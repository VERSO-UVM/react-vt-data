# NASS API Data Collection Script
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

from query.clock import EASTERN_STD_TIME

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

MIN_YEAR = 1997
MAX_YEAR = datetime.now(EASTERN_STD_TIME).year - 1
YEARS = range(MIN_YEAR, MAX_YEAR + 1)

API_KEY = os.environ.get("NASS_API_KEY")

if API_KEY is None:
    logger.warning("API key not found")
else:
    logger.info("API key loaded successfully")

param_url = "https://quickstats.nass.usda.gov/api/get_param_values/"
get_url = "https://quickstats.nass.usda.gov/api/api_GET/"
count_url = "https://quickstats.nass.usda.gov/api/get_counts/"

Params = dict[str, str | list | int | None]

NASS_SOURCES = ["CENSUS", "SURVEY"]
NASS_GEOS: dict[str, Params] = {
    "county": {"agg_level_desc": "COUNTY", "state_name": "VERMONT"},
    "state": {"agg_level_desc": "STATE", "state_name": "VERMONT"},
    "national": {"agg_level_desc": "NATIONAL"},
}

NASS_CENSUS_SECTORS = [
    "ANIMALS & PRODUCTS",
    "CROPS",
    "DEMOGRAPHICS",
    "ECONOMICS",
    "ENVIRONMENTAL",
]

NASS_FILTERS = {
    "SURVEY": {
        "dairy": {
            "short_desc": [
                "MILK - PRODUCTION, MEASURED IN LB",
                "MILK - PRODUCTION, MEASURED IN LB / HEAD",
                "MILK - SALES, MEASURED IN $",
                "CATTLE, COWS, MILK - INVENTORY, AVG, MEASURED IN HEAD",
                "CATTLE, COWS, MILK, LICENSED HERD - OPERATIONS WITH INVENTORY, AVG",
            ],
        },
        "hay and corn": {
            "short_desc": [
                "HAY - YIELD, MEASURED IN TONS / ACRE",
                "HAY, ALFALFA - YIELD, MEASURED IN TONS / ACRE",
                "HAY & HAYLAGE - YIELD, MEASURED IN TONS / ACRE, DRY BASIS",
                "CORN, SILAGE - YIELD, MEASURED IN TONS / ACRE",
            ]
        },
        "land": {
            "short_desc": [
                "RENT, CASH, CROPLAND, NON-IRRIGATED - EXPENSE, MEASURED IN $ / ACRE",
                "RENT, CASH, PASTURELAND - EXPENSE, MEASURED IN $ / ACRE",
                "AG LAND, CROPLAND - ASSET VALUE, MEASURED IN $ / ACRE",
            ]
        },
        "maple": {
            "short_desc": [
                "MAPLE SYRUP - PRODUCTION, MEASURED IN GALLONS",
                "MAPLE SYRUP - YIELD, MEASURED IN GALLONS / TAP",
            ]
        },
    },
    "CENSUS": {
        # 1. Farm operations
        "farm_op": {
            "sector_desc": "ECONOMICS",
            "short_desc": [
                "FARM OPERATIONS - NUMBER OF OPERATIONS",
                "FARM OPERATIONS - ACRES OPERATED",
                "FARM OPERATIONS - AREA OPERATED, MEASURED IN ACRES / OPERATION",
            ],
        },
        # 2. Farm operations by economic class
        "farm_op_econ_class": {
            "sector_desc": "ECONOMICS",
            "short_desc": "FARM OPERATIONS - NUMBER OF OPERATIONS",
            "domain_desc": "ECONOMIC CLASS",
        },
        # 3. Farm economics
        "farm_economics": {
            "sector_desc": "ECONOMICS",
            "short_desc": [
                "COMMODITY TOTALS - SALES, MEASURED IN $",
                "INCOME, NET CASH FARM, OF OPERATIONS - NET INCOME, MEASURED IN $",
                "INCOME, NET CASH FARM, OF OPERATIONS - OPERATIONS WITH GAIN",
                "INCOME, NET CASH FARM, OF OPERATIONS - OPERATIONS WITH LOSS",
                "GOVT PROGRAMS, FEDERAL - RECEIPTS, MEASURED IN $",
            ],
        },
        # 4. Dairy
        "dairy": {
            "sector_desc": "ANIMALS & PRODUCTS",
            "short_desc": [
                "MILK - SALES, MEASURED IN $",
                "MILK - OPERATIONS WITH SALES",
            ],
        },
        # 5. Farm labor
        "farm_labor": {
            "sector_desc": "ECONOMICS",
            "short_desc": [
                "LABOR, HIRED - NUMBER OF WORKERS",
                "LABOR, HIRED - EXPENSE, MEASURED IN $",
                "LABOR, HIRED, GE 150 DAYS - NUMBER OF WORKERS",
                "LABOR, HIRED, LT 150 DAYS - NUMBER OF WORKERS",
                "LABOR, MIGRANT - NUMBER OF WORKERS",
            ],
        },
        # 6. Farm producers
        "farm_producers": {
            "sector_desc": "DEMOGRAPHICS",
            "short_desc": [
                "PRODUCERS, HIRED MANAGER - NUMBER OF PRODUCERS",
            ],
        },
        # 7. Crop production
        "crop_production": {
            "sector_desc": "CROPS",
            "short_desc": [
                "MAPLE SYRUP - NUMBER OF TAPS",
                "MAPLE SYRUP - PRODUCTION, MEASURED IN GALLONS",
                "HAY & HAYLAGE - PRODUCTION, MEASURED IN TONS, DRY BASIS",
                "HAY, ALFALFA - PRODUCTION, MEASURED IN TONS",
            ],
        },
    },
}


