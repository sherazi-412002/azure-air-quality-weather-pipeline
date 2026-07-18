# Build context is repo root (see docker-compose.yml), so paths below are
# relative to the project root, not this docker/ folder.
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY ingestion/dlt/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ingestion/dlt/openaq_pipeline.py .
# .dlt/secrets.toml is git-ignored and holds credentials — mount it at
# runtime (see docker-compose.yml) rather than baking it into the image.

CMD ["python", "openaq_pipeline.py"]
