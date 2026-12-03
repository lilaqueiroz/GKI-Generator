# -*- coding: utf-8 -*-
"""GKI 2026 book figure: 5 complementary indexes (small maps) + GKI (large map).
Run with the ArcGIS Pro Python:  python gki_figure_2026.py
Output (same folder): GKI_Brazil_2026.png / .tif (600 dpi) and .pdf
"""
import os
import numpy as np
import arcpy
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Polygon as MPoly, Rectangle
from matplotlib.collections import PatchCollection, LineCollection

AQUI = os.path.dirname(os.path.abspath(__file__))
RES = r"C:\YOUR_PATH\ICG BR\ICG_2026\ICG_26_resultados\ICG_2026"
UF = r"C:\YOUR_PATH\ICG BR\2024\ICG_2024_V3\ICG_2024_V3.gdb\UF_BR"
SUF = "26"
DPI = int(os.environ.get("GKI_DPI", "600"))
plt.rcParams["font.family"] = "Arial"

SMALL = [("GEI", "ige"), ("GII", "iig"), ("GPI", "igf"), ("GCI", "igq"), ("MRI", "irm")]

# colour ramps (same look as the original figure)
# Thematic rasters: Stretch Min-Max, min 1 / max 10 (custom statistics), sequential
# monochromatic red ramp, gamma 1.0 (linear), NoData transparent, no DRA.
CM_SMALL = LinearSegmentedColormap.from_list(
    "reds", ["#fff5f0", "#fee0d2", "#fcbba1", "#fc9272", "#fb6a4a", "#ef3b2c", "#cb181d", "#a50f15", "#67000d"])
CM_SMALL.set_bad(alpha=0)
# GKI: ArcGIS Pro "Multipart" colour scheme (purple -> light blue -> cyan -> green -> yellow -> red),
# sampled from the Pro symbology panel. Stretch: Percent Clip 0.5 % / 0.5 %, gamma 1.0,
# statistics from the whole dataset, labels 1 and 10.
CM_GKI = LinearSegmentedColormap.from_list("multipart", [
    "#8e1f6a", "#954b86", "#9866a0", "#9a82bd", "#999cd8", "#92b7f5", "#90c6fa", "#8dd1f7", "#89dcf2",
    "#85e7ee", "#80f2eb", "#7afbe3", "#72facb", "#69f6ad", "#5ef391", "#47ef6f", "#34ec4e", "#2dea23",
    "#60ed36", "#8af34f", "#a8f660", "#c9fa71", "#e2fc7f", "#fdf66d", "#f9d658", "#f5ae43", "#f1832f",
    "#ec531c", "#e71d0a"])
CLIP = {}  # percent-clip limits (0.5 % / 99.5 %) from the full-resolution dataset


