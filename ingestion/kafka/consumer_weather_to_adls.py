"""Consumes the `weather.current` Kafka topic and batches raw messages into
newline-delimited JSON files written to `raw/weather/dt=YYYY-MM-DD/` in ADLS
Gen2 -- the bridge between Kafka (streaming ingestion) and the Data Lake that
databricks/notebooks/01_bronze_ingest.py reads from. Runs continuously;
flushes the current batch when either FLUSH_MAX_MESSAGES or
FLUSH_INTERVAL_SECONDS is reached, whichever comes first.
"""
import json
import os
import time
import uuid
from datetime import datetime, timezone

from azure.storage.blob import BlobServiceClient
from kafka import KafkaConsumer

BOOTSTRAP_SERVERS = os.environ["KAFKA_BOOTSTRAP_SERVERS"]
TOPIC = os.environ.get("KAFKA_TOPIC_WEATHER", "weather.current")
GROUP_ID = os.environ.get("KAFKA_CONSUMER_GROUP", "weather-to-adls")

STORAGE_ACCOUNT = os.environ["AZURE_STORAGE_ACCOUNT_NAME"]
STORAGE_KEY = os.environ["AZURE_STORAGE_ACCOUNT_KEY"]
CONTAINER = os.environ.get("AZURE_STORAGE_CONTAINER_RAW", "raw")

FLUSH_INTERVAL_SECONDS = int(os.environ.get("FLUSH_INTERVAL_SECONDS", "60"))
FLUSH_MAX_MESSAGES = int(os.environ.get("FLUSH_MAX_MESSAGES", "100"))


def get_container_client():
    account_url = f"https://{STORAGE_ACCOUNT}.blob.core.windows.net"
    service = BlobServiceClient(account_url=account_url, credential=STORAGE_KEY)
    return service.get_container_client(CONTAINER)


def flush(container_client, batch: list[dict]) -> None:
    if not batch:
        return
    dt = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    blob_name = f"weather/dt={dt}/{uuid.uuid4()}.json"
    body = "\n".join(json.dumps(msg) for msg in batch)
    container_client.upload_blob(name=blob_name, data=body, overwrite=False)
    print(f"wrote {len(batch)} weather readings to {blob_name}")


def main() -> None:
    consumer = KafkaConsumer(
        TOPIC,
        bootstrap_servers=BOOTSTRAP_SERVERS,
        group_id=GROUP_ID,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="earliest",
        enable_auto_commit=True,
    )
    container_client = get_container_client()

    batch: list[dict] = []
    last_flush = time.monotonic()

    # poll() with a timeout (rather than iterating the consumer directly)
    # so the time-based flush still fires during a lull with no messages --
    # weather-producer only publishes once per location per poll cycle,
    # which can easily be longer than FLUSH_INTERVAL_SECONDS.
    while True:
        records = consumer.poll(timeout_ms=5000)
        for messages in records.values():
            for message in messages:
                batch.append(message.value)

        elapsed = time.monotonic() - last_flush
        if batch and (len(batch) >= FLUSH_MAX_MESSAGES or elapsed >= FLUSH_INTERVAL_SECONDS):
            # A transient Azure upload failure must not kill a process meant
            # to run forever -- log it and retry the same batch next loop
            # instead of dropping it or crashing.
            try:
                flush(container_client, batch)
                batch = []
                last_flush = time.monotonic()
            except Exception as exc:
                print(f"failed to flush batch, will retry: {exc}")


if __name__ == "__main__":
    main()
