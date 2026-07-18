-- Thin passthrough over the Gold Delta table Databricks already produced;
-- keeps naming/typing consistent for downstream marts.
select
    city,
    country,
    day as observed_date,
    temperature_c,
    humidity_pct,
    parameter,
    avg_value
from {{ source('gold', 'air_quality_weather') }}
