# Air Quality and Weather Data Pipeline

End-to-end pipeline: OpenWeather (streaming) + OpenAQ (historical batch) →
Kafka / dltHub ingestion → Kestra orchestration → Azure Data Lake Gen2
(raw only) → Azure Databricks as the warehouse (Bronze/Silver/Gold managed
Delta tables, Hive metastore) → dbt → Streamlit dashboard. Everything except
storage and compute (Databricks) runs in Docker. See
[docs/data_lake_structure.md](docs/data_lake_structure.md) for why the lake
and the warehouse are split this way.

## Project structure

```
.
├── infra/terraform/        # IaC — Storage (ADLS Gen2), Databricks, Key Vault, ACR.
│                            #   Code only for now; you're provisioning by hand first
│                            #   (see docs/azure_portal_setup.md), Terraform is for later.
├── docker/                  # One Dockerfile per service, build context = repo root
│   ├── kafka/Dockerfile     #   -> builds ingestion/kafka (weather producer)
│   ├── kafka-consumer/Dockerfile #   -> builds ingestion/kafka (Kafka -> raw/weather/ consumer)
│   ├── dlt/Dockerfile       #   -> builds ingestion/dlt (OpenAQ batch loader)
│   ├── kestra/Dockerfile    #   -> extends kestra/kestra with flows baked in
│   ├── dbt/Dockerfile       #   -> builds dbt/
│   └── dashboard/Dockerfile #   -> builds dashboard/
├── ingestion/
│   ├── kafka/               # OpenWeather producer -> weather.current topic
│   │                        #   + consumer -> raw/weather/dt=.../ in ADLS
│   └── dlt/                 # dltHub batch pipeline -> OpenAQ historical JSON
├── orchestration/kestra/    # Kestra flow definitions (schedules ingestion + Databricks + dbt)
├── databricks/
│   ├── notebooks/           # 01_bronze_ingest -> 02_silver_transform -> 03_gold_aggregate
│   └── jobs/                # Databricks Jobs API task graph (job_config.json)
├── dbt/                     # Models on top of the Gold Delta table
├── dashboard/                # Streamlit app reading Gold via Databricks SQL
├── docs/azure_portal_setup.md
├── docker-compose.yml
└── .env.example
```

Each Dockerfile's `COPY` paths are relative to the repo root (the build
`context` in `docker-compose.yml` is `.`, with `dockerfile:` pointing into
`docker/<service>/`) — that's what lets the Dockerfiles live together under
`docker/` while the application code stays organized by function.

## Phases

**Phase 1 — Provision Azure services (manual, via Portal)**
Follow [docs/azure_portal_setup.md](docs/azure_portal_setup.md): Resource
Group → Storage Account with hierarchical namespace (ADLS Gen2), one
`raw` container for raw data → Azure Databricks workspace + cluster +
SQL warehouse + job. Key Vault and Container Registry are optional add-ons
in the same doc. Copy `.env.example` → `.env` and fill in what you create.

**Phase 2 — Ingestion layer**
`docker compose up kafka zookeeper weather-producer weather-consumer`
streams current weather into Kafka and writes it into `raw/weather/dt=.../`.
`docker compose run openaq-batch` runs the dltHub batch load of OpenAQ
historical data into `raw/openaq/measurements/`. Both land raw JSON into the
`raw` container.

**Phase 3 — Orchestration**
`docker compose up kestra postgres` and import
`orchestration/kestra/flows/air_quality_pipeline.yml`. This is the single
place that schedules ingestion, triggers the Databricks job graph, and runs
dbt — matching the "Unified Orchestration" box in the architecture diagram.

**Phase 4 — Databricks as the warehouse (medallion architecture)**
Import `databricks/notebooks/*.py` into your workspace (or push via Databricks
Repos), and create a Job from `databricks/jobs/job_config.json`. This reads
raw JSON from `raw` and writes Bronze → Silver → Gold as managed Delta tables
in the Hive metastore (`bronze.weather`, `silver.openaq`,
`gold.air_quality_weather`, ...) — Databricks owns that storage, it's not in
ADLS. See [docs/data_lake_structure.md](docs/data_lake_structure.md).

**Phase 5 — Analytics engineering (dbt)**
`docker compose run dbt run` builds `dbt/models/staging` (thin view over
Gold) and `dbt/models/marts` (the daily rollup the dashboard reads).

**Phase 6 — Dashboard**
`docker compose up dashboard` serves Streamlit on `localhost:8501`, querying
the Gold mart through a Databricks SQL warehouse.

**Phase 7 — IaC (later)**
Once the manual setup is stable, `infra/terraform` reproduces it — either as
a second environment (`terraform apply` with a new `environment` var) or by
importing the hand-created resources into Terraform state. See the last
section of `docs/azure_portal_setup.md`.

## Quick start

```bash
cp .env.example .env      # fill in values from the Azure resources you created
docker compose up -d zookeeper kafka weather-producer weather-consumer kestra postgres
docker compose run --rm openaq-batch
docker compose run --rm dbt run
docker compose up -d dashboard
```
