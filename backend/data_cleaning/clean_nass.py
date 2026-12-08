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


def build_and_transform(con: duckdb.DuckDBPyConnection):
    con.execute("""
                CREATE OR REPLACE TABLE lake.CLEANED.nass AS 

                SELECT 
                    LOWER(commodity_desc) AS commodity_desc,
                    LOWER(class_desc) AS class_desc,
                    LOWER(TRIM(REGEXP_REPLACE(short_desc, '^.*-', ''))) AS short_desc,
                    LOWER(freq_desc) AS freq,
                    LOWER(domain_desc) AS domain,
                    LOWER(source_desc) AS source,
                    LOWER(reference_period_desc) AS period,
                    LOWER(state_fips_code) AS state_fips,
                    LOWER(util_practice_desc) AS util_practice_desc,
                    LOWER(unit_desc) AS unit_desc,
                    LOWER(watershed_code) AS watershed_code,
                    LOWER(domaincat_desc) AS domain_category,
                    LOWER(statisticcat_desc) AS statisticcat_desc,
                    year AS year,
                    CAST(REPLACE(Value, ',', '') AS DOUBLE) AS value,
                    LOWER(agg_level_desc) AS agg_level,
                    CAST("CV (%)" AS DOUBLE) AS cv_percent,
                    LOWER(prodn_practice_desc) AS prod_practice,
                    LOWER(sector_desc) AS sector,
                    LOWER(state_name) AS state,

                    FROM lake.RAW.nass
                """)


def clean(con: duckdb.DuckDBPyConnection):
    build_and_transform(con)


def main(con: duckdb.DuckDBPyConnection):
    clean(con)


if __name__ == "__main__":
    from lake_build import get_connection

    con = get_connection()

    try:
        main(con)
    finally:
        con.close()
