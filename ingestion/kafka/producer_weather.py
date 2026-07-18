"""Polls the OpenWeather current-weather endpoint for one or more locations
and publishes each reading to the `weather.current` Kafka topic. Kestra
schedules this on an interval; downstream, a consumer (or Kestra task) lands
raw messages into the `raw` container of ADLS Gen2 as the Bronze source.
"""
import json
import os
import time

import requests
from kafka import KafkaProducer

BOOTSTRAP_SERVERS = os.environ["KAFKA_BOOTSTRAP_SERVERS"]
TOPIC = os.environ.get("KAFKA_TOPIC_WEATHER", "weather.current")
API_KEY = os.environ["OPENWEATHER_API_KEY"]
# "City,CC|City,CC" -- OpenWeather's `q` param accepts "City,CountryCode"
# directly, so each entry is passed straight through.
LOCATIONS = [
    loc.strip()
    for loc in os.environ.get("OPENWEATHER_LOCATIONS", "Lahore,PK").split("|")
    if loc.strip()
]
POLL_SECONDS = int(os.environ.get("POLL_SECONDS", "300"))

URL = "https://api.openweathermap.org/data/2.5/weather"


def fetch_current_weather(location: str) -> dict:
    resp = requests.get(
        URL,
        params={"q": location, "appid": API_KEY, "units": "metric"},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    producer = KafkaProducer(
        bootstrap_servers=BOOTSTRAP_SERVERS,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
    )
    while True:
        for location in LOCATIONS:
            # A single timeout/network hiccup on one location must not kill
            # a process meant to run forever -- log it and keep polling.
            try:
                payload = fetch_current_weather(location)
                producer.send(TOPIC, payload)
                print(f"published weather reading for {location}")
            except requests.exceptions.RequestException as exc:
                print(f"failed to fetch weather for {location}: {exc}")
        producer.flush()
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
