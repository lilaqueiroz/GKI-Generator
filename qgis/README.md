# GKI Generator for QGIS (no ArcGIS needed)

This folder is the **free, open-source version** of the GKI Generator. It calculates the
Geoscientific Knowledge Index of Brazil (GKI) and its five components with the tools that
come with QGIS (GDAL/OGR and NumPy). It reads the same `configs/*.json` files and writes the
same rasters as the ArcGIS Pro version.

| File | What it does |
|---|---|
| `gki_core_qgis.py` | Calculation engine (GEI, GII, GPI, GCI, MRI and GKI). |
| `gki_calculate_processing.py` | QGIS Processing tool **1. Calculate GKI for one year**. |
| `gki_update_zip_processing.py` | QGIS Processing tool **2. Update GKI from a ZIP of yearly data**. |
| `run_gki_qgis.py` | Same as tool 1, from the command line. |
| `update_from_zip_qgis.py` | Same as tool 2, from the command line. |

---

## Quick start (step by step)

### 1. Install QGIS
- Download **QGIS LTR** (3.34 or newer) from **qgis.org › Download** and install it with the default options.

### 2. Download the GKI Generator
- On the GitHub page of the repository, click the green **Code** button › **Download ZIP**.
- Unzip it, for example to `C:\GKI-Generator`. This is your **GKI Generator folder**: it contains `configs\`, `referencia\`, `common\` and `qgis\`.

### 3. Point the configurations to your data
- Open `configs\icg_2026.json` (and the other `.json` files you will use) in Notepad.
- Replace `C:/YOUR_PATH/ICG BR` with the folder that holds your data. Use forward slashes `/`.
- The data (maps, surveys, points) are **not** in the repository. They must exist in the paths listed in the file.

### 4. Add the two tools to QGIS
1. Open QGIS. Menu **Processing › Toolbox** (or **Ctrl+Alt+T**).
2. At the top of the Processing Toolbox panel, click the **Python icon** (the snake) › **Add Script to Toolbox…**
3. Choose `qgis\gki_calculate_processing.py`. Repeat for `qgis\gki_update_zip_processing.py`.
4. A new group **Scripts › GKI Generator** appears with:
   - **1. Calculate GKI for one year**
   - **2. Update GKI from a ZIP of yearly data**

### 5. Calculate one year
1. Double-click **1. Calculate GKI for one year**.
2. **GKI Generator folder**: the folder from step 2 (e.g. `C:\GKI-Generator`).
3. **Year configuration (JSON)**: e.g. `C:\GKI-Generator\configs\icg_2026.json`.
4. Leave **Recalculate only these indices** empty to calculate everything.
5. **Output folder**: leave empty to use `saida` from the configuration, or choose a test folder.
6. Click **Run**. The log shows each step. At the end the rasters open in the project, already styled:
   - **GKI**: "Multipart" colour ramp, percent clip 0.5 %/0.5 % of the dataset, gamma 1, legend 1–10.
   - **Components**: sequential red ramp, min–max 1–10.

   The styles are `.qml` files saved next to each raster, so QGIS reuses them every time you open the raster.

### 6. Update from a ZIP (new years)
1. Build the ZIP as described in [docs/USER_GUIDE.md](../docs/USER_GUIDE.md#automatic-update-from-a-zip-recommended)
   (one sub-folder per year, one sub-folder per domain).
2. Double-click **2. Update GKI from a ZIP of yearly data**, choose the GKI Generator folder and the ZIP, and click **Run**.
3. 2024 and 2025 are **fixed**: they are checked (MD5) and never recalculated. Their folders are set in `configs\anos_fixos.json`.

---

## Other ways to run

**QGIS Python console** (menu Plugins › Python Console):
```python
import sys; sys.path.insert(0, r"C:\GKI-Generator\qgis")
import gki_core_qgis
gki_core_qgis.run(r"C:\GKI-Generator\configs\icg_2026.json")
```

**OSGeo4W Shell** (Start menu › QGIS › OSGeo4W Shell):
```
cd /d C:\GKI-Generator\qgis
python run_gki_qgis.py ..\configs\icg_2026.json
python run_gki_qgis.py ..\configs\icg_2026.json --indices IGQ IGF --out D:\test
python update_from_zip_qgis.py D:\GKI_DATA.zip --out D:\GKI_update
```

The comparison workbook of the ZIP update uses `pandas` and `xlsxwriter`. If QGIS reports that one is missing,
run once in the OSGeo4W Shell: `python -m pip install xlsxwriter pandas`.

---

## How the QGIS engine reproduces ArcGIS

| ArcGIS Pro (Spatial Analyst) | QGIS version (GDAL/OGR + NumPy) |
|---|---|
| Snap raster, extent, mask, 500 m cells | Same grid read from `referencia/snap_raster.tif` |
| Feature To Raster (cell centre) | `gdal.RasterizeLayer` (cell centre; lines burn the cells they cross) |
| Point Density, circle, km² | Points binned to 500 m cells, summed over the exact circle of cells, divided by the circle area (π r²) |
| Buffer 5 km (2D seismic) | OGR `Buffer` in the grid projection |
| Rescale by Function (linear) | `1 + 9·(x − min)/(max − min)`, below min = 1, above max = 10 |
| Weighted Sum, Cell Statistics (max), Con | NumPy arrays |
| Reclassify (10 classes) | `numpy.digitize` with the 2024 class limits |

### Check against the official ArcGIS 2026 rasters
The QGIS engine was run with `configs/icg_2026.json` and compared pixel by pixel (34,457,668 pixels) with the
ArcGIS Pro results of 2026:

| Raster | Identical pixels | Mean (ArcGIS) | Mean (QGIS) |
|---|---|---|---|
| GEI (IGE) 1–10 | 100 % | 3.970 | 3.970 |
| MRI (IRM) 1–10 | 100 % | 4.550 | 4.550 |
| Airborne geophysics (raw) | 99.99 % | 3.870 | 3.870 |
| Seismic / hyperspectral / MT (raw) | 99.99 % | 0.782 | 0.781 |
| GPI (IGF) 1–10 | 88.1 % | 2.756 | 2.757 |
| GCI (IGQ) 1–10 | 85.7 % | 1.996 | 1.997 |
| **GKI 1–10** | 76.3 % (mean difference 0.0005) | 4.173 | 4.174 |
| **GKI classes 1–10** | **99.95 %** | 4.025 | 4.025 |

GII (IIG) has had no new data since 2024 and is reused from the fixed 2024 raster in both versions.

Point density is the only step that is not bit-identical: ArcGIS measures the distance from each point to each
cell centre, while the QGIS engine places each point at the centre of its 500 m cell first. The difference only
appears at the edge of the 50 km circle and is very small, as the table shows.

Memory: one year needs about 4 GB of free RAM (the grid has 75 million cells).
