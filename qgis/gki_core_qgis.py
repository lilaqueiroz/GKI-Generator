# -*- coding: utf-8 -*-
"""
GKI Generator for QGIS - calculation engine (no ArcGIS / arcpy required)
=======================================================================
Geoscientific Knowledge Index of Brazil (GKI, Portuguese "ICG")
Geological Survey of Brazil (SGB)

Pure GDAL/OGR + NumPy port of the ArcGIS engine (../icg_core.py). Everything it needs
ships with QGIS (Windows installer or OSGeo4W), so it runs:
  * from the QGIS Processing Toolbox (gki_processing_qgis.py),
  * from the QGIS Python console, or
  * from the OSGeo4W Shell:  python-qgis run_gki_qgis.py ../configs/icg_2026.json

Method (Queiroz et al. 2026, JGSB 9(SI3), https://doi.org/10.29396/jgsb.2026.v9.SI3.11):

    GKI = 2*GEI + 0.5*GII + GPI + GCI + MRI

    GEI = geology (IGE)            GII = geological integration (IIG)
    GPI = geophysics (IGF)         GCI = geochemistry (IGQ)
    MRI = mineral resources (IRM)

Every index is linearly rescaled to 1-10 with the FIXED 2024 BASELINE thresholds
(values above the historical ceiling get 10). With "nao_regressao" (no regression) no
pixel can fall below the previous year's value: the index is cumulative.

It reads the SAME JSON configuration files as the ArcGIS version (configs/*.json) and
writes the SAME output names (ige_26_resc.tif, icg_26_resc.tif, icg_26_rec.tif ...), so
the report, panel and figure scripts work with either engine.

Config keys (kept in Portuguese for compatibility with the ArcGIS version):
    ano=year, sufixo=suffix, base_dados=data root, saida=output folder,
    anterior=previous-year rasters, nao_regressao=no regression, reaproveitar=reuse raster,
    fontes=sources, classes=scale classes, mapa=value->class map, campo=field,
    pesos=weights, peso=weight, reescala=rescale [min, max], pontos=points,
    pontos_novos=new points, raio=radius, unidade_raio=radius unit (CELL or MAP),
    todo_territorio=whole territory, grupo=group, where=attribute filter.
"""
import datetime
import json
import math
import os
import time

import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions()
ogr.UseExceptions()
osr.UseExceptions()

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                     # repository root (configs/, referencia/)
DEFAULT_SNAP = os.path.join(ROOT, "referencia", "snap_raster.tif")
CELL = 500.0                                     # cell size (m)
NODATA = -3.4028234663852886e38                  # same NoData as the ArcGIS outputs
CLASS_NODATA = 255
INDICES = ["IGE", "IIG", "IGF", "IGQ", "IRM"]
# GKI classes 1-10 (equal interval, identical to 2024/2025): upper bound of classes 1..9
CLASS_BREAKS = [1.9, 2.8, 3.7, 4.6, 5.5, 6.400001, 7.300001, 8.200001, 9.100001]
TRADITIONAL = osr.OAMS_TRADITIONAL_GIS_ORDER

# GKI colour ramp ("Multipart", sampled from ArcGIS Pro) and the red ramp of the components
GKI_RAMP = ["#8e1f6a", "#954b86", "#9866a0", "#9a82bd", "#999cd8", "#92b7f5", "#90c6fa", "#8dd1f7",
            "#89dcf2", "#85e7ee", "#80f2eb", "#7afbe3", "#72facb", "#69f6ad", "#5ef391", "#47ef6f",
            "#34ec4e", "#2dea23", "#60ed36", "#8af34f", "#a8f660", "#c9fa71", "#e2fc7f", "#fdf66d",
            "#f9d658", "#f5ae43", "#f1832f", "#ec531c", "#e71d0a"]
RED_RAMP = ["#fff5f0", "#fee0d2", "#fcbba1", "#fc9272", "#fb6a4a", "#ef3b2c", "#cb181d", "#a50f15", "#67000d"]


