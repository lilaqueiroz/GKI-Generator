# -*- coding: utf-8 -*-
"""PDF report 'GKI evolution since the 2024 baseline' (content of Painel_ICG; text in Portuguese).
Reads painel_dados.json, draws the charts and an HTML page, and prints it to PDF with Edge (headless).
Usage: python relatorio_evolucao_2026.py   (ArcGIS Pro Python)
"""
import os
import sys
import json
import subprocess
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import gki_figure_2026 as g

RES = r"C:\YOUR_PATH\ICG BR\ICG_2026\ICG_26_resultados"
FIG = os.path.join(RES, "figuras")
TMP = os.path.join(RES, "figuras", "_relatorio")
PDF = os.path.join(RES, "Relatorio_Evolucao_ICG_2024_2026.pdf")
LOGO_AZUL = os.path.join(AQUI, "identidade", "sgb_logo_azul.png")      # SGB logos: not in the repository
LOGO_BRANCO = os.path.join(AQUI, "identidade", "sgb_logo_branco.png")
AUTORIA = "Lila Queiroz (GEREMI-SA)"
CITACAO_JGSB = ("Queiroz, L. C.; Almeida, R. C.; Gaia, S. S.; Ferreira, M. V. (2026). The Geoscientific Knowledge Index (GKI): "
                "a composite indicator for mapping geoscience data density in Brazil. "
                "<i>Journal of the Geological Survey of Brazil</i>, 9(SI3). https://doi.org/10.29396/jgsb.2026.v9.SI3.11")
CITACAO_2022 = ("Queiroz, L. C.; Marinho, M. S.; Abram, M. B.; Pinto, L. G. R.; Moreira, A. P. C. (2022). "
                "Mapeamento da densidade do conhecimento geocientífico do Brasil: novo indicador para disponibilidade "
                "de informações georreferenciadas. In: X Simpósio Brasileiro de Exploração Mineral, Ouro Preto. ADIMB.")

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
plt.rcParams["font.family"] = "Arial"

D = json.load(open(os.path.join(RES, "painel_dados.json"), encoding="utf-8"))
ANOS = D["anos"]                       # ['2024', '2025', '2026']
ROT = {"2024": "2024", "2025": "2025", "2026": "2026"}
COR = {"2024": "#b8c2cc", "2025": "#6f9fd8", "2026": "#1f3a5f"}
IND = ["IGE", "IIG", "IGF", "IGQ", "IRM", "ICG"]
NOME = {"IGE": "Geologia", "IIG": "Integração Geológica", "IGF": "Geofísica", "IGQ": "Geoquímica",
        "IRM": "Recursos Minerais", "ICG": "Conhecimento Geocientífico"}
PX_KM2 = 0.25


def br(x, n=2):
    return f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def graficos():
    os.makedirs(TMP, exist_ok=True)
    # 1. medias por indice
    fig, ax = plt.subplots(figsize=(7.2, 2.9))
    x = np.arange(len(IND)); w = 0.26
    for i, a in enumerate(ANOS):
        v = [D["medias"][k][a] for k in IND]
        b = ax.bar(x + (i - 1) * w, v, w, color=COR[a], label=ROT[a])
        if a == "2026":
            for xx, vv in zip(x + (i - 1) * w, v):
                ax.text(xx, vv + 0.08, br(vv), ha="center", va="bottom", fontsize=7.5, color="#1f3a5f")
    ax.set_xticks(x); ax.set_xticklabels(IND, fontsize=9.5)
    ax.set_ylabel("Média (1–10)", fontsize=9); ax.set_ylim(0, 5.3)
    ax.spines[["top", "right"]].set_visible(False); ax.tick_params(labelsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, ncol=3, loc="upper left")
    ax.grid(axis="y", color="#e5e9ef", lw=0.6); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(os.path.join(TMP, "medias.png"), dpi=250); plt.close(fig)

    # 2. classes do ICG (% do territorio)
    fig, ax = plt.subplots(figsize=(7.2, 2.7))
    x = np.arange(1, 11)
    for i, a in enumerate(ANOS):
        c = np.array(D["classes_icg"][a], float); p = c / c.sum() * 100
        ax.bar(x + (i - 1) * w, p, w, color=COR[a], label=ROT[a])
    ax.set_xticks(x); ax.set_xlabel("Classe do ICG", fontsize=9); ax.set_ylabel("% do território", fontsize=9)
    ax.spines[["top", "right"]].set_visible(False); ax.tick_params(labelsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, ncol=3)
    ax.grid(axis="y", color="#e5e9ef", lw=0.6); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(os.path.join(TMP, "classes.png"), dpi=250); plt.close(fig)

    # 3. barra empilhada de classes (faixa colorida com a rampa do ICG)
    fig, ax = plt.subplots(figsize=(7.2, 1.35))
    cores = [g.CM_GKI(i / 9) for i in range(10)]
    for j, a in enumerate(ANOS[::-1]):
        c = np.array(D["classes_icg"][a], float); p = c / c.sum() * 100; left = 0
        for k in range(10):
            ax.barh(j, p[k], left=left, color=cores[k], edgecolor="white", lw=0.4)
            if p[k] > 4.5:
                ax.text(left + p[k] / 2, j, f"{p[k]:.0f}%", ha="center", va="center", fontsize=7,
                        color="white" if k in (0, 1, 9) else "#222")
            left += p[k]
    ax.set_yticks(range(3)); ax.set_yticklabels([ROT[a] for a in ANOS[::-1]], fontsize=8.5)
    ax.set_xlim(0, 100); ax.set_xticks([]); ax.spines[:].set_visible(False)
    fig.tight_layout(); fig.savefig(os.path.join(TMP, "faixa_classes.png"), dpi=250); plt.close(fig)


