"""Monthly aerosol optical depth; wide annual export and long local CSV."""
import csv
from pathlib import Path
from workflows.common import get_rows, write_csv


def monthly_image(ee, regions, year):
    aod_collection = ee.ImageCollection('MODIS/061/MCD19A2_GRANULES').select('Optical_Depth_047')
    monthly_bands = []
    for month in range(1, 13):
        start = ee.Date.fromYMD(year, month, 1)
        end = start.advance(1, 'month')
        filtered = aod_collection.filterDate(start, end).filterBounds(regions)
        # Guard against months where the collection has no images at all.
        has_data = filtered.size().gt(0)
        safe_mean = ee.Image(ee.Algorithms.If(
            has_data, filtered.mean().multiply(0.001),
            ee.Image.constant(0).updateMask(ee.Image.constant(0))))
        monthly_bands.append(safe_mean.rename(f"m{month:02d}"))
    return ee.Image.cat(monthly_bands)


def wide_to_long(rows, year):
    """Combine one yearly wide-format AOD table into long format."""
    return [dict(region_id=row["region_id"], year=year, month=month,
                 AOD=row.get(f"m{month:02d}"))
            for row in rows for month in range(1, 13)]


def extract(ee, regions, year, drive_folder=None):
    year_image = monthly_image(ee, regions, year)
    reduced = year_image.reduceRegions(collection=regions, reducer=ee.Reducer.mean(),
                                       scale=10000, tileScale=4)
    if drive_folder:
        description = f"aod_monthly_{year}"
        task = ee.batch.Export.table.toDrive(
            collection=reduced, description=description, folder=drive_folder,
            fileNamePrefix=description, fileFormat='CSV',
            selectors=['region_id'] + [f"m{m:02d}" for m in range(1, 13)])
        task.start()
        print(f"Started export task for {year}: {description} (id={task.id})")
        return None
    return wide_to_long(get_rows(ee, reduced), year)


def combine_yearly_exports(folder, output_path):
    all_long = []
    files = sorted(Path(folder).glob("aod_monthly_*.csv"))
    if not files:
        raise FileNotFoundError(f"No annual exports found in {folder}")
    for path in files:
        year = int(path.stem.rsplit("_", 1)[1])
        with path.open(newline="", encoding="utf-8") as handle:
            all_long.extend(wide_to_long(list(csv.DictReader(handle)), year))
    write_csv(output_path, sorted(all_long, key=lambda row: (row["region_id"], row["year"], row["month"])))
