import json
from types import SimpleNamespace

import pytest
import requests

from data_collection import nass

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
