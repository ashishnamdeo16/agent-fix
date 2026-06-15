# Sandbox images

Prebuilt, pinned execution environments for untrusted repository code. The
agent runs all cloned code **inside** these disposable containers and never
builds an image from repo content.

## Build

```bash
docker build -t autofix/sandbox-python:latest sandbox-images/python
docker build -t autofix/sandbox-node:latest   sandbox-images/node
```

(Or `make sandbox-images` once the Makefile lands in Phase 6.)

## What they provide

| Image                      | Base             | User (uid)   | Tooling                                  |
|----------------------------|------------------|--------------|------------------------------------------|
| `autofix/sandbox-python`   | `python:3.12-slim` | `appuser` (1000) | git, coreutils (`timeout`), virtualenv, pytest |
| `autofix/sandbox-node`     | `node:22-slim`     | `node` (1000)    | git, coreutils (`timeout`), corepack (pnpm/yarn) |

## Security posture (enforced by the SandboxManager at run time)

- Non-root user, `cap_drop: ALL`, `no-new-privileges`.
- CPU (`--cpus`), memory (`--memory`), and `--pids-limit` caps.
- Network connected only during clone + dependency install, then **disconnected**
  (network `none`) for the test/patch phase.
- Per-command wall-clock timeout via `timeout(1)`.
- Disposable: one container per job, force-removed on completion; an orphan
  reaper cleans up by label.
