# Data Lake vs. Warehouse

**ADLS Gen2 holds raw data only.** One container, `raw`. It is a
replay/audit source of truth for what was actually ingested — nothing else.

**Databricks is the warehouse.** Bronze, Silver, and Gold are managed Delta
tables in Databricks' Hive metastore (`CREATE SCHEMA` + `saveAsTable`, no
`LOCATION`). Databricks owns and manages that physical storage itself — it
is not a folder you create or reason about in the data lake. Every reader
downstream of Bronze (Silver notebook, Gold notebook, dbt, the Streamlit
dashboard) addresses data by `schema.table`, never by ADLS path.

```
Data Lake (ADLS Gen2)                    Databricks (Hive metastore)
──────────────────────                   ───────────────────────────
raw/                                      bronze.weather
├── weather/dt=YYYY-MM-DD/*.json   ───▶   bronze.openaq
└── openaq/measurements/*.jsonl          silver.weather
                                          silver.openaq
                                          gold.air_quality_weather
                                          gold.mart_daily_air_quality (dbt)
```

## Why split it this way

- **Storage lifecycle**: `raw` can get a cheap-tier/TTL policy for raw
  files without touching anything downstream — Bronze/Silver/Gold aren't in
  that container, so a lifecycle rule on `raw` can't accidentally expire
  a Delta table.
- **One access model to reason about**: Databricks clusters need exactly one
  ADLS credential (read access to `raw`, via the storage-key Spark
  config in `docs/azure_portal_setup.md` step 3.5). Bronze/Silver/Gold
  access is entirely inside Databricks' own permission model — no second set
  of storage-level ACLs to keep in sync.
- **dbt and the dashboard were already table-oriented**: `dbt/profiles.yml.example`
  targets `schema: gold` and `dashboard/app.py` runs
  `SELECT * FROM gold.mart_daily_air_quality` — both already assumed
  Databricks-as-warehouse. The notebooks were the one place still using raw
  ABFSS paths for Bronze/Silver/Gold; that's now fixed (see below).
  (Note: the `catalog` isn't `hive_metastore` -- newer Databricks
  accounts/workspaces have legacy Hive Metastore access disabled entirely;
  Bronze/Silver/Gold land in an auto-provisioned "workspace catalog" instead,
  e.g. `dbw_airq_dev` for a workspace named `dbw-airq-dev`. See
  `dbt/profiles.yml.example` for how to find yours.)

## Rules

- `raw` is the **only** thing in ADLS Gen2 (`infra/terraform/storage.tf`
  → `data_lake_containers = ["raw"]`). Don't add bronze/silver/gold
  containers back.
- Partition `raw` by ingestion date (`dt=YYYY-MM-DD`) so replays and
  backfills are cheap.
- Bronze/Silver/Gold are schemas in the Hive metastore
  (`spark.sql("CREATE SCHEMA IF NOT EXISTS bronze")` etc., done once per
  notebook run — idempotent). Tables: `bronze.weather`, `bronze.openaq`,
  `silver.weather`, `silver.openaq`, `gold.air_quality_weather`.
- Notebooks read/write with `spark.table(...)` /
  `.saveAsTable(...)`, never `spark.read.format("delta").load(<path>)`.

## Fix applied when this was changed

`databricks/notebooks/01_bronze_ingest.py`, `02_silver_transform.py`, and
`03_gold_aggregate.py` previously built `abfss://bronze@.../weather` /
`abfss://silver@.../openaq` / `abfss://gold@.../air_quality_weather` paths
by hand and used `.load()`/`.save()`. Rewritten to `spark.table("bronze.weather")`
/ `.saveAsTable("silver.weather")` etc., with a `CREATE SCHEMA IF NOT
EXISTS` per layer. `infra/terraform/databricks.tf` also dropped the
`azurerm_databricks_access_connector` resource — that's a Unity Catalog
mechanism and isn't used once Bronze/Silver/Gold aren't external-location
tables. `databricks_sku` default changed from `premium` to `standard`
accordingly (Premium was only there for Unity Catalog).

## Kafka → `raw/weather/` bridge

`01_bronze_ingest.py` reads `raw_path/weather/`, which is written by
`ingestion/kafka/consumer_weather_to_adls.py` (Docker service
`weather-consumer`), not by the producer itself. The producer only
publishes to the `weather.current` topic; the consumer polls that topic,
batches messages (flushed every `FLUSH_MAX_MESSAGES` or
`FLUSH_INTERVAL_SECONDS`, whichever comes first), and writes each batch as
one newline-delimited JSON blob to `raw/weather/dt=YYYY-MM-DD/<uuid>.json`
via the Azure Blob SDK (works against an ADLS Gen2 account the same as
against a plain storage account for simple blob writes).
