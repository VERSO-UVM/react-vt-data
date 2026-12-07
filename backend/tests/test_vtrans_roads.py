"""
Road density from VTrans mileage (data_cleaning/clean_vtrans_roads.py).

Real values copied from the lake, with the SQL to find them:

    -- One Grand Isle County town, every road class
    SELECT town_geoid, aotclass, aotclass_name, miles
    FROM lake.RAW.vtrans_roads
    WHERE town_geoid = '5001367000' AND miles > 0;

    -- One Essex County town, Class 3 only
    SELECT town_geoid, aotclass, miles
    FROM lake.RAW.vtrans_roads
    WHERE town_geoid = '5000906325' AND aotclass = 3;

    -- Land area
    SELECT * FROM lake.CLEANED.land_area WHERE geoid IN ('50013', '50009', '50');
"""

import pandas as pd
import pytest

from data_cleaning.clean_vtrans_roads import build_road_density

# Town 5001367000 (Grand Isle County), 2026 VTrans data
TOWN = pd.DataFrame(
    {
        "town_geoid": ["5001367000"] * 6,
        "aotclass": [2, 3, 4, 30, 40, 7],
        # Class 2, Class 3, Class 4, State Highway, US Highway, Legal Trail
        "miles": [7.630, 14.500, 0.090, 1.592, 5.783, 0.320],
    }
)
# Public = everything but the legal trail:
# 7.630 + 14.500 + 0.090 + 1.592 + 5.783 = 29.595
TOWN_PUBLIC_MILES = 29.595

LAND_AREA = pd.DataFrame(
    {
        "geoid": ["50013", "50009", "50"],
        "geo_type": ["county", "county", "state"],
        "land_sqmi": [81.770, 662.370, 9217.261],
    }
)


def _expect(got, expected, what):
    __tracebackhide__ = True
    if got != expected:
        pytest.fail(f"{what}\nExpected: {expected}\nGot:      {got}", pytrace=False)


def _row(out, geoid):
    return out[out["geoid"] == geoid].iloc[0]


def test_legal_trails_are_not_counted():
    out = build_road_density(TOWN, LAND_AREA)
    _expect(
        round(_row(out, "50013")["road_miles"], 3),
        TOWN_PUBLIC_MILES,
        "road_density: Grand Isle miles should leave out the 0.32 mi legal trail",
    )


def test_town_rolls_up_to_its_county_and_density_uses_land_area():
    out = build_road_density(TOWN, LAND_AREA)
    # 29.595 / 81.770 = 0.3619
    _expect(
        round(_row(out, "50013")["road_density"], 4),
        0.3619,
        "road_density: Grand Isle density should be miles / land sq mi",
    )


def test_state_is_total_miles_over_total_land():
    # Add one real Essex town row (Class 3) so there are two counties
    raw = pd.concat(
        [
            TOWN,
            pd.DataFrame(
                {"town_geoid": ["5000906325"], "aotclass": [3], "miles": [8.55]}
            ),
        ]
    )
    out = build_road_density(raw, LAND_AREA)
    # (29.595 + 8.55) / 9217.261 = 38.145 / 9217.261 = 0.00414
    _expect(
        round(_row(out, "50")["road_density"], 5),
        0.00414,
        "road_density: Vermont should be total miles / total land, not a mean",
    )


def test_rows_without_a_town_are_dropped():
    # The live data has 0.02 mi of Class 3 with no TOWNGEOID
    raw = pd.concat(
        [
            TOWN,
            pd.DataFrame({"town_geoid": [None], "aotclass": [3], "miles": [0.02]}),
        ]
    )
    out = build_road_density(raw, LAND_AREA)
    _expect(
        sorted(out["geoid"]),
        ["50", "50013"],
        "road_density: rows with no town should not create a place",
    )
