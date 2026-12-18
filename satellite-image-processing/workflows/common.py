"""Shared Earth Engine boundary and CSV handling."""
import csv
import json
import time
from pathlib import Path


def request_info(obj, attempts=4):
    for attempt in range(attempts):
        try:
            return obj.getInfo()
        except Exception:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** attempt)


def get_rows(ee, reduced):
    # Strip geometry before transferring results.
    result = request_info(reduced.map(lambda f: ee.Feature(None, f.toDictionary())))
    return [feature["properties"] for feature in result["features"]]


def load_regions(ee, asset=None, geojson=None, id_field="region_id"):
    if geojson:
        features = json.loads(Path(geojson).read_text())["features"]
        collection = ee.FeatureCollection([
            ee.Feature(ee.Geometry(f["geometry"]), f["properties"]) for f in features
        ])
    else:
        collection = ee.FeatureCollection(asset)
    regions = collection.map(lambda f: ee.Feature(f.geometry(), {"region_id": f.get(id_field)}))
    ids = request_info(regions.aggregate_array("region_id"))
    count = request_info(regions.size())
    if not ids or len(ids) != count or any(i is None or i == "" for i in ids) or len(set(ids)) != count:
        raise ValueError("Boundary layer needs a unique, nonempty identifier for each polygon.")
    return regions, ids


def write_csv(path, rows, fields=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0])
    partial = path.with_suffix(path.suffix + ".partial")
    with partial.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    partial.replace(path)
