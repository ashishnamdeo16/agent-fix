"""Docker-backed SandboxManager.

Disposable, single-use containers with strict isolation:

* non-root user (from the image), ``cap_drop: ALL``, ``no-new-privileges``
* CPU (``nano_cpus``), memory (``mem_limit``), and ``pids_limit`` caps
* network connected only for clone + dependency install, then **disconnected**
  (network ``none``) for the test/patch phase
* every command bounded by ``timeout(1)`` inside the container
* force-removed on completion; ``reap_orphans`` cleans up by label

The Docker SDK is synchronous, so every blocking call is dispatched to a thread
via ``asyncio.to_thread`` to keep the event loop responsive.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

from app.core.config import Settings
from app.core.errors import SandboxError
from app.core.logging import get_logger
from app.core.utils import new_id
from app.sandbox.base import (
    SANDBOX_ID_LABEL,
    SANDBOX_LABEL,
    SandboxManager,
    config_for_language,
)
from app.sandbox.detect import detect_environment
from app.sandbox.models import (
    CommandResult,
    EnvDetection,
    PatchApplyResult,
    SandboxConfig,
    SandboxHandle,
    TestSummary,
)
from app.sandbox.patch import (
    build_apply_script,
    build_diff_command,
    build_revert_script,
    diff_stats,
)
from app.sandbox.test_parsers import framework_for_command, parse_test_output
from app.schemas.enums import ExecutionResult, Language

log = get_logger(__name__)

_PROBE_FILES = ("package.json", "pyproject.toml", "requirements.txt")


class DockerSandboxManager(SandboxManager):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Any | None = None
        self._client_error: str | None = None
        self._configs: dict[str, SandboxConfig] = {}
        self._logs: dict[str, str] = {}

    # ---- client lifecycle ----

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        try:
            import docker  # imported lazily so the app runs without docker installed

            client = docker.from_env()
            client.ping()
        except Exception as exc:  # noqa: BLE001
            self._client_error = str(exc)
            raise SandboxError(
                "Docker daemon is not available. Start Docker to run sandboxes.",
                details={"cause": str(exc)},
            ) from exc
        self._client = client
        return client

    async def _run(self, fn, *args, **kwargs):  # type: ignore[no-untyped-def]
        return await asyncio.to_thread(fn, *args, **kwargs)

    # ---- exec primitive ----

    async def _exec(
        self,
        handle: SandboxHandle,
        script: str,
        *,
        timeout_seconds: int,
        workdir: str | None = None,
    ) -> CommandResult:
        client = self._get_client()
        container = await self._run(client.containers.get, handle.container_id)
        # Bound the command with coreutils `timeout`; 124/137 indicate a kill.
        wrapped = ["timeout", "-k", "5", f"{timeout_seconds}s", "bash", "-lc", script]

        started = time.perf_counter()
        exec_kwargs: dict[str, Any] = {"demux": True}
        if workdir:
            exec_kwargs["workdir"] = workdir
        exit_code, output = await self._run(container.exec_run, wrapped, **exec_kwargs)
        duration_ms = int((time.perf_counter() - started) * 1000)

        stdout_b, stderr_b = output if isinstance(output, tuple) else (output, None)
        stdout = (stdout_b or b"").decode("utf-8", errors="replace")
        stderr = (stderr_b or b"").decode("utf-8", errors="replace")
        timed_out = exit_code in (124, 137)

        return CommandResult(
            command=script,
            exit_code=int(exit_code if exit_code is not None else -1),
            stdout=stdout,
            stderr=stderr,
            duration_ms=duration_ms,
            timed_out=timed_out,
        )

    # ---- lifecycle ----

    async def create_sandbox(self, *, sandbox_id: str, language: Language) -> SandboxHandle:
        client = self._get_client()
        config = config_for_language(self._settings, language)
        self._configs[sandbox_id] = config
        name = f"autofix-{sandbox_id[:8]}-{new_id()[:6]}"

        def _create() -> Any:
            return client.containers.run(
                config.image,
                command=["sleep", "infinity"],
                name=name,
                detach=True,
                working_dir=config.work_dir,
                labels={SANDBOX_LABEL: "true", SANDBOX_ID_LABEL: sandbox_id},
                # ---- security / resource controls ----
                network_mode="bridge",  # online for clone + install; disconnected later
                mem_limit=config.memory_limit,
                nano_cpus=int(config.cpu_limit * 1_000_000_000),
                pids_limit=config.pids_limit,
                cap_drop=["ALL"],
                security_opt=["no-new-privileges:true"],
                read_only=False,
                tmpfs={"/tmp": "rw,size=256m"},  # noqa: S108 - isolated container tmpfs
                auto_remove=False,
            )

        try:
            container = await self._run(_create)
        except SandboxError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise SandboxError(
                f"Failed to create sandbox from image '{config.image}'.",
                details={"cause": str(exc)},
            ) from exc

        log.info("sandbox.created", sandbox_id=sandbox_id, image=config.image, name=name)
        return SandboxHandle(
            id=sandbox_id,
            container_id=container.id,
            name=name,
            language=language,
            repo_dir=config.repo_dir,
            online=True,
        )

    async def clone_repo(
        self, handle: SandboxHandle, url: str, *, commit: str | None = None
    ) -> CommandResult:
        config = self._configs[handle.id]
        checkout = f" && git -C {handle.repo_dir} checkout {commit}" if commit else ""
        script = (
            f"rm -rf {handle.repo_dir} && "
            f"git clone --depth 1 {url} {handle.repo_dir}{checkout}"
        )
        res = await self._exec(
            handle, script, timeout_seconds=self._settings.repo_clone_timeout_seconds
        )
        log.info("sandbox.clone", sandbox_id=handle.id, ok=res.ok, exit=res.exit_code)
        if not res.ok:
            raise SandboxError(
                "Repository clone failed.",
                details={"stderr": res.stderr[-2000:], "exit_code": res.exit_code},
            )
        _ = config
        return res

    async def detect_environment(self, handle: SandboxHandle) -> EnvDetection:
        listing = await self._exec(
            handle, f"cd {handle.repo_dir} && ls -1A", timeout_seconds=30
        )
        present = {line.strip() for line in listing.stdout.splitlines() if line.strip()}

        contents: dict[str, str] = {}
        for fname in _PROBE_FILES:
            if fname in present:
                read = await self._exec(
                    handle, f"cat {handle.repo_dir}/{fname}", timeout_seconds=30
                )
                if read.ok:
                    contents[fname] = read.stdout

        env = detect_environment(present, contents.get)
        log.info(
            "sandbox.detect",
            sandbox_id=handle.id,
            language=env.language.value,
            pm=env.package_manager,
        )
        return env

    async def install_dependencies(
        self, handle: SandboxHandle, env: EnvDetection
    ) -> CommandResult:
        script = f"cd {handle.repo_dir} && {env.install_command}"
        res = await self._exec(
            handle, script, timeout_seconds=self._settings.sandbox_setup_timeout_seconds
        )
        log.info("sandbox.install", sandbox_id=handle.id, ok=res.ok, exit=res.exit_code)
        return res

    async def go_offline(self, handle: SandboxHandle) -> None:
        if not handle.online:
            return
        client = self._get_client()

        def _disconnect() -> None:
            container = client.containers.get(handle.container_id)
            container.reload()
            networks = container.attrs.get("NetworkSettings", {}).get("Networks", {})
            for net_name in list(networks.keys()):
                try:
                    client.networks.get(net_name).disconnect(container, force=True)
                except Exception:  # noqa: BLE001, S110 - best-effort isolation
                    pass

        await self._run(_disconnect)
        handle.online = False
        log.info("sandbox.offline", sandbox_id=handle.id)

    async def run_tests(self, handle: SandboxHandle, env: EnvDetection) -> TestSummary:
        config = self._configs[handle.id]
        if config.offline_for_tests and handle.online:
            await self.go_offline(handle)

        framework = framework_for_command(env.test_command)
        script = f"cd {handle.repo_dir} && {env.test_command}"
        res = await self._exec(
            handle, script, timeout_seconds=config.test_timeout_seconds
        )
        self._logs[handle.id] = res.combined

        summary = parse_test_output(
            framework,
            stdout=res.stdout,
            stderr=res.stderr,
            exit_code=res.exit_code,
            timed_out=res.timed_out,
            command=env.test_command,
        )
        log.info(
            "sandbox.test",
            sandbox_id=handle.id,
            result=summary.result.value,
            passed=summary.passed,
            failed=summary.failed,
        )
        return summary

    async def apply_patch(self, handle: SandboxHandle, diff: str) -> PatchApplyResult:
        stats = diff_stats(diff)
        if not stats.valid:
            return PatchApplyResult(applied=False, error=stats.error)

        script = build_apply_script(diff, repo_dir=handle.repo_dir)
        res = await self._exec(handle, script, timeout_seconds=120)
        log.info("sandbox.patch", sandbox_id=handle.id, applied=res.ok)
        return PatchApplyResult(
            applied=res.ok,
            files_changed=stats.files_changed,
            additions=stats.additions,
            deletions=stats.deletions,
            error=None if res.ok else (res.stderr[-2000:] or "git apply failed"),
            command_result=res,
        )

    async def read_files(
        self, handle: SandboxHandle, paths: list[str], *, max_bytes: int = 16000
    ) -> dict[str, str]:
        out: dict[str, str] = {}
        for rel in paths[:10]:
            safe = rel.strip().lstrip("/")
            if not safe or ".." in safe:
                continue
            res = await self._exec(
                handle, f"head -c {max_bytes} {handle.repo_dir}/{safe}", timeout_seconds=30
            )
            if res.ok and res.stdout:
                out[safe] = res.stdout
        return out

    async def get_diff(self, handle: SandboxHandle) -> str:
        res = await self._exec(
            handle, build_diff_command(handle.repo_dir), timeout_seconds=60
        )
        return res.stdout

    async def revert(self, handle: SandboxHandle) -> CommandResult:
        return await self._exec(
            handle, build_revert_script(handle.repo_dir), timeout_seconds=60
        )

    async def collect_logs(self, handle: SandboxHandle) -> str:
        return self._logs.get(handle.id, "")

    async def destroy_sandbox(self, handle: SandboxHandle) -> None:
        self._logs.pop(handle.id, None)
        self._configs.pop(handle.id, None)
        try:
            client = self._get_client()
        except SandboxError:
            return

        def _remove() -> None:
            try:
                container = client.containers.get(handle.container_id)
                container.remove(force=True)
            except Exception:  # noqa: BLE001, S110 - already gone is fine
                pass

        await self._run(_remove)
        log.info("sandbox.destroyed", sandbox_id=handle.id)

    async def reap_orphans(self) -> int:
        client = self._get_client()

        def _reap() -> int:
            containers = client.containers.list(
                all=True, filters={"label": f"{SANDBOX_LABEL}=true"}
            )
            count = 0
            for c in containers:
                try:
                    c.remove(force=True)
                    count += 1
                except Exception:  # noqa: BLE001, S110 - best-effort reaping
                    pass
            return count

        removed = await self._run(_reap)
        if removed:
            log.info("sandbox.reaped", count=removed)
        return removed


__all__ = ["DockerSandboxManager", "ExecutionResult"]
