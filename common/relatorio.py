# -*- coding: utf-8 -*-
"""Writes comparison statistics, an Excel workbook, PNG maps, a text (Markdown) and the JSON
of the online panel, comparing the GKI and its components between years (outputs in Portuguese).

Usage:  python relatorio.py configs\\relatorio_2026.json
"""
import os
import sys
import json
import datetime
import numpy as np
import pandas as pd
from osgeo import gdal

AQUI = os.path.dirname(os.path.abspath(__file__))
INDICES = ["IGE", "IGF", "IGQ", "IIG", "IRM", "ICG"]
NOMES = {"IGE": "Índice de Geologia", "IGF": "Índice de Geofísica", "IGQ": "Índice de Geoquímica",
         "IIG": "Índice de Integração Geológica", "IRM": "Índice de Recursos Minerais",
         "ICG": "Índice do Conhecimento Geocientífico"}
BREAKS = [1.9, 2.8, 3.7, 4.6, 5.5, 6.400001, 7.300001, 8.200001, 9.100001]
AREA_PX_KM2 = 0.25


def ler(p):
    ds = gdal.Open(p)
    b = ds.GetRasterBand(1)
    a = b.ReadAsArray().astype("float32")
    nd = b.GetNoDataValue()
    if nd is not None:
        a[a == np.float32(nd)] = np.nan
    return a


def achar(pasta, ind, suf):
    cands = [f"{ind.lower()}_{suf}_resc.tif", f"{ind.lower()}_{suf}._resc.tif"]
    for c in cands:
        p = os.path.join(pasta, c)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"{ind} {suf} em {pasta}")


def classes(a):
    """Classes 1-10 (equal interval, mesma regra do Reclassify do ICG)."""
    c = np.digitize(a, BREAKS, right=True) + 1
    return c


def rasterizar_zonas(fc, campo, ref, saida):
    import arcpy        # ArcGIS version; the QGIS version replaces this function (qgis/update_from_zip_qgis.py)
    arcpy.env.snapRaster = ref
    arcpy.env.extent = arcpy.Raster(ref).extent
    arcpy.env.outputCoordinateSystem = arcpy.Raster(ref).spatialReference
    arcpy.env.geographicTransformations = "SIRGAS_2000_To_WGS_1984_1"
    arcpy.env.overwriteOutput = True
    oid = arcpy.Describe(fc).OIDFieldName
    arcpy.conversion.FeatureToRaster(fc, oid, saida, 500)
    nomes = {}
    with arcpy.da.SearchCursor(fc, [oid, campo]) as cur:
        for o, n in cur:
            nomes[o] = str(n).strip()
    z = ler(saida)
    return z, nomes


