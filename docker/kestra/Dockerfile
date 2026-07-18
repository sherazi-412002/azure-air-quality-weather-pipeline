# Build context is repo root (see docker-compose.yml). Extends the official
# image with the flow definitions baked in. Local dev still bind-mounts
# orchestration/kestra/flows for live editing (see docker-compose.yml); this
# image matters once you deploy Kestra somewhere without that mount.
FROM kestra/kestra:latest

COPY orchestration/kestra/flows /app/flows
