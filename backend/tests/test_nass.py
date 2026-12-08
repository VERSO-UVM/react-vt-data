import json
from types import SimpleNamespace

import duckdb
import pytest
import requests

from data_cleaning.clean_nass import NASS_CODES, build_nass_codes, code_sql, number_sql
from data_collection import nass
from query.production_db import get_db

SURVEY_FILTERS = nass.NASS_FILTERS["SURVEY"]
MAPLE_FILTER = SURVEY_FILTERS["maple"]["short_desc"]


@pytest.fixture(autouse=True)
def fake_api_key(monkeypatch):
    monkeypatch.setattr(nass, "API_KEY", "test-api-key")


def _response(status: int = 200, payload=None) -> requests.Response:
    req = requests.Response()
    req.status_code = status
    req._content = json.dumps(payload if payload is not None else {}).encode()
    return req


@pytest.fixture
def fake_api(monkeypatch) -> SimpleNamespace:
    """Create an api that can be called with api.status, api.error, etc."""
    api = SimpleNamespace(
        calls=[],
        count=lambda params: 1,
        status=lambda params: 200,
        error=lambda params: None,
    )

    def fake_get(url, params, timeout):
        api.calls.append((url, params))
        if err := api.error(params):
            raise err
        if url == nass.count_url:
            return _response(payload={"count": api.count(params)})
        return _response(api.status(params), {"data": [{"Value": "1"}]})

    # Replace nass requests.get with our fake_get, used throughout
    monkeypatch.setattr(nass.requests, "get", fake_get)

    # Skip sleep commands
    monkeypatch.setattr(nass.time, "sleep", lambda no_sleep: None)

    return api


def data_calls(api: SimpleNamespace) -> list:
    """Split up params into list of params"""
    return [params for url, params in api.calls if url == nass.get_url]


class TestCollect:
    def test_gets_every_filter_and_geo(self, fake_api):
        df = nass.collect(years=range(2021, 2023))

        n_filters = sum(len(filter) for filter in nass.NASS_FILTERS.values())
        assert len(df) == n_filters * len(nass.NASS_GEOS)
        assert set(df["geo_type"]) == set(nass.NASS_GEOS)

        params = data_calls(fake_api)[0]
        assert params["key"] == "test-api-key"
        assert params["year"] == [2021, 2022]

    def test_sends_filter_and_geo_params(self, fake_api):
        nass.collect(years=range(2022, 2023), geos=["county"], sources=["SURVEY"])

        sent = data_calls(fake_api)
        # Each short_desc (var name) in calls should match default SURVEY_FILTERS
        assert [param["short_desc"] for param in sent] == [
            filter["short_desc"] for filter in SURVEY_FILTERS.values()
        ]
        for param in sent:
            assert param["source_desc"] == "SURVEY"
            assert param["agg_level_desc"] == "COUNTY"
            assert param["state_name"] == "VERMONT"

    @pytest.mark.parametrize("bad_count", [0, 50001])
    def test_skips_filter_with_no_or_50001_records(self, fake_api, bad_count):
        def get_count(params) -> int:
            """Make bad counts for the maple filter only"""
            if params["short_desc"] == MAPLE_FILTER:
                return bad_count
            return 1

        fake_api.count = get_count

        df = nass.collect(geos=["state"], sources=["SURVEY"])

        # Maple should not be included
        assert len(df) == len(SURVEY_FILTERS) - 1
        assert MAPLE_FILTER not in [
            param["short_desc"] for param in data_calls(fake_api)
        ]

    @pytest.mark.parametrize("status", [413, 500])
    def test_skips_filter_when_data_request_fails(self, fake_api, status):
        # Bad status for maple
        fake_api.status = lambda param: (
            status if param["short_desc"] == MAPLE_FILTER else 200
        )

        df = nass.collect(geos=["state"], sources=["SURVEY"])

        # Maple should be called, but not have a record
        assert MAPLE_FILTER in [param["short_desc"] for param in data_calls(fake_api)]
        assert len(df) == len(SURVEY_FILTERS) - 1


class TestClean:
    def split_cell(self, raw: str):
        literal = f"'{raw}'"
        return duckdb.sql(
            f"SELECT {number_sql(literal)}, {code_sql(literal)}"
        ).fetchone()

    # Common cases to deal with in NASS data
    @pytest.mark.parametrize(
        "raw, number, code",
        [
            ("1,111", 1111.0, None),
            ("  2.5 ", 2.5, None),
            ("              (D)", None, "(D)"),
            ("(L)", None, "(L)"),
            ("", None, None),
        ],
    )
    def test_cell_splits_into_number_and_code(self, raw, number, code):
        assert self.split_cell(raw) == (number, code)

    def test_nass_codes_table_has_all_codes_and_definitions(self):
        con = duckdb.connect()
        con.execute("ATTACH ':memory:' AS lake")
        con.execute("CREATE SCHEMA lake.CLEANED")
        build_nass_codes(con, NASS_CODES)

        rows = con.execute(
            "SELECT code, definition FROM lake.CLEANED.nass_codes"
        ).fetchall()
        assert dict(rows) == NASS_CODES

    @pytest.mark.requires_warehouse
    def test_every_code_in_data_has_definition(self):
        unknown = (
            get_db()
            .execute(
                """
                SELECT DISTINCT code FROM (
                    SELECT value_code AS code FROM main.nass
                    UNION SELECT cv_code FROM main.nass
                )
                WHERE code IS NOT NULL
                AND code NOT IN (SELECT code FROM main.nass_codes)
                """
            )
            .fetchall()
        )
        assert not unknown, f"add to NASS_CODES: {unknown}"