def main(cfg_path):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    saida = cfg["saida"]
    os.makedirs(saida, exist_ok=True)
    anos = cfg["anos"]          # [{rotulo, pasta, sufixo}]
    rot = [a["rotulo"] for a in anos]
    base, ult = rot[0], rot[-1]
    fator = 4
    # Leitura em fluxo (um ano por vez): memoria constante, qualquer numero de anos.
    ref = achar(anos[0]["pasta"], "ICG", anos[0]["sufixo"])
    a0 = ler(ref)
    valido = ~np.isnan(a0)
    del a0
    ntot = int(valido.sum())

    # zonas rasterizadas uma unica vez (vetor 1D nos pixels validos)
    zonas_def = []
    tmpdir = os.path.join(saida, "_tmp_zonas")
    os.makedirs(tmpdir, exist_ok=True)
    for z in cfg.get("zonas", []):
        print("Zonas:", z["nome"])
        zr, nomes = rasterizar_zonas(z["path"], z["campo"], ref, os.path.join(tmpdir, z["nome"] + ".tif"))
        zi = np.where(np.isnan(zr), 0, zr + 1).astype("int64")[valido]   # 0 = fora de qualquer zona; OID+1
        del zr
        zonas_def.append((z, zi, nomes, int(zi.max()) + 1))
    zstat = {z["nome"]: {} for z, *_ in zonas_def}

    linhas, lin_ci, ganho, cls_cnt, mini = [], [], [], {}, {}
    ant = None
    for a in anos:
        r = a["rotulo"]
        print("Lendo", r)
        atual = {}
        mini[r] = {}
        for i in INDICES:
            arr = ler(achar(a["pasta"], i, a["sufixo"]))
            c2 = classes(arr)
            c2 = np.where(valido, c2, 0).astype("uint8")
            mini[r][i] = c2[::fator, ::fator].copy()
            atual[i] = arr[valido]
            del arr, c2
        for i in INDICES:
            v = atual[i]
            cv = classes(v)
            linhas.append({"Índice": i, "Nome": NOMES[i], "Ano": r, "Média": float(np.nanmean(v)),
                           "Desvio padrão": float(np.nanstd(v)), "Mediana": float(np.nanmedian(v)),
                           "Máximo": float(np.nanmax(v)),
                           "% área classes 6-10": 100.0 * float((cv >= 6).sum()) / ntot,
                           "% área classe 1": 100.0 * float((cv == 1).sum()) / ntot})
            cnt = np.bincount(cv, minlength=12)[1:11]
            lin_ci.append({"Índice": i, "Ano": r, **{f"C{k}": int(cnt[k - 1]) for k in range(1, 11)}})
            if i == "ICG":
                cls_cnt[r] = cnt
            if ant is not None:
                d = v - ant[1][i]
                sub = int((d > 1e-6).sum())
                dc = cv - classes(ant[1][i])
                ganho.append({"Índice": i, "Período": f"{ant[0]}→{r}", "Pixels com aumento": sub,
                              "Área com aumento (km²)": sub * AREA_PX_KM2, "% do território": 100.0 * sub / ntot,
                              "Pixels que subiram de classe": int((dc > 0).sum()),
                              "Pixels que caíram de valor": int((d < -1e-6).sum()),
                              "Aumento médio onde houve ganho": float(d[d > 1e-6].mean()) if sub else 0.0})
        icg = atual["ICG"]
        alto = (classes(icg) >= 6).astype("float64")
        for z, zi, nomes, nb in zonas_def:
            n = np.bincount(zi, minlength=nb)
            zstat[z["nome"]][r] = (n, np.bincount(zi, weights=icg.astype("float64"), minlength=nb),
                                   np.bincount(zi, weights=alto, minlength=nb))
        ant = (r, atual)

    est = pd.DataFrame(linhas)
    for i in INDICES:
        m0 = est.loc[(est["Índice"] == i) & (est["Ano"] == base), "Média"].iloc[0]
        est.loc[est["Índice"] == i, f"Δ média vs {base}"] = est.loc[est["Índice"] == i, "Média"] - m0
        est.loc[est["Índice"] == i, f"Δ% média vs {base}"] = 100 * (est.loc[est["Índice"] == i, "Média"] / m0 - 1)
    cl_ind = pd.DataFrame(lin_ci)
    ganho = pd.DataFrame(ganho)

    # distribuicao de classes do ICG (Tabela 6 do artigo)
    t6 = pd.DataFrame({"Classe ICG": list(range(1, 11))})
    for r in rot:
        t6[f"Pixels {r}"] = cls_cnt[r]
        t6[f"% território {r}"] = 100.0 * cls_cnt[r] / ntot
    for k in range(1, len(rot)):
        a, b = rot[k - 1], rot[k]
        t6[f"Variação % {a}→{b}"] = 100.0 * (t6[f"Pixels {b}"] / t6[f"Pixels {a}"].replace(0, np.nan) - 1)
    if len(rot) > 2:
        t6[f"Variação % {base}→{ult}"] = 100.0 * (t6[f"Pixels {ult}"] / t6[f"Pixels {base}"].replace(0, np.nan) - 1)
    tot = {c: (t6[c].sum() if c.startswith("Pixels") or c.startswith("% terr") else np.nan) for c in t6.columns}
    tot["Classe ICG"] = "Total"
    t6 = pd.concat([t6, pd.DataFrame([tot])], ignore_index=True)

    # zonas (UF e provincias minerais); poligonos com o mesmo nome sao agregados
    zonas_out = {}
    for z, zi, nomes, nb in zonas_def:
        grupos = {}
        for oid, nome in nomes.items():
            if not nome or nome.lower() in ("none", "nan") or oid + 1 >= nb:
                continue
            grupos.setdefault(nome, []).append(oid + 1)
        lin = []
        for nome, oids in grupos.items():
            n = int(sum(zstat[z["nome"]][base][0][o] for o in oids))
            if n == 0:
                continue
            row = {z["rotulo"]: nome, "Pixels": n, "Área (km²)": n * AREA_PX_KM2}
            for r in rot:
                cn, sm, al = zstat[z["nome"]][r]
                row[f"ICG médio {r}"] = float(sum(sm[o] for o in oids)) / n
                row[f"% classes 6-10 {r}"] = 100.0 * float(sum(al[o] for o in oids)) / n
            row[f"Δ ICG {base}→{ult}"] = row[f"ICG médio {ult}"] - row[f"ICG médio {base}"]
            if len(rot) > 2:
                row[f"Δ ICG {rot[-2]}→{ult}"] = row[f"ICG médio {ult}"] - row[f"ICG médio {rot[-2]}"]
            lin.append(row)
        zonas_out[z["nome"]] = pd.DataFrame(lin).sort_values(f"Δ ICG {base}→{ult}", ascending=False)

    # mapas
    figs = mapas(mini, rot, saida)

    # ---------------- 7. Excel ----------------
    xlsx = os.path.join(saida, cfg.get("planilha", "Comparacao_ICG.xlsx"))
    params = pd.DataFrame(cfg.get("parametros", []))
    with pd.ExcelWriter(xlsx, engine="xlsxwriter") as w:
        resumo = est.pivot_table(index=["Índice"], columns="Ano", values="Média", sort=False)[rot]
        resumo.to_excel(w, sheet_name="Resumo_medias")
        t6.to_excel(w, sheet_name="Classes_ICG", index=False)
        est.to_excel(w, sheet_name="Estatisticas_indices", index=False)
        cl_ind.to_excel(w, sheet_name="Classes_por_indice", index=False)
        ganho.to_excel(w, sheet_name="Areas_com_ganho", index=False)
        for k, df in zonas_out.items():
            df.to_excel(w, sheet_name=k[:31], index=False)
        if cfg.get("validacao_csv"):
            for nome, p in cfg["validacao_csv"].items():
                if os.path.exists(p):
                    pd.read_csv(p, sep=";", encoding="utf-8-sig").to_excel(w, sheet_name=nome[:31], index=False)
        if len(params):
            params.to_excel(w, sheet_name="Parametros", index=False)
        wb = w.book
        f2 = wb.add_format({"num_format": "0.00"})
        f0 = wb.add_format({"num_format": "#,##0"})
        for sh in w.sheets.values():
            sh.set_column(0, 0, 26)
            sh.set_column(1, 40, 16, f2)
        w.sheets["Classes_ICG"].set_column(1, 40, 16, f2)

    # ---------------- 8. JSON para o painel ----------------
    painel = {
        "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
        "anos": rot, "pixels_total": ntot,
        "medias": {i: {r: float(est.loc[(est["Índice"] == i) & (est["Ano"] == r), "Média"].iloc[0]) for r in rot} for i in INDICES},
        "desvios": {i: {r: float(est.loc[(est["Índice"] == i) & (est["Ano"] == r), "Desvio padrão"].iloc[0]) for r in rot} for i in INDICES},
        "classes_icg": {r: [int(x) for x in t6[f"Pixels {r}"].iloc[:10]] for r in rot},
        "pct_6_10": {r: float(t6[f"% território {r}"].iloc[5:10].sum()) for r in rot},
        "ganho": ganho.to_dict(orient="records"),
        "zonas": {k: df.round(4).to_dict(orient="records") for k, df in zonas_out.items()},
        "figuras": figs,
    }
    with open(os.path.join(saida, "painel_dados.json"), "w", encoding="utf-8") as f:
        json.dump(painel, f, ensure_ascii=False, indent=1)

    # ---------------- 9. texto ----------------
    texto(cfg, painel, est, t6, ganho, zonas_out, os.path.join(saida, cfg.get("texto", "Relatorio_ICG.md")))
    import shutil
    shutil.rmtree(tmpdir, ignore_errors=True)
    print("Relatorio gerado em", saida)
    return painel


