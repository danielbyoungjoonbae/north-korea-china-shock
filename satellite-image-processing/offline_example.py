"""Small offline example using invented pixels. No Earth Engine credentials needed."""
import json
import statistics
from collections import Counter
from pathlib import Path

from workflows import atmospheric_data, cropland, ndvi, nighttime_lights
from workflows.common import write_csv

ROOT = Path(__file__).resolve().parent
YEAR = 2010
# Purely illustrative coefficients, not estimated or tied to any satellite pair.
COEFFICIENTS = (0.2, 1.05, -0.001)


def valid(values):
    return [value for value in values if value is not None]


def mean(values):
    observed = valid(values)
    return statistics.mean(observed) if observed else None


def local_landsat(scenes):
    """Illustrate reflectance scaling, index calculation and composite selection for one pixel."""
    scored = []
    for scene in scenes:
        if len(valid(scene)) != 6:
            continue
        blue, green, red, nir, swir1, swir2 = [val * 0.0000275 - 0.2 for val in scene]
        bands = [blue, green, red, nir, swir1, swir2]
        if any(not 0 < v <= 1 for v in bands):
            continue
        ndvi_value = (nir - red) / (nir + red)
        wi = (green - swir1) / (green + swir1)
        ndbi = (swir1 - nir) / (swir1 + nir)
        brightness = sum(bands)
        bad = brightness >= 1.0 or (brightness <= 0.35 and wi <= 0.1 and ndvi_value <= 0.8)
        scored.append(dict(blue=blue, green=green, red=red, nir=nir, swir1=swir1, swir2=swir2,
                           NDVI=ndvi_value, NDBI=ndbi, WI=wi, brightness=brightness, bad=bad))
    fields = ["blue", "green", "red", "nir", "swir1", "swir2", "NDVI", "NDBI", "WI"]
    if not scored:
        return dict(valid_scenes=0, **dict.fromkeys(fields))
    average = statistics.mean(scene["brightness"] for scene in scored)
    greenest = max(scored, key=lambda scene: scene["NDVI"])
    msd_best = min(scored, key=lambda scene: (average - scene["brightness"])**2)
    composite = msd_best if greenest["bad"] else greenest
    return dict(valid_scenes=len(scored), **{field: composite[field] for field in fields})


def build():
    regions = json.loads((ROOT / "example/synthetic_pixels.json").read_text())["regions"]
    output = ROOT / "outputs"
    tables = {name: [] for name in ("nighttime-lights", "landsat", "ndvi", "atmospheric-data",
                                      "cropland", "elevation", "temperature")}
    for region in regions:
        key = {"region_id": region["region_id"], "year": YEAR}
        tables["nighttime-lights"].append(dict(**key, **nighttime_lights.summarize_histogram(
            Counter(valid(region["nighttime"])), COEFFICIENTS)))
        tables["landsat"].append(dict(**key, **local_landsat(region["landsat"])))
        tables["ndvi"].append(dict(**key, mean_ndvi=ndvi.scale_ndvi(mean(region["ndvi"]))))
        wide = {"region_id": key["region_id"], **{f"m{month:02d}": value * 0.001 if value is not None else None
                                                   for month, value in enumerate(region["aod"], 1)}}
        tables["atmospheric-data"].extend(atmospheric_data.wide_to_long([wide], YEAR))
        tables["cropland"].append(dict(**key, **cropland.landcover_fractions(Counter(valid(region["landcover"])))))
        tables["elevation"].append(dict(region_id=key["region_id"], mean_elevation_m=mean(region["elevation"])))
        tables["temperature"].append(dict(**key, mean_temp_k=mean(region["temperature"])))
    for name, rows in tables.items():
        write_csv(output / (name + ".csv"), rows)
        print(f"{name}: {len(rows)} rows")
    return tables


if __name__ == "__main__":
    build()
