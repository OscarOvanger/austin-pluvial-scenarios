# Austin pluvial flood scenarios

Use the prepared 4 m depth GeoTIFFs in GIS or in the Austin heritage impact model. Run new uniform-runoff scenarios locally or in a batch job using the same terrain and solver. The tools are command line scripts.

## Choose a layer

| GeoTIFF | Forcing | Use |
| --- | --- | --- |
| `pluvial_runoff_50mm.tif` | 50 mm uniform effective runoff | Reference scenario for the impact model |
| `pluvial_runoff_25mm.tif` | 25 mm uniform effective runoff | Lower-runoff sensitivity run |
| `pluvial_runoff_100mm.tif` | 100 mm uniform effective runoff | Higher-runoff sensitivity run |
| `pluvial_aorc_20151030_20151031.tif` | AORC rainfall on October 30–31, 2015 (Austin time), converted to runoff with a coefficient of 1 | Historical forcing comparison with an assumed no-loss surface |

All four are static Fill-Spill-Merge ponding depths in **metres**. Valid zero means dry and GeoTIFF NoData means excluded or outside the modeled terrain. The rasters share the EPSG:6577 grid (Texas Central, metres). They cover the available Travis DEM footprint in the Austin area. The grid covers 93.2% of Austin’s full-purpose city limits. Use the data manifest for the coverage method.

Use the 50 mm layer as the reference if one flood input is needed. Apply the impact model’s documented transformation and weight to that layer, then rerun with the other maps to measure sensitivity. If a weighted scenario average is later needed, document how the scenario weights were chosen and how missing values are handled. These runoff values have no assigned return periods or probabilities.

The model routes effective runoff downhill and fills terrain depressions, allowing water to spill or drain from the modeled domain. The raster describes retained ponding under each forcing. Storm drains, river flooding, and flood timing are outside this calculation. Missing terrain acts as an open outlet, so results near gaps and the model edge depend on the available terrain. The historical input is an event precipitation estimate with an assumed runoff coefficient.

## Use the ready-made rasters

The project destination is `/corral-repl/tacc/aci/PT2050/projects/PTDATAX-211/austin-pluvial-data-v1/`. Ask the project data custodian for access. The data folder contains the four depth rasters, `travis_dem_4m.tif` for new runs, and `manifest.json` with sources, coverage, file sizes, and SHA-256 checksums. In QGIS, load a depth GeoTIFF and inspect native pixel values. Set zero transparent for display if desired.

To join flood values to sites, use a CSV with `lon` and `lat` in WGS84 decimal degrees. Existing columns such as a site ID are retained. The script uses the native pixel containing each point and returns `flood_depth_m` and `flood_status` (wet, dry, or unmodeled). Unmodeled depth is blank. Keep project site coordinates and site-level outputs in access-controlled storage.

```sh
git clone https://github.com/OscarOvanger/austin-pluvial-scenarios.git
cd austin-pluvial-scenarios
conda env create -f environment.yml
conda activate austin-pluvial
python -s sample_points.py data/pluvial_runoff_50mm.tif points.csv points_with_flood.csv
```

For basin or other polygon summaries, report the valid coverage fraction and use valid cells for wet fraction or depth statistics. Select a statistic that matches the question, such as the fraction of covered area with depth above an agreed threshold. Use the full-domain rasters as the input to those summaries and keep unmodeled areas distinct from dry areas.

## Run your own scenarios

Put the package DEM at `data/travis_dem_4m.tif`. Install Git and a C++17 build toolchain (Visual Studio 2022 Build Tools with Desktop development with C++ and a Windows SDK, or GCC on Linux). In the activated Conda environment:

```sh
python -s install_solver.py
python -s run_scenario.py --runoff-mm 30 60 90
```

The script builds one terrain depression hierarchy and reuses it for the requested depths. Each scenario writes a GeoTIFF and JSON statistics in `outputs/`. Choose a new directory with `--out-dir` for repeat runs. The full 4 m grid uses roughly 17 GiB of available memory including reserve in the preflight estimate, and runs on a workstation or a TACC compute node. A smaller prepared DEM can be supplied with `--dem`; cropping changes drainage at the edges.

The repository pins the corrected RichDEM fork used by the Travis workflow. The original project contains terrain preparation, historical AORC forcing, and the model validation notes. This handoff focuses on pluvial output and fast repeat runs with uniform effective runoff.

- [Original Travis inundation project](https://github.com/OscarOvanger/Inundation_Map_Travis)
- [RichDEM FSM fork](https://github.com/mdp0023/richdem)
- [NOAA AORC](https://registry.opendata.aws/noaa-nws-aorc/)
- [City of Austin GIS Division jurisdiction data](https://maps.austintexas.gov/gis/rest/Shared/JurisdictionsFill/MapServer/0)