def tabela(linhas, cab, classe=""):
    h = f'<table class="{classe}"><tr>' + "".join(f"<th>{c}</th>" for c in cab) + "</tr>"
    for l in linhas:
        h += "<tr>" + "".join(f"<td>{c}</td>" for c in l) + "</tr>"
    return h + "</table>"


def delta(v):
    cls = "pos" if v > 0.0005 else "zero"
    return f'<span class="{cls}">{"+" if v > 0.0005 else ""}{br(v)}</span>'


def html():
    m = D["medias"]; cl = D["classes_icg"]
    pct = {a: np.array(cl[a], float) / np.sum(cl[a]) * 100 for a in ANOS}
    gan = {(r["Índice"], r["Período"]): r for r in D["ganho"]}
    g26 = gan[("ICG", "2025→2026")]
    sub = lambda a: sum(pct[a][2:4])  # classes 2 e 3 (indices 1,2)
    c23 = {a: pct[a][1] + pct[a][2] for a in ANOS}
    data_ger = D["gerado_em"][:10].split("-"); data_ger = f"{data_ger[2]}/{data_ger[1]}/{data_ger[0]}"

    # tabela medias e desvios
    lin = []
    for k in IND:
        lin.append([f"<b>{k}</b> <span class='mut'>{NOME[k]}</span>"] +
                   [f"{br(m[k][a])} <span class='mut'>± {br(D['desvios'][k][a])}</span>" for a in ANOS] +
                   [delta(m[k]["2026"] - m[k]["2024"]), delta(m[k]["2026"] - m["ICG"]["2026"] * 0 - m[k]["2025"])])
    t_medias = tabela(lin, ["Índice", "2024", "2025", "2026", "Δ 2024→2026", "Δ 2025→2026"])

    lin = []
    for k in IND:
        for per in ("2024→2025", "2025→2026"):
            r = gan[(k, per)]
            lin.append([f"<b>{k}</b>", per.replace("2025", "2025"), br(r["Área com aumento (km²)"], 0),
                        br(r["% do território"], 1) + "%", br(r["Pixels que subiram de classe"] * PX_KM2, 0),
                        br(r["Aumento médio onde houve ganho"]), str(r["Pixels que caíram de valor"])])
    t_ganho = tabela(lin, ["Índice", "Período", "Área com aumento (km²)", "% território",
                           "Área que subiu de classe (km²)", "Ganho médio", "Pixels que caíram"], "small")

    lin = [[f"<b>{c}</b>"] + [br(pct[a][c - 1], 1) + "%" for a in ANOS] for c in range(1, 11)]
    lin.append(["<b>6–10</b>"] + [f"<b>{br(D['pct_6_10'][a], 1)}%</b>" for a in ANOS])
    t_classes = tabela(lin, ["Classe", "2024", "2025", "2026"], "small narrow")

    def zona(lista, chave, fs):
        lin = []
        for r in sorted(lista, key=lambda r: -r["ICG médio 2026"]):
            lin.append([r[chave], br(r["Área (km²)"], 0), br(r["ICG médio 2024"]), br(r["ICG médio 2025"]),
                        f"<b>{br(r['ICG médio 2026'])}</b>", br(r["% classes 6-10 2026"], 1) + "%",
                        delta(r["Δ ICG 2024→2026"]), delta(r["Δ ICG 2025→2026"])])
        return tabela(lin, [chave.replace("Província mineral", "Província"), "Área (km²)", "ICG 2024", "ICG 2025",
                            "ICG 2026", "% cl. 6–10 (2026)", "Δ 2024→26", "Δ 2025→26"], fs)
    t_uf = zona(D["zonas"]["UF"], "UF", "small")
    t_pr = zona(D["zonas"]["Provincias_minerais"], "Província mineral", "tiny")

    def fig(p):
        if not os.path.exists(p):           # optional files (e.g. SGB logos) may be missing
            return "data:image/gif;base64,R0lGODlhAQABAAAAACw="
        return "file:///" + p.replace("\\", "/").replace(" ", "%20")

    css = """
@page { size: A4; margin: 13mm 13mm 17mm 13mm; }
.rodape { position: fixed; bottom: -11mm; left: 0; right: 0; height: 8mm; display: flex; align-items: center; justify-content: space-between; border-top: 1px solid #dfe6ee; padding-top: 1.5mm; }
.rodape img { height: 6.5mm; width: auto; opacity: .9; }
.rodape span { font-size: 7.4pt; color: #7d8b99; }
.sobre p { margin: 1.5mm 0; text-align: justify; }
.cit { font-size: 8.8pt; border-left: 3px solid #f2c14e; padding: 2mm 3mm; background: #fffaf0; margin: 2mm 0; }
.ficha td:first-child { width: 42mm; color: #55657a; } .ficha td { text-align: left; font-size: 9pt; }

* { box-sizing: border-box; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.6pt; color: #1e2a36; margin: 0; line-height: 1.38; }
.band { background: linear-gradient(120deg, #1f3a5f 0%, #2e5b8f 60%, #3c7bb5 100%); color: #fff; padding: 7mm 8mm 6mm; border-radius: 3mm; }
.band h1 { margin: 0; font-size: 21pt; letter-spacing: .2px; }
.band .s { font-size: 10pt; opacity: .92; margin-top: 1.5mm; }
.band .f { font-family: Consolas, monospace; font-size: 9.5pt; margin-top: 2.5mm; background: rgba(255,255,255,.14); display: inline-block; padding: 1mm 3mm; border-radius: 2mm; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 4mm 0 2mm; }
.k { border: 1px solid #d7e0ea; border-radius: 2.5mm; padding: 3mm 3.5mm; background: #f7f9fc; }
.k .v { font-size: 17pt; font-weight: 700; color: #1f3a5f; line-height: 1.1; }
.k .l { font-size: 8.3pt; color: #55657a; margin-top: 1mm; }
.k .d { font-size: 8.5pt; color: #1b7f4b; font-weight: 600; }
h2 { font-size: 13pt; color: #1f3a5f; margin: 5mm 0 2mm; padding-bottom: 1mm; border-bottom: 2px solid #3c7bb5; }
h3 { font-size: 10.5pt; color: #2e5b8f; margin: 3mm 0 1.5mm; }
table { border-collapse: collapse; width: 100%; margin: 1.5mm 0 2mm; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #1f3a5f; color: #fff; font-weight: 600; padding: 1.3mm 1.6mm; font-size: 8.6pt; text-align: center; }
td { padding: 1.1mm 1.6mm; border-bottom: 1px solid #e3e9f0; text-align: right; font-size: 8.8pt; }
td:first-child { text-align: left; }
tr:nth-child(even) td { background: #f6f8fb; }
table.small td { font-size: 8.2pt; padding: .8mm 1.4mm; } table.small th { font-size: 8pt; }
table.tiny td { font-size: 7.2pt; padding: .25mm 1.2mm; line-height: 1.25; } table.tiny th { font-size: 7.4pt; padding: .9mm 1.2mm; }
table.narrow { width: 100%; }
.mut { color: #7a8796; font-size: 7.8pt; }
.pos { color: #1b7f4b; font-weight: 600; } .zero { color: #9aa5b1; }
.msg { display: grid; grid-template-columns: 1fr 1fr; gap: 2.5mm; }
.m { border-left: 3px solid #3c7bb5; background: #f4f7fb; padding: 2mm 3mm; border-radius: 0 2mm 2mm 0; font-size: 8.9pt; }
.m b { color: #1f3a5f; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 3mm; align-items: start; }
.grid3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 2mm; }
img { max-width: 100%; display: block; }
.cap { font-size: 8pt; color: #66788a; margin-top: 1mm; text-align: center; }
.pb { page-break-before: always; }
.box { background: #fff8e6; border: 1px solid #f0d9a0; border-radius: 2mm; padding: 2.5mm 3.5mm; font-size: 8.7pt; }
.method { background: #f4f7fb; border-radius: 2mm; padding: 2.5mm 3.5mm; font-size: 8.7pt; }
ul { margin: 1mm 0; padding-left: 5mm; } li { margin-bottom: .8mm; }
.foot { font-size: 7.8pt; color: #8090a0; margin-top: 3mm; }
"""
    k_icg = m["ICG"]
    h = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Relatório ICG 2026</title>
