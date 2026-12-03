# -*- coding: utf-8 -*-
"""Command line of the GKI Generator (ArcGIS Pro).

Examples:
  python run_icg.py configs\\icg_2024_baseline.json
  python run_icg.py configs\\icg_2026.json
  python run_icg.py configs\\icg_2026.json --indices IGQ IRM     (so alguns indices)
  python run_icg.py configs\\icg_2026.json --manter-trabalho      (mantem intermediarios)
"""
import argparse
import icg_core

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Gera/atualiza o ICG (ano base 2024).")
    ap.add_argument("config")
    ap.add_argument("--indices", nargs="*", choices=icg_core.INDICES)
    ap.add_argument("--manter-trabalho", action="store_true")
    a = ap.parse_args()
    icg_core.executar(a.config, a.indices, limpar=not a.manter_trabalho)
