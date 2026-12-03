# GKI Generator – Geoscientific Knowledge Index of Brazil

The **Geoscientific Knowledge Index of Brazil (GKI)** – in Portuguese *Índice do Conhecimento Geocientífico (ICG)* –
was developed by the **Geological Survey of Brazil (SGB)**. It maps, on a 500 m grid, how much geoscientific
information is available across the Brazilian territory. It combines five component indices: geology, geological
integration, geophysics, geochemistry and mineral resources.

This repository holds the **Python** code that **generates and updates the GKI every year**, always keeping
**2024 as the baseline year**. It runs in two GIS environments:
- **ArcGIS Pro**: Python toolbox (`.pyt`) and desktop app, using arcpy and Spatial Analyst;
- **QGIS**: Processing Toolbox scripts, using GDAL/OGR and NumPy only (free and open source).

```
GKI = 2·GEI + 0.5·GII + GPI + GCI + MRI
```

| English | Index | Code in the files |
|---|---|---|
| GEI | Geology | IGE |
| GII | Geological integration | IIG |
| GPI | Geophysics | IGF |
| GCI | Geochemistry | IGQ |
| MRI | Mineral resources | IRM |
| GKI | Geoscientific Knowledge Index | ICG |

## Principles
- **Fixed 2024 thresholds** in every 1–10 rescale. Values above the historical ceiling get 10.
- **No regression:** no pixel falls below the previous year.
- **Cumulative:** each year adds the new data to the data of the previous years.
- **2024 and 2025 are fixed years** (checked by MD5 and saved as read-only).

## Repository layout
```
GKI-Generator/
├── README.md            this page
├── configs/             configuration of each year (JSON, 2024 thresholds)   ─┐
├── referencia/          reference grid (500 m, Polyconic, central meridian −51°) │ shared by
├── common/              shared Python: ZIP update rules, report, validation, panel │ both versions
├── docs/                user guide                                            ─┘
├── arcgis/              ArcGIS Pro version  (see arcgis/README.md)
└── qgis/                QGIS version        (see qgis/README.md)
```

All code is Python. The input data (maps, surveys, points) and the results (rasters) are **not** in this repository.

## Choose your version
| | ArcGIS Pro | QGIS |
|---|---|---|
| Requirements | ArcGIS Pro 3.x with Spatial Analyst | QGIS 3.34 LTR or newer (free) |
| Folder | [`arcgis/`](arcgis/README.md) | [`qgis/`](qgis/README.md) |
| How to start | `arcgis/ICG_Calculator_App.py` or toolbox `arcgis/ICG_Calculator.pyt` | Processing Toolbox › *GKI Generator* |
| Engine | `arcgis/icg_core.py` (arcpy) | `qgis/gki_core_qgis.py` (GDAL/OGR + NumPy) |

Both versions read the same `configs/` and `referencia/`, and write the same rasters (`icg_26_resc.tif`, …).
The QGIS version was checked against the official ArcGIS 2026 rasters (see [qgis/README.md](qgis/README.md)).

## First use
1. Download the repository (green button **Code › Download ZIP**) and unzip it.
2. In every file in `configs/`, replace `C:/YOUR_PATH/ICG BR` with the path of your data folder.
3. Follow the guide of your version: [arcgis/README.md](arcgis/README.md) or [qgis/README.md](qgis/README.md).

Full manual (ZIP update, configuration keys, outputs): [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Input data
The input data are not distributed here. They are the geological maps, airborne surveys, geochemical and
geophysical stations and mineral-resource assessments of the Geological Survey of Brazil. Public SGB datasets
can be downloaded from the SGB GeoSGB portal. Results depend on the data versions used.

## Disclaimer
This software is provided "as is", without warranty. The official GKI values are the ones published by the
Geological Survey of Brazil (SGB); results produced with other data or settings are the responsibility of the user.

## License
MIT License – see [LICENSE](LICENSE).

## Citation
Queiroz, L. C.; Almeida, R. C.; Gaia, S. S.; Ferreira, M. V. (2026). The Geoscientific Knowledge Index (GKI): a composite indicator
for mapping geoscience data density in Brazil. *Journal of the Geological Survey of Brazil*, 9(SI3).
https://doi.org/10.29396/jgsb.2026.v9.SI3.11

Geological Survey of Brazil (SGB).
