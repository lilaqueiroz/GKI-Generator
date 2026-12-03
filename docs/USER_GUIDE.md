# GKI Generator – User guide

Tool that **generates and updates automatically** the Geoscientific Knowledge Index of Brazil
(GKI, Portuguese *ICG*) and its five component indices, following Queiroz et al. (2026), *Journal of the Geological Survey of Brazil* 9(SI3),
https://doi.org/10.29396/jgsb.2026.v9.SI3.11.

```
GKI = 2·GEI + 0.5·GII + GPI + GCI + MRI
```

| Code in files | English | Index |
|---|---|---|
| IGE | GEI | Geology |
| IIG | GII | Geological integration |
| IGF | GPI | Geophysics |
| IGQ | GCI | Geochemistry |
| IRM | MRI | Mineral resources |
| ICG | GKI | Geoscientific Knowledge Index |

File names, configuration keys and raster names keep the Portuguese codes (IGE, IIG, IGF, IGQ, IRM, ICG),
so the ArcGIS and QGIS versions read and write exactly the same files.

## Principles (baseline year is always 2024)
1. **Fixed 2024 thresholds** in every normalisation (linear rescale to 1–10).
   Values above the historical ceiling get **10** (saturation); the scale never goes above 10.
2. **No regression**: in each update, no pixel of any index (or of the GKI) falls below the previous year.
   A region with GKI 10 in 2024 stays 10.
3. **Cumulative**: each year uses all data up to that year (2024 base + new 2025 data + new 2026 data …).
4. **2024 and 2025 are fixed years.** They are never recalculated by the updater: their rasters are checked
   by MD5 and set read-only.
5. New points (geochemistry, gravity) are cleaned: duplicates and points already present in earlier databases are removed.

## Two versions, same results
| | ArcGIS Pro version | QGIS version |
|---|---|---|
| Folder | `arcgis/` | `qgis/` |
| Needs | ArcGIS Pro 3.x + Spatial Analyst | QGIS 3.28 or newer (free) |
| Engine | `arcgis/icg_core.py` (arcpy) | `qgis/gki_core_qgis.py` (GDAL/OGR + NumPy) |
| One year | `arcgis/run_icg.py`, app, `arcgis/ICG_Calculator.pyt` | `qgis/run_gki_qgis.py`, Processing tool 1 |
| ZIP update | `common/atualizar_zip.py`, app | `qgis/update_from_zip_qgis.py`, Processing tool 2 |
| Styles | ArcGIS symbology | `.qml` written next to each raster |

Both use the same `configs/*.json`, the same reference grid (`referencia/snap_raster.tif`), the shared code in `common/` and the same output names.
Step by step: [arcgis/README.md](../arcgis/README.md) and [qgis/README.md](../qgis/README.md).

## Automatic update from a ZIP (recommended)
Build a ZIP with **one sub-folder per year** and, inside each year, **one sub-folder per domain**:

```
GKI_DATA.zip
└── GKI_DATA/
    ├── 2026/
    │   ├── IGE/            geological maps (polygons; field ESCALA, or the scale in the name: 25K, 50K, 100K, 250K …)
    │   ├── IIG/            integration products (state maps with ESCALA, geological-geophysical sheets, ARIM)
    │   ├── IRM/            mineral resource assessments (polygons with field ICG, 1–9)
    │   ├── IGQ/            geochemical sampling points
    │   └── IGF/
    │       ├── AERO/       airborne surveys (polygons with field ESP_LV_M = line spacing in m)
    │       ├── GRAV/       gravity stations (points)
    │       ├── MT/         magnetotelluric stations (points)
    │       ├── SISMICA_2D/ 2D seismic lines
    │       ├── SISMICA_3D/ 3D seismic areas
    │       └── HIPER/      hyperspectral imaging areas
    └── 2027/ …
```

Then run one of:
- ArcGIS app › **⇪ Atualizar a partir de ZIP…** (Update from ZIP), or ArcGIS Pro tool *0*;
- QGIS › Processing Toolbox › **GKI Generator › 2. Update GKI from a ZIP of yearly data**;
- command line: `python common/atualizar_zip.py GKI_DATA.zip --saida FOLDER` (ArcGIS Python) or
  `python qgis/update_from_zip_qgis.py GKI_DATA.zip --out FOLDER` (QGIS).

The tool:
1. **Checks and protects 2024 and 2025** (MD5 in `configs/fixos_manifesto.json`, files set read-only).
   Folders `2024/` or `2025/` inside the ZIP are **ignored**.
2. Calculates **every year in sequence from the fixed 2025**, accumulating the data.
3. **Domain without data in a year = same as the previous year.** A year without a folder = GKI equal to the previous year.
4. Writes to the output folder: `ICG_YYYY/` (rasters), `Comparacao_ICG_2024_a_YYYY.xlsx` (comparison workbook),
   `Relatorio_ICG_YYYY.md` (text with insights), `figuras/` (maps), `Painel_ICG.html` (self-contained panel) and
   `Resumo_atualizacao.md` (what was read in each year and domain).

