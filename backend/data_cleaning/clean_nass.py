import duckdb

from data_cleaning.geo_lookup import load_initcap

NASS_CODES = {
    "(D)": "Withheld to avoid disclosing data for individual operations.",
    "(DU)": "DU Beginning January 2015, NASS no longer publish preliminary prices. NASS continues to publish full-month prices. For a detailed explanation of this change, see http://www.nass.usda.gov/Surveys/Guide_to_NASS_Surveys/Prices/updates.pdf.",
    "(H)": "Coefficient of variation or generalized coefficient of variation is greater than or equal to 99.95 percent or the standard error is greater than or equal to 99.95 percent of the mean.",
    "(L)": "Coefficient of variation or generalized coefficient of variation is less than 0.05 percent or the standard error is less than 0.05 percent of the mean.",
    "(NA)": "Not available.",
    "(S)": "Insufficient number of reports to establish an estimate.",
    "(X)": "Not applicable.",
    "(Z)": "Less than half the rounding unit.",
}


def build_nass_codes(
    con: duckdb.DuckDBPyConnection, NASS_CODES: dict[str, str]
) -> None:
    """Separate table for NASS data codes"""
    rows = ", ".join(f"('{code}', '{desc}')" for code, desc in NASS_CODES.items())
    con.execute(f"""---sql
        CREATE OR REPLACE TABLE lake.CLEANED.nass_codes (code VARCHAR, definition VARCHAR);
        INSERT INTO lake.CLEANED.nass_codes VALUES {rows}
    """)


def number_sql(col: str) -> str:
    return f"TRY_CAST(REPLACE(TRIM({col}), ',', '') AS DOUBLE)"


def code_sql(col: str) -> str:
    return f"CASE WHEN TRIM({col}) LIKE '(%)' THEN TRIM({col}) END"


def build_and_transform(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"""---sql
        CREATE OR REPLACE TABLE lake.CLEANED.nass AS 
            SELECT 
                LOWER(commodity_desc) AS commodity,
                LOWER(class_desc) AS class,
                LOWER(TRIM(REGEXP_REPLACE(short_desc, '^.*-', ''))) AS variable,
                LOWER(freq_desc) AS frequency,
                LOWER(domain_desc) AS domain,
                LOWER(source_desc) AS source,
                LOWER(reference_period_desc) AS period,
                LOWER(util_practice_desc) AS util_practice,
                LOWER(unit_desc) AS unit,
                LOWER(domaincat_desc) AS domain_category,
                LOWER(statisticcat_desc) AS stat_category,
                TRY_CAST(year AS INTEGER) AS year,

                -- new col for value code separate from value
                {number_sql("Value")} AS value,
                {code_sql("Value")} AS value_code,

                -- new col for cv code
                {number_sql('"CV (%)"')} AS coefficient_of_variation_percent,
                {code_sql('"CV (%)"')} AS coefficient_of_variation_code,

                -- Same geography convention as ACS-5: geo_type picks the
                -- level, geoid is '50' for the state and the 5-digit FIPS
                -- for a county, county_fips is NULL on state rows. NASS
                -- sends '' (not NULL) for county fields on state rows, and
                -- county_code 998 means "other (combined) counties".
                LOWER(agg_level_desc) AS geo_type,
                CASE
                    WHEN agg_level_desc = 'STATE' THEN state_fips_code
                    WHEN agg_level_desc = 'COUNTY' AND county_code <> '998'
                        THEN concat(state_fips_code, county_code)
                END AS geoid,
                CASE
                    WHEN agg_level_desc = 'COUNTY' AND county_code <> '998'
                        THEN concat(state_fips_code, county_code)
                END AS county_fips,
                LOWER(prodn_practice_desc) AS prod_practice,
                LOWER(sector_desc) AS sector,
                initcap(state_name) AS state,
                LOWER(NULLIF(county_name, '')) AS county_name,
                state_fips_code AS state_fips,
                NULLIF(county_ansi, '') AS county_ansi,

                FROM lake.RAW.nass
            """)


def main(con: duckdb.DuckDBPyConnection):
    load_initcap(con)
    build_nass_codes(con, NASS_CODES)
    build_and_transform(con)


if __name__ == "__main__":
    from lake_build import get_connection

    con = get_connection()

    try:
        main(con)
    finally:
        con.close()