<style>{css}</style></head><body>



<div class="sobre">
<h2 style="margin-top:0">Sobre o Índice do Conhecimento Geocientífico (ICG)</h2>
<p>O <b>ICG</b> (<i>Geoscientific Knowledge Index – GKI</i>) é um indicador estratégico do Serviço Geológico do Brasil (SGB). Ele mede a
<b>densidade espacial da informação geocientífica</b> disponível no território continental brasileiro, numa grade de 500 m.
O índice combina cinco componentes complementares, cada um reescalado de 1 a 10:</p>
<table class="small"><tr><th>Componente</th><th>O que mede</th><th>Peso</th></tr>
<tr><td><b>IGE</b> – Geologia</td><td style="text-align:left">Cartografia geológica publicada, ponderada pela escala (1:25.000 a 1:2.500.000)</td><td>2</td></tr>
<tr><td><b>IIG</b> – Integração Geológica</td><td style="text-align:left">Mapas estaduais, folhas geológico-geofísicas e produtos ARIM</td><td>0,5</td></tr>
<tr><td><b>IGF</b> – Geofísica</td><td style="text-align:left">Aerolevantamentos, gravimetria, magnetotelúrica, sísmica 2D/3D e hiperespectral</td><td>1</td></tr>
<tr><td><b>IGQ</b> – Geoquímica</td><td style="text-align:left">Densidade de amostras geoquímicas</td><td>1</td></tr>
<tr><td><b>IRM</b> – Recursos Minerais</td><td style="text-align:left">Avaliações de recursos minerais (DEREM)</td><td>1</td></tr></table>
<p>A metodologia segue as diretrizes internacionais para índices compostos: arcabouço teórico, seleção dos dados, padronização,
normalização e ponderação, e integração e validação. Desde 2026, o cálculo usa os <b>limiares fixos do ano base 2024</b> e a regra de
<b>não regressão</b>, o que torna os anos diretamente comparáveis. Os anos 2024 e 2025 são fixos; cada novo ano soma os dados publicados ao acervo anterior.</p>
<h3>Como citar</h3>
<div class="cit">{CITACAO_JGSB}</div>
<div class="cit">{CITACAO_2022}</div>
<h3>Ficha técnica</h3>
<table class="ficha">
<tr><td>Autoria</td><td><b>{AUTORIA}</b></td></tr>
<tr><td>Instituição</td><td>Serviço Geológico do Brasil (SGB-CPRM)</td></tr>
<tr><td>Data de geração</td><td>{data_ger}</td></tr>
<tr><td>Base de cálculo</td><td>Grade de 500 m · Projeção Policônica, SIRGAS 2000, MC −51° · {br(D['pixels_total'],0)} pixels</td></tr>
<tr><td>Ferramenta</td><td>GKI Generator (ICG Calculator 2026), ArcGIS Pro + Python</td></tr>
</table>
</div>

