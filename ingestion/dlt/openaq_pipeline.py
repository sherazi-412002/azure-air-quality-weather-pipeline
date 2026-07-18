"""dltHub pipeline that batch-loads historical OpenAQ air-quality data into
the `raw` container of ADLS Gen2. Kestra triggers this as a scheduled
batch task, separate from the always-on Kafka weather stream.

OpenAQ v3 API notes (why this is a two-hop fetch instead of one call):
- There's no flat `/measurements?city=` search in v3. Locations are filtered
  by ISO country code (or bbox / coordinates+radius), not city name.
- Measurements aren't attached to locations directly -- each location has one
  sensor per parameter (PM2.5, PM10, ...), and readings are pulled per
  sensor via /sensors/{id}/measurements/daily.
- Every v3 request requires an `X-API-Key` header. Get a free key at
  https://explore.openaq.org/register and set OPENAQ_API_KEY.
- `date_from`/`sort`/`order_by` are all silently ignored on
  /measurements/daily -- confirmed by testing against live sensors, not an
  assumption. Results are always oldest-first for the sensor's entire
  history, so a sensor active since 2016 returns 2016 data regardless of
  what you pass. OPENAQ_BACKFILL_DAYS can't be enforced as a request filter
  because of this; the only way to reach *recent* data is to discover the
  total count and jump straight to the last page.
"""
import os
import time

import dlt
import requests

OPENAQ_BASE_URL = os.environ.get("OPENAQ_BASE_URL", "https://api.openaq.org/v3")
OPENAQ_API_KEY = os.environ["OPENAQ_API_KEY"]
OPENAQ_COUNTRIES = [
    c.strip() for c in os.environ.get("OPENAQ_COUNTRIES", "PK").split(",") if c.strip()
]  # ISO 3166-1 alpha-2, comma-separated
OPENAQ_MAX_ROWS_PER_SENSOR = int(os.environ.get("OPENAQ_MAX_ROWS_PER_SENSOR", "1000"))
OPENAQ_MAX_LOCATIONS_PER_COUNTRY = int(
    os.environ.get("OPENAQ_MAX_LOCATIONS_PER_COUNTRY", "50")
)

HEADERS = {"X-API-Key": OPENAQ_API_KEY}


def get(url: str, params: dict) -> requests.Response:
    # OpenAQ's free tier caps at 60 req/min. Fetching each sensor's recent
    # page takes 2 calls (count discovery + the page itself), so anything
    # beyond a handful of locations blows through that quickly with no
    # backoff. Retry on 429 using Retry-After when present, else a fixed
    # backoff long enough to clear the per-minute window.
    for attempt in range(5):
        resp = requests.get(url, headers=HEADERS, params=params, timeout=30)
        if resp.status_code != 429:
            resp.raise_for_status()
            return resp
        wait = int(resp.headers.get("Retry-After", 15))
        print(f"rate limited, waiting {wait}s (attempt {attempt + 1}/5)")
        time.sleep(wait)
    resp.raise_for_status()
    return resp


def get_locations(country: str, limit: int) -> list[dict]:
    # /locations has no server-side recency sort either, and its default
    # ordering surfaces long-decommissioned regulatory monitors first (some
    # haven't reported since 2016) -- confirmed live stations exist (IDs in
    # the millions, i.e. recently registered) but sit far past position 100
    # in that default order. Pull a wide candidate pool, then sort
    # client-side by datetimeLast and keep the most recently active ones.
    resp = get(
        f"{OPENAQ_BASE_URL}/locations",
        params={"iso": country, "limit": max(limit * 20, 300)},
    )
    locations = resp.json()["results"]
    locations.sort(
        key=lambda loc: (loc.get("datetimeLast") or {}).get("utc") or "",
        reverse=True,
    )
    return locations[:limit]


def get_recent_sensor_measurements(sensor_id: int, limit: int) -> list[dict]:
    # Discover the total record count, then fetch only the last page --
    # see the module docstring for why this is necessary.
    resp = get(
        f"{OPENAQ_BASE_URL}/sensors/{sensor_id}/measurements/daily",
        params={"limit": 1},
    )
    found = resp.json().get("meta", {}).get("found", 0)
    if found == 0:
        return []

    last_page = max(1, -(-found // limit))  # ceil division
    resp = get(
        f"{OPENAQ_BASE_URL}/sensors/{sensor_id}/measurements/daily",
        params={"limit": limit, "page": last_page},
    )
    return resp.json().get("results", [])


@dlt.resource(name="measurements", write_disposition="append")
def openaq_measurements():
    for country in OPENAQ_COUNTRIES:
        for location in get_locations(country, limit=OPENAQ_MAX_LOCATIONS_PER_COUNTRY):
            for sensor in location.get("sensors", []):
                readings = get_recent_sensor_measurements(
                    sensor["id"], limit=OPENAQ_MAX_ROWS_PER_SENSOR
                )
                if not readings:
                    continue
                yield [
                    {
                        "country": country,
                        "location_id": location["id"],
                        "location_name": location.get("name"),
                        "parameter": sensor.get("parameter", {}).get("name"),
                        "unit": sensor.get("parameter", {}).get("units"),
                        "value": reading.get("value"),
                        "measured_at": reading.get("period", {}).get("datetimeFrom", {}).get("utc"),
                    }
                    for reading in readings
                ]


def run() -> None:
    # bucket_url in .dlt/secrets.toml already points at the `raw`
    # container, so dataset_name here becomes the entity folder inside it:
    # raw/openaq/measurements/<load_id>.<file_id>.jsonl
    pipeline = dlt.pipeline(
        pipeline_name="openaq_historical",
        destination="filesystem",  # configured for azure via .dlt/secrets.toml
        dataset_name="openaq",
    )
    load_info = pipeline.run(openaq_measurements())
    print(load_info)


if __name__ == "__main__":
    run()
