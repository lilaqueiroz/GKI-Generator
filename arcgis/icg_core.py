# -*- coding: utf-8 -*-
"""
GKI Generator (ArcGIS Pro) - calculation engine of the Geoscientific Knowledge Index (GKI / ICG)
Geological Survey of Brazil (SGB)

Method: Queiroz et al. (2026, JGSB 9(SI3), https://doi.org/10.29396/jgsb.2026.v9.SI3.11).

    GKI = 2*GEI + 0.5*GII + GPI + GCI + MRI      (files: ICG = 2*IGE + 0.5*IIG + IGF + IGQ + IRM)

Every component is normalised (Rescale by Function, linear, 1-10) with the FIXED THRESHOLDS
OF THE 2024 BASELINE. Values above the historical threshold get 10 (saturation). Optionally
the "no regression" rule (nao_regressao) is applied: no pixel can fall below the previous
year's value (the index is cumulative).

Requires ArcGIS Pro (arcpy) with Spatial Analyst. Version without ArcGIS: qgis/gki_core_qgis.py.
Function and variable names are in Portuguese (same names as the configuration keys).
"""
import os
import json
import time
import shutil
import datetime

import arcpy
from arcpy.sa import (Con, IsNull, Raster, PointDensity, NbrCircle, Log10,
                      RescaleByFunction, TfLinear, WeightedSum, WSTable,
                      Reclassify, RemapRange, CellStatistics)

AQUI = os.path.dirname(os.path.abspath(__file__))          # arcgis/
RAIZ = os.path.dirname(AQUI)                               # repository root
SNAP_PADRAO = os.path.join(RAIZ, "referencia", "snap_raster.tif")
TRANSF_GEO = "SIRGAS_2000_To_WGS_1984_1"

# Pesos da aerogeofisica por espacamento de linhas de voo (m) - Tabela 2 do artigo
def peso_aero(esp):
    esp = float(esp)
    if esp <= 400:
        return 5
    if esp <= 500:
        return 4
    if esp <= 1500:
        return 3
    if esp <= 3000:
        return 2
    return 1

# Classes do ICG (equal interval, identicas a 2024/2025)
REMAP_CLASSES = [[1, 1.9, 1], [1.9, 2.8, 2], [2.8, 3.7, 3], [3.7, 4.6, 4], [4.6, 5.5, 5],
                 [5.5, 6.400001, 6], [6.400001, 7.300001, 7], [7.300001, 8.200001, 8],
                 [8.200001, 9.100001, 9], [9.100001, 10.000001, 10]]

INDICES = ["IGE", "IIG", "IGF", "IGQ", "IRM"]


class Log:
    def __init__(self, arq=None, callback=None):
        self.arq = arq
        self.cb = callback
        self.t0 = time.time()

    def __call__(self, msg):
        linha = f"[{datetime.datetime.now():%H:%M:%S} +{time.time() - self.t0:6.0f}s] {msg}"
        if self.arq:
            with open(self.arq, "a", encoding="utf-8") as f:
                f.write(linha + "\n")
        if self.cb:
            try:
                self.cb(linha)
            except Exception:
                pass
        else:
            print(linha, flush=True)


# ----------------------------------------------------------------------------
# Configuracao
# ----------------------------------------------------------------------------
def carregar_config(caminho):
    with open(caminho, encoding="utf-8") as f:
        cfg = json.load(f)
    base = cfg.get("base_dados") or os.path.dirname(os.path.abspath(caminho))
    cfg_dir = os.path.dirname(os.path.abspath(caminho))

    def resolve(o):
        if isinstance(o, dict):
            return {k: resolve(v) for k, v in o.items()}
        if isinstance(o, list):
            return [resolve(v) for v in o]
        if isinstance(o, str):
            s = o.replace("${BASE}", base).replace("${CALC}", RAIZ).replace("${CFG}", cfg_dir)
            return s
        return o
    cfg = resolve(cfg)
    cfg["_arquivo"] = os.path.abspath(caminho)
    return cfg


