"""Annual MODIS land-cover fractions using the IGBP classification."""
from workflows.common import get_rows

FOREST_CLASSES = ['1', '2', '3', '4', '5']
CROPLAND_CLASSES = ['12', '14']  # Cropland + Cropland/Natural Vegetation Mosaics
URBAN_CLASSES = ['13']


def landcover_fractions(histogram):
    hist = {str(int(float(k))): float(v) for k, v in (histogram or {}).items()}
    total = sum(hist.values())

    def class_count(class_list):
        return sum(hist.get(c, 0) for c in class_list) / total if total else None

    return dict(fraction_forest=class_count(FOREST_CLASSES),
                fraction_cropland=class_count(CROPLAND_CLASSES),
                fraction_urban=class_count(URBAN_CLASSES))


def extract(ee, regions, year):
    landcover_collection = ee.ImageCollection('MODIS/061/MCD12Q1').select('LC_Type1')
    start = ee.Date.fromYMD(year, 1, 1)
    end = start.advance(1, 'year')
    filtered = landcover_collection.filterDate(start, end)
    if not filtered.size().getInfo():
        raise ValueError("No land-cover image for the requested year; MCD12Q1 begins in 2001.")
    # One classified image per year already - just grab it directly.
    landcover_year = filtered.first()
    # Unweighted histogram gives equal weight to valid pixel centers.
    reduced = landcover_year.reduceRegions(
        collection=regions, reducer=ee.Reducer.frequencyHistogram().unweighted().setOutputs(['landcover_hist']),
        scale=500, tileScale=4)
    return [dict(region_id=r['region_id'], year=year, **landcover_fractions(r.get('landcover_hist')))
            for r in get_rows(ee, reduced)]
