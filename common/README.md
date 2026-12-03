# Shared code (used by the ArcGIS and QGIS versions)

| File | What it does |
|---|---|
| `atualizar_zip.py` | Rules of the automatic update from a ZIP: finds the year folders, classifies the data by domain, chains the years from the fixed 2025, protects 2024/2025 (MD5). The ArcGIS version runs it directly; the QGIS version (`qgis/update_from_zip_qgis.py`) plugs in its own readers and engine. |
| `relatorio.py` | Comparison between years: Excel workbook, Markdown text, PNG maps and the data of the panel (outputs in Portuguese). |
| `gerar_painel.py` | Builds the self-contained HTML panel (`Painel_ICG.html`); the HTML template is inside the file. |
| `validar.py` | Pixel-by-pixel comparison of two folders of rasters (GDAL). |

Requirements: Python with GDAL, NumPy, pandas, matplotlib and xlsxwriter (all included in ArcGIS Pro; in QGIS
install xlsxwriter once with `python -m pip install xlsxwriter` in the OSGeo4W Shell if needed).
