"""Landsat Collection 2 surface reflectance, cloud masking and composite summaries."""
import ee

BANDS = ["blue", "green", "red", "nir", "swir1", "swir2", "NDVI", "NDBI", "WI"]
STATS = ["count", "sum", "mean", "median", "stdev", "min", "max"]
# A fixed 30-m equal-area analysis grid.
ANALYSIS_CRS = 'PROJCS["WGS 84 / NSIDC EASE-Grid 2.0 Global",GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563,AUTHORITY["EPSG","7030"]],AUTHORITY["EPSG","6326"]],PRIMEM["Greenwich",0,AUTHORITY["EPSG","8901"]],UNIT["degree",0.0174532925199433,AUTHORITY["EPSG","9122"]],AUTHORITY["EPSG","4326"]],PROJECTION["Cylindrical_Equal_Area"],PARAMETER["standard_parallel_1",30],PARAMETER["central_meridian",0],PARAMETER["false_easting",0],PARAMETER["false_northing",0],UNIT["metre",1,AUTHORITY["EPSG","9001"]],AXIS["Easting",EAST],AXIS["Northing",NORTH],AUTHORITY["EPSG","6933"]]'
ANALYSIS_TRANSFORM = [30, 0, 0, 0, -30, 0]

def scale_sr(image):
    sr = image.select(
        ['SR_B1','SR_B2','SR_B3','SR_B4','SR_B5','SR_B7'],
        ['blue','green','red','nir','swir1','swir2']
    ).multiply(0.0000275).add(-0.2)
    qa = image.select(['QA_PIXEL','QA_RADSAT'])
    return ee.Image.cat([sr, qa])

def mask_clouds(image):
    qa = image.select('QA_PIXEL')
    radsat = image.select('QA_RADSAT')
    cloud  = qa.bitwiseAnd(1 << 3).neq(0)
    shadow = qa.bitwiseAnd(1 << 4).neq(0)
    snow   = qa.bitwiseAnd(1 << 5).neq(0)
    sat    = radsat.neq(0)
    mask = cloud.Or(shadow).Or(snow).Or(sat).Not()
    valid = image.select(['blue','green','red','nir','swir1','swir2']).mask().reduce(ee.Reducer.min())
    return image.updateMask(mask).updateMask(valid)

def mask_invalid_reflectance(img):
    for b in ['blue','green','red','nir','swir1','swir2']:
        img = img.updateMask(img.select(b).gt(0)).updateMask(img.select(b).lte(1))
    return img

def add_brightness(image):
    br = image.select(['red','green','blue','nir','swir1','swir2']).reduce(ee.Reducer.sum())
    return image.addBands(br.rename('brightness'))

def add_indices(image):
    ndvi = image.normalizedDifference(['nir','red']).rename('NDVI')
    wi   = image.normalizedDifference(['green','swir1']).rename('WI')
    ndbi = image.normalizedDifference(['swir1','nir']).rename('NDBI')
    return image.addBands([ndvi, wi, ndbi])

def tag_bad_pixels(image):
    bright_clouds = image.select('brightness').gte(1.0)
    dark_shadows  = image.select('brightness').lte(0.35) \
                    .And(image.select('WI').lte(0.1)) \
                    .And(image.select('NDVI').lte(0.8))
    bad = bright_clouds.Or(dark_shadows)
    return image.addBands(bad.rename('Bad'))

def summary_reducer():
    # Equal weighting gives count, sum, mean, etc. the same pixel population.
    reducer = ee.Reducer.count()
    for extra in [ee.Reducer.sum().unweighted(), ee.Reducer.mean().unweighted(),
                  ee.Reducer.median(maxBuckets=4096, maxRaw=10000).unweighted(),
                  ee.Reducer.stdDev().unweighted(), ee.Reducer.min(), ee.Reducer.max()]:
        reducer = reducer.combine(reducer2=extra, sharedInputs=True)
    return reducer


def build_composite(collection_id, region, start, end):
    # End dates are exclusive. User chooses the collection and date interval.
    collection = (ee.ImageCollection(collection_id)
        .filterDate(start, end)
        .filterBounds(region)
        .filterMetadata('CLOUD_COVER', 'less_than', 50)
        .filter(ee.Filter.gte('IMAGE_QUALITY', 7))
        .map(scale_sr).map(mask_clouds).map(mask_invalid_reflectance)
        .map(add_indices).map(add_brightness).map(tag_bad_pixels))
    mean_brightness = collection.select('brightness').mean()

    def add_msd(image):
        msd = mean_brightness.subtract(image.select('brightness')).pow(2).multiply(-1)
        return image.addBands(msd.rename('MSD'))

    scored = collection.map(add_msd)
    greenest = scored.qualityMosaic('NDVI')
    msd_best = scored.qualityMosaic('MSD')
    composite = greenest.where(greenest.select('Bad').eq(1), msd_best).select(BANDS)
    # Empty collections produce nine fully masked bands.
    empty = ee.Image.constant([0] * len(BANDS)).rename(BANDS).updateMask(ee.Image(0))
    image = ee.Image(ee.Algorithms.If(collection.size().gt(0), composite, empty))
    return image.toFloat(), collection


def extract(regions, collection_id, start, end):
    from workflows.common import get_rows
    if collection_id not in ('LANDSAT/LT05/C02/T1_L2', 'LANDSAT/LE07/C02/T1_L2'):
        raise ValueError("The original band mapping supports Landsat 5 and 7 Collection 2.")
    image, collection = build_composite(collection_id, regions.geometry(), start, end)
    reduced = image.reduceRegions(collection=regions, reducer=summary_reducer(),
                                  crs=ANALYSIS_CRS, crsTransform=ANALYSIS_TRANSFORM, tileScale=4)
    reduced = reduced.map(lambda f: f.set("scene_count", collection.filterBounds(f.geometry()).size()))
    rows = []
    for props in get_rows(ee, reduced):
        row = dict(region_id=props["region_id"], source_collection=collection_id,
                   start=start, end=end, scene_count=props["scene_count"])
        for band in BANDS:
            count = props.get(band + "_count") or 0
            row[band + "_count"] = count
            for stat in STATS[1:]:
                suffix = "stdDev" if stat == "stdev" else stat
                row[band + "_" + stat] = props.get(band + "_" + suffix) if count else None
        rows.append(row)
    return rows
