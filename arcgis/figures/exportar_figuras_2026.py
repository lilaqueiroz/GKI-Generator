# -*- coding: utf-8 -*-
"""Exports the 2026 figures (GKI and components), one file each, with legends in Portuguese.
Symbology:
  IGE, IIG, IGF, IGQ, IRM: stretch min-max (min 1, max 10), sequential red ramp, gamma 1, NoData transparent.
  ICG (GKI): ArcGIS Pro "Multipart" ramp, percent clip 0.5 % / 0.5 % (dataset statistics), gamma 1, labels 1 and 10.
Usage: python exportar_figuras_2026.py   (ArcGIS Pro Python)
"""
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Rectangle, Ellipse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gki_figure_2026 as g

SAIDA = r"C:\YOUR_PATH\ICG BR\ICG_2026\ICG_26_resultados\figuras"
DPI = 400
FIGS = [
    ("icg", "ICG", "Índice do Conhecimento Geocientífico"),
    ("ige", "IGE", "Índice de Geologia"),
    ("iig", "IIG", "Índice de Integração Geológica"),
    ("igf", "IGF", "Índice de Geofísica"),
    ("igq", "IGQ", "Índice de Geoquímica"),
    ("irm", "IRM", "Índice de Recursos Minerais"),
]


def figura(arq, sigla, nome, polys, sr):
    a, ext, _ = g.ler(arq, 3)
    W, H = 8.27, 8.6
    fig = plt.figure(figsize=(W, H), facecolor="white")
    ax = fig.add_axes([0.03, 0.02, 0.94, 0.86])
    if sigla == "ICG":
        vmin, vmax = g.CLIP["icg"]
        cmap = g.CM_GKI
        leg_txt = f"{sigla} 2026"
    else:
        vmin, vmax, cmap = 1, 10, g.CM_SMALL
        leg_txt = f"{sigla} 2026"
    ax.imshow(a, extent=ext, cmap=cmap, vmin=vmin, vmax=vmax, interpolation="nearest", zorder=1)
    g.contorno(ax, polys, 0.5, "#222222")
    pad = 120000
    ax.set_xlim(ext[0] - pad, ext[1] + pad); ax.set_ylim(ext[2] - pad, ext[3] + 110000)
    ax.set_aspect("equal"); ax.axis("off")

    fig.text(0.5, 0.965, f"{nome} ({sigla}) – 2026", fontsize=16, ha="center", va="top", color="#333")
    fig.text(0.5, 0.928, "Serviço Geológico do Brasil · ano base 2024 (limiares fixos)", fontsize=9.5,
             ha="center", va="top", color="#666")

    cs = (ext[1] - ext[0]) / a.shape[1]
    valido = ~np.isnan(a)
    rd = fig.canvas.get_renderer()

    def tem_dado(x, y, r=20000):
        c0, c1 = int((x - r - ext[0]) / cs), int((x + r - ext[0]) / cs) + 1
        l0, l1 = int((ext[3] - y - r) / cs), int((ext[3] - y + r) / cs) + 1
        if c1 <= 0 or l1 <= 0 or c0 >= valido.shape[1] or l0 >= valido.shape[0]:
            return False
        return valido[max(l0, 0):l1, max(c0, 0):c1].any()

    textos = []

    def livre(t, outros=()):
        bb = t.get_window_extent(rd).expanded(1.06, 1.15)
        (dx0, dy0), (dx1, dy1) = ax.transData.inverted().transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        for xx in np.linspace(dx0, dx1, 10):
            for yy in np.linspace(dy0, dy1, 6):
                if tem_dado(xx, yy, 6000):
                    return False
        return not any(bb.overlaps(o.get_window_extent(rd)) for o in outros)

    # meridianos (O = oeste) e paralelo 15°S
    for lon in (-65, -60, -55, -50, -45, -40):
        for lat in np.arange(8.0, -20, -0.1):
            x, y = g.proj(lon, lat, sr)
            if tem_dado(x, y):
                break
        y0 = y + 35000
        t = ax.text(x, y0 + 60000, f"{abs(lon)}°O", fontsize=9, ha="center", va="bottom", color="#333", zorder=6)
        while not livre(t, textos):
            y0 += 20000
            t.set_position((x, y0 + 60000))
        ax.plot([x, x], [y0, y0 + 50000], color="#444", lw=0.6, zorder=6)
        textos.append(t)
    for lon in np.arange(-30, -45, -0.1):
        x, y = g.proj(lon, -15, sr)
        if tem_dado(x, y):
            break
    ax.plot([x + 35000, x + 85000], [y, y], color="#444", lw=0.6, zorder=6)
    textos.append(ax.text(x + 95000, y, "15°S", fontsize=9, rotation=90, ha="left", va="center",
                          color="#333", zorder=6))
    t = ax.text(0, 0, "OCEANO ATLÂNTICO", fontsize=9, color="#5f86ad", rotation=58, ha="center",
                va="center", style="italic", zorder=6)
    for lon_, lat_ in ((-35.5, -20.0), (-35.0, -21.0), (-34.5, -19.0), (-36.0, -22.0), (-33.0, -12.0)):
        t.set_position(g.proj(lon_, lat_, sr))
        if livre(t, textos):
            break
    textos.append(t)

    # legenda (canto inferior esquerdo, area sem dados a oeste de MS / sul do AC)
    fx = fig.add_axes([0, 0, 1, 1], facecolor="none"); fx.axis("off"); fx.set_xlim(0, 1); fx.set_ylim(0, 1)
    fx.text(0.06, 0.285, f"{nome}\n({leg_txt})", fontsize=11, color="#333", va="top", ha="left",
            linespacing=1.2, fontweight="bold")
    cb = fig.add_axes([0.075, 0.07, 0.035, 0.14])
    cb.imshow(np.linspace(10, 1, 256).reshape(-1, 1), cmap=cmap, vmin=1, vmax=10, aspect="auto")
    cb.set_xticks([]); cb.set_yticks([])
    for s in cb.spines.values():
        s.set_linewidth(0.5)
    fx.text(0.12, 0.205, "10 – maior conhecimento", fontsize=9.5, va="center")
    fx.text(0.12, 0.075, "1 – menor conhecimento", fontsize=9.5, va="center")
    if sigla == "ICG":
        fx.text(0.06, 0.04, f"Percent Clip 0,5% (cores de {vmin:.2f} a {vmax:.2f})".replace(".", ","),
                fontsize=8, color="#666", va="center")
    else:
        fx.text(0.06, 0.04, "Escala linear (Mín–Máx: 1 a 10)", fontsize=8, color="#666", va="center")

    # rosa dos ventos (N) e escala grafica
    nx, ny, r = 0.90, 0.20, 0.03
    kx = H / W
    fx.add_patch(Ellipse((nx, ny), r * kx, r, fill=False, lw=0.7, color="#333"))
    for ang, fc in ((90, "#222"), (270, "white"), (0, "white"), (180, "#222")):
        tt = np.deg2rad(ang)
        tip = (nx + r * np.cos(tt) * kx, ny + r * np.sin(tt))
        l_ = (nx + r * 0.2 * np.cos(tt + np.pi / 2) * kx, ny + r * 0.2 * np.sin(tt + np.pi / 2))
        r_ = (nx + r * 0.2 * np.cos(tt - np.pi / 2) * kx, ny + r * 0.2 * np.sin(tt - np.pi / 2))
        fx.add_patch(MPoly([tip, l_, (nx, ny), r_], closed=True, fc=fc, ec="#222", lw=0.5))
    fx.text(nx, ny + r * 1.12, "N", fontsize=9, ha="center", va="bottom")
    bx0 = fig.transFigure.inverted().transform(ax.transData.transform((0, 0)))[0]
    bx1 = fig.transFigure.inverted().transform(ax.transData.transform((500000, 0)))[0]
    L = bx1 - bx0
    sx, sy = 0.96 - L, 0.075
    fx.add_patch(Rectangle((sx, sy), L / 2, 0.006, fc="#222", ec="#222", lw=0.5))
    fx.add_patch(Rectangle((sx + L / 2, sy), L / 2, 0.006, fc="white", ec="#222", lw=0.5))
    for i, s_ in enumerate(("0", "250", "500")):
        fx.text(sx + i * L / 2, sy + 0.011, s_, fontsize=9, ha="center", va="bottom")
    fx.text(sx + L / 2, sy - 0.005, "km", fontsize=9, ha="center", va="top")
    fx.text(0.96, 0.03, "Projeção Policônica · SIRGAS 2000 · MC −51°", fontsize=7.5, color="#777", ha="right")

    # conferencia: textos e legenda nao podem cair sobre o mapa
    fig.canvas.draw()
    prob = []
    for t in fx.texts + textos:
        bb = t.get_window_extent(rd)
        (dx0, dy0), (dx1, dy1) = ax.transData.inverted().transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        if any(tem_dado(xx, yy, 3000) for xx in np.linspace(dx0, dx1, 12) for yy in np.linspace(dy0, dy1, 6)):
            prob.append(t.get_text().split("\n")[0])
    for nome_b, b in (("barra", cb.get_window_extent(rd)),):
        (dx0, dy0), (dx1, dy1) = ax.transData.inverted().transform([(b.x0, b.y0), (b.x1, b.y1)])
        if any(tem_dado(xx, yy, 3000) for xx in np.linspace(dx0, dx1, 8) for yy in np.linspace(dy0, dy1, 8)):
            prob.append(nome_b)
    out = os.path.join(SAIDA, f"{arq}_2026.png")
    fig.savefig(out, dpi=DPI, facecolor="white")
    plt.close(fig)
    print(f"{out}  | sobreposicoes: {'nenhuma' if not prob else ', '.join(prob)}")


def main():
    os.makedirs(SAIDA, exist_ok=True)
    _, _, sr = g.ler("icg", 3)  # tambem calcula o Percent Clip do ICG
    polys = g.ufs(sr)
    for arq, sigla, nome in FIGS:
        figura(arq, sigla, nome, polys, sr)


if __name__ == "__main__":
    main()
