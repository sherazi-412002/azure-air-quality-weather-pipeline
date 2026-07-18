"""Streamlit dashboard reading the dbt-published Gold mart
(mart_daily_air_quality) from Azure Databricks SQL warehouse.
"""
import os

import pandas as pd
import streamlit as st
from databricks import sql

DATABRICKS_HOST = os.environ["DATABRICKS_HOST"]
DATABRICKS_HTTP_PATH = os.environ["DATABRICKS_HTTP_PATH"]
DATABRICKS_TOKEN = os.environ["DATABRICKS_TOKEN"]


@st.cache_data(ttl=300)
def load_data() -> pd.DataFrame:
    with sql.connect(
        server_hostname=DATABRICKS_HOST,
        http_path=DATABRICKS_HTTP_PATH,
        access_token=DATABRICKS_TOKEN,
    ) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM gold.mart_daily_air_quality")
            return cursor.fetchall_arrow().to_pandas()


st.set_page_config(page_title="Air Quality & Weather", layout="wide")
st.title("Air Quality and Weather Dashboard")

df = load_data()

city = st.selectbox("City", sorted(df["city"].unique()))
city_df = df[df["city"] == city]

col1, col2 = st.columns(2)
with col1:
    st.subheader("Temperature (°C)")
    st.line_chart(city_df, x="observed_date", y="avg_temperature_c")
with col2:
    st.subheader("Air Quality Parameter")
    st.line_chart(city_df, x="observed_date", y="avg_parameter_value", color="parameter")

st.dataframe(city_df)