<div class="pb"></div>
<div class="band">
  <h1>Índice do Conhecimento Geocientífico – ICG 2026</h1>
  <div class="s">Evolução em relação ao ano base 2024 (limiares fixos) · 2024 e 2025 são anos fixos · gerado em {data_ger}</div>
  <div class="f">ICG = 2·IGE + 0,5·IIG + IGF + IGQ + IRM</div>
</div>

<div class="kpis">
  <div class="k"><div class="v">{br(k_icg['2026'])}</div><div class="l">ICG médio 2026</div>
    <div class="d">+{br(k_icg['2026']-k_icg['2024'])} desde 2024 (+{br((k_icg['2026']/k_icg['2024']-1)*100,1)}%)</div></div>
  <div class="k"><div class="v">{br(D['pct_6_10']['2026'],1)}%</div><div class="l">território nas classes 6–10</div>
    <div class="d">{br(D['pct_6_10']['2024'],1)}% em 2024 · {br(D['pct_6_10']['2025'],1)}% em 2025</div></div>
  <div class="k"><div class="v">{br(g26['Área com aumento (km²)']/1e6,2)} mi km²</div><div class="l">área com ganho no ICG em 2026</div>
    <div class="d">{br(g26['% do território'],1)}% do território · nenhum pixel caiu</div></div>
  <div class="k"><div class="v">{br(pct['2026'][0],2)}%</div><div class="l">território na classe 1</div>
    <div class="d">era {br(pct['2024'][0],1)}% em 2024</div></div>
