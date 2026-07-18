-- Daily rollup per city/parameter for the Streamlit dashboard. Gold is
-- already daily grain (see 03_gold_aggregate.py), so this is now a thin
-- passthrough rather than a re-aggregation -- kept as its own mart since
-- the dashboard/dbt contract expects mart_daily_air_quality by name.
select
    city,
    parameter,
    observed_date,
    avg(temperature_c) as avg_temperature_c,
    avg(humidity_pct) as avg_humidity_pct,
    avg(avg_value) as avg_parameter_value
from {{ ref('stg_air_quality_weather') }}
group by 1, 2, 3
