"""
**Description**:
    Fetches official road mileage from the VTrans "VT Road Centerline" layer
    (public ArcGIS REST service, no key). Used for road density.
    The server sums AOTMILES for us (a statistics query), so no geometry is
    downloaded. AOTMILES counts a divided highway once, which is how VTrans
    publishes its own mileage tables.
    Source: https://vtrans.vermont.gov/planning/maps/stats
    Columns: town_geoid | aotclass | aotclass_name | miles
             (one row per town x road class, every class kept)
"""

import pandas as pd
import requests

LAYER_URL = (
    "https://maps.vtrans.vermont.gov/arcgis/rest/services/"
    "Master/General/FeatureServer/39"
)

# Sum AOTMILES for each town x road class
SUM_MILES = '[{"statisticType":"sum","onStatisticField":"AOTMILES","outStatisticFieldName":"miles"}]'


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------


def fetch_class_names() -> dict[int, str]:
    """AOTCLASS code -> label (e.g. 3 -> "Town Highway Class 3") from the layer."""
    r = requests.get(LAYER_URL, params={"f": "json"}, timeout=30)
    r.raise_for_status()
    field = next(f for f in r.json()["fields"] if f["name"] == "AOTCLASS")
    return {c["code"]: c["name"] for c in field["domain"]["codedValues"]}


def fetch_miles() -> pd.DataFrame:
    """Total miles per town and road class, summed on the server."""
    r = requests.get(
        f"{LAYER_URL}/query",
        params={
            "where": "1=1",
            "groupByFieldsForStatistics": "TOWNGEOID,AOTCLASS",
            "outStatistics": SUM_MILES,
            "f": "json",
        },
        timeout=60,
    )
    r.raise_for_status()
    body = r.json()
    if "error" in body:
        raise RuntimeError(f"VTrans query failed: {body['error']}")
    # The layer returns at most 4,000 rows per request; ~254 towns x a few
    # classes is well under that, but fail loudly if it ever isn't.
    if body.get("exceededTransferLimit"):
        raise RuntimeError("VTrans query hit the row limit; results are cut off")

    df = pd.DataFrame([f["attributes"] for f in body["features"]])
    return df.rename(
        columns={"TOWNGEOID": "town_geoid", "AOTCLASS": "aotclass"}
    ).astype({"town_geoid": "string"})


# ---------------------------------------------------------------------------
# Main scrape runner
# ---------------------------------------------------------------------------


def collect() -> pd.DataFrame:
    df = fetch_miles()
    df["aotclass_name"] = df["aotclass"].map(fetch_class_names())
    return df[["town_geoid", "aotclass", "aotclass_name", "miles"]]


if __name__ == "__main__":
    df = collect()