</div>

<h2>Médias dos índices (escala 1–10)</h2>
<img src="{fig(os.path.join(TMP,'medias.png'))}" style="width:165mm;margin:0 auto">
{t_medias}

<h2 class="pb">Principais mensagens</h2>
<div class="msg">
 <div class="m"><b>1. Crescimento cumulativo, sem retrocesso.</b> O ICG médio subiu +{br(k_icg['2026']-k_icg['2024'])} (+{br((k_icg['2026']/k_icg['2024']-1)*100,1)}%) entre 2024 e 2026, e as classes 6–10 foram de {br(D['pct_6_10']['2024'],1)}% para {br(D['pct_6_10']['2026'],1)}% do território. Nenhum pixel regrediu.</div>
 <div class="m"><b>2. 2025 foi estrutural, 2026 é localizado.</b> Em 2025, quase 100% do território ganhou valor (mapa 1:2,5M e DEREM). Em 2026, o ganho cobre {br(g26['% do território'],1)}% ({br(g26['Área com aumento (km²)']/1e6,2)} mi km²); {br(g26['Pixels que subiram de classe']*PX_KM2/1e3,0)} mil km² mudaram de classe.</div>
 <div class="m"><b>3. A classe 1 praticamente desapareceu:</b> {br(pct['2024'][0],1)}% em 2024 e {br(pct['2026'][0],2)}% em 2026. O desafio agora são as classes 2–3 ({br(c23['2026'],0)}% do território), concentradas na Amazônia.</div>
 <div class="m"><b>4. O IRM é o motor de 2026.</b> As 17 entregas do DEREM elevaram o IRM em 1,05 mi km² (12,2%), com +1,31 em média onde avançou. O IRM médio foi de {br(m['IRM']['2024'])} para {br(m['IRM']['2026'])}, o maior avanço entre os complementares.</div>
 <div class="m"><b>5. IGE: pouca área, alta intensidade.</b> As 17 cartas de 2026 (13 em 1:100.000 e 4 em 1:25.000) cobrem só 0,45% do território, mas somam +2,41 ao IGE onde incidem.</div>
 <div class="m"><b>6. Geofísica e geoquímica avançam devagar.</b> IGF: +6,6% do território (3 aerolevantamentos, 289 estações gravimétricas e MT). IGQ: +4,3% com 8.390 amostras; é a menor média ({br(m['IGQ']['2026'])}).</div>
 <div class="m"><b>7. A integração (IIG) está estagnada desde 2024.</b> Não houve produto novo. Cada mapa estadual ou ARIM eleva o ICG diretamente (peso 0,5).</div>
 <div class="m"><b>8. Por que 2026 parece 2025.</b> Cada ponto na soma vale cerca de 0,24 no ICG (limiares 5,52–43,38). Só cerca de 1% do país ganhou mais de 0,5, o que se nota no mapa.</div>
</div>

<h2>Mapa do ICG 2026</h2>
<img src="{fig(os.path.join(FIG,'icg_2026.png'))}" style="width:132mm;margin:0 auto">
<div class="cap">ICG 2026: rampa Multipart (ArcGIS Pro), Percent Clip 0,5%/0,5%, gamma 1,0.</div>

