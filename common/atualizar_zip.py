# -*- coding: utf-8 -*-
"""
AUTOMATIC UPDATE FROM A ZIP (or folder) OF YEARLY DATA - ArcGIS Pro version
==========================================================================
(QGIS version: qgis/update_from_zip_qgis.py, which reuses the rules of this file.)

Input: a .zip (or folder) with one sub-folder per new year (2026, 2027, ...). Inside each
year, one sub-folder per domain (flexible names; case and accents are ignored):

  2026/
    IGE/        geological maps (polygons). Field ESCALA (e.g. 100000 or "1:100.000") or the
                scale in the folder/file name (25K, 50K, 100K, 250K, 500K, 1M).
    IIG/        integration products (state maps with field ESCALA, geological-geophysical
                sheets, ARIM).
    IRM/        DEREM mineral resource assessments (polygons with field ICG, 1-9).
    IGQ/        geochemical sampling points.
    IGF/AERO/   airborne surveys (polygons with field ESP_LV_M).
    IGF/GRAV/   gravity stations (points).
    IGF/MT/     magnetotelluric stations (points).
    IGF/SISMICA_2D/, IGF/SISMICA_3D/, IGF/HIPER/   2D lines, 3D areas and hyperspectral.

Rules:
  * 2024 (baseline) and 2025 (corrected) are FIXED and UNCHANGEABLE (configs/anos_fixos.json):
    year folders <= 2025 inside the ZIP are ignored; the fixed rasters are checked by MD5
    and set read-only; nothing is written to the fixed folders.
  * Years are chained from 2025: the config of each year accumulates all previous sources
    + the new ones of the year (point densities use the full database, without duplicates).
  * Domain WITHOUT DATA in a year = SAME AS THE PREVIOUS YEAR (the rescaled raster is reused).
    Year missing from the ZIP = every index equal to the previous year.
  * Fixed 2024 rescale thresholds; values above the ceiling = 10; no regression pixel by pixel.

Usage:
  python atualizar_zip.py DATA.zip [--saida FOLDER] [--ate 2028] [--so-relatorio]
  (--saida = output folder, --ate = last year, --so-relatorio = report only, reuse calculated years)
Function names, messages and the generated report are in Portuguese.
"""
import argparse
import copy
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import unicodedata
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))          # common/
RAIZ = os.path.dirname(AQUI)                               # repository root
CONFIGS = os.path.join(RAIZ, "configs")
ARQ_FIXOS = os.path.join(CONFIGS, "anos_fixos.json")
ARQ_MANIFESTO = os.path.join(CONFIGS, "fixos_manifesto.json")
ANO_FIXO_MAX = 2025
INDICES = ["IGE", "IIG", "IGF", "IGQ", "IRM", "ICG"]
EXT_IGNORAR = ("DUPLICAT", "IGNORAR", "OBSOLET", "ANTIG", "BACKUP")


