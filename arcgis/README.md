# GKI Generator for ArcGIS Pro

Needs **ArcGIS Pro 3.x with the Spatial Analyst extension**. Everything runs with the Python that comes
with ArcGIS Pro (`arcgispro-py3`), which already has arcpy, GDAL, pandas and matplotlib.

| File | What it does |
|---|---|
| `icg_core.py` | Calculation engine (arcpy + Spatial Analyst). |
| `run_icg.py` | Calculates one year from the command line. |
| `ICG_Calculator_App.py` | Desktop app (window with buttons; interface in Portuguese). |
| `ICG_Calculator.pyt` | ArcGIS Pro toolbox (tools 0 update from ZIP, 1 generate, 2 validate, 3 report). |
| `figures/` | 2026 book figure (English), one map per index (Portuguese) and the PDF report. |

The shared files are in `../common/` (ZIP update, report, validation, HTML panel) and the year settings in `../configs/`.

## Step by step

### 1. Point the configurations to your data
Open each file in `configs\` in Notepad and replace `C:/YOUR_PATH/ICG BR` with your data folder (use `/`).

### 2. Open the app
Open **Start › ArcGIS › Python Command Prompt** and run:
```
cd /d C:\GKI-Generator\arcgis
pythonw ICG_Calculator_App.py
```
In the app:
1. Choose the year configuration (`configs/icg_2026.json`) and click **▶ Gerar / atualizar ICG** (generate / update).
2. For a new year, click **Novo ano a partir desta config…** (new year from this config).
3. **Validar** (validate) compares pixel by pixel with reference rasters; **Relatório…** writes the workbook, text and maps.
4. **⇪ Atualizar a partir de ZIP…** (update from ZIP) runs the automatic yearly update.

### 3. Or use the ArcGIS Pro toolbox
ArcGIS Pro › **Catalog › Toolboxes › Add Toolbox** › `arcgis\ICG_Calculator.pyt`.

### 4. Or use the command line (ArcGIS Python Command Prompt)
```
cd /d C:\GKI-Generator\arcgis
python run_icg.py ..\configs\icg_2026.json
python ..\common\atualizar_zip.py D:\GKI_DATA.zip --saida D:\GKI_update
python ..\common\validar.py <generated_folder> <reference_folder> 26
python ..\common\relatorio.py ..\configs\relatorio_2026.json
```

### Figures (`figures/`)
Set the data path at the top of each script, then run it with the ArcGIS Python:
- `gki_figure_2026.py` – GKI + 5 components, A4, 600 dpi (English).
- `exportar_figuras_2026.py` – one PNG per index, 400 dpi (Portuguese legends).
- `relatorio_evolucao_2026.py` – PDF report (uses Microsoft Edge to print; SGB logos are optional files in `figures/identidade/`).