def aero_weight(spacing):
    """Airborne geophysics weight by flight-line spacing (m) - Table 2 of the article."""
    s = float(spacing)
    if s <= 400:
        return 5
    if s <= 500:
        return 4
    if s <= 1500:
        return 3
    if s <= 3000:
        return 2
    return 1


class Log:
    def __init__(self, path=None, callback=None):
        self.path = path
        self.cb = callback
        self.t0 = time.time()

    def __call__(self, msg):
        line = f"[{datetime.datetime.now():%H:%M:%S} +{time.time() - self.t0:6.0f}s] {msg}"
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        if self.cb:
            try:
                self.cb(line)
            except Exception:
                pass
        else:
            print(line, flush=True)


# ----------------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------------
def load_config(path):
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    base = cfg.get("base_dados") or os.path.dirname(os.path.abspath(path))
    cfg_dir = os.path.dirname(os.path.abspath(path))

    def resolve(o):
        if isinstance(o, dict):
            return {k: resolve(v) for k, v in o.items()}
        if isinstance(o, list):
            return [resolve(v) for v in o]
        if isinstance(o, str):
            return o.replace("${BASE}", base).replace("${CALC}", ROOT).replace("${CFG}", cfg_dir)
        return o
    cfg = resolve(cfg)
    cfg["_arquivo"] = os.path.abspath(path)
    return cfg


def rescale_params(r):
    """r = [min, max] or [min, max, lower_threshold, upper_threshold]."""
    if len(r) == 2:
        return r[0], r[1], r[0], r[1]
    return tuple(r)


