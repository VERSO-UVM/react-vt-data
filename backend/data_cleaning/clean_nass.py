# - CV Abbreviations -
# D Withheld to avoid disclosing data for individual operations.
# DU Beginning January 2015, NASS no longer publish preliminary prices. NASS
# continues to publish full-month prices. For a detailed explanation of this change,
# see
# http://www.nass.usda.gov/Surveys/Guide_to_NASS_Surveys/Prices/updates.pdf.
# GE Greater than or equal.
# GT Greater than
# H Coefficient of variation or generalized coefficient of variation is greater than or
# equal to 99.95 percent or the standard error is greater than or equal to 99.95
# percent of the mean.
# L Coefficient of variation or generalized coefficient of variation is less than
# 0.05 percent or the standard error is less than 0.05 percent of the mean.
# LE Less than or equal.
# LT Less than.
# NA Not available.
# S Insufficient number of reports to establish an estimate.
# X Not applicable.
# Z Less than half the rounding unit.
import duckdb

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


def build_and_transform(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""---sql
        CREATE OR REPLACE TABLE lake.CLEANED.nass AS 
            SELECT 
                LOWER(commodity_desc) AS commodity_desc,
                LOWER(class_desc) AS class_desc,
                LOWER(TRIM(REGEXP_REPLACE(short_desc, '^.*-', ''))) AS short_desc,
                LOWER(freq_desc) AS freq,
                LOWER(domain_desc) AS domain,
                LOWER(source_desc) AS source,
                LOWER(reference_period_desc) AS period,
                LOWER(util_practice_desc) AS util_practice_desc,
                LOWER(unit_desc) AS unit_desc,
                LOWER(domaincat_desc) AS domain_category,
                LOWER(statisticcat_desc) AS statisticcat_desc,
                TRY_CAST(year AS INTEGER) AS year,

                -- new col for value code separate from value
                TRY_CAST(REPLACE(TRIM(Value), ',', '') AS DOUBLE) AS value,
                CASE WHEN TRIM(Value) LIKE '(%)' THEN TRIM(Value) END AS value_code,

                -- new col for cv code
                TRY_CAST(REPLACE(TRIM("CV (%)"), ',', '') AS DOUBLE) AS cv_percent,
                CASE WHEN TRIM("CV (%)") LIKE '(%)' THEN TRIM("CV (%)") END AS cv_code,

                LOWER(agg_level_desc) AS agg_level,
                LOWER(prodn_practice_desc) AS prod_practice,
                LOWER(sector_desc) AS sector,
                initcap(state_name) AS state,
                LOWER(county_name) AS county_name,

                state_fips_code AS state_fips,
                county_code AS county_fips,
                county_ansi as county_ansi,

                FROM lake.RAW.nass
            """)


def main(con: duckdb.DuckDBPyConnection):
    build_nass_codes(con, NASS_CODES)
    build_and_transform(con)


if __name__ == "__main__":
    from lake_build import get_connection

    con = get_connection()

    try:
        main(con)
    finally:
        con.close()
