#!/usr/bin/env python3
'''Compute static Fill-Spill-Merge ponding on a prepared metre DEM.'''
import argparse
from pathlib import Path
import tempfile

import numpy as np
import psutil
import rasterio

from flood_scenarios.common import NODATA, atomic_json, pluvial_engine_fingerprint, windows

GIB = 2**30


def write_depth(target, terrain, depths, stats, runoff_mm):
    profile = dict(terrain.profile, driver="GTiff", dtype="float32", count=1,
                   nodata=NODATA, compress="deflate", predictor=3,
                   tiled=True, blockxsize=512, blockysize=512, BIGTIFF="IF_SAFER")
    with tempfile.TemporaryDirectory(prefix=".scenario-", dir=target.parent) as directory:
        partial = Path(directory) / target.name
        wet = 0
        maximum = 0.0
        with rasterio.open(partial, "w", **profile) as dst:
            dst.set_band_unit(1, "metre")
            dst.set_band_description(1, "Static pluvial ponding depth")
            dst.update_tags(model="Fill-Spill-Merge", uniform_effective_runoff_mm=runoff_mm,
                            nodata_policy="open_outlet", dry_value=0)
            for window in windows(dst.width, dst.height):
                cells = window.toslices()
                valid = terrain.valid[cells]
                block = np.maximum(depths[cells], 0)
                wet += int(np.count_nonzero(valid & (block > 0)))
                maximum = max(maximum, float(np.max(block, where=valid, initial=0)))
                dst.write(np.where(valid, block, NODATA).astype("float32"), 1, window=window)
        partial.replace(target)
    stats.update(wet_cells=wet, maximum_depth_m=maximum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dem", type=Path, default=Path("data/travis_dem_4m.tif"),
                        help="Prepared EPSG:6577 DEM with metre elevations")
    parser.add_argument("--runoff-mm", type=float, nargs="+", required=True,
                        help="One or more uniform effective runoff depths in millimetres")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    args = parser.parse_args()
    if not all(np.isfinite(depth) and depth >= 0 for depth in args.runoff_mm):
        parser.error("Runoff must be finite and nonnegative.")
    targets = {
        depth: args.out_dir / f"pluvial_runoff_{depth:.12g}mm.tif"
        for depth in args.runoff_mm
    }
    if len(set(targets.values())) != len(targets):
        parser.error("Runoff values collide after formatting output names.")
    if any(target.exists() or target.with_suffix(".json").exists() for target in targets.values()):
        parser.error("An output already exists. Choose a fresh --out-dir.")
    with rasterio.open(args.dem) as src:
        if src.crs is None or src.crs.to_epsg() != 6577 or src.units[0] != "metre":
            parser.error("Use the supplied prepared EPSG:6577 DEM with metre elevations.")
        estimate = 44 * src.height * src.width + 3 * GIB
    available = psutil.virtual_memory().available
    if available < estimate:
        parser.error(f"Estimated available memory needed: {estimate/GIB:.1f} GiB "
                     f"(including 3 GiB reserve). Available: {available/GIB:.1f} GiB.")
    from flood_scenarios.pluvial import PreparedFSM

    engine = pluvial_engine_fingerprint()
    terrain = PreparedFSM.from_raster(args.dem)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for runoff_mm, target in targets.items():
        print(f"Solving {runoff_mm:g} mm effective runoff", flush=True)
        depths, stats = terrain.solve(runoff_mm / 1000)
        write_depth(target, terrain, depths, stats, runoff_mm)
        del depths
        atomic_json(target.with_suffix(".json"), {
            "depth_file": target.name, "dem_file": args.dem.name,
            "uniform_effective_runoff_mm": runoff_mm, "engine": engine,
            "statistics": stats,
        })
        print(f"Saved {target}", flush=True)


if __name__ == "__main__":
    main()