def rescale_params(r):
    """r = [min, max] ou [min, max, lim_inf, lim_sup]."""
    if len(r) == 2:
        return r[0], r[1], r[0], r[1]
    return tuple(r)


# ----------------------------------------------------------------------------
# Calculadora
# ----------------------------------------------------------------------------
class ICGCalculator:
    def __init__(self, cfg, log=None):
        self.cfg = cfg
        self.ano = str(cfg["ano"])
        self.sufixo = cfg.get("sufixo", self.ano[-2:])
        self.saida = cfg["saida"]
        os.makedirs(self.saida, exist_ok=True)
        self.log = log or Log(os.path.join(self.saida, f"log_icg_{self.sufixo}.txt"))
        self.work = os.path.join(self.saida, "_trabalho")
        os.makedirs(self.work, exist_ok=True)
        self.gdb = os.path.join(self.work, "icg_trabalho.gdb")
        if not arcpy.Exists(self.gdb):
            arcpy.management.CreateFileGDB(self.work, "icg_trabalho.gdb")
        self._n = 0
        self.relatorio = {"ano": self.ano, "config": cfg.get("_arquivo"), "nao_regressao": {}}

    # ---------------- ambiente ----------------
    def ambiente(self):
        if arcpy.CheckExtension("Spatial") != "Available":
            raise RuntimeError("Extensao Spatial Analyst indisponivel.")
        arcpy.CheckOutExtension("Spatial")
        snap = self.cfg.get("snap_raster", SNAP_PADRAO)
        r = Raster(snap)
        arcpy.env.snapRaster = snap
        arcpy.env.extent = r.extent
        arcpy.env.mask = snap
        arcpy.env.cellSize = 500
        arcpy.env.outputCoordinateSystem = r.spatialReference
        arcpy.env.geographicTransformations = TRANSF_GEO
        arcpy.env.overwriteOutput = True
        arcpy.env.scratchWorkspace = self.work
        arcpy.env.workspace = self.gdb
        arcpy.env.pyramid = "NONE"
        arcpy.env.rasterStatistics = "STATISTICS"
        self.log(f"Ambiente: snap={snap} | celula 500 m | {r.spatialReference.name}")

    def _nome(self, p):
        self._n += 1
        return os.path.join(self.gdb, f"{p}_{self._n}")

    # ---------------- primitivas ----------------
    def _layer(self, fonte):
        path = fonte["path"]
        if not arcpy.Exists(path):
            raise FileNotFoundError(path)
        where = fonte.get("where")
        if where:
            lyr = f"lyr_{self._n}_{abs(hash(path)) % 99999}"
            self._n += 1
            arcpy.management.MakeFeatureLayer(path, lyr, where)
            return lyr
        return path

    def presenca(self, fonte):
        """Raster 0/1 de presenca (centro da celula) de uma fonte vetorial.
        fonte {'todo_territorio': true} = cobertura de todo o territorio (ex.: Mapa Geologico 1:2,5M)."""
        if fonte.get("todo_territorio"):
            return Con(IsNull(Raster(arcpy.env.snapRaster)), 0, 1)
        lyr = self._layer(fonte)
        oid = arcpy.Describe(lyr).OIDFieldName
        out = self._nome("ftr")
        arcpy.conversion.FeatureToRaster(lyr, oid, out, 500)
        return Con(IsNull(Raster(out)), 0, 1)

    def presenca_uniao(self, fontes):
        rs = [self.presenca(f) for f in fontes]
        if len(rs) == 1:
            return rs[0]
        return CellStatistics(rs, "MAXIMUM", "DATA")

    def raster_campo(self, fonte, campo, mapa=None):
        """FeatureToRaster usando um campo (ou um campo de peso derivado de 'mapa')."""
        lyr = self._layer(fonte)
        if mapa:
            mem = self._nome("cp")
            arcpy.management.CopyFeatures(lyr, mem)
            arcpy.management.AddField(mem, "PESO_ICG", "DOUBLE")
            nao = set()
            with arcpy.da.UpdateCursor(mem, [campo, "PESO_ICG"]) as cur:
                for row in cur:
                    k = str(row[0]).strip() if row[0] is not None else ""
                    if isinstance(row[0], float) and row[0].is_integer():
                        k = str(int(row[0]))
                    v = mapa.get(k)
                    if v is None:
                        nao.add(k)
                    row[1] = v
                    cur.updateRow(row)
            if nao:
                self.log(f"   aviso: valores de '{campo}' sem peso (ignorados): {sorted(nao)[:15]}")
            lyr, campo = mem, "PESO_ICG"
        out = self._nome("ftr")
        arcpy.conversion.FeatureToRaster(lyr, campo, out, 500)
        return Raster(out)

    def pontos_novos(self, spec):
        """Une pontos de varios arquivos novos, remove geometrias nulas, duplicatas internas e
        pontos coincidentes (tolerancia ~1 m) com bases anteriores. Retorna fonte {'path':...}."""
        sr = arcpy.SpatialReference(4674)
        casas = spec.get("casas_decimais", 5)
        ja = set()
        for p in spec.get("excluir_coincidentes_com", []):
            with arcpy.da.SearchCursor(p, ["SHAPE@XY"], spatial_reference=sr) as c:
                for (xy,) in c:
                    if xy and xy[0] is not None:
                        ja.add((round(xy[0], casas), round(xy[1], casas)))
        out = self._nome("pts_novos")
        arcpy.management.CreateFeatureclass(os.path.dirname(out), os.path.basename(out), "POINT", spatial_reference=sr)
        arcpy.management.AddField(out, "ORIGEM", "TEXT", field_length=120)
        vistos, n_tot, n_nulo, n_dup, n_ant = set(), 0, 0, 0, 0
        with arcpy.da.InsertCursor(out, ["SHAPE@XY", "ORIGEM"]) as ins:
            for f in spec["fontes"]:
                lyr = self._layer(f)
                with arcpy.da.SearchCursor(lyr, ["SHAPE@XY"], spatial_reference=sr) as c:
                    for (xy,) in c:
                        n_tot += 1
                        if not xy or xy[0] is None:
                            n_nulo += 1
                            continue
                        k = (round(xy[0], casas), round(xy[1], casas))
                        if k in ja:
                            n_ant += 1
                            continue
                        if k in vistos:
                            n_dup += 1
                            continue
                        vistos.add(k)
                        ins.insertRow([xy, os.path.basename(f["path"])[:120]])
        self.log(f"   pontos novos: {n_tot} lidos | {len(vistos)} incluidos | {n_dup} duplicados | "
                 f"{n_ant} ja existentes em bases anteriores | {n_nulo} sem geometria")
        self.relatorio.setdefault("pontos_novos", []).append(
            {"lidos": n_tot, "incluidos": len(vistos), "duplicados": n_dup, "ja_existentes": n_ant, "nulos": n_nulo,
             "fontes": [f["path"] for f in spec["fontes"]]})
        return {"path": out}

    def densidade(self, pontos, raio, unidade="CELL", novos=None):
        """Point Density (km2). 'pontos' = lista de fontes; e feito merge se houver mais de uma."""
        pontos = list(pontos)
        if novos:
            pontos.append(self.pontos_novos(novos))
        if len(pontos) == 1:
            entrada = self._layer(pontos[0])
        else:
            lyrs = [self._layer(p) for p in pontos]
            entrada = self._nome("merge_pts")
            arcpy.management.Merge(lyrs, entrada)
        n = int(arcpy.management.GetCount(entrada)[0])
        self.log(f"   PointDensity: {n} pontos, raio {raio} {unidade}")
        return PointDensity(entrada, "NONE", 500, NbrCircle(raio, unidade), "SQUARE_KILOMETERS")

    def reescalar(self, r, params):
        mn, mx, li, ls = rescale_params(params)
        return RescaleByFunction(r, TfLinear(mn, mx, li, "#", ls, "#"), 1, 10)

    def salvar(self, r, nome):
        p = os.path.join(self.saida, nome + ".tif")
        if arcpy.Exists(p):
            arcpy.management.Delete(p)
        r.save(p)
        self.log(f"   -> {nome}.tif")
        return p

    def nao_regredir(self, r_novo, indice):
        """Max(novo, anterior) se configurado. Retorna raster e no. de pixels corrigidos."""
        ant = (self.cfg.get("anterior") or {}).get(indice)
        if not ant or not self.cfg.get("nao_regressao", True):
            return r_novo
        r_ant = Raster(ant)
        tmp = self._nome(f"nr_{indice}")
        r_novo.save(tmp)
        r_novo = Raster(tmp)
        dif = Con(r_ant > r_novo + 1e-6, 1, 0)
        n = int(arcpy.RasterToNumPyArray(dif, nodata_to_value=0).sum())
        self.relatorio["nao_regressao"][indice] = n
        self.log(f"   nao-regressao {indice}: {n} pixels elevados ao valor do ano anterior")
        if n == 0:
            return r_novo
        return Con(r_ant > r_novo, r_ant, r_novo)

    # ---------------- indices ----------------
    def ige(self):
        c = self.cfg["IGE"]
        self.log("IGE - Indice de Geologia")
        pesos = c["classes"]
        grupos = {}
        for f in c["fontes"]:
            if "classe" in f:
                grupos.setdefault(f["classe"], []).append(f)
            else:
                # divide a fonte por valor do campo de escala
                for valor, classe in f["mapa"].items():
                    w = f"{arcpy.AddFieldDelimiters(f['path'], f['campo'])} = {valor}"
                    if f.get("where"):
                        w = f"({f['where']}) AND {w}"
                    if int(arcpy.management.GetCount(arcpy.management.MakeFeatureLayer(f["path"], f"chk{self._n}", w))[0]) == 0:
                        self._n += 1
                        continue
                    self._n += 1
                    grupos.setdefault(classe, []).append({"path": f["path"], "where": w})
        soma = None
        for classe, fontes in grupos.items():
            w = pesos[classe]
            self.log(f"   classe {classe} (peso {w}): {len(fontes)} fonte(s)")
            r = self.presenca_uniao(fontes) * w
            soma = r if soma is None else soma + r
        bruto = self.salvar(soma, f"ige_{self.sufixo}")
        resc = self.reescalar(Raster(bruto), c["reescala"])
        return bruto, resc

    def iig(self):
        c = self.cfg["IIG"]
        self.log("IIG - Indice de Integracao Geologica")
        # fontes do mesmo 'grupo' (mesmo tipo de produto) se unem pelo maximo; grupos diferentes se somam
        grupos = {}
        for n, f in enumerate(c["fontes"]):
            if "pesos" in f:
                r = self.raster_campo(f, f["campo"], f["pesos"])
                r = Con(IsNull(r), 0, r)
            else:
                r = self.presenca(f) * f["peso"]
            g = f.get("grupo", f"_{n}")
            grupos[g] = r if g not in grupos else Con(r > grupos[g], r, grupos[g])
        soma = None
        for r in grupos.values():
            soma = r if soma is None else soma + r
        bruto = self.salvar(soma, f"iig_{self.sufixo}")
        return bruto, self.reescalar(Raster(bruto), c["reescala"])

    def irm(self):
        c = self.cfg["IRM"]
        self.log("IRM - Indice de Recursos Minerais")
        rs = []
        for f in c["fontes"]:
            r = self.raster_campo(f, f.get("campo", "ICG"))
            sem = -987654.0
            rr = Con(IsNull(r), sem, r)          # sem NoData: comparacoes validas em todo o grid
            out = Con(rr == sem, 0, rr)
            for k, v in (f.get("remap") or {}).items():
                out = Con(rr == float(k), float(v), out)
            rs.append(out)
        soma = rs[0] if len(rs) == 1 else CellStatistics(rs, "MAXIMUM", "DATA")
        bruto = self.salvar(soma, f"irm_{self.sufixo}")
        return bruto, self.reescalar(Raster(bruto), c["reescala"])

    def _densidade_log_clip(self, c, nome):
        pd = self.densidade(c["pontos"], c.get("raio", 100), c.get("unidade_raio", "CELL"), c.get("pontos_novos"))
        lg = Log10(pd + 1)
        clip = Con(lg > c["clip"], c["clip"], lg)
        return clip

    def igq(self):
        c = self.cfg["IGQ"]
        self.log("IGQ - Indice de Geoquimica")
        clip = self._densidade_log_clip(c, "igq")
        bruto = self.salvar(clip, f"igq_{self.sufixo}")
        return bruto, self.reescalar(Raster(bruto), c["reescala"])

    def igf(self):
        c = self.cfg["IGF"]
        self.log("IGF - Indice de Geofisica")
        # Aerogeofisica: um raster por espacamento de linha de voo (presenca*peso), soma
        a = c["aero"]
        esp = {}
        for f in a["fontes"]:
            lyr = self._layer(f)
            with arcpy.da.SearchCursor(lyr, [a.get("campo", "ESP_LV_M")]) as cur:
                for (v,) in cur:
                    if v is not None and float(v) > 0:
                        esp.setdefault(float(v), set()).add(id(f))
        soma_ag = None
        for v in sorted(esp):
            fontes = []
            for f in a["fontes"]:
                if id(f) in esp[v]:
                    w = f"{arcpy.AddFieldDelimiters(f['path'], a.get('campo', 'ESP_LV_M'))} = {v:g}"
                    if f.get("where"):
                        w = f"({f['where']}) AND {w}"
                    fontes.append({"path": f["path"], "where": w})
            r = self.presenca_uniao(fontes) * peso_aero(v)
            soma_ag = r if soma_ag is None else soma_ag + r
        self.log(f"   aerogeofisica: {len(esp)} espacamentos ({', '.join(f'{v:g}' for v in sorted(esp))})")
        ag_bruto = self.salvar(soma_ag, f"igf_aero_{self.sufixo}")
        ag = self.reescalar(Raster(ag_bruto), a["reescala"])
        ag = self.nao_regredir(ag, "IGF_aero")
        # Gravimetria
        g = c["grav"]
        grav = self.reescalar(self._densidade_log_clip(g, "grav"), g["reescala"])
        grav = self.nao_regredir(grav, "IGF_grav")
        # Sismica 2D/3D + hiperespectral + magnetotelurico
        s = c["sismica_hiper_mt"]
        partes = []
        if s.get("sis2d"):
            fs = s["sis2d"] if isinstance(s["sis2d"], list) else [s["sis2d"]]
            bufs = []
            for f in fs:
                buf = self._nome("sis2d_buf")
                arcpy.analysis.Buffer(self._layer(f), buf, f"{f.get('buffer_m', 5000)} Meters", "FULL", "ROUND", "NONE", None, "PLANAR")
                bufs.append({"path": buf})
            partes.append(self.presenca_uniao(bufs) * fs[0].get("peso", 5))
        for k in ("sis3d", "hiper"):
            if s.get(k):
                fs = s[k] if isinstance(s[k], list) else [s[k]]
                partes.append(self.presenca_uniao(fs) * fs[0].get("peso", 5))
        if s.get("mt"):
            f = s["mt"]
            pd = self.densidade(f["pontos"], f.get("raio", 50000), f.get("unidade_raio", "MAP"), f.get("pontos_novos"))
            partes.append(Con(pd > 0, f.get("peso", 5), 0))
        shm = partes[0]
        for p in partes[1:]:
            shm = shm + p
        shm_bruto = self.salvar(shm, f"igf_sis_hip_mt_{self.sufixo}")
        shm_r = self.reescalar(Raster(shm_bruto), s["reescala"])
        shm_r = self.nao_regredir(shm_r, "IGF_shm")
        p = c["pesos"]
        ws = WeightedSum(WSTable([[ag, "VALUE", p["aero"]], [shm_r, "VALUE", p["shm"]], [grav, "VALUE", p["grav"]]]))
        bruto = self.salvar(ws, f"igf_{self.sufixo}")
        return bruto, self.reescalar(Raster(bruto), c["reescala"])

    # ---------------- ICG ----------------
    def calcular(self, indices=None):
        self.ambiente()
        self.log(f"===== ICG {self.ano} | config: {self.cfg.get('_arquivo')}")
        resc = {}
        reaproveitar = self.cfg.get("reaproveitar") or {}
        funcs = {"IGE": self.ige, "IIG": self.iig, "IGF": self.igf, "IGQ": self.igq, "IRM": self.irm}
        for ind in INDICES:
            nome = f"{ind.lower()}_{self.sufixo}_resc"
            existente = os.path.join(self.saida, nome + ".tif")
            if indices and ind not in indices:
                if arcpy.Exists(existente):
                    self.log(f"{ind}: mantido o raster ja calculado ({nome}.tif)")
                    resc[ind] = existente
                continue
            if ind in reaproveitar:
                self.log(f"{ind}: reaproveitado de {reaproveitar[ind]} (sem dados novos)")
                r = Raster(reaproveitar[ind])
            else:
                _, r = funcs[ind]()
                r = self.nao_regredir(r, ind)
            resc[ind] = self.salvar(r, nome)
        if set(resc) != set(INDICES):
            self.log("ICG nao calculado: faltam indices " + str(sorted(set(INDICES) - set(resc))))
            return resc
        c = self.cfg["ICG"]
        p = c["pesos"]
        self.log("ICG - soma ponderada 2*IGE + 0.5*IIG + IGF + IGQ + IRM")
        ws = WeightedSum(WSTable([[resc[i], "VALUE", p[i]] for i in INDICES]))
        bruto = self.salvar(ws, f"icg_{self.sufixo}")
        r = self.reescalar(Raster(bruto), c["reescala"])
        r = self.nao_regredir(r, "ICG")
        resc["ICG"] = self.salvar(r, f"icg_{self.sufixo}_resc")
        rec = Reclassify(Raster(resc["ICG"]), "VALUE", RemapRange(REMAP_CLASSES), "NODATA")
        resc["ICG_classes"] = self.salvar(rec, f"icg_{self.sufixo}_rec")
        with open(os.path.join(self.saida, f"execucao_icg_{self.sufixo}.json"), "w", encoding="utf-8") as f:
            json.dump({**self.relatorio, "saidas": resc,
                       "data": datetime.datetime.now().isoformat(timespec="seconds")}, f, indent=2, ensure_ascii=False)
        self.log("===== concluido")
        return resc

    def limpar(self):
        try:
            arcpy.management.Delete("memory")
            shutil.rmtree(self.work, ignore_errors=True)
        except Exception:
            pass


def executar(config_path, indices=None, limpar=True, callback=None):
    cfg = carregar_config(config_path)
    os.makedirs(cfg["saida"], exist_ok=True)
    log = Log(os.path.join(cfg["saida"], f"log_icg_{cfg.get('sufixo', str(cfg['ano'])[-2:])}.txt"), callback)
    calc = ICGCalculator(cfg, log)
    try:
        return calc.calcular(indices)
    finally:
        if limpar:
            calc.limpar()