def value_key(v):
    """Normalises an attribute value to the text keys used in the config maps."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def open_layer(path, where=None):
    """Opens a shapefile, GeoPackage or File Geodatabase layer ('.../data.gdb/layer')."""
    p = path.replace("\\", "/")
    i = p.lower().find(".gdb/")
    if i >= 0:
        ds = ogr.Open(p[:i + 4])
        lyr = ds.GetLayerByName(p[i + 5:]) if ds else None
    else:
        ds = ogr.Open(p)
        lyr = ds.GetLayer(0) if ds else None
    if lyr is None:
        raise FileNotFoundError(path)
    if where:
        lyr.SetAttributeFilter(where)
    return ds, lyr


def _vector_ds():
    if int(gdal.VersionInfo()) >= 3110000:          # GDAL 3.11+: MEM handles vectors
        return gdal.GetDriverByName("MEM").Create("", 0, 0, 0, gdal.GDT_Unknown)
    return ogr.GetDriverByName("Memory").CreateDataSource("mem")


def _parts(g):
    """Single parts of a (multi)geometry: buffering each line on its own is much faster."""
    if g.GetGeometryCount() == 0 or ogr.GT_Flatten(g.GetGeometryType()) in (ogr.wkbPolygon,):
        yield g
    else:
        for i in range(g.GetGeometryCount()):
            yield from _parts(g.GetGeometryRef(i))


def transform_xy(ct, xy):
    """Transforms (x, y) pairs; points that cannot be transformed (invalid coordinates) are dropped."""
    if ct is None or not xy:
        return list(xy)
    try:
        return [p[:2] for p in ct.TransformPoints(xy)]
    except RuntimeError:
        out = []
        for x, y in xy:
            try:
                out.append(ct.TransformPoint(x, y)[:2])
            except RuntimeError:
                pass
        return out


def _linear(g):
    if g is not None and g.HasCurveGeometry():
        return g.GetLinearGeometry()
    return g


# ----------------------------------------------------------------------------
# Raster grid (500 m, Polyconic CM -51 deg, from the snap raster)
# ----------------------------------------------------------------------------
class Grid:
    def __init__(self, snap):
        ds = gdal.Open(snap)
        self.gt = ds.GetGeoTransform()
        self.w, self.h = ds.RasterXSize, ds.RasterYSize
        self.wkt = ds.GetProjection()
        b = ds.GetRasterBand(1)
        a = b.ReadAsArray()
        nd = b.GetNoDataValue()
        self.mask = (a != nd) if nd is not None else np.ones(a.shape, bool)
        self.srs = osr.SpatialReference(wkt=self.wkt)
        self.srs.SetAxisMappingStrategy(TRADITIONAL)
        if abs(self.gt[1] - CELL) > 1e-6:
            raise ValueError(f"Snap raster cell size must be {CELL} m (found {self.gt[1]}).")

    def mem(self, dtype=gdal.GDT_Byte, fill=0):
        ds = gdal.GetDriverByName("MEM").Create("", self.w, self.h, 1, dtype)
        ds.SetGeoTransform(self.gt)
        ds.SetProjection(self.wkt)
        ds.GetRasterBand(1).Fill(fill)
        return ds

    def transform_to_grid(self, src_srs):
        if src_srs is None:
            src_srs = osr.SpatialReference()
            src_srs.ImportFromEPSG(4674)               # SIRGAS 2000 when the layer has no CRS
        src_srs = src_srs.Clone()
        src_srs.SetAxisMappingStrategy(TRADITIONAL)
        if src_srs.IsSame(self.srs):
            return None
        return osr.CoordinateTransformation(src_srs, self.srs)

    def read(self, path):
        """Reads a raster as float64 (NoData = NaN), warping it to the grid if needed."""
        ds = gdal.Open(path)
        if (ds.RasterXSize, ds.RasterYSize) != (self.w, self.h) or \
                any(abs(a - b) > 1e-3 for a, b in zip(ds.GetGeoTransform(), self.gt)):
            ds = gdal.Warp("", ds, format="MEM", dstSRS=self.wkt, xRes=CELL, yRes=CELL,
                           outputBounds=(self.gt[0], self.gt[3] - self.h * CELL, self.gt[0] + self.w * CELL, self.gt[3]),
                           resampleAlg="near")
        b = ds.GetRasterBand(1)
        a = b.ReadAsArray().astype("float64")
        nd = b.GetNoDataValue()
        if nd is not None:
            a[a == nd] = np.nan
        a[a < -1e37] = np.nan
        return a


# ----------------------------------------------------------------------------
# Calculator
# ----------------------------------------------------------------------------
class GKICalculator:
    def __init__(self, cfg, log=None):
        self.cfg = cfg
        self.year = str(cfg["ano"])
        self.suffix = cfg.get("sufixo", self.year[-2:])
        self.out = cfg["saida"]
        os.makedirs(self.out, exist_ok=True)
        self.log = log or Log(os.path.join(self.out, f"log_icg_{self.suffix}.txt"))
        self.report = {"ano": self.year, "config": cfg.get("_arquivo"), "motor": "QGIS (GDAL/OGR/NumPy)",
                       "nao_regressao": {}}
        self.grid = None

    # ---------------- environment ----------------
    def environment(self):
        snap = self.cfg.get("snap_raster", DEFAULT_SNAP)
        self.grid = Grid(snap)
        self.log(f"Environment: snap={snap} | cell {CELL:g} m | {self.grid.srs.GetName()} | "
                 f"{self.grid.w} x {self.grid.h} cells, {int(self.grid.mask.sum())} valid")

    # ---------------- vector -> raster primitives ----------------
    def _features(self, source):
        """Yields (geometry in grid CRS, feature) for a source {'path', 'where'}."""
        ds, lyr = open_layer(source["path"], source.get("where"))
        ct = self.grid.transform_to_grid(lyr.GetSpatialRef())
        for f in lyr:
            g = _linear(f.GetGeometryRef())
            if g is None or g.IsEmpty():
                continue
            g = g.Clone()
            if ct is not None:
                g.Transform(ct)
            yield g, f
        del ds

    def _burn(self, items, dtype=gdal.GDT_Byte, fill=0, attribute=None):
        """Rasterises (geometry, value) pairs into one array.
        Cell assignment = cell centre (same as ArcGIS Feature To Raster); lines burn the cells they cross."""
        vds = _vector_ds()
        lyr = vds.CreateLayer("burn", self.grid.srs, ogr.wkbUnknown)
        lyr.CreateField(ogr.FieldDefn("v", ogr.OFTReal))
        defn = lyr.GetLayerDefn()
        n = 0
        for g, v in items:
            f = ogr.Feature(defn)
            f.SetGeometry(g)
            f.SetField("v", float(v))
            lyr.CreateFeature(f)
            n += 1
        rds = self.grid.mem(dtype, fill)
        if n:
            if attribute:
                gdal.RasterizeLayer(rds, [1], lyr, options=["ATTRIBUTE=v"])
            else:
                gdal.RasterizeLayer(rds, [1], lyr, burn_values=[1])
        a = rds.GetRasterBand(1).ReadAsArray()
        return a, n

    def presence(self, source):
        """0/1 presence raster of a vector source.
        {'todo_territorio': true} = covers the whole territory (e.g. Geological Map of Brazil 1:2.5M)."""
        return self.presence_union([source])

    def presence_union(self, sources):
        if any(s.get("todo_territorio") for s in sources):
            return self.grid.mask.astype("uint8")
        items = ((g, 1) for s in sources for g, _ in self._features(s))
        a, _ = self._burn(items)
        return (a > 0).astype("uint8")

    def field_raster(self, source, field, mapping=None):
        """Raster of a numeric field (or of a weight taken from 'mapping'); NaN where there is no feature."""
        missing = set()

        def items():
            for g, f in self._features(source):
                raw = f.GetField(field)
                if mapping:
                    k = value_key(raw)
                    v = mapping.get(k)
                    if v is None:
                        missing.add(k)
                        continue
                else:
                    if raw is None:
                        continue
                    v = raw
                yield g, v
        # ArcGIS Feature To Raster keeps the FIRST feature where polygons overlap; GDAL keeps the last,
        # so the features are burned in reverse order (checked: identical to ArcGIS for the MRI).
        a, _ = self._burn(reversed(list(items())), gdal.GDT_Float64, np.nan, attribute=True)
        if missing:
            self.log(f"   warning: values of '{field}' without a weight (ignored): {sorted(missing)[:15]}")
        return a

    def _points_xy(self, source, to_srs):
        """Point coordinates of a source in 'to_srs' (multipoints/other geometries -> centroid)."""
        ds, lyr = open_layer(source["path"], source.get("where"))
        src = lyr.GetSpatialRef()
        if src is None:
            src = osr.SpatialReference()
            src.ImportFromEPSG(4674)
        src = src.Clone()
        src.SetAxisMappingStrategy(TRADITIONAL)
        ct = None if src.IsSame(to_srs) else osr.CoordinateTransformation(src, to_srs)
        xy, n_null = [], 0
        for f in lyr:
            g = f.GetGeometryRef()
            if g is None or g.IsEmpty():
                n_null += 1
                continue
            if ogr.GT_Flatten(g.GetGeometryType()) != ogr.wkbPoint:
                g = g.Centroid()
            x, y = g.GetX(), g.GetY()
            if not (math.isfinite(x) and math.isfinite(y)):
                n_null += 1
                continue
            xy.append((x, y))
        del ds
        n = len(xy)
        xy = transform_xy(ct, xy)
        return xy, n_null + n - len(xy)

    def new_points(self, spec):
        """Merges points of several new files, removing null geometries, internal duplicates and points
        coinciding (~1 m, rounded SIRGAS 2000 degrees) with earlier databases. Returns grid-CRS coordinates."""
        geo = osr.SpatialReference()
        geo.ImportFromEPSG(4674)
        geo.SetAxisMappingStrategy(TRADITIONAL)
        dec = spec.get("casas_decimais", 5)
        old = set()
        for p in spec.get("excluir_coincidentes_com", []):
            xy, _ = self._points_xy({"path": p}, geo)
            old.update((round(x, dec), round(y, dec)) for x, y in xy)
        seen, keep, n_tot, n_null, n_dup, n_old = set(), [], 0, 0, 0, 0
        for src in spec["fontes"]:
            xy, nn = self._points_xy(src, geo)
            n_tot += len(xy) + nn
            n_null += nn
            for x, y in xy:
                k = (round(x, dec), round(y, dec))
                if k in old:
                    n_old += 1
                    continue
                if k in seen:
                    n_dup += 1
                    continue
                seen.add(k)
                keep.append((x, y))
        self.log(f"   new points: {n_tot} read | {len(keep)} included | {n_dup} duplicates | "
                 f"{n_old} already in earlier databases | {n_null} without geometry")
        self.report.setdefault("pontos_novos", []).append(
            {"lidos": n_tot, "incluidos": len(keep), "duplicados": n_dup, "ja_existentes": n_old, "nulos": n_null,
             "fontes": [f["path"] for f in spec["fontes"]]})
        if keep:
            keep = transform_xy(osr.CoordinateTransformation(geo, self.grid.srs), keep)
        return keep

    def density(self, points, radius, unit="CELL", new=None):
        """Point density (points per km2) in a circular neighbourhood, like ArcGIS Point Density:
        points within the radius of each cell centre / circle area. Points are binned to 500 m cells."""
        xy = []
        for p in points:
            pts, _ = self._points_xy(p, self.grid.srs)
            xy.extend(pts)
        if new:
            xy.extend(self.new_points(new))
        radius_m = float(radius) * (CELL if str(unit).upper() == "CELL" else 1.0)
        self.log(f"   point density: {len(xy)} points, radius {radius_m / 1000:g} km")
        return disk_density(self.grid, np.asarray(xy, dtype="float64").reshape(-1, 2), radius_m)

    def rescale(self, a, params):
        mn, mx, lo, hi = rescale_params(params)
        out = 1.0 + 9.0 * (a - mn) / (mx - mn)
        out = np.where(a < lo, 1.0, out)
        out = np.where(a > hi, 10.0, out)
        return np.clip(out, 1.0, 10.0)

    def save(self, a, name, dtype=gdal.GDT_Float32, nodata=NODATA):
        p = os.path.join(self.out, name + ".tif")
        if os.path.exists(p):
            gdal.GetDriverByName("GTiff").Delete(p)
        arr = np.where(self.grid.mask & ~np.isnan(a), a, nodata)
        ds = gdal.GetDriverByName("GTiff").Create(p, self.grid.w, self.grid.h, 1, dtype,
                                                  ["COMPRESS=LZW", "TILED=YES", "BIGTIFF=IF_SAFER"])
        ds.SetGeoTransform(self.grid.gt)
        ds.SetProjection(self.grid.wkt)
        b = ds.GetRasterBand(1)
        b.SetNoDataValue(nodata)
        b.WriteArray(arr)
        b.ComputeStatistics(False)
        ds = None
        self.log(f"   -> {name}.tif")
        return p

    def no_regression(self, a, index):
        """max(new, previous) when configured."""
        prev = (self.cfg.get("anterior") or {}).get(index)
        if not prev or not self.cfg.get("nao_regressao", True):
            return a
        b = self.grid.read(prev)
        up = b > a + 1e-5                    # tolerance: float32 rounding of the stored rasters
        n = int(np.count_nonzero(up & self.grid.mask))
        self.report["nao_regressao"][index] = n
        self.log(f"   no regression {index}: {n} pixels raised to the previous year's value")
        return np.where(up, b, a) if n else a

    # ---------------- indices ----------------
    def gei(self):
        c = self.cfg["IGE"]
        self.log("GEI (IGE) - Geology index")
        weights = c["classes"]
        groups = {}
        for f in c["fontes"]:
            if "classe" in f or f.get("todo_territorio"):
                groups.setdefault(f.get("classe", "2_5M"), []).append(f)
            else:
                groups.setdefault(("__map__", id(f)), f)
        total = np.zeros((self.grid.h, self.grid.w), "float64")
        # sources split by the value of their scale field
        for key, f in list(groups.items()):
            if not (isinstance(key, tuple) and key[0] == "__map__"):
                continue
            del groups[key]
            per_class = {}
            for g, feat in self._features(f):
                cls = f["mapa"].get(value_key(feat.GetField(f["campo"])))
                if cls:
                    per_class.setdefault(cls, []).append(g)
            for cls, geoms in per_class.items():
                groups.setdefault(cls, []).append({"_geoms": geoms})
        for cls, sources in groups.items():
            w = weights[cls]
            self.log(f"   class {cls} (weight {w}): {len(sources)} source(s)")
            if any(s.get("todo_territorio") for s in sources):
                pres = self.grid.mask.astype("uint8")
            else:
                def items():
                    for s in sources:
                        if "_geoms" in s:
                            for g in s["_geoms"]:
                                yield g, 1
                        else:
                            for g, _ in self._features(s):
                                yield g, 1
                a, _ = self._burn(items())
                pres = (a > 0).astype("uint8")
            total += pres * w
        raw = self.save(total, f"ige_{self.suffix}")
        return raw, self.rescale(total, c["reescala"])

    def gii(self):
        c = self.cfg["IIG"]
        self.log("GII (IIG) - Geological integration index")
        groups = {}
        for n, f in enumerate(c["fontes"]):
            if "pesos" in f:
                r = np.nan_to_num(self.field_raster(f, f["campo"], f["pesos"]), nan=0.0)
            else:
                r = self.presence(f) * float(f["peso"])
            g = f.get("grupo", f"_{n}")
            groups[g] = r if g not in groups else np.maximum(groups[g], r)
        total = sum(groups.values())
        raw = self.save(total, f"iig_{self.suffix}")
        return raw, self.rescale(total, c["reescala"])

    def mri(self):
        c = self.cfg["IRM"]
        self.log("MRI (IRM) - Mineral resources index")
        best = None
        for f in c["fontes"]:
            r = self.field_raster(f, f.get("campo", "ICG"))
            out = np.where(np.isnan(r), 0.0, r)
            for k, v in (f.get("remap") or {}).items():
                out = np.where(r == float(k), float(v), out)
            best = out if best is None else np.maximum(best, out)
        raw = self.save(best, f"irm_{self.suffix}")
        return raw, self.rescale(best, c["reescala"])

    def _density_log_clip(self, c):
        pd = self.density(c["pontos"], c.get("raio", 100), c.get("unidade_raio", "CELL"), c.get("pontos_novos"))
        lg = np.log10(pd + 1.0)
        return np.minimum(lg, c["clip"])

    def gci(self):
        c = self.cfg["IGQ"]
        self.log("GCI (IGQ) - Geochemistry index")
        clip = self._density_log_clip(c)
        raw = self.save(clip, f"igq_{self.suffix}")
        return raw, self.rescale(clip, c["reescala"])

    def gpi(self):
        c = self.cfg["IGF"]
        self.log("GPI (IGF) - Geophysics index")
        # Airborne geophysics: presence x weight for each flight-line spacing, summed
        a = c["aero"]
        field = a.get("campo", "ESP_LV_M")
        by_spacing = {}
        for f in a["fontes"]:
            for g, feat in self._features(f):
                v = feat.GetField(field)
                if v is not None and float(v) > 0:
                    by_spacing.setdefault(float(v), []).append(g)
        aero = np.zeros((self.grid.h, self.grid.w), "float64")
        for v in sorted(by_spacing):
            arr, _ = self._burn((g, 1) for g in by_spacing[v])
            aero += (arr > 0) * aero_weight(v)
        self.log(f"   airborne surveys: {len(by_spacing)} line spacings ({', '.join(f'{v:g}' for v in sorted(by_spacing))})")
        self.save(aero, f"igf_aero_{self.suffix}")
        ag = self.no_regression(self.rescale(aero, a["reescala"]), "IGF_aero")
        del aero
        # Gravimetry
        g = c["grav"]
        grav = self.no_regression(self.rescale(self._density_log_clip(g), g["reescala"]), "IGF_grav")
        # 2D/3D seismic + hyperspectral + magnetotelluric
        s = c["sismica_hiper_mt"]
        parts = []
        if s.get("sis2d"):
            fs = s["sis2d"] if isinstance(s["sis2d"], list) else [s["sis2d"]]

            def buffered():
                for f in fs:
                    d = float(f.get("buffer_m", 5000))
                    for geom, _ in self._features(f):
                        for part in _parts(geom):
                            yield part.Buffer(d, 8), 1
            arr, _ = self._burn(buffered())
            parts.append((arr > 0) * float(fs[0].get("peso", 5)))
        for k in ("sis3d", "hiper"):
            if s.get(k):
                fs = s[k] if isinstance(s[k], list) else [s[k]]
                parts.append(self.presence_union(fs) * float(fs[0].get("peso", 5)))
        if s.get("mt"):
            f = s["mt"]
            pd = self.density(f["pontos"], f.get("raio", 50000), f.get("unidade_raio", "MAP"), f.get("pontos_novos"))
            parts.append(np.where(pd > 0, float(f.get("peso", 5)), 0.0))
        shm = sum(parts)
        self.save(shm, f"igf_sis_hip_mt_{self.suffix}")
        shm_r = self.no_regression(self.rescale(shm, s["reescala"]), "IGF_shm")
        del shm, parts
        w = c["pesos"]
        ws = ag * w["aero"] + shm_r * w["shm"] + grav * w["grav"]
        raw = self.save(ws, f"igf_{self.suffix}")
        return raw, self.rescale(ws, c["reescala"])

    # ---------------- GKI ----------------
    def calculate(self, indices=None):
        self.environment()
        self.log(f"===== GKI {self.year} | config: {self.cfg.get('_arquivo')}")
        resc = {}
        reuse = self.cfg.get("reaproveitar") or {}
        funcs = {"IGE": self.gei, "IIG": self.gii, "IGF": self.gpi, "IGQ": self.gci, "IRM": self.mri}
        for ind in INDICES:
            name = f"{ind.lower()}_{self.suffix}_resc"
            existing = os.path.join(self.out, name + ".tif")
            if indices and ind not in indices:
                if os.path.exists(existing):
                    self.log(f"{ind}: keeping the raster already calculated ({name}.tif)")
                    resc[ind] = existing
                continue
            if ind in reuse:
                self.log(f"{ind}: reused from {reuse[ind]} (no new data)")
                r = self.grid.read(reuse[ind])
            else:
                _, r = funcs[ind]()
                r = self.no_regression(r, ind)
            resc[ind] = self.save(r, name)
            del r
        if set(resc) != set(INDICES):
            self.log("GKI not calculated: missing indices " + str(sorted(set(INDICES) - set(resc))))
            return resc
        c = self.cfg["ICG"]
        w = c["pesos"]
        self.log("GKI (ICG) - weighted sum 2*GEI + 0.5*GII + GPI + GCI + MRI")
        ws = np.zeros((self.grid.h, self.grid.w), "float64")
        for i in INDICES:
            ws += self.grid.read(resc[i]) * float(w[i])
        self.save(ws, f"icg_{self.suffix}")
        r = self.no_regression(self.rescale(ws, c["reescala"]), "ICG")
        del ws
        resc["ICG"] = self.save(r, f"icg_{self.suffix}_resc")
        cls = (np.digitize(r, CLASS_BREAKS, right=True) + 1).astype("float64")
        cls[np.isnan(r)] = np.nan
        resc["ICG_classes"] = self.save(cls, f"icg_{self.suffix}_rec", gdal.GDT_Byte, CLASS_NODATA)
        write_styles(self.out, self.suffix, r[self.grid.mask])
        with open(os.path.join(self.out, f"execucao_icg_{self.suffix}.json"), "w", encoding="utf-8") as f:
            json.dump({**self.report, "saidas": resc,
                       "data": datetime.datetime.now().isoformat(timespec="seconds")}, f, indent=2, ensure_ascii=False)
        self.log("===== done")
        return resc


# ----------------------------------------------------------------------------
# Point density with a circular neighbourhood (exact disk of cells, no SciPy needed)
# ----------------------------------------------------------------------------
def disk_density(grid, xy, radius_m):
    h, w = grid.h, grid.w
    rc = radius_m / CELL
    R = int(math.floor(rc))
    if len(xy) == 0:
        return np.zeros((h, w), "float64")
    col = np.floor((xy[:, 0] - grid.gt[0]) / CELL).astype("int64") + R
    row = np.floor((grid.gt[3] - xy[:, 1]) / CELL).astype("int64") + R
    H, W = h + 2 * R, w + 2 * R
    ok = (col >= 0) & (col < W) & (row >= 0) & (row < H)
    # counts per padded cell, with a leading zero column so that a row cumsum gives prefix sums
    cnt = np.bincount(row[ok] * (W + 1) + col[ok] + 1, minlength=H * (W + 1)).astype("int32").reshape(H, W + 1)
    np.cumsum(cnt, axis=1, out=cnt)
    out = np.zeros((h, w), "int32")
    for dy in range(-R, R + 1):
        hw = int(math.floor(math.sqrt(max(rc * rc - dy * dy, 0.0)) + 1e-9))
        rows = slice(R + dy, R + dy + h)
        out += cnt[rows, R + hw + 1:R + hw + 1 + w]
        out -= cnt[rows, R - hw:R - hw + w]
    del cnt
    area_km2 = math.pi * (radius_m / 1000.0) ** 2
    return out / area_km2


# ----------------------------------------------------------------------------
# QGIS styles (.qml next to each raster: QGIS loads them automatically)
# ----------------------------------------------------------------------------
def _qml(vmin, vmax, colors, low_label, high_label):
    items = []
    for i, c in enumerate(colors):
        v = vmin + (vmax - vmin) * i / (len(colors) - 1)
        items.append(f'          <item alpha="255" value="{v:.6f}" label="{v:.2f}" color="{c}"/>')
    return f"""<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis version="3.34.0" styleCategories="AllStyleCategories">
  <pipe>
    <rasterrenderer type="singlebandpseudocolor" band="1" opacity="1" alphaBand="-1" nodataColor=""
                    classificationMin="{vmin:.6f}" classificationMax="{vmax:.6f}">
      <rasterTransparency/>
      <minMaxOrigin>
        <limits>None</limits><extent>WholeRaster</extent><statAccuracy>Exact</statAccuracy>
        <cumulativeCutLower>0.005</cumulativeCutLower><cumulativeCutUpper>0.995</cumulativeCutUpper>
        <stdDevFactor>2</stdDevFactor>
      </minMaxOrigin>
      <rastershader>
        <colorrampshader colorRampType="INTERPOLATED" classificationMode="1" clip="0"
                         minimumValue="{vmin:.6f}" maximumValue="{vmax:.6f}" labelPrecision="2">
{chr(10).join(items)}
          <rampLegendSettings minimumLabel="{low_label}" maximumLabel="{high_label}" prefix="" suffix=""
                              direction="1" useContinuousLegend="1" orientation="2"/>
        </colorrampshader>
      </rastershader>
    </rasterrenderer>
    <brightnesscontrast brightness="0" contrast="0" gamma="1"/>
    <huesaturation saturation="0" grayscaleMode="0" colorizeOn="0"/>
    <rasterresampler maxOversampling="2"/>
  </pipe>
  <blendMode>0</blendMode>
