# NASS API Data Collection Script
import os
import re
import time

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ.get("NASS_API_KEY")

YEARS = range(1997, 2022 + 1, 5)

master_df = pd.DataFrame

if API_KEY is None:
    print("API key not found")
else:
    print("API key loaded successfully")

param_url = "https://quickstats.nass.usda.gov/api/get_param_values/"
get_url = "https://quickstats.nass.usda.gov/api/api_GET/"
count_url = "https://quickstats.nass.usda.gov/api/get_counts/"

# Set Params as class to pass as type hints throughout functions
Params = dict[str, str | int | None]


def build_request(source: str, years, **kwargs: str | int) -> Params:
    params: Params = {
        "key": API_KEY,
        "format": "JSON",
        "source_desc": source,
        "year": list(years),
        "state_name": "VERMONT",
    }

    for key, value in kwargs.items():
        params[key] = value

    print("REQUEST PARAMETERS:")
    print({k: v for k, v in params.items() if k != "key"})

    return params


def get_record_count(count_url, params: dict) -> int:
    response = requests.get(count_url, params=params, timeout=60)
    response.raise_for_status()

    return int(response.json()["count"])


def get_table_name(params: dict) -> str:
    parts = [
        params["source_desc"],
        params["sector_desc"],
        params.get("year"),
        params.get("state_name"),
    ]
    skip = {"key", "format", "source_desc", "sector_desc", "year", "state_name"}

    for k in sorted(params):
        if k in skip:
            continue
        if k == "agg_level_desc" and params[k] == "STATE":
            continue
        parts.append(params[k])

    table_pieces = []
    for p in parts:
        if p not in (None, ""):
            table_pieces.append(str(p))

    table_name = ("_").join(table_pieces)

    return re.sub(r"\W+", "_", table_name).strip("_").lower()


# Get raw data from NASS API based on the specified parameters
def get_NASS_data(params: Params, table_name: str) -> pd.DataFrame | None:

    response = requests.get(get_url, params=params, timeout=60)
    print("Status code:", response.status_code)

    if response.status_code == 413:
        print(f"TOO LARGE: {table_name}, split by group_desc")
        return None

    if response.status_code != 200:
        print(f"Request failed for {table_name}: {response.text[:500]}")
        return None

    raw_data = response.json()

    if "data" not in raw_data:
        print(f"No data field for {table_name}: {raw_data}")
        return None

    return pd.DataFrame(raw_data["data"])


SECTORS = ["ANIMALS & PRODUCTS", "CROPS", "DEMOGRAPHICS", "ECONOMICS", "ENVIRONMENTAL"]


filters_census = {
    "farm_op": {
        "sector_desc": "ECONOMICS",
        "group_desc": "FARMS & LAND & ASSETS",
        "commodity_desc": "FARM OPERATIONS",
        "short_desc": [
            "FARM OPERATIONS - NUMBER OF OPERATIONS",
            "FARM OPERATIONS - ACRES OPERATED",
            "FARM OPERATIONS - AREA OPERATED, MEASURED IN ACRES / OPERATION",
        ],
    },
    "farm_op_econ_class": {
        "sector_desc": "ECONOMICS",
        "group_desc": "FARMS & LAND & ASSETS",
        "commodity_desc": "FARM OPERATIONS",
        "short_desc": "FARM OPERATIONS - NUMBER OF OPERATIONS",
        "domain_desc": "ECONOMIC CLASS",
    },
    # "acres_op": {
    #     "sector_desc": "ECONOMICS",
    #     "group_desc": "FARMS & LAND & ASSETS",
    #     "commodity_desc": "FARM OPERATIONS",
    #     "short_desc": "FARM OPERATIONS - ACRES OPERATED",
    # },
}


def run_filter(years, source="CENSUS", **filters) -> pd.DataFrame:

    filters.setdefault("agg_level_desc", "STATE")
    # for year in years:
    try:
        params = build_request(source, years, **filters)

        table_name = get_table_name(params)

        count = get_record_count(count_url, params)

        if count == 0:
            print(f"no data: {table_name}")
        elif count > 50000:
            print(f"TOO LARGE ({count}): {table_name}")
        else:
            # return get_NASS_data(params, table_name)
            df = get_NASS_data(params, table_name)
            print(df.info)

        print(f"OK ({count}): {table_name}")
        return df

    except (
        requests.RequestException,
        requests.JSONDecodeError,
        KeyError,
        ValueError,
    ) as e:
        print(f"FAILED {table_name}: {type(e).__name__}: {e}")
    time.sleep(2)


def collect(years=YEARS):
    master_df = pd.DataFrame()
    for name, filters in filters_census.items():
        print(f"Collecting: {name}")
        df = run_filter(years, **filters)
        master_df = pd.concat([master_df, df])
    print(master_df.info)


if __name__ == "__main__":
    collect()