<div class="pb"></div>
<h2>Índices complementares 2026</h2>
<div class="grid3">
 <div><img src="{fig(os.path.join(FIG,'ige_2026.png'))}"></div>
 <div><img src="{fig(os.path.join(FIG,'iig_2026.png'))}"></div>
 <div><img src="{fig(os.path.join(FIG,'igf_2026.png'))}"></div>
 <div><img src="{fig(os.path.join(FIG,'igq_2026.png'))}"></div>
 <div><img src="{fig(os.path.join(FIG,'irm_2026.png'))}"></div>
 <div class="method" style="font-size:8pt"><b>Simbologia dos índices complementares</b><br>
   Stretch Min–Máx (mín 1, máx 10, estatísticas personalizadas), rampa sequencial vermelha, gamma 1,0,
   NoData transparente, DRA desligado.<br><br>
   <b>Ano base 2024:</b> os limiares de reescala são sempre os de 2024. Valores acima do teto histórico recebem 10.
   Nenhum pixel pode cair em relação ao ano anterior.</div>
</div>

<h2>Distribuição das classes do ICG</h2>
<img src="{fig(os.path.join(TMP,'faixa_classes.png'))}">
<div class="grid2">
  <div><img src="{fig(os.path.join(TMP,'classes.png'))}"></div>
  <div>{t_classes}</div>
</div>

<h2 class="pb">Onde houve ganho</h2>
<div class="grid2" style="width:165mm;margin:0 auto">
  <div><img src="{fig(os.path.join(FIG,'icg_ganho_classes.png'))}"><div class="cap">Ganho de classe do ICG, 2024 → 2026</div></div>
  <div><img src="{fig(r'C:/YOUR_PATH/ICG BR/ICG_2026/PDAC/GKI_diferenca_2025_2026.png')}"><div class="cap">Ganho de valor do ICG, 2025 → 2026</div></div>
</div>
{t_ganho}

<h2 class="pb">Unidades da Federação</h2>
<div class="msg" style="margin-bottom:2mm">
 <div class="m"><b>Maiores avanços 2024→2026:</b> MS (+0,97), SP (+0,85), GO (+0,77), AC (+0,76) e PR (+0,72).<br>
   <b>Só em 2026:</b> MS (+0,27), TO (+0,22), GO (+0,16), RR (+0,15) e SC (+0,14), a fronteira de expansão no Centro-Oeste e no Norte.</div>
 <div class="m"><b>ICG mais alto:</b> PB (7,12), RN (7,09) e PE (6,45), no Nordeste cristalino.<br>
   <b>ICG mais baixo:</b> AC (2,16), AM (2,87) e PA (3,56). A Amazônia continua sendo a principal lacuna.</div>
</div>
{t_uf}

<h2 class="pb">Províncias minerais</h2>
<div class="msg" style="margin-bottom:2mm">
 <div class="m"><b>Maiores avanços 2024→2026:</b> Dianópolis-Natividade (+1,03), Gurupi (+0,84), Vale do Ribeira (+0,83), Vale do Curaçá (+0,82) e Arenópolis (+0,76).<br>
   <b>Só em 2026:</b> Dianópolis-Natividade (+0,51), Surumu (+0,39), Porto Nacional (+0,39) e Niquelândia-Barro Alto (+0,26).</div>
 <div class="m"><b>ICG mais alto:</b> São Gabriel (8,37), Vale do Ribeira (8,36) e Seridó (7,87).<br>
   <b>ICG mais baixo:</b> Paragominas (3,37), Evaporítica Amazônica (3,87) e Parima (3,93): potencial reconhecido, pouco conhecimento de base.</div>
</div>
{t_pr}

<h2 class="pb">Implicações para o planejamento</h2>
<ul>
 <li><b>Priorizar a Amazônia ocidental e setentrional</b> (AC, AM, PA, RR e as províncias Parima e Evaporítica Amazônica) com mapeamento 1:250.000/1:100.000 e aerogeofísica. Ali cada produto novo leva pixels das classes 2–3 para 4–5.</li>
 <li><b>Retomar os produtos de integração (IIG):</b> é o caminho mais barato para elevar o ICG em grandes áreas.</li>
 <li><b>Ampliar a densidade geoquímica regional:</b> o IGQ é o índice mais fraco e ganha pouco com campanhas pontuais.</li>
 <li><b>Manter o fluxo do DEREM:</b> o IRM respondeu por mais da metade da área com ganho em 2026.</li>
</ul>

<h2>Ressalvas</h2>
<div class="box"><ul>
 <li>Há ruído numérico de até 0,006 em 12 pixels do IGF 2025, sem efeito nas classes nem nas médias.</li>
 <li>2024 e 2025 são anos fixos e protegidos (MD5 e somente leitura). As próximas atualizações partem deles e usam sempre os limiares de 2024.</li>
</ul></div>

