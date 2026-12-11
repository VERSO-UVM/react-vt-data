"""
**Author**:
    Ian Sargent
**Created**:
    2026-08-17
**Description**:
    This is the master orchestrating data loading script.
    Running this document will load each CLEANED table from
    the DuckLake schema into a DuckDB database instance for
    API querying.
**Run with**:
python -m run_data_loading
"""

import logging
import os
import tempfile
from pathlib import Path

import duckdb

from logger.logging import setup_etl_logging
from warehouse_schema import write_schema_snapshot

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "Data"))

logger = logging.getLogger(__name__)


def _publish_warehouse(staging_path: Path, warehouse_path: Path) -> None:
    os.replace(staging_path, warehouse_path)


def get_cleaned_tables(db_con: duckdb.DuckDBPyConnection) -> list[str]:
    """
    List all active DuckLake tables within the 'CLEANED' lake schema.
    """
    query = """
        SELECT 
            t.table_name
        FROM __ducklake_metadata_lake.ducklake_table t
        JOIN __ducklake_metadata_lake.ducklake_schema s 
            ON t.schema_id = s.schema_id
        WHERE s.schema_name = 'CLEANED'
            AND t.end_snapshot IS NULL 
            AND s.end_snapshot IS NULL
        ORDER BY table_name
    """
    tables = [row[0] for row in db_con.execute(query).fetchall()]

    return tables


def create_duckdb():
    warehouse_path = DATA_DIR / "warehouse.duckdb"
    schema_path = DATA_DIR / "warehouse.schema.json"
    lake_db_path = DATA_DIR / "lake"
    storage_path = DATA_DIR / "lake.files"

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=DATA_DIR, prefix=".warehouse-build-"
    ) as temp_dir:
        staging_dir = Path(temp_dir)
        staging_path = staging_dir / "warehouse.duckdb"
        staging_schema_path = staging_dir / "warehouse.schema.json"
        db_con = duckdb.connect(str(staging_path))
        try:
            db_con.execute(
                f"""
                ATTACH '{lake_db_path.as_posix()}'
                AS lake (
                    TYPE ducklake,
                    DATA_PATH '{storage_path.as_posix()}',
                    OVERRIDE_DATA_PATH TRUE
                )
                """
            )

            tables = get_cleaned_tables(db_con)
            total_tables = len(tables)

            failed = []

            for i, table in enumerate(tables):
                try:
                    db_con.execute(
                        f'''
                        CREATE OR REPLACE TABLE "{table}"
                        AS
                        SELECT *
                        FROM lake.CLEANED."{table}"
                        '''
                    )
                except duckdb.Error as e:
                    failed.append((table, str(e)))

                print(
                    f"\r{i + 1}/{total_tables} processed",
                    end="",
                    flush=True,
                )

            print()
            if failed:
                logger.error("%d tables failed:", len(failed))
                for table, error in failed:
                    logger.error("  %s: %s", table, error)
                raise RuntimeError(
                    f"{len(failed)} table(s) failed to load; "
                    "the existing warehouse was left unchanged"
                )

            # Record what was built; compatibility is checked later by the MCP tests.
            write_schema_snapshot(db_con, staging_schema_path)
        finally:
            db_con.close()

        _publish_warehouse(staging_path, warehouse_path)
        os.replace(staging_schema_path, schema_path)

    logger.info("DATABASE COMPLETED!")
    logger.info("Schema snapshot: %s", schema_path)


def main():
    setup_etl_logging("load")
    create_duckdb()


if __name__ == "__main__":
    main()
