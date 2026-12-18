"""Static SRTM elevation and annual ERA5 2m air temperature."""
from workflows.common import get_rows


def elevation(ee, regions):
    # SRTM elevation (static, single snapshot — no year dimension).
    dataset = ee.Image('CGIAR/SRTM90_V4')
    elevation = dataset.select('elevation')
    reduced = elevation.reduceRegions(
        collection=regions, reducer=ee.Reducer.mean().setOutputs(['mean_elevation_m']),
        scale=90, tileScale=4)
    return [dict(region_id=r['region_id'], mean_elevation_m=r.get('mean_elevation_m'))
            for r in get_rows(ee, reduced)]


def temperature(ee, regions, year):
    temp_collection = ee.ImageCollection('ECMWF/ERA5/DAILY').select('mean_2m_air_temperature')
    start = ee.Date.fromYMD(year, 1, 1)
    end = start.advance(1, 'year')
    filtered = temp_collection.filterDate(start, end)
    expected_days = end.difference(start, "day").getInfo()
    if filtered.size().getInfo() != expected_days:
        raise ValueError("ERA5 daily collection does not cover the complete requested year.")
    # Mean of daily means across the whole year = annual mean temperature.
    temp_year_mean = filtered.mean()
    reduced = temp_year_mean.reduceRegions(
        collection=regions, reducer=ee.Reducer.mean().setOutputs(['mean_temp_k']),
        scale=27830, tileScale=4)
    return [dict(region_id=r['region_id'], year=year, mean_temp_k=r.get('mean_temp_k'))
            for r in get_rows(ee, reduced)]