def ler(nome, f):
    r = arcpy.Raster(os.path.join(RES, f"{nome}_{SUF}_resc.tif"))
    a = arcpy.RasterToNumPyArray(r, nodata_to_value=np.nan).astype("float32")
    v = a[~np.isnan(a)]
    CLIP[nome] = tuple(float(x) for x in np.percentile(v, [0.5, 99.5]))
    del v
    h, w = (a.shape[0] // f) * f, (a.shape[1] // f) * f
    b = a[:h, :w].reshape(h // f, f, w // f, f)
    with np.errstate(all="ignore"):
        m = np.nanmean(b, axis=(1, 3))
    ext = r.extent
    x0, y1 = ext.XMin, ext.YMax
    cs = r.meanCellWidth
    return m, (x0, x0 + (w // f) * f * cs, y1 - (h // f) * f * cs, y1), r.spatialReference


def ufs(sr):
    polys = []
    with arcpy.da.SearchCursor(UF, ["SHAPE@"], spatial_reference=sr) as cur:
        for (g,) in cur:
            for part in g:
                ring = []
                for p in part:
                    if p is None:  # interior ring separator
                        if len(ring) > 2:
                            polys.append(np.array(ring))
                        ring = []
                    else:
                        ring.append((p.X, p.Y))
                if len(ring) > 2:
                    polys.append(np.array(ring))
    return polys


def proj(lon, lat, sr):
    g = arcpy.PointGeometry(arcpy.Point(lon, lat), arcpy.SpatialReference(4674)).projectAs(sr)
    return g.firstPoint.X, g.firstPoint.Y


def contorno(ax, polys, lw, cor="#3a3a3a"):
    ax.add_collection(PatchCollection([MPoly(p, closed=True) for p in polys],
                                      facecolor="none", edgecolor=cor, linewidth=lw, zorder=5))


def main():
    print("lendo GKI...")
    gki, ext, sr = ler("icg", 3)
    polys = ufs(sr)
    # A4 page (210 x 297 mm): font sizes below are real print sizes (>= 8 pt)
    W, H = 8.27, 11.69
    fig = plt.figure(figsize=(W, H), facecolor="white")
    camadas = []   # (axes, array, extent) -> used by the overlap check
    textos = []    # texts that must not touch data or each other

    # ---------- small maps ----------
    pos = {"GEI": (0.07, 0.805), "GII": (0.385, 0.805), "GPI": (0.70, 0.805),
           "GCI": (0.23, 0.635), "MRI": (0.545, 0.635)}
    sw, sh = 0.235, 0.165
    for nome, arq in SMALL:
        print("lendo", nome)
        a, e, _ = ler(arq, 10)
        sa = fig.add_axes([pos[nome][0], pos[nome][1], sw, sh])
        sa.imshow(a, extent=e, cmap=CM_SMALL, vmin=1, vmax=10, interpolation="nearest", zorder=1)
        contorno(sa, polys, 0.15, "#9a8a80")
        sa.set_xlim(e[0], e[1]); sa.set_ylim(e[2], e[3]); sa.set_aspect("equal"); sa.axis("off")
        camadas.append((sa, a, e))
        if nome in ("GEI", "GII", "GPI"):
            t = sa.text(0.20, 1.01, nome, transform=sa.transAxes, fontsize=14, ha="center", va="bottom")
        elif nome == "GCI":
            t = sa.text(-0.01, 0.04, nome, transform=sa.transAxes, fontsize=14, ha="right", va="bottom")
        else:
            t = sa.text(1.01, 0.04, nome, transform=sa.transAxes, fontsize=14, ha="left", va="bottom")
        textos.append(t)

    # ---------- GKI ----------
    ax = fig.add_axes([0.06, 0.01, 0.91, 0.585])
    ax.imshow(gki, extent=ext, cmap=CM_GKI, vmin=CLIP["icg"][0], vmax=CLIP["icg"][1], interpolation="nearest", zorder=1)
    print("GKI percent clip 0.5%%: min %.3f  max %.3f" % CLIP["icg"])
    contorno(ax, polys, 0.5, "#222222")
    pad = 120000
    ax.set_xlim(ext[0] - pad, ext[1] + pad); ax.set_ylim(ext[2] - pad, ext[3] + 90000)
    ax.set_aspect("equal"); ax.axis("off")
    camadas.append((ax, gki, ext))
    cs = (ext[1] - ext[0]) / gki.shape[1]
    valido = ~np.isnan(gki)

    def tem_dado(x, y, r=20000):
        c0, c1 = int((x - r - ext[0]) / cs), int((x + r - ext[0]) / cs) + 1
        l0, l1 = int((ext[3] - y - r) / cs), int((ext[3] - y + r) / cs) + 1
        if c1 <= 0 or l1 <= 0 or c0 >= valido.shape[1] or l0 >= valido.shape[0]:
            return False
        c0, l0 = max(c0, 0), max(l0, 0)
        return valido[l0:l1, c0:c1].any()

    rd0 = fig.canvas.get_renderer()
    nx, ny, r = 0.885, 0.135, 0.024   # north arrow position (figure units)
    rosa_bb = fig.transFigure.transform([(nx - r * 2.2, ny - r * 1.9), (nx + r * 2.2, ny + r * 1.9)])

    def livre(t, outros, *caixas_extra):
        """True when text t touches no map pixel, no other text and no extra box (display coords)."""
        bb = t.get_window_extent(rd0).expanded(1.06, 1.15)
        (dx0, dy0), (dx1, dy1) = ax.transData.inverted().transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
        for xx in np.linspace(dx0, dx1, 10):
            for yy in np.linspace(dy0, dy1, 6):
                if tem_dado(xx, yy, 6000):
                    return False
        if any(bb.overlaps(o.get_window_extent(rd0)) for o in outros):
            return False
        for c in caixas_extra:
            (a0, b0), (a1, b1) = c
            if bb.x0 < a1 and bb.x1 > a0 and bb.y0 < b1 and bb.y1 > b0:
                return False
        return True

    # meridian ticks: start just north of the coast/border where each meridian leaves Brazil
    for lon in (-65, -60, -55, -50, -45, -40):
        for lat in np.arange(8.0, -20, -0.1):
            x, y = proj(lon, lat, sr)
            if tem_dado(x, y):
                break
        y0 = y + 35000
        t = ax.text(x, y0 + 60000, f"{abs(lon)}°W", fontsize=8.5, ha="center", va="bottom",
                    color="#333", zorder=6)
        while not livre(t, textos):          # raise the label until it clears the map
            y0 += 20000
            t.set_position((x, y0 + 60000))
        ax.plot([x, x], [y0, y0 + 50000], color="#444", lw=0.6, zorder=6)
        textos.append(t)
    # 15°S tick on the Atlantic coast
    for lon in np.arange(-30, -45, -0.1):
        x, y = proj(lon, -15, sr)
        if tem_dado(x, y):
            break
    x0 = x + 35000
    ax.plot([x0, x0 + 50000], [y, y], color="#444", lw=0.6, zorder=6)
    textos.append(ax.text(x0 + 60000, y, "15°S", fontsize=8.5, rotation=90, ha="left", va="center",
                          color="#333", zorder=6))

    t = ax.text(0, 0, "ATLANTIC OCEAN", fontsize=9, color="#5f86ad", rotation=58, ha="center",
                va="center", style="italic", zorder=6)
    for lon_, lat_ in ((-35.5, -20.0), (-35.0, -21.0), (-34.5, -19.0), (-36.0, -22.0), (-33.5, -18.0),
                       (-34.0, -22.5), (-33.0, -12.0)):
        t.set_position(proj(lon_, lat_, sr))
        if livre(t, textos, rosa_bb):
            break
    textos.append(t)

    # ---------- legend block (left) ----------
    fx = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor="none"); fx.axis("off")
    fx.set_xlim(0, 1); fx.set_ylim(0, 1)
    for yy in (0.272, 0.267, 0.057, 0.052):
        fx.plot([0.05, 0.30], [yy, yy], color="#bdbdbd", lw=0.9)
    textos.append(fx.text(0.06, 0.238, "GEOSCIENTIFIC\nKNOWLEDGE INDEX\nOF BRAZIL (GKI)\n2026", fontsize=16,
                          color="#4d4d4d", va="top", ha="left", linespacing=1.15))
    cb = fig.add_axes([0.11, 0.075, 0.03, 0.055])
    cb.imshow(np.linspace(10, 1, 200).reshape(-1, 1), cmap=CM_GKI, vmin=1, vmax=10, aspect="auto")
    cb.set_xticks([]); cb.set_yticks([])
    for s in cb.spines.values():
        s.set_linewidth(0.5)
    textos.append(fx.text(0.148, 0.127, "10", fontsize=10, va="center"))
    textos.append(fx.text(0.148, 0.078, "1", fontsize=10, va="center"))

    # ---------- north arrow ----------
    kx = H / W  # figure units are not square: scale x so the rose stays round
    from matplotlib.patches import Ellipse
    fx.add_patch(Ellipse((nx, ny), r * kx, r, fill=False, lw=0.7, color="#333"))
    for ang, fc in ((90, "#222"), (270, "white"), (0, "white"), (180, "#222")):
        t = np.deg2rad(ang)
        tip = (nx + r * np.cos(t) * kx, ny + r * np.sin(t))
        lft = (nx + r * 0.2 * np.cos(t + np.pi / 2) * kx, ny + r * 0.2 * np.sin(t + np.pi / 2))
        rgt = (nx + r * 0.2 * np.cos(t - np.pi / 2) * kx, ny + r * 0.2 * np.sin(t - np.pi / 2))
        fx.add_patch(MPoly([tip, lft, (nx, ny), rgt], closed=True, fc=fc, ec="#222", lw=0.5))
    rosa = [fx.text(nx, ny + r * 1.12, "N", fontsize=8, ha="center", va="bottom"),
            fx.text(nx, ny - r * 1.12, "S", fontsize=8, ha="center", va="top"),
            fx.text(nx - r * 1.12 * kx, ny, "W", fontsize=8, ha="right", va="center"),
            fx.text(nx + r * 1.12 * kx, ny, "E", fontsize=8, ha="left", va="center")]
    textos += rosa

    # ---------- scale bar 0-250-500 km ----------
    bx0 = fig.transFigure.inverted().transform(ax.transData.transform((0, 0)))[0]
    bx1 = fig.transFigure.inverted().transform(ax.transData.transform((500000, 0)))[0]
    L = bx1 - bx0
    sx, sy = 0.955 - L, 0.058
    fx.add_patch(Rectangle((sx, sy), L / 2, 0.005, fc="#222", ec="#222", lw=0.5))
    fx.add_patch(Rectangle((sx + L / 2, sy), L / 2, 0.005, fc="white", ec="#222", lw=0.5))
    for i, t in enumerate(("0", "250", "500")):
        textos.append(fx.text(sx + i * L / 2, sy + 0.009, t, fontsize=8, ha="center", va="bottom"))
    textos.append(fx.text(sx + L / 2, sy - 0.004, "km", fontsize=8, ha="center", va="top"))

    # ---------- overlap check ----------
    fig.canvas.draw()
    rd = fig.canvas.get_renderer()
    caixas = [(t.get_text().replace("\n", " "), t.get_window_extent(rd).expanded(1.04, 1.10)) for t in textos]
    blocos = [("barra de cores", cb.get_window_extent(rd)),
              ("rosa dos ventos", fx.transData.transform([(nx - r, ny - r * 1.6), (nx + r, ny + r * 1.6)])),
              ("escala", fx.transData.transform([(sx - 0.01, sy - 0.02), (sx + L + 0.01, sy + 0.02)]))]
    problemas = []
    for nome, bb in caixas:
        for a_, arr, e in camadas:   # text over map data?
            inv = a_.transData.inverted()
            (dx0, dy0), (dx1, dy1) = inv.transform([(bb.x0, bb.y0), (bb.x1, bb.y1)])
            c = (arr.shape[1]) / (e[1] - e[0])
            c0, c1 = sorted((int((dx0 - e[0]) * c), int((dx1 - e[0]) * c)))
            l0, l1 = sorted((int((e[3] - dy0) * c), int((e[3] - dy1) * c)))
            c0, l0 = max(c0, 0), max(l0, 0)
            if c1 > 0 and l1 > 0 and (~np.isnan(arr[l0:l1 + 1, c0:c1 + 1])).any():
                problemas.append(f"'{nome}' sobre o mapa")
        for nome2, bb2 in caixas:
            if nome < nome2 and bb.overlaps(bb2):
                problemas.append(f"'{nome}' x '{nome2}'")
    for nome, b in blocos:
        b = np.asarray(b) if not hasattr(b, "x0") else np.array([[b.x0, b.y0], [b.x1, b.y1]])
        inv = ax.transData.inverted()
        (dx0, dy0), (dx1, dy1) = inv.transform(b)
        for x_ in np.linspace(dx0, dx1, 12):
            for y_ in np.linspace(dy0, dy1, 12):
                if ext[0] < x_ < ext[1] and ext[2] < y_ < ext[3] and tem_dado(x_, y_, 1000):
                    problemas.append(f"{nome} sobre o mapa")
                    break
    problemas = sorted(set(problemas))
    menor = min(t.get_fontsize() for t in textos)
    print(f"Menor fonte (A4): {menor} pt")
    print("Sobreposicoes:", "nenhuma" if not problemas else "; ".join(problemas))
    with open(os.path.join(AQUI, "verificacao_layout.txt"), "w", encoding="utf-8") as f:
        f.write(f"Pagina A4 {W} x {H} in, {DPI} dpi\nMenor fonte: {menor} pt\n")
        f.write("Sobreposicoes: " + ("nenhuma" if not problemas else "; ".join(problemas)) + "\n")

    for ext_ in ("png", "tif", "pdf"):
        out = os.path.join(AQUI, f"GKI_Brazil_2026.{ext_}")
        kw = {"pil_kwargs": {"compression": "tiff_lzw"}} if ext_ == "tif" else {}
        fig.savefig(out, dpi=DPI, facecolor="white", **kw)
        print("salvo", out)


if __name__ == "__main__":
    main()
