# Build context is repo root (see docker-compose.yml), so paths below are
# relative to the project root, not this docker/ folder.
FROM python:3.11-slim

WORKDIR /usr/app
RUN pip install --no-cache-dir dbt-databricks==1.8.3
COPY dbt/ .

# ENTRYPOINT (not CMD) so `docker compose run dbt run` appends "run" to
# "dbt" instead of replacing the whole command -- `run` alone isn't an
# executable.
ENTRYPOINT ["dbt"]
CMD ["run"]