def build_request(source: str, years: range, **kwargs: str | int) -> Params:
    params: Params = {
        "key": API_KEY,
        "format": "JSON",
        "source_desc": source,
        "year": list(years),
    }
    params.update(kwargs)

    return params


def get_record_count(count_url, params: dict) -> int:
    response = requests.get(count_url, params=params, timeout=60)
    response.raise_for_status()

    return int(response.json()["count"])


def get_table_name(params: dict) -> str:
    parts = [
        params["source_desc"],
        params.get("sector_desc"),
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
    logger.info(f"Status code: {response.status_code}")

    if response.status_code == 413:
        logger.warning(f"TOO LARGE: {table_name}, split by group_desc")
        return None

    if response.status_code != 200:
        logger.warning(f"Request failed for {table_name}: {response.text[:500]}")
        return None

    raw_data = response.json()

    if "data" not in raw_data:
        logger.warning(f"No data field for {table_name}: {raw_data}")
        return None

    return pd.DataFrame(raw_data["data"])


def run_filter(nass_source: str, years: range, **filters) -> pd.DataFrame | None:

    filters.setdefault("agg_level_desc", "STATE")
    df = None
    table_name = nass_source

    try:
        params = build_request(nass_source, years, **filters)

        table_name = get_table_name(params)

        count = get_record_count(count_url, params)

        if count == 0:
            logger.warning(f"no data: {table_name}")
        elif count > 50000:
            logger.warning(f"TOO LARGE ({count}): {table_name}")
        else:
            # return get_NASS_data(params, table_name)
            df = get_NASS_data(params, table_name)

        logger.info(f"OK ({count}): {table_name}")
        time.sleep(1)
        return df

    except (
        requests.RequestException,
        requests.JSONDecodeError,
        KeyError,
        ValueError,
    ) as e:
        sanitized = str(e).replace(API_KEY, "***") if API_KEY else str(e)
        logger.warning(f"FAILED {table_name}: {type(e).__name__}: {sanitized}")


def collect(
    years: range = YEARS,
    geos: list[str] | None = None,
    sources: list[str] | None = None,
) -> pd.DataFrame:
    logger.info(f"API key exists: {API_KEY is not None}")
    logger.info(f"API key length: {len(API_KEY) if API_KEY else 0}")
    logger.info(f"Years received: {list(years)}")

    geos = geos or list(NASS_GEOS)
    sources = sources or list(NASS_FILTERS)
    frames = []

    for src in sources:
        for filters in NASS_FILTERS[src].values():
            for geo in geos:
                df = run_filter(src, years, **filters, **NASS_GEOS[geo])
                if df is not None:
                    frames.append(df.assign(geo_type=geo))

    if not frames:
        logger.warning("No data collected.")
        return pd.DataFrame()

    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Scrape NASS Census and Survey data")
    p.add_argument("--start-year", type=int, default=MIN_YEAR)
    p.add_argument("--end-year", type=int, default=MAX_YEAR)
    p.add_argument(
        "--source", nargs="+", choices=list(NASS_SOURCES), default=list(NASS_FILTERS)
    )
    p.add_argument(
        "--geos",
        nargs="+",
        choices=list(NASS_GEOS),
        default=list(NASS_GEOS),
        metavar="GEO",
        help=f"Geographies to scrape (default: all). Choices: {list(NASS_GEOS)}",
    )
    args = p.parse_args()

    collect(
        years=range(args.start_year, args.end_year + 1),
        geos=args.geos,
        sources=args.source,
    )