<div class="foot">Fontes: ICG_26_resultados (rasters ICG_2024_base, ICG_2025, ICG_2026), painel_dados.json e planilha comparativa 2024–2026.
Pixel de 500 m (0,25 km²), {br(D['pixels_total'],0)} pixels no território continental. Projeção Policônica, SIRGAS 2000, MC −51°.</div>
</body></html>"""
    p = os.path.join(TMP, "relatorio.html")
    open(p, "w", encoding="utf-8").write(h)
    return p



def capa():
    data_ger = D["gerado_em"][:10].split("-")
    meses = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
             "outubro", "novembro", "dezembro"]
    quando = f"{meses[int(data_ger[1]) - 1].capitalize()} de {data_ger[0]}"
    def fig(p):
        if not os.path.exists(p):           # optional files (e.g. SGB logos) may be missing
            return "data:image/gif;base64,R0lGODlhAQABAAAAACw="
        return "file:///" + p.replace("\\", "/").replace(" ", "%20")
    h = f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Capa ICG 2026</title><style>
@page {{ size: A4; margin: 0; }}
html, body {{ margin: 0; height: 297mm; width: 210mm; overflow: hidden; }}
body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #fff;
  background: radial-gradient(ellipse at 75% 30%, #1f6fb2 0%, #0f4f8f 35%, #0b3466 70%, #071f3f 100%); position: relative; }}
.mapa {{ position: absolute; right: -8mm; top: 136mm; width: 124mm; opacity: .55; }}
svg.linhas {{ position: absolute; inset: 0; }}
.t {{ position: absolute; left: 20mm; right: 20mm; top: 42mm; }}
.t .a {{ font-weight: 200; font-size: 34pt; letter-spacing: 2px; line-height: 1.05; }}
.t .b {{ font-weight: 900; font-size: 40pt; line-height: 1.02; letter-spacing: .5px; }}
.ano {{ display: inline-block; margin-top: 8mm; border: 1.2px solid #f2c14e; border-radius: 2mm; padding: 2mm 9mm;
  font-size: 30pt; font-weight: 300; letter-spacing: 1px; }}
.sub {{ margin-top: 7mm; font-size: 13pt; font-weight: 400; opacity: .95; max-width: 125mm; line-height: 1.35; }}
.aut {{ position: absolute; left: 20mm; bottom: 58mm; font-size: 11pt; line-height: 1.5; }}
.aut b {{ font-size: 13pt; }}
.aut .y {{ color: #f2c14e; font-weight: 600; letter-spacing: .5px; font-size: 9pt; text-transform: uppercase; }}
.cit {{ position: absolute; left: 20mm; right: 20mm; bottom: 38mm; font-size: 8.3pt; opacity: .85; border-top: 1px solid rgba(255,255,255,.35); padding-top: 2.5mm; }}
.logo {{ position: absolute; left: 50%; transform: translateX(-50%); bottom: 13mm; height: 17mm; }}
</style></head><body>
<img class="mapa" src="{fig(mapa_capa())}">
<svg class="linhas" viewBox="0 0 210 297" preserveAspectRatio="none">
  <path d="M0 22 H26 L29 25 V40 L31 42 H60 L63 39 V0" fill="none" stroke="#f2c14e" stroke-width=".35"/>
  <path d="M210 104 H168 L165 107 V150 L168 153 H210" fill="none" stroke="#f2c14e" stroke-width=".35"/>
  <path d="M0 196 H9 L12 199 V297" fill="none" stroke="#f2c14e" stroke-width=".35"/>
  <path d="M150 297 V272 L153 269 H210" fill="none" stroke="#f2c14e" stroke-width=".35"/>
</svg>
<div class="t">
  <div class="a">ÍNDICE DO</div>
  <div class="b">CONHECIMENTO<br>GEOCIENTÍFICO</div>
  <div class="ano">ICG 2026</div>
  <div class="sub">Evolução em relação ao ano base 2024 (limiares fixos)<br>2024 e 2025 são anos fixos · gerado em {data_ger[2]}/{data_ger[1]}/{data_ger[0]}</div>
</div>
<div class="aut"><span class="y">Autoria</span><br><b>{AUTORIA}</b><br>Serviço Geológico do Brasil · {quando}</div>
<div class="cit">Metodologia: Queiroz et al. (2026). <i>Journal of the Geological Survey of Brazil</i>, 9(SI3).<br>https://doi.org/10.29396/jgsb.2026.v9.SI3.11</div>
<img class="logo" src="{fig(LOGO_BRANCO)}">
</body></html>"""
    p = os.path.join(TMP, "capa.html")
    open(p, "w", encoding="utf-8").write(h)
    return p


