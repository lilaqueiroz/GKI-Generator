# -*- coding: utf-8 -*-
"""
GKI Generator for QGIS - automatic update from a ZIP (or folder) of yearly data
==============================================================================
Same rules as the shared updater (../common/atualizar_zip.py), with arcpy replaced by GDAL/OGR:

  * Input: a .zip (or folder) with one sub-folder per year (2026/, 2027/ ...). Inside each year,
    one sub-folder per domain (names are flexible; case and accents are ignored):
        IGE/  geological maps (polygons, field ESCALA such as 100000 or "1:100.000",
              or the scale in the folder/file name: 25K, 50K, 100K, 250K, 500K, 1M)
        IIG/  integration products (state maps with field ESCALA, geological-geophysical sheets, ARIM)
        IRM/  mineral resource assessments (polygons with field ICG, 1-9)
        IGQ/  geochemical sampling points
        IGF/AERO/ airborne surveys (polygons with field ESP_LV_M = flight-line spacing in m)
        IGF/GRAV/ gravity stations   IGF/MT/ magnetotelluric stations
        IGF/SISMICA_2D/, IGF/SISMICA_3D/, IGF/HIPER/  2D lines, 3D areas, hyperspectral
  * 2024 (baseline) and 2025 are FIXED: year folders <= 2025 are ignored, the fixed rasters
    are checked by MD5 and set read-only, nothing is written to the fixed folders.
  * Years are chained from 2025; a domain without data in a year = same as the previous year.
  * Rescale thresholds from the 2024 baseline; values above the ceiling = 10; no regression.

Usage (OSGeo4W Shell or any Python with GDAL):
    python update_from_zip_qgis.py DATA.zip [--out FOLDER] [--until 2028] [--report-only]
"""
import argparse
import os
import re
import sys

from osgeo import gdal, ogr

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for p in (HERE, os.path.join(ROOT, "common")):
    if p not in sys.path:
        sys.path.insert(0, p)

import gki_core_qgis                      # noqa: E402
import atualizar_zip as az                # noqa: E402  (shared rules: year folders, domains, scales)

ogr.UseExceptions()
gdal.UseExceptions()

GEOM_NAMES = {ogr.wkbPoint: "Point", ogr.wkbMultiPoint: "Multipoint", ogr.wkbLineString: "Polyline",
              ogr.wkbMultiLineString: "Polyline", ogr.wkbPolygon: "Polygon", ogr.wkbMultiPolygon: "Polygon",
              ogr.wkbCurvePolygon: "Polygon", ogr.wkbMultiSurface: "Polygon", ogr.wkbCompoundCurve: "Polyline",
              ogr.wkbMultiCurve: "Polyline"}


class _Field:
    """Minimal field description (name/type), like arcpy.Field."""
    def __init__(self, name, ogr_type):
        self.name = name
        self.type = "String" if ogr_type == ogr.OFTString else "Double"


def _layers_in(folder):
    """Yields (path, layer_name or None) of every shapefile, GeoPackage and File Geodatabase layer."""
    for dirpath, dirnames, files in os.walk(folder):
        gdbs = [d for d in dirnames if d.lower().endswith(".gdb")]
        dirnames[:] = [d for d in dirnames if not d.startswith("_") and not d.lower().endswith(".gdb")]
        for g in gdbs:
            p = os.path.join(dirpath, g)
            ds = ogr.Open(p)
            if ds:
                for i in range(ds.GetLayerCount()):
                    yield os.path.join(p, ds.GetLayer(i).GetName()), ds.GetLayer(i).GetName()
        for f in files:
            if f.lower().endswith((".shp", ".gpkg")):
                yield os.path.join(dirpath, f), None


def inventory(year_folder, log=az._print):
    """Lists the features (shp, gpkg, gdb) of a year folder and classifies them by domain."""
    items = []
    for p, _ in _layers_in(year_folder):
        rel = os.path.relpath(p, year_folder)
        parts = [x for x in re.split(r"[\\/]", rel) if x]
        if any(x.startswith("_") for x in parts) or any(e in az.norm(rel) for e in az.EXT_IGNORAR):
            log(f"   ignored (name says duplicate/obsolete): {rel}")
            continue
        try:
            ds, lyr = gki_core_qgis.open_layer(p)
            geom = GEOM_NAMES.get(ogr.GT_Flatten(lyr.GetGeomType()), "Unknown")
            d = lyr.GetLayerDefn()
            fields = {d.GetFieldDefn(i).GetName().upper(): _Field(d.GetFieldDefn(i).GetName(), d.GetFieldDefn(i).GetType())
                      for i in range(d.GetFieldCount())}
            n = lyr.GetFeatureCount()
            if geom == "Unknown" and n:
                g = lyr.GetNextFeature().GetGeometryRef()
                geom = GEOM_NAMES.get(ogr.GT_Flatten(g.GetGeometryType()), "Unknown") if g else "Unknown"
            del ds
        except Exception as e:
            log(f"   ignored (could not be read): {rel} ({e})")
            continue
        if n == 0:
            log(f"   ignored (empty): {rel}")
            continue
        dom = az.dominio(parts)
        sub = az.sub_igf(parts) if dom == "IGF" else None
        if dom is None and "ESP_LV_M" in fields:
            dom, sub = "IGF", "aero"
        items.append({"path": p.replace("\\", "/"), "rel": rel, "partes": parts, "geom": geom,
                      "campos": fields, "n": n, "dom": dom, "sub": sub})
    return items