def _print(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------------------
# utilitarios
# ---------------------------------------------------------------------------
def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return s.upper()


def tokens(s):
    return set(t for t in re.split(r"[^A-Z0-9]+", norm(s)) if t)


def resolver(o, base, cfg_dir):
    if isinstance(o, dict):
        return {k: resolver(v, base, cfg_dir) for k, v in o.items()}
    if isinstance(o, list):
        return [resolver(v, base, cfg_dir) for v in o]
    if isinstance(o, str):
        return o.replace("${BASE}", base).replace("${CALC}", RAIZ).replace("${CFG}", cfg_dir)
    return o


def carregar_fixos():
    f = json.load(open(ARQ_FIXOS, encoding="utf-8"))
    return resolver(f, f["base_dados"], CONFIGS)


def resc(pasta, suf, ind):
    return os.path.join(pasta, f"{ind.lower()}_{suf}_resc.tif").replace("\\", "/")


# ---------------------------------------------------------------------------
# protecao dos anos fixos
# ---------------------------------------------------------------------------
def _md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            h.update(b)
    return h.hexdigest()


def arquivos_fixos(fx):
    arqs = []
    for a in fx["fixos"]:
        for i in INDICES:
            arqs.append(resc(a["pasta"], a["sufixo"], i))
        arqs.append(os.path.join(a["pasta"], f"icg_{a['sufixo']}_rec.tif").replace("\\", "/"))
    return arqs


def proteger_fixos(fx, log=_print):
    """Confere (MD5) e marca como somente leitura os rasters de 2024 e 2025.
    Na primeira execucao grava o manifesto; depois, qualquer alteracao interrompe a atualizacao."""
    arqs = arquivos_fixos(fx)
    falt = [p for p in arqs if not os.path.exists(p)]
    if falt:
        raise FileNotFoundError("Rasters dos anos fixos nao encontrados (ver configs/anos_fixos.json):\n" + "\n".join(falt))
    man = json.load(open(ARQ_MANIFESTO, encoding="utf-8")) if os.path.exists(ARQ_MANIFESTO) else {}
    log("Conferindo anos fixos 2024 e 2025 (MD5)...")
    novo = {}
    for p in arqs:
        k = os.path.relpath(p, fx["base_dados"]).replace("\\", "/")
        h = _md5(p)
        novo[k] = h
        if k in man and man[k] != h:
            raise RuntimeError(f"O raster fixo {k} foi ALTERADO desde o registro do manifesto. "
                               "2024 e 2025 sao inalteraveis: restaure o arquivo original antes de atualizar.")
        try:
            os.chmod(p, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)
        except OSError:
            pass
    if not man:
        json.dump({"_descricao": "MD5 dos rasters fixos de 2024 e 2025 (nao editar).",
                   "_registrado_em": datetime.datetime.now().isoformat(timespec="seconds"), **novo},
                  open(ARQ_MANIFESTO, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        log(f"   manifesto criado: {ARQ_MANIFESTO}")
    log(f"   OK: {len(arqs)} rasters fixos conferidos e protegidos (somente leitura).")


# ---------------------------------------------------------------------------
# extracao do ZIP
# ---------------------------------------------------------------------------
def extrair(zip_path, destino, log=_print):
    if os.path.isdir(zip_path):
        return zip_path
    if os.path.exists(destino):
        shutil.rmtree(destino, ignore_errors=True)
    os.makedirs(destino, exist_ok=True)
    raiz = os.path.realpath(destino)
    n = 0
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            nome = info.filename
            if not info.flag_bits & 0x800:          # ZIP do Windows sem UTF-8: nomes em CP850
                try:
                    nome = nome.encode("cp437").decode("cp850")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
            alvo = os.path.realpath(os.path.join(destino, nome))
            if not alvo.startswith(raiz):
                continue                           # protege contra caminhos fora da pasta
            if info.is_dir() or nome.endswith("/"):
                os.makedirs(alvo, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with z.open(info) as src, open(alvo, "wb") as dst:
                shutil.copyfileobj(src, dst)
            n += 1
            if nome.lower().endswith(".zip"):      # zips internos (ex.: shapefile zipado)
                sub = os.path.splitext(alvo)[0]
                with zipfile.ZipFile(alvo) as zz:
                    zz.extractall(sub)
    log(f"ZIP extraido: {n} arquivos em {destino}")
    return destino


def pastas_ano(raiz):
    """{ano: pasta}: pastas cujo nome contem um ano (20xx); nao desce dentro de uma pasta de ano."""
    anos = {}
    for d, subs, _ in os.walk(raiz):
        manter = []
        for s in subs:
            m = re.search(r"(?<!\d)(20\d{2})(?!\d)", s)
            if m:
                anos.setdefault(int(m.group(1)), []).append(os.path.join(d, s))
            else:
                manter.append(s)
        subs[:] = manter
    return anos


# ---------------------------------------------------------------------------
# classificacao dos dados de um ano
# ---------------------------------------------------------------------------
REGRAS = [  # (dominio, funcao sobre texto normalizado e tokens)
    ("IIG", lambda t, k: "IIG" in k or "INTEGRA" in t or "ARIM" in k),
    ("IRM", lambda t, k: "IRM" in k or "REC_MIN" in t or "RECMIN" in k or "RECURSOS" in t or "DEREM" in t),
    ("IGQ", lambda t, k: "IGQ" in k or "GEOQUIM" in t or "AMOSTRA" in t),
    ("IGF", lambda t, k: "IGF" in k or "GEOFIS" in t or "AERO" in t or "GRAV" in t or "SISM" in t
     or "HIPER" in t or "MT" in k or "MAGNETOTEL" in t),
    ("IGE", lambda t, k: "IGE" in k or "GEOLOG" in t or "CARTA" in t or "MAPEAMENTO" in t),
]


def dominio(partes):
    for p in partes:
        t, k = norm(p), tokens(p)
        for d, f in REGRAS:
            if f(t, k):
                return d
    return None


def sub_igf(partes):
    t = norm(" ".join(partes))
    k = tokens(" ".join(partes))
    if "AERO" in t:
        return "aero"
    if "GRAV" in t:
        return "grav"
    if "MAGNETOTEL" in t or "MT" in k:
        return "mt"
    if "SISM" in t or "SEISM" in t:
        return "sis3d" if ("3D" in k or "3D" in t) else "sis2d"
    if "HIPER" in t or "HYPER" in t:
        return "hiper"
    return None


CLASSES_ESCALA = [(50000, "25_50K"), (100000, "100K"), (250000, "250K"), (500000, "500K"), (1000000, "1M")]


def classe_de_escala(denom):
    for lim, c in CLASSES_ESCALA:
        if denom <= lim * 1.0001:
            return c
    return "2_5M"


def denom_de_valor(v):
    """100000, 100000.0, '1:100.000', '1/100 000', '100K' -> 100000."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    s = norm(v).replace(" ", "")
    m = re.search(r"(\d+(?:[.,]\d+)?)M\b", s)
    if m and ":" not in s:
        return float(m.group(1).replace(",", ".")) * 1e6
    m = re.search(r"(\d+)K\b", s)
    if m:
        return float(m.group(1)) * 1000
    s = s.split(":")[-1].split("/")[-1]
    s = re.sub(r"[.,](?=\d{3}\b)", "", s)
    s = re.sub(r"[^\d.]", "", s)
    try:
        return float(s) if s else None
    except ValueError:
        return None


def denom_de_nome(partes):
    t = norm(" ".join(partes))
    for pad, mult in ((r"(?<![\d.])(\d{2,4})\s*K(?![A-Z])", 1000), (r"1[_:\s]?(\d{2,3})[._\s]?000(?!\d)", 1000),
                      (r"(?<!\d)(25|50|100|250|500)000(?!\d)", 1000), (r"(?<![\d.])(1|2[._,]5)\s*M(?![A-Z])", 1e6)):
        m = re.search(pad, t)
        if m:
            return float(m.group(1).replace("_", ".").replace(",", ".")) * mult
    return None


def inventario(pasta_ano, log=_print):
    """Lista as feicoes (shp e feature classes de gdb) de uma pasta de ano e classifica por dominio."""
    import arcpy
    itens = []
    for dirpath, dirnames, fcs in arcpy.da.Walk(pasta_ano, datatype="FeatureClass"):
        dirnames[:] = [d for d in dirnames if not d.startswith("_")]
        for fc in fcs:
            p = os.path.join(dirpath, fc)
            rel = os.path.relpath(p, pasta_ano)
            partes = [x for x in re.split(r"[\\/]", rel) if x]
            if any(x.startswith("_") for x in partes) or any(e in norm(rel) for e in EXT_IGNORAR):
                log(f"   ignorado (nome indica duplicata/obsoleto): {rel}")
                continue
            try:
                desc = arcpy.Describe(p)
                geom = desc.shapeType
                campos = {f.name.upper(): f for f in arcpy.ListFields(p)}
                n = int(arcpy.management.GetCount(p)[0])
            except Exception as e:
                log(f"   ignorado (nao foi possivel ler): {rel} ({e})")
                continue
            if n == 0:
                log(f"   ignorado (vazio): {rel}")
                continue
            dom = dominio(partes)
            sub = sub_igf(partes) if dom == "IGF" else None
            if dom is None and "ESP_LV_M" in campos:
                dom, sub = "IGF", "aero"
            itens.append({"path": p.replace("\\", "/"), "rel": rel, "partes": partes, "geom": geom,
                          "campos": campos, "n": n, "dom": dom, "sub": sub})
    return itens


def fontes_ige(it, log):
    import arcpy
    p, campos = it["path"], it["campos"]
    fld = next((campos[c] for c in ("ESCALA", "ESCALA_N", "ESCALA_NUM", "SCALE") if c in campos), None)
    out = []
    if fld is not None:
        vals = set()
        with arcpy.da.SearchCursor(p, [fld.name]) as cur:
            for (v,) in cur:
                vals.add(v)
        por_classe, sem = {}, []
        for v in vals:
            d = denom_de_valor(v)
            if d is None:
                sem.append(v)
                continue
            por_classe.setdefault(classe_de_escala(d), []).append(v)
        if sem:
            log(f"   aviso IGE {it['rel']}: valores de {fld.name} sem escala reconhecida (ignorados): {sem[:10]}")
        delim = arcpy.AddFieldDelimiters(p, fld.name)
        for c, vs in sorted(por_classe.items()):
            if c == "2_5M":
                continue                               # o 1:2,5M ja cobre todo o territorio
            if fld.type == "String":
                lista = ", ".join("'" + str(v).replace("'", "''") + "'" for v in vs)
            else:
                lista = ", ".join(f"{float(v):g}" for v in vs)
            out.append({"path": p, "classe": c, "where": f"{delim} IN ({lista})"})
        return out
    d = denom_de_nome(it["partes"])
    if d is None:
        log(f"   aviso IGE {it['rel']}: sem campo ESCALA e sem escala no nome (ex.: 100K) - ignorado")
        return []
    c = classe_de_escala(d)
    return [] if c == "2_5M" else [{"path": p, "classe": c}]


def _eh_ponto(it):
    return it["geom"] in ("Point", "Multipoint")


def aplicar_ano(cfg, base_cfg, itens, log):
    """Acrescenta as fontes novas do ano a config acumulada. Retorna {indice: [descricoes]}."""
    novos = {k: [] for k in ["IGE", "IIG", "IRM", "IGQ", "IGF"]}
    for it in itens:
        d, rel = it["dom"], it["rel"]
        if d is None:
            log(f"   aviso: dominio nao identificado (use subpastas IGE, IIG, IRM, IGQ, IGF/...): {rel}")
            continue
        if d == "IGE":
            if it["geom"] != "Polygon":
                log(f"   aviso IGE: {rel} nao e poligono - ignorado")
                continue
            fs = fontes_ige(it, log)
            cfg["IGE"]["fontes"].extend(fs)
            if fs:
                novos["IGE"].append(f"{rel} ({', '.join(sorted(set(f['classe'] for f in fs)))})")
        elif d == "IRM":
            if "ICG" not in it["campos"]:
                log(f"   aviso IRM: {rel} sem campo ICG - ignorado")
                continue
            cfg["IRM"]["fontes"].append({"path": it["path"], "campo": "ICG"})
            novos["IRM"].append(rel)
        elif d == "IGQ":
            if not _eh_ponto(it):
                log(f"   aviso IGQ: {rel} nao e ponto - ignorado")
                continue
            q = cfg["IGQ"]
            q.setdefault("pontos_novos", {"excluir_coincidentes_com": [f["path"] for f in q["pontos"]], "fontes": []})
            q["pontos_novos"]["fontes"].append({"path": it["path"]})
            novos["IGQ"].append(f"{rel} ({it['n']} pontos)")
        elif d == "IIG":
            if "IIG" not in cfg or not cfg["IIG"].get("fontes"):
                cfg["IIG"] = copy.deepcopy(base_cfg["IIG"])
                for f, g in zip(cfg["IIG"]["fontes"], ["estaduais", "folhas_geol_geof", "arim"]):
                    f.setdefault("grupo", g)
            pes = cfg["IIG"]["fontes"][0].get("pesos", {})
            if "ESCALA" in it["campos"]:
                cfg["IIG"]["fontes"].append({"path": it["path"], "campo": "ESCALA", "pesos": pes, "grupo": "estaduais"})
            else:
                t = norm(rel)
                g = "arim" if "ARIM" in t else ("folhas_geol_geof" if ("FOLHA" in t or "GEOFIS" in t) else "outros_iig")
                cfg["IIG"]["fontes"].append({"path": it["path"], "peso": 4, "grupo": g})
            novos["IIG"].append(rel)
        elif d == "IGF":
            s, g = it["sub"], cfg["IGF"]
            if s is None:
                log(f"   aviso IGF: tipo nao identificado (use AERO, GRAV, MT, SISMICA_2D, SISMICA_3D, HIPER): {rel}")
                continue
            if s == "aero":
                if "ESP_LV_M" not in it["campos"]:
                    log(f"   aviso IGF aero: {rel} sem campo ESP_LV_M - ignorado")
                    continue
                g["aero"]["fontes"].append({"path": it["path"]})
            elif s == "grav":
                if not _eh_ponto(it):
                    log(f"   aviso IGF grav: {rel} nao e ponto - ignorado")
                    continue
                gr = g["grav"]
                gr.setdefault("pontos_novos", {"excluir_coincidentes_com": [f["path"] for f in gr["pontos"]], "fontes": []})
                gr["pontos_novos"]["fontes"].append({"path": it["path"]})
            elif s == "mt":
                if not _eh_ponto(it):
                    log(f"   aviso IGF MT: {rel} nao e ponto - ignorado")
                    continue
                shm = g["sismica_hiper_mt"]
                if not shm.get("mt"):
                    shm["mt"] = {"pontos": [], "raio": 50000, "unidade_raio": "MAP", "peso": 5}
                shm["mt"]["pontos"].append({"path": it["path"]})
            else:
                shm = g["sismica_hiper_mt"]
                atual = shm.get(s)
                lista = [] if not atual else (atual if isinstance(atual, list) else [atual])
                novo = {"path": it["path"], "peso": 5}
                if s == "sis2d":
                    novo["buffer_m"] = 5000
                lista.append(novo)
                shm[s] = lista
            novos["IGF"].append(f"{rel} ({s})")
    return novos


# ---------------------------------------------------------------------------
# processo principal
# ---------------------------------------------------------------------------
def atualizar(zip_path, saida=None, ate=None, so_relatorio=False, callback=None):
    log = callback or _print
    t0 = datetime.datetime.now()
    fx = carregar_fixos()
    proteger_fixos(fx, log)
    fixos = fx["fixos"]
    ult_fixo = fixos[-1]
    if saida is None:
        saida = os.path.join(os.path.dirname(os.path.abspath(zip_path)), "ICG_atualizacao")
    saida = os.path.abspath(saida)
    for a in fixos:
        if os.path.abspath(a["pasta"]).lower() == saida.lower() or os.path.abspath(a["pasta"]).lower().startswith(saida.lower() + os.sep):
            raise RuntimeError("A pasta de saida nao pode conter as pastas fixas de 2024/2025.")
    os.makedirs(saida, exist_ok=True)
    pasta_cfg = os.path.join(saida, "configs")
    os.makedirs(pasta_cfg, exist_ok=True)

    dados = extrair(zip_path, os.path.join(saida, "_dados_zip"), log)
    anos_zip = pastas_ano(dados)
    ignorados = sorted(a for a in anos_zip if a <= ANO_FIXO_MAX)
    if ignorados:
        log(f"Pastas de {ignorados} IGNORADAS: 2024 e 2025 sao anos fixos e inalteraveis.")
    anos_novos = sorted(a for a in anos_zip if a > ANO_FIXO_MAX)
    if not anos_novos:
        raise RuntimeError("Nenhuma pasta de ano > 2025 encontrada no ZIP (ex.: 2026/, 2027/).")
    ultimo = max(anos_novos) if ate is None else int(ate)
    anos = list(range(ANO_FIXO_MAX + 1, ultimo + 1))
    log(f"Anos a processar: {anos} (encadeados a partir do 2025 fixo)")

    base_cfg = resolver(json.load(open(fixos[0]["config"], encoding="utf-8")), fx["base_dados"], CONFIGS)
    cfg_ant = resolver(json.load(open(ult_fixo["config"], encoding="utf-8")), fx["base_dados"], CONFIGS)
    cfg_ant.pop("reaproveitar", None)
    pasta_ant, suf_ant = ult_fixo["pasta"], ult_fixo["sufixo"]
    resumo, anos_rel = [], [{"rotulo": a["rotulo"], "pasta": a["pasta"], "sufixo": a["sufixo"]} for a in fixos]

    for ano in anos:
        suf = str(ano)[-2:]
        log(f"\n===== {ano} =====")
        cfg = copy.deepcopy(cfg_ant)
        cfg.pop("reaproveitar", None)
        cfg.pop("_PENDENTE", None)
        cfg["ano"], cfg["sufixo"] = ano, suf
        cfg["base_dados"] = fx["base_dados"]
        cfg["saida"] = os.path.join(saida, f"ICG_{ano}").replace("\\", "/")
        cfg["nao_regressao"] = True
        cfg["anterior"] = {i: resc(pasta_ant, suf_ant, i) for i in INDICES}
        for k in ["IGE", "IRM", "IGQ", "IGF", "ICG"]:
            cfg[k]["reescala"] = base_cfg[k]["reescala"]          # limiares fixos do ano base 2024
        if "IIG" in cfg:
            cfg["IIG"]["reescala"] = base_cfg["IIG"]["reescala"]
        itens = []
        for p in anos_zip.get(ano, []):
            log(f"Lendo {p}")
            itens += inventario(p, log)
        novos = aplicar_ano(cfg, base_cfg, itens, log)
        reap = {}
        for ind in ["IGE", "IIG", "IGF", "IGQ", "IRM"]:
            if novos[ind]:
                log(f"{ind}: {len(novos[ind])} fonte(s) nova(s): " + "; ".join(novos[ind]))
            else:
                reap[ind] = resc(pasta_ant, suf_ant, ind)
                log(f"{ind}: sem dados novos -> igual a {ano - 1}")
        cfg["reaproveitar"] = reap
        cfg["_descricao"] = (f"ICG {ano} gerado automaticamente a partir do ZIP {os.path.basename(zip_path)}. "
                             f"Encadeado a partir de {ano - 1}; anos fixos 2024/2025; limiares do ano base 2024.")
        cfg_path = os.path.join(pasta_cfg, f"icg_{ano}.json")
        json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        resumo.append({"ano": ano, "novos": novos, "reaproveitados": sorted(reap), "sem_pasta": ano not in anos_zip})
        if not so_relatorio or not os.path.exists(resc(cfg["saida"], suf, "ICG")):
            if os.path.join(RAIZ, "arcgis") not in sys.path:
                sys.path.append(os.path.join(RAIZ, "arcgis"))   # ArcGIS engine (QGIS replaces it)
            import icg_core
            icg_core.executar(cfg_path, callback=callback)
        anos_rel.append({"rotulo": str(ano), "pasta": cfg["saida"], "sufixo": suf})
        cfg_ant, pasta_ant, suf_ant = cfg, cfg["saida"], suf

    # ---------------- relatorio comparativo + painel ----------------
    log("\n===== Relatorio comparativo =====")
    ult = anos[-1]
    notas = ["2024 = ano base (limiares de reescala fixos). 2025 = ICG 2025 com os limiares de 2024. "
             "Ambos sao fixos e inalteraveis.",
             "Regra de nao regressao: cada indice e o ICG de um ano sao, pixel a pixel, maiores ou iguais aos do ano anterior.",
             "Dominio sem dado novo em um ano = igual ao ano anterior."]
    for r in resumo:
        com = [i for i in ["IGE", "IIG", "IGF", "IGQ", "IRM"] if r["novos"][i]]
        notas.append(f"{r['ano']}: " + ("pasta ausente no ZIP - todos os indices iguais a " + str(r['ano'] - 1)
                                        if r["sem_pasta"] else
                                        f"dados novos em {', '.join(com) or 'nenhum indice'}"
                                        + (f"; iguais ao ano anterior: {', '.join(r['reaproveitados'])}" if r["reaproveitados"] else "")) + ".")
    rel_cfg = {
        "titulo": f"ICG {ult} – evolução do conhecimento geocientífico em relação ao ano base 2024",
        "saida": saida.replace("\\", "/"),
        "planilha": f"Comparacao_ICG_2024_a_{ult}.xlsx",
        "texto": f"Relatorio_ICG_{ult}.md",
        "anos": anos_rel,
        "zonas": [z for z in fx.get("zonas", []) if os.path.exists(z["path"]) or ".gdb" in z["path"]],
        "parametros": [
            {"Item": "Ano base", "Valor": "2024 (limiares fixos em todos os anos)"},
            {"Item": "Anos fixos", "Valor": "2024 e 2025 – inalteráveis"},
            {"Item": "ICG", "Valor": "2·IGE + 0,5·IIG + IGF + IGQ + IRM; reescala 5,5183–43,3834 → 1–10; acima do teto = 10"},
            {"Item": "Domínio sem dado", "Valor": "igual ao ano anterior"},
            {"Item": "Não regressão", "Valor": "nenhum pixel fica abaixo do valor do ano anterior"},
            {"Item": "Origem dos dados", "Valor": os.path.basename(zip_path)},
        ],
        "notas": notas,
    }
    rel_path = os.path.join(pasta_cfg, f"relatorio_{ult}.json")
    json.dump(rel_cfg, open(rel_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    import relatorio
    relatorio.main(rel_path)
    sys.path.insert(0, AQUI)
    import gerar_painel
    gerar_painel.main(saida, os.path.join(pasta_cfg, f"icg_{ult}.json"), os.path.join(saida, "Painel_ICG.html"))

    # resumo legivel
    L = [f"# Atualização automática do ICG – {anos[0]} a {ult}\n",
         f"Origem: `{zip_path}` · executado em {t0:%d/%m/%Y %H:%M} · duração {datetime.datetime.now() - t0}\n",
         "Anos fixos (não recalculados): 2024 (base) e 2025.\n"]
    if ignorados:
        L.append(f"Pastas ignoradas no ZIP (anos fixos): {', '.join(map(str, ignorados))}.\n")
    for r in resumo:
        L.append(f"## {r['ano']}\n")
        if r["sem_pasta"]:
            L.append(f"Sem pasta no ZIP: todos os índices iguais a {r['ano'] - 1}.\n")
            continue
        for i in ["IGE", "IIG", "IGF", "IGQ", "IRM"]:
            if r["novos"][i]:
                L.append(f"- **{i}**: " + "; ".join(r["novos"][i]))
            else:
                L.append(f"- **{i}**: sem dados novos → igual a {r['ano'] - 1}")
        L.append("")
    L.append(f"Resultados: `ICG_AAAA/`, `{rel_cfg['planilha']}`, `{rel_cfg['texto']}`, `figuras/`, `Painel_ICG.html`.")
    open(os.path.join(saida, "Resumo_atualizacao.md"), "w", encoding="utf-8").write("\n".join(L))
    log(f"\nConcluido. Resultados em {saida}")
    return saida


def main():
    ap = argparse.ArgumentParser(description="Atualiza o ICG a partir de um ZIP com subpastas por ano.")
    ap.add_argument("zip", help="arquivo .zip (ou pasta) com subpastas 2026/, 2027/, ...")
    ap.add_argument("--saida", help="pasta de resultados (padrao: ICG_atualizacao ao lado do ZIP)")
    ap.add_argument("--ate", type=int, help="ultimo ano a gerar (anos sem pasta = iguais ao anterior)")
    ap.add_argument("--so-relatorio", action="store_true", help="reaproveita anos ja calculados na saida")
    a = ap.parse_args()
    atualizar(a.zip, a.saida, a.ate, a.so_relatorio)


if __name__ == "__main__":
    main()
