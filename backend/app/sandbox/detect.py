"""Environment detection.

Pure logic over the set of files present at the repository root plus a reader
callback, so it is fully unit-testable without a container. The DockerSandbox
gathers the file set / file contents via ``exec`` and calls ``detect_environment``.

Supported now: Python (pip / poetry) and Node.js (npm / yarn / pnpm).
"""

from __future__ import annotations

import json
from collections.abc import Callable

from app.sandbox.models import EnvDetection
from app.schemas.enums import Language

FileReader = Callable[[str], str | None]

# Marker files we probe for at the repo root.
PY_MARKERS = (
    "pyproject.toml",
    "requirements.txt",
    "setup.py",
    "setup.cfg",
    "poetry.lock",
    "Pipfile",
)
NODE_MARKERS = ("package.json",)


def _detect_node(present: set[str], read: FileReader) -> EnvDetection:
    files = [f for f in NODE_MARKERS if f in present]
    # Package manager from lockfile.
    if "pnpm-lock.yaml" in present:
        pm, install = "pnpm", "pnpm install --frozen-lockfile=false"
    elif "yarn.lock" in present:
        pm, install = "yarn", "yarn install"
    elif "package-lock.json" in present:
        pm, install = "npm", "npm ci || npm install"
    else:
        pm, install = "npm", "npm install"

    for lock in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml"):
        if lock in present:
            files.append(lock)

    # Prefer the package.json "test" script if present.
    test_command = f"{pm} test --silent" if pm != "npm" else "npm test --silent"
    notes = None
    raw = read("package.json")
    if raw:
        try:
            pkg = json.loads(raw)
            scripts = pkg.get("scripts", {}) or {}
            if "test" in scripts:
                test_command = f"{pm} test"
            else:
                test_command = "npx --no-install jest --ci || npx jest --ci"
                notes = "No 'test' script; falling back to jest."
        except json.JSONDecodeError:
            notes = "package.json is not valid JSON; using default test command."

    return EnvDetection(
        language=Language.NODE,
        package_manager=pm,
        install_command=install,
        test_command=test_command,
        files_found=files,
        notes=notes,
    )


def _detect_python(present: set[str], read: FileReader) -> EnvDetection:
    files = [f for f in PY_MARKERS if f in present]

    is_poetry = False
    if "poetry.lock" in present:
        is_poetry = True
    elif "pyproject.toml" in present:
        raw = read("pyproject.toml") or ""
        if "[tool.poetry]" in raw:
            is_poetry = True

    # Invoke pytest via `python -m pytest` (not the bare console script) so the
    # repo root is added to sys.path — this makes `src/`-layout imports resolve.
    if is_poetry:
        pm = "poetry"
        install = "pip install poetry && poetry install --no-interaction --no-ansi"
        test_command = "poetry run python -m pytest -p no:cacheprovider -q"
    elif "Pipfile" in present:
        pm = "pipenv"
        install = "pip install pipenv && pipenv install --dev --skip-lock"
        test_command = "pipenv run python -m pytest -p no:cacheprovider -q"
    else:
        pm = "pip"
        parts = []
        if "requirements.txt" in present:
            parts.append("pip install -r requirements.txt")
        if "pyproject.toml" in present or "setup.py" in present or "setup.cfg" in present:
            parts.append("pip install -e . || pip install .")
        if not parts:
            parts.append("true")  # nothing to install
        install = " && ".join(parts)
        test_command = "python -m pytest -p no:cacheprovider -q"

    return EnvDetection(
        language=Language.PYTHON,
        package_manager=pm,
        install_command=install,
        test_command=test_command,
        files_found=files,
    )


def detect_environment(present_files: set[str], read_file: FileReader) -> EnvDetection:
    """Detect language + package manager + install/test commands.

    Node is checked first: a repo with both ``package.json`` and a Python file is
    most often a JS project with tooling scripts.
    """
    present = {p.strip().lstrip("./") for p in present_files}

    if any(m in present for m in NODE_MARKERS):
        return _detect_node(present, read_file)
    if any(m in present for m in PY_MARKERS):
        return _detect_python(present, read_file)

    return EnvDetection(
        language=Language.UNKNOWN,
        package_manager="unknown",
        install_command="true",
        test_command="false",
        files_found=[],
        notes="No recognized Python or Node.js project markers were found.",
    )