def mapa_capa():
    """ICG 2026 sem textos e com fundo transparente, para a capa."""
    out = os.path.join(TMP, "icg_capa.png")
    a, ext, sr = g.ler("icg", 4)
    polys = g.ufs(sr)
    fig = plt.figure(figsize=(6, 6.2))
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis("off")
    ax.imshow(a, extent=ext, cmap=g.CM_GKI, vmin=g.CLIP["icg"][0], vmax=g.CLIP["icg"][1], interpolation="nearest")
    g.contorno(ax, polys, 0.35, "#ffffff")
    ax.set_aspect("equal")
    fig.savefig(out, dpi=220, transparent=True)
    plt.close(fig)
    return out


def rodape(n, primeira=2):
    """PDF so com o rodape (logo SGB discreto + autoria + numero de pagina), n paginas."""
    def fig(p):
        if not os.path.exists(p):           # optional files (e.g. SGB logos) may be missing
            return "data:image/gif;base64,R0lGODlhAQABAAAAACw="
        return "file:///" + p.replace("\\", "/").replace(" ", "%20")
    pags = "".join(f"""<div class="pg"><div class="r"><img src="{fig(LOGO_AZUL)}">
<span>ICG 2026 · Evolução em relação ao ano base 2024 · Autoria: {AUTORIA} · Serviço Geológico do Brasil</span>
<b>{k + primeira}</b></div></div>""" for k in range(n))
    h = f"""<!doctype html><html><head><meta charset="utf-8"><style>
@page {{ size: A4; margin: 0; }} body {{ margin: 0; font-family: 'Segoe UI', Arial, sans-serif; }}
.pg {{ width: 210mm; height: 297mm; position: relative; page-break-after: always; overflow: hidden; }}
.r {{ position: absolute; left: 13mm; right: 13mm; bottom: 5mm; height: 7mm; display: flex; align-items: center;
     justify-content: space-between; border-top: .6px solid #dfe6ee; padding-top: 1.2mm; }}
.r img {{ height: 5.5mm; opacity: .85; }} .r span {{ font-size: 7pt; color: #8a97a5; }}
.r b {{ font-size: 8pt; color: #fff; background: #2e5b8f; border-radius: 1.2mm; padding: .4mm 2mm; }}
</style></head><body>{pags}</body></html>"""
    hp = os.path.join(TMP, "rodape.html")
    open(hp, "w", encoding="utf-8").write(h)
    pp = os.path.join(TMP, "rodape.pdf")
    imprimir(hp, pp)
    return pp


def imprimir(html_path, pdf_path):
    import tempfile, time, shutil
    url = "file:///" + html_path.replace("\\", "/")
    if os.path.exists(pdf_path):
        os.remove(pdf_path)
    perfil = tempfile.mkdtemp(prefix="edgeprof_")       # perfil novo: evita reaproveitar um Edge aberto
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run",
                    "--user-data-dir=" + perfil,
                    "--no-pdf-header-footer", "--allow-file-access-from-files",
                    "--print-to-pdf=" + pdf_path, url], check=False, timeout=180)
    for _ in range(120):
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            break
        time.sleep(0.5)
    shutil.rmtree(perfil, ignore_errors=True)
    if not os.path.exists(pdf_path):
        raise RuntimeError("Edge nao gerou " + pdf_path)


def main():
    import pypdf
    graficos()
    p = html()
    c = capa()
    pc, pm = os.path.join(TMP, "capa.pdf"), os.path.join(TMP, "miolo.pdf")
    imprimir(c, pc)
    imprimir(p, pm)
    w = pypdf.PdfWriter()
    w.add_page(pypdf.PdfReader(pc).pages[0])
    miolo = pypdf.PdfReader(pm).pages
    rod = pypdf.PdfReader(rodape(len(miolo))).pages
    for pg, rp in zip(miolo, rod):
        pg.merge_page(rp)
        w.add_page(pg)
    w.add_metadata({"/Title": "Índice do Conhecimento Geocientífico – ICG 2026", "/Author": AUTORIA,
                    "/Subject": "Evolução do ICG em relação ao ano base 2024"})
    with open(PDF, "wb") as f:
        w.write(f)
    print(PDF, os.path.getsize(PDF), "paginas:", len(w.pages))


if __name__ == "__main__":
    main()
