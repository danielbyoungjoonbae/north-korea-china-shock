"""Run an Earth Engine extraction using a user-supplied polygon layer."""
import argparse
from workflows import atmospheric_data, cropland, ndvi, nighttime_lights, terrain_temperature
from workflows.common import load_regions, write_csv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workflow", choices=["nighttime-lights", "landsat", "ndvi", "atmospheric-data",
                                              "cropland", "elevation", "temperature", "combine-aod"])
    parser.add_argument("--project", help="Your Earth Engine cloud project")
    boundaries = parser.add_mutually_exclusive_group()
    boundaries.add_argument("--boundary-asset", help="Your Earth Engine polygon FeatureCollection asset")
    boundaries.add_argument("--geojson", help="Local GeoJSON FeatureCollection of polygons")
    parser.add_argument("--id-field", default="region_id")
    parser.add_argument("--year", type=int)
    parser.add_argument("--image", help="Full DMSP stable-lights image ID")
    parser.add_argument("--reference-image", help="Optional DMSP reference grid image ID")
    parser.add_argument("--coefficients", nargs=3, type=float, metavar=("A", "B", "C"))
    parser.add_argument("--collection", choices=["LANDSAT/LT05/C02/T1_L2", "LANDSAT/LE07/C02/T1_L2"])
    parser.add_argument("--start", help="Inclusive date, YYYY-MM-DD")
    parser.add_argument("--end", help="Exclusive date, YYYY-MM-DD")
    parser.add_argument("--drive-folder", help="Optional Drive folder for asynchronous AOD export")
    parser.add_argument("--input-folder", help="Directory with downloaded aod_monthly_YYYY.csv files")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.workflow == "combine-aod":
        if not args.input_folder:
            parser.error("combine-aod requires --input-folder")
        atmospheric_data.combine_yearly_exports(args.input_folder, args.output)
        return
    if not args.project or not (args.boundary_asset or args.geojson):
        parser.error("Live extraction requires --project and --boundary-asset or --geojson.")
    if args.workflow in ("ndvi", "atmospheric-data", "cropland", "temperature") and not args.year:
        parser.error("This workflow requires --year.")
    if args.workflow == "nighttime-lights" and not args.image:
        parser.error("nighttime-lights requires --image")
    if args.workflow == "landsat" and not all((args.collection, args.start, args.end)):
        parser.error("landsat requires --collection, --start and --end")
    import ee
    ee.Initialize(project=args.project)
    regions, ids = load_regions(ee, args.boundary_asset, args.geojson, args.id_field)
    if args.workflow == "nighttime-lights":
        rows = nighttime_lights.extract(ee, regions, args.image, args.reference_image, args.coefficients)
    elif args.workflow == "landsat":
        from workflows import landsat
        rows = landsat.extract(regions, args.collection, args.start, args.end)
    elif args.workflow == "ndvi":
        rows = ndvi.extract(ee, regions, args.year)
    elif args.workflow == "atmospheric-data":
        rows = atmospheric_data.extract(ee, regions, args.year, args.drive_folder)
    elif args.workflow == "cropland":
        rows = cropland.extract(ee, regions, args.year)
    elif args.workflow == "elevation":
        rows = terrain_temperature.elevation(ee, regions)
    elif args.workflow == "temperature":
        rows = terrain_temperature.temperature(ee, regions, args.year)
    if rows is None:
        return
    received = set(row["region_id"] for row in rows)
    expected_count = len(ids) * (12 if args.workflow == "atmospheric-data" else 1)
    if received != set(ids) or len(rows) != expected_count:
        raise ValueError("Unexpected number of output rows or region identifiers.")
    write_csv(args.output, rows)
    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
