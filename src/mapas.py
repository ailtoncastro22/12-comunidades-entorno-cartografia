"""Gera a série de mapas do diagnóstico (PNG + caderno PDF) com o layout padronizado de cartografia.py.
Para adicionar um mapa, inclua um item em MAPAS com a lista de camadas desejadas.

Uso (depois de src/comunidades.py):  python src/mapas.py
"""
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages

from cartografia import Camada, mapa

RAIZ = Path(__file__).resolve().parents[1]
DATA, OUT = RAIZ / "data", RAIZ / "outputs"
UTM = "EPSG:31980"
AUTOR = "Ailton Mereles De Castro Junior"
CRS_NOME = "SIRGAS 2000 / UTM zona 20S"


def ler(caminho):
    return gpd.read_file(caminho).to_crs(UTM)


def camadas():
    projeto = ler(DATA / "area_projeto.geojson")
    municipios = ler(DATA / "municipios.geojson")
    rios = ler(DATA / "hidrografia.geojson")
    rodovias = ler(DATA / "rodovias.geojson")
    comunidades = ler(OUT / "comunidades.geojson")
    comunidades["rotulo"] = comunidades["id"] + " " + comunidades["nome"].str.replace("Comunidade ", "Com. ")
    isolados = ler(OUT / "domicilios_isolados.geojson")
    cnefe = pd.read_csv(DATA / "enderecos_cnefe.csv")
    enderecos = gpd.GeoDataFrame(cnefe, geometry=gpd.points_from_xy(cnefe["LONGITUDE"], cnefe["LATITUDE"]), crs="EPSG:4674").to_crs(UTM)

    limite = projeto.union_all()
    aneis = []
    for i, (r0, r1) in enumerate([(0, 5), (5, 10), (10, 20)]):
        g = limite.buffer(r1 * 1000).difference(limite.buffer(r0 * 1000) if r0 else limite)
        aneis.append(gpd.GeoDataFrame(geometry=[g], crs=UTM))
    entorno = gpd.GeoDataFrame(geometry=[limite.buffer(20_000)], crs=UTM)

    def pontos(especie):
        return enderecos[(enderecos["COD_ESPECIE"] == especie) & enderecos.within(entorno.union_all())]

    cor_faixa = {"Dentro do projeto": "#c0392b", "0–5 km": "#e67e22", "5–10 km": "#d4ac0d", "10–20 km": "#7f8c8d"}
    c = {
        "municipios": Camada(municipios, "poligono", "Limite municipal", {"color": "#f4f1e8", "edgecolor": "#8d8d8d", "linewidth": 0.8},
                             rotulo="municipio", estilo_rotulo={"fontsize": 8, "color": "#666", "style": "italic"}),
        "rios": Camada(rios, "linha", "Hidrografia", {"color": "#3b83c4", "linewidth": 1.4}, rotulo="nome",
                       estilo_rotulo={"fontsize": 7, "color": "#1f5f99", "style": "italic"}),
        "rodovias": Camada(rodovias, "linha", "Rodovia / ramal", {"color": "#5d4037", "linewidth": 1.3, "linestyle": "--"}),
        "projeto": Camada(projeto, "poligono", "Área do projeto", {"facecolor": "#a5d6a7", "edgecolor": "#1b5e20", "linewidth": 1.8, "alpha": 0.85}),
        "projeto_contorno": Camada(projeto, "poligono", "Área do projeto", {"facecolor": "none", "edgecolor": "#1b5e20", "linewidth": 1.8}),
        "anel_5": Camada(aneis[0], "poligono", "Faixa 0–5 km", {"color": "#fdebd0", "edgecolor": "#e0b383", "linewidth": 0.5}),
        "anel_10": Camada(aneis[1], "poligono", "Faixa 5–10 km", {"color": "#fcf3cf", "edgecolor": "#d9c27a", "linewidth": 0.5}),
        "anel_20": Camada(aneis[2], "poligono", "Faixa 10–20 km", {"color": "#f2f3f4", "edgecolor": "#b3b6b7", "linewidth": 0.5}),
        "entorno": Camada(entorno, "poligono", "Entorno de 20 km", {"facecolor": "none", "edgecolor": "#555", "linewidth": 1, "linestyle": ":"}),
        "isolados": Camada(isolados, "ponto", "Domicílio isolado", {"s": 6, "c": "#555", "edgecolors": "none"}),
        "comunidades_cinza": Camada(comunidades, "poligono", "Comunidade", {"color": "#d5d8dc", "edgecolor": "#7b7d7d", "linewidth": 0.6},
                                    rotulo="id", estilo_rotulo={"fontsize": 6.5, "xytext": (0, 10), "textcoords": "offset points"}),
        "escolas": Camada(pontos(4), "ponto", "Escola", {"s": 42, "marker": "s", "c": "#2471a3", "edgecolors": "white"}),
        "saude": Camada(pontos(5), "ponto", "Unidade de saúde", {"s": 60, "marker": "P", "c": "#c0392b", "edgecolors": "white"}),
        "templos": Camada(pontos(8), "ponto", "Templo religioso", {"s": 38, "marker": "^", "c": "#7d3c98", "edgecolors": "white"}),
        "agro": Camada(pontos(3), "ponto", "Estabelecimento agropecuário", {"s": 10, "marker": "o", "c": "#b9770e", "edgecolors": "none"}),
    }
    for faixa, cor in cor_faixa.items():  # uma camada por faixa: cor e legenda próprias
        legenda = "Comunidade dentro do projeto" if faixa.startswith("Dentro") else f"Comunidade a {faixa}"
        c[f"comunidades_{faixa}"] = Camada(comunidades[comunidades["faixa"] == faixa], "poligono", legenda,
                                           {"color": cor, "edgecolor": "black", "linewidth": 0.6},
                                           rotulo="rotulo", estilo_rotulo={"fontsize": 6.5, "xytext": (0, 9), "textcoords": "offset points",
                                                                           "fontweight": "bold"})
    return c, municipios, projeto, entorno


