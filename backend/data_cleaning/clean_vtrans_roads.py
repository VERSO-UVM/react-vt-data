"""
**Description**:
    Data cleaning script for the raw `vtrans_roads` table in the DuckLake.
    Turns town x road-class mileage into lake.CLEANED.road_density: public
    road miles, land area and road miles per sq mi for the 14 Vermont
    counties and Vermont, keyed (geo_type + geoid) to match
    lake.CLEANED.land_area. Must run after clean_gazetteer (alphabetical
    order in run_data_cleaning.py takes care of that).
**Run with**:
python -m data_cleaning.clean_vtrans_roads
"""

import duckdb
import pandas as pd

# Public roads, the same set VTrans uses for its published totals:
# Class 1-4 town highways (1-4) and every state, US and interstate code,
# including one-way halves and ramps (11-59). Left out: legal trails (7),
# private roads and driveways (8-10), forest highways (5-6), proposed,
# discontinued and unknown (60+).
PUBLIC_AOTCLASS = frozenset([1, 2, 3, 4, *range(11, 60)])


def read_raw_data(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """
    Reads lake.RAW.vtrans_roads (town_geoid | aotclass | aotclass_name | miles).
    """
    return con.execute(
        """--sql
        SELECT
            town_geoid,
            aotclass,
            miles
        FROM lake.RAW.vtrans_roads
        """
    ).df()


def read_land_area(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """
    Reads lake.CLEANED.land_area (geoid | geo_type | land_sqmi).
    """
    return con.execute(
        """--sql
        SELECT
            geoid,
            geo_type,
            land_sqmi
        FROM lake.CLEANED.land_area
        """
    ).df()


def build_road_density(raw: pd.DataFrame, land_area: pd.DataFrame) -> pd.DataFrame:
    """
    Builds the 15 road-density rows (14 counties + Vermont).
    Pure pandas, no lake, so tests can call it on small inline frames.

    Args:
        raw: town_geoid | aotclass | miles, one row per town x road class
        land_area: the land_area table

    Returns:
        pd.DataFrame: geoid | geo_type | road_miles | land_sqmi | road_density
    """
    # 1. Public roads in a known town. A few hundredths of a mile have no town.
    public = raw[raw["aotclass"].isin(PUBLIC_AOTCLASS) & raw["town_geoid"].notna()]

    # 2. Town geoid "5000148700" -> county geoid "50001" (state + county FIPS)
    counties = (
        public.groupby(public["town_geoid"].str[:5])["miles"]
        .sum()
        .rename("road_miles")
        .rename_axis("geoid")
        .reset_index()
    )
    counties["geo_type"] = "county"

    # 3. Vermont total from the county sums
    state = pd.DataFrame(
        {
            "geoid": ["50"],
            "geo_type": ["state"],
            "road_miles": [counties["road_miles"].sum()],
        }
    )

    # 4. Land area joins on geoid + geo_type (no NULL national row here)
    out = pd.concat([counties, state], ignore_index=True).merge(
        land_area[["geoid", "geo_type", "land_sqmi"]],
        on=["geoid", "geo_type"],
        how="left",
        validate="one_to_one",
    )
    # Vermont = total miles / total land, not the mean of county densities
    out["road_density"] = out["road_miles"] / out["land_sqmi"]

    return out[["geoid", "geo_type", "road_miles", "land_sqmi", "road_density"]]


def clean(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return build_road_density(read_raw_data(con), read_land_area(con))


def add_to_lake(con: duckdb.DuckDBPyConnection, clean_df: pd.DataFrame) -> None:
    """
    Writes the rows to lake.CLEANED.road_density with explicit column types.
    """
    con.register("clean_df", clean_df)
    con.execute(
        """--sql
        CREATE OR REPLACE TABLE lake.CLEANED.road_density AS
        SELECT
            CAST(geoid AS VARCHAR) AS geoid,
            CAST(geo_type AS VARCHAR) AS geo_type,
            CAST(road_miles AS DOUBLE) AS road_miles,
            CAST(land_sqmi AS DOUBLE) AS land_sqmi,
            CAST(road_density AS DOUBLE) AS road_density
        FROM clean_df
        """
    )


def main(con: duckdb.DuckDBPyConnection):
    clean_df = clean(con)
    add_to_lake(con, clean_df)
