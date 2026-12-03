# -*- coding: utf-8 -*-
"""
Runs the GKI calculation for one year without ArcGIS.

OSGeo4W Shell (installed with QGIS):
    cd "C:\\path\\to\\GKI-Generator\\qgis"
    python run_gki_qgis.py ..\\configs\\icg_2026.json
    python run_gki_qgis.py ..\\configs\\icg_2026.json --indices IGQ IGF --out D:\\test

QGIS Python console:
    import sys; sys.path.insert(0, r"C:\\path\\to\\GKI-Generator\\qgis")
    import gki_core_qgis; gki_core_qgis.run(r"C:\\path\\to\\GKI-Generator\\configs\\icg_2026.json")
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gki_core_qgis  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Calculates the GKI (ICG) for one year with GDAL/OGR/NumPy.")
    ap.add_argument("config", help="year configuration, e.g. ../configs/icg_2026.json")
    ap.add_argument("--indices", nargs="*", choices=gki_core_qgis.INDICES,
                    help="recalculate only these indices (the others are read from the output folder)")
    ap.add_argument("--out", help="output folder (default: 'saida' in the configuration)")
    a = ap.parse_args()
    cfg = gki_core_qgis.load_config(a.config)
    if a.out:
        cfg["saida"] = a.out
    os.makedirs(cfg["saida"], exist_ok=True)
    log = gki_core_qgis.Log(os.path.join(cfg["saida"], f"log_icg_{cfg.get('sufixo', str(cfg['ano'])[-2:])}.txt"))
    res = gki_core_qgis.GKICalculator(cfg, log).calculate(a.indices)
    print("\n".join(f"{k}: {v}" for k, v in res.items()))


if __name__ == "__main__":
    main()
