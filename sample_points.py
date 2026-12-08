'''Append native flood-depth values to a WGS84 point CSV.'''
import argparse
import csv
import math
from pathlib import Path
import tempfile

import numpy as np
import rasterio
from rasterio.warp import transform


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raster", type=Path, help="Delivered pluvial-depth GeoTIFF")
    parser.add_argument("points", type=Path, help="CSV with lon and lat columns")
    parser.add_argument("output", type=Path, help="New CSV path")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists. Choose a new filename.")
    with rasterio.open(args.raster) as src, args.points.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        additions = ["flood_depth_m", "flood_status"]
        if not {"lon", "lat"}.issubset(fields) or any(name in fields for name in additions):
            parser.error("CSV needs lon and lat columns and must have no flood_depth_m or flood_status columns.")
        if src.count != 1 or src.crs is None or src.nodata is None or src.units[0] != "metre":
            parser.error("Use a georeferenced depth GeoTIFF with metre units and NoData metadata.")
        with tempfile.TemporaryDirectory(prefix=".samples-", dir=args.output.parent) as directory:
            partial = Path(directory) / "samples.csv"
            with partial.open("w", encoding="utf-8", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=fields + additions)
                writer.writeheader()
                for row in reader:
                    try:
                        lon, lat = float(row["lon"]), float(row["lat"])
                    except (TypeError, ValueError):
                        parser.error(f"Invalid lon/lat on CSV line {reader.line_num}.")
                    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                        parser.error(f"Invalid lon/lat on CSV line {reader.line_num}.")
                    x, y = transform("EPSG:4326", src.crs, [lon], [lat])
                    depth = None
                    if math.isfinite(x[0]) and math.isfinite(y[0]):
                        iy, ix = src.index(x[0], y[0])
                        if 0 <= iy < src.height and 0 <= ix < src.width:
                            value = next(src.sample([(x[0], y[0])], masked=True))[0]
                            if not np.ma.is_masked(value) and math.isfinite(value) and value >= 0:
                                depth = float(value)
                    row["flood_depth_m"] = "" if depth is None else depth
                    row["flood_status"] = "unmodeled" if depth is None else ("dry" if depth == 0 else "wet")
                    writer.writerow(row)
            partial.replace(args.output)


if __name__ == "__main__":
    main()
