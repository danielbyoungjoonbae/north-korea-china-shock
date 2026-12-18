# Satellite Image Processing

Examples of extracting, preprocessing, and summarizing satellite imagery and gridded environmental data with Google Earth Engine and Python. Each workflow accepts an arbitrary user-supplied polygon layer. The offline example uses three fictional regions with invented observations.

![Seven processing outputs for fictional regions, showing zero and fully masked observations](example/workflow_preview.png)

## Workflows and data sources

| Workflow | Operations | Original data source |
| --- | --- | --- |
| [Nighttime lights](workflows/nighttime_lights.py) | Valid pixel counts, median, mean, maximum, total brightness, optional grid alignment and quadratic pixel calibration | [NOAA/Earth Observation Group DMSP-OLS stable lights v4](https://developers.google.com/earth-engine/datasets/catalog/NOAA_DMSP-OLS_NIGHTTIME_LIGHTS) |
| [Landsat](workflows/landsat.py) | Surface reflectance scaling, cloud/shadow/snow and saturation masking, spectral indices, quality mosaics and regional summary statistics | USGS [Landsat 5 Collection 2 Tier 1 Level 2](https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LT05_C02_T1_L2), [Landsat 7 Collection 2 Tier 1 Level 2](https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LE07_C02_T1_L2) |
| [Vegetation](workflows/ndvi.py) | Annual mean NDVI | NASA LP DAAC [MOD13C1 v6.1](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13C1) |
| [Atmospheric data](workflows/atmospheric_data.py) | Monthly aerosol optical depth, annual wide exports and wide-to-long conversion | NASA LP DAAC [MCD19A2 v6.1 MAIAC AOD](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD19A2_GRANULES) |
| [Cropland and land cover](workflows/cropland.py) | Annual forest, cropland and urban fractions | NASA LP DAAC [MCD12Q1 v6.1 IGBP land cover](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD12Q1) |
| [Terrain and temperature](workflows/terrain_temperature.py) | Static mean elevation and annual mean temperature | CGIAR-CSI [SRTM 90m](https://developers.google.com/earth-engine/datasets/catalog/CGIAR_SRTM90_V4); ECMWF/Copernicus [ERA5 Daily Aggregates](https://developers.google.com/earth-engine/datasets/catalog/ECMWF_ERA5_DAILY) |

All live sources are accessed through Earth Engine. The scripts use [regional reducers](https://developers.google.com/earth-engine/apidocs/ee-image-reduceregions) and, where appropriate, frequency histograms. For the optional DMSP calibration, supply coefficients relevant to your selected satellite images. See [Li and Zhou (2017), A Stepwise Calibration of Global DMSP/OLS Stable Nighttime Light Data](https://doi.org/10.3390/rs9060637) for an example of published calibration methods.

## Run the offline example

Python 3.9 or newer is sufficient to run the supplied [fictional pixel fixture](example/synthetic_pixels.json) through the local calculation examples.

```sh
python3 offline_example.py
```

This creates seven CSV files under `outputs/`. Region B has valid zero nighttime brightness, while Region C has no valid observations. NDVI uses invented raw integer values, land cover uses invented IGBP classes, AOD uses three illustrative monthly values, and the Landsat example uses synthetic reflectance scenes for one pixel. The offline Landsat calculation illustrates reflectance scaling, indices, and the quality mosaic rule. The live version also reads the satellite QA layers and aggregates all valid pixels in each region.

To regenerate the figure, install matplotlib and run:

```sh
python3 -m pip install matplotlib
python3 plot_example.py
```

## Run an Earth Engine extraction

Install the dependencies and authenticate once using your own Earth Engine project.

```sh
python3 -m pip install -r requirements.txt
earthengine authenticate
```

Supply any polygon FeatureCollection with one unique identifier per region. Use `--boundary-asset projects/YOUR_PROJECT/assets/YOUR_BOUNDARIES` or `--geojson /path/to/your_boundaries.geojson`. By default, the identifier field is called `region_id`; use `--id-field` for a differently named identifier. The scripts standardize this identifier in the CSV. Choose regions appropriate to the resolution and coverage of each product.

The examples below use a placeholder boundary file, project name and output paths. Substitute your own values and choose the relevant dates.

```sh
python3 extract.py nighttime-lights --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --image NOAA/DMSP-OLS/NIGHTTIME_LIGHTS/F182010 --output outputs/nighttime.csv

python3 extract.py landsat --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --collection LANDSAT/LT05/C02/T1_L2 --start 2010-06-01 --end 2010-09-01 \
  --output outputs/landsat.csv

python3 extract.py ndvi --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --year 2010 --output outputs/ndvi.csv

python3 extract.py atmospheric-data --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --year 2010 --output outputs/aod.csv

python3 extract.py cropland --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --year 2010 --output outputs/landcover.csv

python3 extract.py elevation --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --output outputs/elevation.csv

python3 extract.py temperature --project YOUR_PROJECT --geojson YOUR_BOUNDARIES.geojson \
  --year 2010 --output outputs/temperature.csv
```

For larger AOD jobs, `--drive-folder YOUR_FOLDER` starts an asynchronous annual wide-table export to Google Drive. Once downloaded, combine yearly files named `aod_monthly_YYYY.csv` into a long panel:

```sh
python3 extract.py combine-aod --input-folder YOUR_FOLDER --output outputs/aod_long.csv
```

## Processing details

- **Nighttime lights:** Count every valid pixel center, including zeros. Compute exact equally weighted statistics from the brightness histogram. Supply `--reference-image` to check and align the expected half-cell shift to a compatible DMSP reference grid. Supply `--coefficients A B C` only when a calibrated quadratic is required. The calibration is applied to positive pixel values before summing, with results clipped to 0–63. The offline coefficients are illustrative.
- **Landsat:** Convert Collection 2 surface reflectance to physical units, remove cloudy or saturated pixels, mask invalid reflectance, calculate NDVI, NDBI and the green/SWIR1 water index, then build quality mosaics using NDVI and brightness. Regional statistics use valid pixel centers on a fixed equal-area 30-meter grid. The included band mapping supports Landsat 5 and 7. Date windows and sensors are user-selected.
- **MODIS NDVI:** Calculate the annual mean using the NDVI values already scaled by Earth Engine. The offline fixture converts unscaled integer values using the product scale factor of 0.0001.
- **AOD:** Calculate monthly means, convert to optical-depth units (scale 0.001), and preserve missing months with a masked single-band image. Uses 10 km regional reduction and the source product masks.
- **Land cover:** Calculate the share of valid pixel centers in the IGBP forest classes 1–5, cropland classes 12/14, and urban class 13. Fractions are in 0–1. MCD12Q1 begins in 2001. The script checks availability before extraction.
- **Terrain and temperature:** SRTM elevation is measured in meters. ERA5 annual means are in Kelvin. The legacy daily collection ends in mid-2020, so choose a complete available year. Its coarse grid can produce similar values in neighboring small regions.

The examples cover the core extraction and transformation logic. For very large boundary collections, process manageable subsets using the same unique region identifiers.