</qgis>
"""


def write_styles(folder, suffix, gki_values):
    """GKI: 'Multipart' ramp, percent clip 0.5 %/0.5 % of the dataset, gamma 1, labels 1 and 10.
    Components: min-max 1-10, sequential red ramp, gamma 1. NoData is transparent."""
    v = gki_values[~np.isnan(gki_values)]
    lo, hi = (float(np.percentile(v, 0.5)), float(np.percentile(v, 99.5))) if v.size else (1.0, 10.0)
    with open(os.path.join(folder, f"icg_{suffix}_resc.qml"), "w", encoding="utf-8") as f:
        f.write(_qml(lo, hi, GKI_RAMP, "1", "10"))
    for i in INDICES:
        with open(os.path.join(folder, f"{i.lower()}_{suffix}_resc.qml"), "w", encoding="utf-8") as f:
            f.write(_qml(1.0, 10.0, RED_RAMP, "1 (lower knowledge)", "10 (higher knowledge)"))


def run(config_path, indices=None, callback=None):
    """Runs one year. Same signature as icg_core.executar (used by the ZIP updater)."""
    cfg = load_config(config_path)
    os.makedirs(cfg["saida"], exist_ok=True)
    log = Log(os.path.join(cfg["saida"], f"log_icg_{cfg.get('sufixo', str(cfg['ano'])[-2:])}.txt"), callback)
    return GKICalculator(cfg, log).calculate(indices)


def executar(config_path, indices=None, limpar=True, callback=None):     # ArcGIS-compatible alias
    return run(config_path, indices, callback)
