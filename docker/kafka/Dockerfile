# Build context is repo root (see docker-compose.yml), so paths below are
# relative to the project root, not this docker/ folder.
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY ingestion/kafka/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ingestion/kafka/producer_weather.py .

CMD ["python", "producer_weather.py"]
