# Disposable execution sandbox for Node.js repositories.
# Prebuilt and pinned by the platform; the agent NEVER builds images from
# untrusted repo content. The official node image ships a non-root `node` user
# (uid 1000); we run as that user. git + coreutils provide cloning and the
# `timeout` command used to bound every exec.
FROM node:22-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git ca-certificates coreutils \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /workspace \
    && chown -R node:node /workspace

# Enable corepack so pnpm/yarn are available without a network fetch at runtime.
RUN corepack enable

USER node
WORKDIR /workspace
ENV HOME=/home/node

CMD ["sleep", "infinity"]
