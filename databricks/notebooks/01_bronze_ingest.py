# Databricks notebook source
# Reads raw JSON landed by Kafka (weather) and dltHub (OpenAQ) from the
# `raw` container in ADLS Gen2 -- the only thing the data lake holds.
# Writes append-only Bronze as managed Delta tables (no LOCATION): Databricks
# owns the physical storage for these from here on, the lake does not.

spark.sql("CREATE SCHEMA IF NOT EXISTS bronze")

# Account name isn't sensitive (only the key is, and that's set as a Spark
# config on the cluster -- see docs/azure_portal_setup.md step 5), so it's
# hardcoded here rather than pulled from a secret scope.
STORAGE_ACCOUNT = "sgairqdatalake"
raw_path = f"abfss://raw@{STORAGE_ACCOUNT}.dfs.core.windows.net"

# recursiveFileLookup disables Spark's Hive-style partition discovery on the
# weather/dt=YYYY-MM-DD/ folders. Without it, Spark injects its own `dt`
# column (DATE, parsed from the folder name) which collides with and
# silently overwrites OpenWeather's own `dt` field in the JSON payload (the
# reading's Unix timestamp, an integer) -- same column name, two different
# meanings, partition discovery wins and 02_silver_transform.py's
# from_unixtime(dt) then fails on a DATE instead of the expected BIGINT.
weather_raw = spark.read.option("recursiveFileLookup", "true").json(f"{raw_path}/weather/")
weather_raw.write.format("delta").mode("append").saveAsTable("bronze.weather")

openaq_raw = spark.read.option("recursiveFileLookup", "true").json(f"{raw_path}/openaq/measurements/")
openaq_raw.write.format("delta").mode("append").saveAsTable("bronze.openaq")