MAPAS = [
    {"arquivo": "01_localizacao", "titulo": "Mapa de Localização", "subtitulo": "Projeto Florestal Jacundá e municípios do entorno",
     "camadas": ["municipios", "rios", "rodovias", "projeto"], "extensao": "municipios"},
    {"arquivo": "02_comunidades_entorno", "titulo": "Comunidades no Entorno", "subtitulo": "Núcleos de domicílios até 20 km\ndo limite do projeto",
     "camadas": ["anel_20", "anel_10", "anel_5", "rios", "rodovias", "projeto_contorno", "isolados",
                 "comunidades_Dentro do projeto", "comunidades_0–5 km", "comunidades_5–10 km", "comunidades_10–20 km"], "extensao": "entorno"},
    {"arquivo": "03_equipamentos_sociais", "titulo": "Equipamentos Sociais", "subtitulo": "Escolas, saúde, templos e\nestabelecimentos agropecuários",
     "camadas": ["entorno", "rios", "rodovias", "projeto_contorno", "comunidades_cinza", "agro", "templos", "escolas", "saude"], "extensao": "entorno"},
]


def main() -> None:
    pasta = OUT / "mapas"
    pasta.mkdir(parents=True, exist_ok=True)
    c, municipios, projeto, entorno = camadas()
    extensoes = {"municipios": municipios.total_bounds, "entorno": entorno.buffer(1500).total_bounds}
    with PdfPages(OUT / "caderno_de_mapas.pdf") as pdf:
        for m in MAPAS:
            fig = mapa(m["titulo"], m["subtitulo"], [c[n] for n in m["camadas"]], extensoes[m["extensao"]],
                       localizacao=municipios, destaque=projeto, crs_nome=CRS_NOME,
                       fontes="CNEFE/IBGE, IBGE, ANA, DNIT (estrutura)", autor=AUTOR)
            fig.savefig(pasta / f"{m['arquivo']}.png", dpi=150)
            pdf.savefig(fig)
            plt.close(fig)
            print("  ✔", m["arquivo"])
    print(f"{len(MAPAS)} mapas em {pasta} + caderno_de_mapas.pdf")


if __name__ == "__main__":
    main()