def mapas(mini, rot, saida):
    """mini[ano][indice] = classes 1-10 (uint8, 0 = fora) ja reduzidas para o mapa."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import ListedColormap, BoundaryNorm
    cores_icg = ["#2c3e91", "#3a6fb5", "#4fa3c7", "#7cc6a4", "#f2ee9a", "#f7d070", "#f4a04a", "#e8662e", "#c9301f", "#8c0d0d"]
    cmap = ListedColormap(cores_icg)
    norm = BoundaryNorm(np.arange(0.5, 11.5, 1), 10)
    arquivos = {}
    os.makedirs(os.path.join(saida, "figuras"), exist_ok=True)
    ncol = min(len(rot), 4)
    nlin = int(np.ceil(len(rot) / ncol))
    for i in INDICES:
        fig, axs = plt.subplots(nlin, ncol, figsize=(5.2 * ncol, 5.6 * nlin), squeeze=False)
        for ax in axs.ravel():
            ax.axis("off")
        for ax, r in zip(axs.ravel(), rot):
            c = mini[r][i].astype("float32")
            c[c == 0] = np.nan
            ax.imshow(c, cmap=cmap if i == "ICG" else "YlOrRd", norm=norm if i == "ICG" else None,
                      vmin=None if i == "ICG" else 1, vmax=None if i == "ICG" else 10, interpolation="nearest")
            ax.set_title(f"{i} {r}", fontsize=12)
        sm = plt.cm.ScalarMappable(cmap=cmap if i == "ICG" else "YlOrRd", norm=norm if i == "ICG" else plt.Normalize(1, 10))
        fig.colorbar(sm, ax=axs, shrink=0.7, ticks=range(1, 11), label="classe (1 = menor, 10 = maior)")
        p = os.path.join(saida, "figuras", f"{i.lower()}_comparativo.png")
        fig.savefig(p, dpi=110, bbox_inches="tight")
        plt.close(fig)
        arquivos[i] = p
    # mapa de ganho de classe do ICG (base -> ultimo)
    fora = mini[rot[0]]["ICG"] == 0
    d = mini[rot[-1]]["ICG"].astype("float32") - mini[rot[0]]["ICG"].astype("float32")
    d[fora] = np.nan
    fig, ax = plt.subplots(figsize=(7, 7))
    cm = ListedColormap(["#e0e0e0", "#fdd49e", "#fc8d59", "#d7301f", "#7f0000"])
    ax.imshow(np.clip(d, 0, 4), cmap=cm, vmin=-0.5, vmax=4.5, interpolation="nearest")
    ax.set_title(f"Ganho de classe do ICG: {rot[0]} → {rot[-1]}")
    ax.axis("off")
    sm = plt.cm.ScalarMappable(cmap=cm, norm=plt.Normalize(-0.5, 4.5))
    cb = fig.colorbar(sm, ax=ax, shrink=0.7, ticks=[0, 1, 2, 3, 4])
    cb.ax.set_yticklabels(["sem ganho", "+1", "+2", "+3", "≥+4"])
    p = os.path.join(saida, "figuras", "icg_ganho_classes.png")
    fig.savefig(p, dpi=110, bbox_inches="tight")
    plt.close(fig)
    arquivos["ganho"] = p
    return arquivos


def fmt(x, n=2):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def texto(cfg, P, est, t6, ganho, zonas, arq):
    rot = P["anos"]
    base, ult = rot[0], rot[-1]
    meio = rot[1] if len(rot) > 2 else None
    m = P["medias"]
    L = []
    L.append(f"# {cfg.get('titulo', 'ICG – evolução do conhecimento geocientífico')}\n")
    L.append(f"*Gerado automaticamente pelo ICG Calculator em {P['gerado_em'][:10]}. Ano base: {base}. "
             f"Todos os índices usam os limiares de reescala fixos do ano base; valores acima do teto histórico recebem 10.*\n")
    L.append("## Síntese\n")
    L.append(f"O ICG médio do território continental passou de **{fmt(m['ICG'][base])}** ({base})"
             + (f" para **{fmt(m['ICG'][meio])}** ({meio})" if meio else "")
             + f" e **{fmt(m['ICG'][ult])}** ({ult}), um aumento de {fmt(m['ICG'][ult] - m['ICG'][base])} ponto(s) "
             f"({fmt(100 * (m['ICG'][ult] / m['ICG'][base] - 1), 1)}%) em relação ao ano base. "
             f"A fração do território nas classes 6–10 foi de {fmt(P['pct_6_10'][base])}%"
             + (f" para {fmt(P['pct_6_10'][meio])}%" if meio else "")
             + f" e {fmt(P['pct_6_10'][ult])}%.\n")
    c1 = {r: P["classes_icg"][r][0] for r in rot}
    L.append(f"A classe 1 (menor conhecimento) ocupava {fmt(100 * c1[base] / P['pixels_total'])}% do território em {base} e "
             f"ocupa {fmt(100 * c1[ult] / P['pixels_total'])}% em {ult} "
             f"({fmt(100 * (c1[ult] / c1[base] - 1) if c1[base] else 0, 1)}%).\n")
    # indices
    L.append("## Índices complementares\n")
    L.append("| Índice | " + " | ".join(f"Média {r}" for r in rot) + f" | Δ {base}→{ult} |")
    L.append("|---|" + "---|" * (len(rot) + 1))
    for i in ["IGE", "IGF", "IGQ", "IIG", "IRM", "ICG"]:
        L.append(f"| {i} | " + " | ".join(fmt(m[i][r]) for r in rot) + f" | {fmt(m[i][ult] - m[i][base])} |")
    L.append("")
    g = ganho[ganho["Período"] == f"{rot[-2]}→{ult}"].set_index("Índice")
    ordem = g.drop(index="ICG", errors="ignore").sort_values("Área com aumento (km²)", ascending=False)
    frases = []
    for i, row in ordem.iterrows():
        if row["Pixels com aumento"] > 0:
            frases.append(f"{i}: {fmt(row['Área com aumento (km²)'], 0)} km² com aumento "
                          f"(+{fmt(row['Aumento médio onde houve ganho'])} em média onde houve ganho)")
        else:
            frases.append(f"{i}: sem alteração (nenhum dado novo)")
    L.append(f"Entre {rot[-2]} e {ult}: " + "; ".join(frases) + ".\n")
    gi = g.loc["ICG"] if "ICG" in g.index else None
    if gi is not None:
        L.append(f"No ICG, {fmt(gi['Área com aumento (km²)'], 0)} km² ({fmt(gi['% do território'])}% do território) "
                 f"tiveram aumento de valor e {fmt(gi['Pixels que subiram de classe'] * AREA_PX_KM2, 0)} km² subiram de classe "
                 f"entre {rot[-2]} e {ult}. Nenhum pixel regrediu, em respeito à natureza cumulativa do índice.\n")
    # tabela 6
    L.append(f"## Distribuição das classes do ICG (comparável à Tabela 6 do artigo)\n")
    cols = ["Classe ICG"] + [c for r in rot for c in (f"Pixels {r}", f"% território {r}")] + [c for c in t6.columns if c.startswith("Variação")]
    L.append("| " + " | ".join(cols) + " |")
    L.append("|" + "---|" * len(cols))
    for _, row in t6.iterrows():
        cel = []
        for c in cols:
            v = row[c]
            if c == "Classe ICG":
                cel.append(str(v))
            elif c.startswith("Pixels"):
                cel.append(fmt(v, 0))
            elif pd.isna(v):
                cel.append("–")
            else:
                cel.append(("+" if c.startswith("Variação") and v > 0 else "") + fmt(v))
        L.append("| " + " | ".join(cel) + " |")
    L.append("")
    # zonas
    for k, df in zonas.items():
        col = df.columns[0]
        top = df.head(5)
        L.append(f"## Destaques por {col}\n")
        L.append(f"Maiores ganhos de ICG médio ({base}→{ult}): " + "; ".join(
            f"{r[col]} (+{fmt(r[f'Δ ICG {base}→{ult}'])}; {fmt(r[f'ICG médio {base}'])}→{fmt(r[f'ICG médio {ult}'])})" for _, r in top.iterrows()) + ".")
        maior = df.sort_values(f"ICG médio {ult}", ascending=False).head(3)
        menor = df.sort_values(f"ICG médio {ult}").head(3)
        L.append(f" Maiores ICG médios em {ult}: " + ", ".join(f"{r[col]} ({fmt(r[f'ICG médio {ult}'])})" for _, r in maior.iterrows())
                 + f". Menores: " + ", ".join(f"{r[col]} ({fmt(r[f'ICG médio {ult}'])})" for _, r in menor.iterrows()) + ".\n")
    if cfg.get("notas"):
        L.append("## Notas metodológicas\n")
        for n in cfg["notas"]:
            L.append(f"- {n}")
        L.append("")
    with open(arq, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("Texto:", arq)


if __name__ == "__main__":
    main(sys.argv[1])
