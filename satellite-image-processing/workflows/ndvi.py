"""Annual mean NDVI from MOD13C1."""
from workflows.common import get_rows


def scale_ndvi(value):
    # Convert raw MOD13C1 integer values when using external, unscaled pixels.
    return value * 0.0001 if value is not None else None


def extract(ee, regions, year):
    ndvi_collection = ee.ImageCollection('MODIS/061/MOD13C1').select('NDVI')
    start = ee.Date.fromYMD(year, 1, 1)
    end = start.advance(1, 'year')
    filtered = ndvi_collection.filterDate(start, end)
    empty = ee.Image.constant(0).rename('NDVI').updateMask(ee.Image(0))
    # Earth Engine already applies the MOD13C1 scale factor.
    ndvi_year_mean = ee.Image(ee.Algorithms.If(filtered.size().gt(0), filtered.mean(), empty))
    reduced = ndvi_year_mean.reduceRegions(
        collection=regions, reducer=ee.Reducer.mean().setOutputs(['mean_ndvi']),
        scale=5000, tileScale=4)
    return [dict(region_id=r['region_id'], year=year, mean_ndvi=r.get('mean_ndvi'))
            for r in get_rows(ee, reduced)]
