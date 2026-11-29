"""Layout cartográfico padronizado (A4 paisagem) em matplotlib: moldura, grade de coordenadas UTM,
escala gráfica, seta do norte, legenda automática, mapa de localização e quadro de informações.

Cada camada é descrita por uma `Camada`; a legenda é montada a partir do próprio estilo, então
basta trocar a lista de camadas para gerar outro mapa com a mesma identidade visual."""
from dataclasses import dataclass, field
from datetime import date

import geopandas as gpd
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

HALO = [pe.withStroke(linewidth=2.5, foreground="white")]
FONTE_TITULO = {"fontsize": 15, "fontweight": "bold", "color": "#1b3a2b"}


@dataclass
class Camada:
    gdf: gpd.GeoDataFrame
    tipo: str                    # "poligono" | "linha" | "ponto"
    legenda: str | None = None
    estilo: dict = field(default_factory=dict)
    rotulo: str | None = None    # coluna usada como rótulo
    estilo_rotulo: dict = field(default_factory=dict)

    def desenhar(self, ax):
        if self.tipo == "ponto":
            ax.scatter(self.gdf.geometry.x, self.gdf.geometry.y, zorder=6, **self.estilo)
        else:
            self.gdf.plot(ax=ax, **self.estilo)
        if self.rotulo:
            for _, r in self.gdf.iterrows():
                p = r.geometry.representative_point() if self.tipo != "linha" else r.geometry.interpolate(0.5, normalized=True)
                ax.annotate(r[self.rotulo], (p.x, p.y), path_effects=HALO, zorder=8,
                            **({"fontsize": 7, "ha": "center"} | self.estilo_rotulo))

    def simbolo(self):
        e = self.estilo
        if self.tipo == "poligono":
            return Patch(facecolor=e.get("color", e.get("facecolor", "none")), edgecolor=e.get("edgecolor", "none"),
                         linewidth=e.get("linewidth", 1), linestyle=e.get("linestyle", "-"), alpha=e.get("alpha"),
                         hatch=e.get("hatch"), label=self.legenda)
        if self.tipo == "linha":
            return Line2D([], [], color=e.get("color"), linewidth=e.get("linewidth", 1), linestyle=e.get("linestyle", "-"), label=self.legenda)
        return Line2D([], [], linestyle="none", marker=e.get("marker", "o"), markersize=7, markerfacecolor=e.get("c", e.get("color")),
                      markeredgecolor=e.get("edgecolors", "black"), label=self.legenda)


def _passo(largura_m):
    """Intervalo 'redondo' para grade e escala."""
    for p in [500, 1000, 2000, 2500, 5000, 10000, 20000, 25000, 50000]:
        if largura_m / p <= 6:
            return p
    return 100000


def _escala(ax, x0, y0, largura_mapa):
    passo = _passo(largura_mapa) / 4  # 4 segmentos, ~1/4 da largura do mapa
    for i in range(4):
        ax.add_patch(Rectangle((x0 + i * passo, y0), passo, largura_mapa * 0.007, facecolor="black" if i % 2 == 0 else "white",
                               edgecolor="black", linewidth=0.6, zorder=9))
    altura = largura_mapa * 0.007
    for i in [0, 2, 4]:
        valor = i * passo / 1000
        ax.text(x0 + i * passo, y0 + altura * 2.2, f"{valor:g}".replace(".", ","), ha="center", fontsize=7, zorder=9, path_effects=HALO)
    ax.text(x0 + 4 * passo + passo * 0.25, y0, "km", fontsize=7, va="bottom", zorder=9, path_effects=HALO)


def _norte(fig, x, y, tamanho=0.1):
    """Rosa dos ventos de 8 pontas com as pontas cardeais em duas cores. (x, y) e tamanho em fração da figura."""
    import math

    from matplotlib.patches import Circle, Polygon

    tinta = FONTE_TITULO["color"]
    larg = tamanho * fig.get_figheight() / fig.get_figwidth()
    rosa = fig.add_axes([x - larg / 2, y - tamanho / 2, larg, tamanho], zorder=12)
    rosa.set_xlim(-1.45, 1.45)
    rosa.set_ylim(-1.45, 1.6)
    rosa.set_aspect("equal")
    rosa.set_axis_off()
    rosa.add_patch(Circle((0, 0), 1.18, facecolor="white", edgecolor="none", alpha=0.85))
    rosa.add_patch(Circle((0, 0), 0.62, fill=False, edgecolor=tinta, linewidth=0.6))

    def ponta(angulo, comp, base):
        a = math.radians(angulo)
        topo = (comp * math.sin(a), comp * math.cos(a))
        esq = (base * math.sin(a - math.pi / 2), base * math.cos(a - math.pi / 2))
        dir_ = (base * math.sin(a + math.pi / 2), base * math.cos(a + math.pi / 2))
        rosa.add_patch(Polygon([(0, 0), esq, topo], facecolor=tinta, edgecolor=tinta, linewidth=0.5))
        rosa.add_patch(Polygon([(0, 0), dir_, topo], facecolor="white", edgecolor=tinta, linewidth=0.5))

    for ang in [45, 135, 225, 315]:
        ponta(ang, 0.72, 0.13)
    for ang in [90, 180, 270]:
        ponta(ang, 1.05, 0.2)
    ponta(0, 1.2, 0.22)
    rosa.text(0, 1.28, "N", ha="center", va="bottom", fontsize=11, fontweight="bold", color=tinta, path_effects=HALO)


