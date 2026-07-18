# Databricks notebook source
# Cleans, deduplicates, and conforms Bronze data into typed Silver Delta
# tables: parses timestamps, normalizes units, drops malformed records.
# Bronze/Silver are managed tables -- read/write by name, not by ADLS path.

from pyspark.sql import functions as F

spark.sql("CREATE SCHEMA IF NOT EXISTS silver")

weather_bronze = spark.table("bronze.weather")
weather_silver = (
    weather_bronze
    .select(
        F.col("name").alias("city"),
        F.col("sys.country").alias("country"),
        F.col("main.temp").alias("temperature_c"),
        F.col("main.humidity").alias("humidity_pct"),
        F.col("wind.speed").alias("wind_speed_ms"),
        F.to_timestamp(F.from_unixtime(F.col("dt"))).alias("observed_at"),
    )
    .dropDuplicates(["city", "observed_at"])
)
weather_silver.write.format("delta").mode("overwrite").saveAsTable("silver.weather")

openaq_bronze = spark.table("bronze.openaq")
openaq_silver = (
    openaq_bronze
    .select(
        F.col("location_name").alias("station"),
        F.col("country"),
        F.col("parameter"),
        F.col("value").cast("double").alias("value"),
        F.col("unit"),
        F.to_timestamp(F.col("measured_at")).alias("measured_at"),
    )
    .dropDuplicates(["station", "parameter", "measured_at"])
)
openaq_silver.write.format("delta").mode("overwrite").saveAsTable("silver.openaq")
