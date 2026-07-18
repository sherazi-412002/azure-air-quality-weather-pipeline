# Databricks notebook source
# Joins Silver weather + air-quality by country and day into a Gold Delta
# table shaped for dbt marts and the Streamlit dashboard.
# Silver/Gold are managed tables -- read/write by name, not by ADLS path.
#
# Joined on (country, day), not city/station or hour:
# - OpenAQ stations aren't named after cities (e.g. "Clinton C403/C304/AH113"
#   in Houston, TX), so there's no direct city<->station match -- country is
#   the coarsest common ground both sides actually carry.
# - OpenAQ's /measurements/daily endpoint produces one aggregated value per
#   day per sensor, not per hour -- joining at hourly grain would mean only
#   one specific hour per day could ever match, guaranteeing misses for the
#   other 23. Daily is the grain both sides can actually produce.

from pyspark.sql import functions as F

spark.sql("CREATE SCHEMA IF NOT EXISTS gold")

weather = spark.table("silver.weather")
openaq = spark.table("silver.openaq")

weather_daily = (
    weather
    .withColumn("day", F.date_trunc("day", "observed_at"))
    .groupBy("city", "country", "day")
    .agg(
        F.avg("temperature_c").alias("temperature_c"),
        F.avg("humidity_pct").alias("humidity_pct"),
    )
)
openaq_daily = (
    openaq
    .withColumn("day", F.date_trunc("day", "measured_at"))
    .groupBy("country", "day", "parameter")
    .agg(F.avg("value").alias("avg_value"))
)

gold = weather_daily.join(
    openaq_daily,
    (weather_daily.country == openaq_daily.country) & (weather_daily.day == openaq_daily.day),
    "inner",
).select(
    weather_daily.city,
    weather_daily.country,
    weather_daily.day,
    weather_daily.temperature_c,
    weather_daily.humidity_pct,
    openaq_daily.parameter,
    openaq_daily.avg_value,
)

gold.write.format("delta").mode("overwrite").saveAsTable("gold.air_quality_weather")