def _ajustar_extensao(xmin, ymin, xmax, ymax, razao):
    """Expande a extensão para a proporção do quadro do mapa, sem distorcer."""
    largura, altura = xmax - xmin, ymax - ymin
    if largura / altura < razao:
        extra = (altura * razao - largura) / 2
        return xmin - extra, ymin, xmax + extra, ymax
    extra = (largura / razao - altura) / 2
    return xmin, ymin - extra, xmax, ymax + extra


def mapa(titulo, subtitulo, camadas, extensao, localizacao, destaque, crs_nome, fontes, autor):
    """Monta uma prancha A4 paisagem e devolve a figura."""
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.add_artist(Rectangle((0.008, 0.01), 0.984, 0.98, transform=fig.transFigure, fill=False, linewidth=1.2, edgecolor="#1b3a2b"))
    ax = fig.add_axes([0.06, 0.06, 0.63, 0.88])
    pos = ax.get_position()
    razao = (pos.width * fig.get_figwidth()) / (pos.height * fig.get_figheight())
    xmin, ymin, xmax, ymax = _ajustar_extensao(*extensao, razao)

    for c in camadas:
        c.desenhar(ax)
    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.set_facecolor("#fbfbf7")
    ax.set_xlabel("")
    ax.set_ylabel("")

    # grade de coordenadas
    passo = _passo(xmax - xmin)
    xs = [x for x in range(int(xmin // passo + 1) * passo, int(xmax), passo)]
    ys = [y for y in range(int(ymin // passo + 1) * passo, int(ymax), passo)]
    ax.set_xticks(xs, [f"{x:,.0f}".replace(",", ".") for x in xs])
    ax.set_yticks(ys, [f"{y:,.0f}".replace(",", ".") for y in ys], rotation=90, va="center")
    ax.tick_params(labelsize=6.5, direction="in", top=True, right=True, labeltop=True, labelright=True, length=4)
    ax.grid(color="#999", linewidth=0.3, linestyle=(0, (4, 4)))
    for s in ax.spines.values():
        s.set_linewidth(1)

    largura = xmax - xmin
    _escala(ax, xmin + largura * 0.04, ymin + largura * 0.035, largura)
    _norte(fig, pos.x0 + 0.05, pos.y1 - 0.075)

    # painel lateral
    fig.text(0.73, 0.925, titulo, va="top", **FONTE_TITULO)
    fig.text(0.73, 0.875, subtitulo, va="top", fontsize=9.5, color="#444", wrap=True)
    leg_ax = fig.add_axes([0.725, 0.47, 0.255, 0.37])
    leg_ax.set_axis_off()
    simbolos = [c.simbolo() for c in camadas if c.legenda]
    leg_ax.legend(handles=simbolos, loc="upper left", title="Legenda", title_fontproperties={"weight": "bold", "size": 9},
                  fontsize=8, frameon=False, alignment="left", handlelength=2.2, labelspacing=0.7)

    loc_ax = fig.add_axes([0.73, 0.2, 0.245, 0.24])
    localizacao.plot(ax=loc_ax, color="#eef2e6", edgecolor="#888", linewidth=0.5)
    destaque.plot(ax=loc_ax, color="#c0392b")
    loc_ax.add_patch(Rectangle((xmin, ymin), xmax - xmin, ymax - ymin, fill=False, edgecolor="black", linewidth=1))
    for _, r in localizacao.iterrows():
        p = r.geometry.representative_point()
        loc_ax.text(p.x, p.y, r.iloc[0], fontsize=5.5, ha="center", color="#555", path_effects=HALO)
    loc_ax.set_xlabel("")
    loc_ax.set_ylabel("")
    loc_ax.set_xticks([])
    loc_ax.set_yticks([])
    loc_ax.set_title("Localização", fontsize=8, fontweight="bold", loc="left")

    fig.text(0.73, 0.165, "\n".join([
        f"Sistema de referência: {crs_nome}",
        f"Fontes: {fontes}",
        f"Elaboração: {autor}",
        f"Data: {date.today():%m/%Y}",
        "Dados sintéticos para portfólio.",
    ]), va="top", fontsize=6.8, color="#333", linespacing=1.6)
    return fig