def gei_sources(it, log):
    """Splits a geological-map layer into scale classes (attribute filters in OGR SQL)."""
    p, fields = it["path"], it["campos"]
    fld = next((fields[c] for c in ("ESCALA", "ESCALA_N", "ESCALA_NUM", "SCALE") if c in fields), None)
    out = []
    if fld is not None:
        ds, lyr = gki_core_qgis.open_layer(p)
        vals = {f.GetField(fld.name) for f in lyr}
        del ds
        per_class, unknown = {}, []
        for v in vals:
            d = az.denom_de_valor(v)
            if d is None:
                unknown.append(v)
                continue
            per_class.setdefault(az.classe_de_escala(d), []).append(v)
        if unknown:
            log(f"   GEI warning {it['rel']}: values of {fld.name} without a known scale (ignored): {unknown[:10]}")
        for c, vs in sorted(per_class.items()):
            if c == "2_5M":
                continue                       # 1:2.5M already covers the whole territory
            if fld.type == "String":
                lst = ", ".join("'" + str(v).replace("'", "''") + "'" for v in vs)
            else:
                lst = ", ".join(f"{float(v):g}" for v in vs)
            out.append({"path": p, "classe": c, "where": f'"{fld.name}" IN ({lst})'})
        return out
    d = az.denom_de_nome(it["partes"])
    if d is None:
        log(f"   GEI warning {it['rel']}: no ESCALA field and no scale in the name (e.g. 100K) - ignored")
        return []
    c = az.classe_de_escala(d)
    return [] if c == "2_5M" else [{"path": p, "classe": c}]


def zones_raster(fc, field, ref, out):
    """OGR version of relatorio.rasterizar_zonas: raster of feature ids + {id: name}."""
    import numpy as np
    grid = gki_core_qgis.Grid(ref)
    ds, lyr = gki_core_qgis.open_layer(fc)
    ct = grid.transform_to_grid(lyr.GetSpatialRef())
    names, items = {}, []
    for k, f in enumerate(lyr, start=1):
        g = gki_core_qgis._linear(f.GetGeometryRef())
        if g is None:
            continue
        g = g.Clone()
        if ct is not None:
            g.Transform(ct)
        items.append((g, k))
        names[k] = str(f.GetField(field)).strip()
    calc = gki_core_qgis.GKICalculator.__new__(gki_core_qgis.GKICalculator)
    calc.grid = grid
    a, _ = calc._burn(items, gdal.GDT_Int32, 0, attribute=True)
    z = a.astype("float64")
    z[z == 0] = np.nan
    return z, names


def _patch():
    """Plugs the GDAL/OGR functions into the shared updater and report modules."""
    az.inventario = inventory
    az.fontes_ige = gei_sources
    sys.modules["icg_core"] = gki_core_qgis            # engine used by atualizar_zip.atualizar
    import relatorio
    relatorio.rasterizar_zonas = zones_raster


def update(zip_path, out=None, until=None, report_only=False, callback=None):
    _patch()
    if out is None:
        out = os.path.join(os.path.dirname(os.path.abspath(zip_path)), "GKI_update")
    return az.atualizar(zip_path, out, until, report_only, callback)


def main():
    ap = argparse.ArgumentParser(description="Updates the GKI from a ZIP with one sub-folder per year (QGIS/GDAL).")
    ap.add_argument("zip", help=".zip file (or folder) with sub-folders 2026/, 2027/ ...")
    ap.add_argument("--out", help="results folder (default: GKI_update next to the ZIP)")
    ap.add_argument("--until", type=int, help="last year to generate (years without a folder = same as previous)")
    ap.add_argument("--report-only", action="store_true", help="reuse years already calculated in the output folder")
    a = ap.parse_args()
    update(a.zip, a.out, a.until, a.report_only)


if __name__ == "__main__":
    main()
