FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash git curl jq ca-certificates gnupg nodejs npm \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @anthropic-ai/claude-code

COPY pyproject.toml /tmp/pyproject.toml
RUN pip install --no-cache-dir --break-system-packages /tmp/

RUN useradd -m -s /bin/bash agent
USER agent
WORKDIR /home/agent/sync-forge

COPY --chown=agent:agent sync_forge/ sync_forge/
COPY --chown=agent:agent templates/ templates/
COPY --chown=agent:agent entrypoint.sh ./
RUN chmod +x entrypoint.sh

ENTRYPOINT ["./entrypoint.sh"]