Reading rules: shapefiles, GeoPackages (QGIS version) and File Geodatabase feature classes; folder names are matched
ignoring case and accents (e.g. `GEOQUIMICA_2027`, `REC_MIN`, `Gravimetria` are recognised); files or folders starting
with `_` or containing "duplicata", "obsoleto", "antigo", "backup" or "ignorar" are skipped.

## ArcGIS Pro version
### App
Run `pythonw arcgis/ICG_Calculator_App.py` in the ArcGIS **Python Command Prompt**:
1. Choose the year configuration (`configs/icg_2026.json`) and click **▶ Gerar / atualizar ICG** (generate/update).
2. For a **new year** (e.g. 2027) click **Novo ano a partir desta config…** (new year from this config): it creates
   `configs/icg_2027.json` with the 2026 sources and the 2024 thresholds; add the new 2027 files to each index list.
3. **Validar** (validate) compares, pixel by pixel, with a folder of reference rasters.
4. **Relatório…** (report) writes the comparison workbook, the text with insights and the maps.

### Inside ArcGIS Pro
Catalog › Toolboxes › Add Toolbox › `arcgis/ICG_Calculator.pyt` (tools 0 update from ZIP, 1 generate, 2 validate, 3 report).

### Command line
```
ArcGIS Python Command Prompt, in the repository folder:
python arcgis\run_icg.py configs\icg_2026.json
python common\validar.py <generated_folder> <reference_folder> 24
python common\relatorio.py configs\relatorio_2026.json
```

## Configurations included
| File | Use |
|---|---|
| `icg_2024_baseline.json` | Reproduces the 2024 GKI exactly from `2024/Dados`. Defines the fixed thresholds. |
| `icg_2025.json` | 2025 (fixed year): cumulative data, fixed 2024 thresholds, no regression relative to 2024. |
| `icg_2026.json` | **Example** of a new year: 2024 + 2025 sources plus new files with generic names under `${BASE}/2026/`. Replace them with your own files. |
| `relatorio_2026.json` | Workbook, text and maps comparing 2024, 2025 and 2026. |
| `anos_fixos.json` | Fixed years (2024, 2025), their folders, and the zones used in the report (states, mineral provinces). |

Before the first run, replace `C:/YOUR_PATH/ICG BR` with the folder that holds your data (`base_dados` in each file).

### Configuration keys (Portuguese, shared by both versions)
| Key | Meaning |
|---|---|
| `ano`, `sufixo` | year and output suffix (`26` → `icg_26_resc.tif`) |
| `base_dados` | data root, used as `${BASE}` in paths; `${CALC}` = repository root folder |
| `saida` | output folder |
| `anterior` + `nao_regressao` | previous-year rasters for the no-regression rule |
| `reaproveitar` | index without new data, reused from the given raster |
| `IGE.fontes` | geological-map polygons; `campo` + `mapa` (scale → class) or a fixed `classe`; optional `where` |
| `IGE.classes` | weight per scale class (1:2.5M = 1 … 1:25k–50k = 5); `todo_territorio` = covers all of Brazil |
| `IIG.fontes` | `pesos` (weights) per field value, or a presence `peso`; `grupo` = same product type (combined by maximum) |
| `IRM.fontes` | mineral-resource polygons with the weight in field `ICG`; several databases combined by **maximum** |
| `IGQ.pontos`, `IGF.grav.pontos` | point databases; `pontos_novos` = new files, de-duplicated; `raio` + `unidade_raio` = radius (CELL or MAP units) |
| `IGF.aero.fontes` | airborne surveys (field `ESP_LV_M`; weights 5/4/3/2/1 by line spacing ≤400/≤500/≤1500/≤3000/>3000 m) |
| `IGF.sismica_hiper_mt` | 2D seismic (5 km buffer), 3D, hyperspectral, MT (point density within 50 km > 0 → 5) |
| `reescala` | rescale thresholds `[min, max]` → 1–10 (always the 2024 values) |
| `pesos` | weights of the weighted sums (GPI and GKI) |

## Outputs (per year, suffix YY)
`ige_YY.tif` (raw), `ige_YY_resc.tif` (1–10), … , `icg_YY.tif` (weighted sum), `icg_YY_resc.tif` (GKI 1–10),
`icg_YY_rec.tif` (10 classes), `log_icg_YY.txt`, `execucao_icg_YY.json` (run record), and the GPI intermediates
(`igf_aero_YY.tif`, `igf_sis_hip_mt_YY.tif`). The QGIS version also writes `*_resc.qml` styles.

## Figures and reports (`arcgis/figures/`, ArcGIS Python)
- `gki_figure_2026.py` – book figure in English (GKI + 5 components, A4, 600 dpi).
- `exportar_figuras_2026.py` – one map per index, Portuguese legends, 400 dpi.
- `relatorio_evolucao_2026.py` – PDF report of the evolution since the 2024 baseline.

Symbology: components with min–max stretch 1–10 and a sequential red ramp; GKI with the "Multipart" ramp,
percent clip 0.5 %/0.5 % of the dataset, gamma 1, labels 1 and 10.
