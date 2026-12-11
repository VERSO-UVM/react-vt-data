import duckdb

import run_data_loading


def test_publish_warehouse_keeps_existing_reader_available(tmp_path):
    warehouse_path = tmp_path / "warehouse.duckdb"
    staging_path = tmp_path / "staging.duckdb"

    with duckdb.connect(str(warehouse_path)) as connection:
        connection.execute("CREATE TABLE sample AS SELECT 1 AS value")
    with duckdb.connect(str(staging_path)) as connection:
        connection.execute("CREATE TABLE sample AS SELECT 2 AS value")

    existing_reader = duckdb.connect(str(warehouse_path), read_only=True)
    try:
        run_data_loading._publish_warehouse(staging_path, warehouse_path)

        assert existing_reader.execute("SELECT value FROM sample").fetchone() == (1,)
    finally:
        existing_reader.close()

    with duckdb.connect(str(warehouse_path), read_only=True) as new_reader:
        assert new_reader.execute("SELECT value FROM sample").fetchone() == (2,)
