# Disposable execution sandbox for Python repositories.
# Prebuilt and pinned by the platform; the agent NEVER builds images from
# untrusted repo content. Runs as a non-root user with git + coreutils
# (coreutils provides `timeout`, used to bound every command).
FROM python:3.12-slim

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git ca-certificates coreutils \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 -s /bin/bash appuser \
    && mkdir -p /workspace \
    && chown -R appuser:appuser /workspace

# Common test/build tooling preinstalled so offline test runs don't need network.
RUN pip install --no-cache-dir \
        virtualenv \
        pytest \
        pytest-json-report

# Console scripts from `pip install --user` (poetry, pipenv, ...) land in
# ~/.local/bin. Commands run via `bash -lc` (login shell), which sources
# /etc/profile and would otherwise reset PATH, so expose it via profile.d too.
RUN printf 'export PATH="$HOME/.local/bin:$PATH"\n' > /etc/profile.d/local-bin.sh \
    && chmod 0644 /etc/profile.d/local-bin.sh

USER appuser
WORKDIR /workspace
ENV HOME=/home/appuser
# Console scripts from `pip install --user` (e.g. poetry, pipenv) land here; keep
# them on PATH so detected install/test commands can invoke them across execs.
ENV PATH="/home/appuser/.local/bin:${PATH}"

# Kept alive by the SandboxManager; commands run via `docker exec`.
CMD ["sleep", "infinity"]
