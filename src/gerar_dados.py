"""Gera dados sintéticos para o diagnóstico de comunidades no entorno de um projeto fictício:

- data/enderecos_cnefe.csv     pontos de endereço no estilo do CNEFE/IBGE (domicílios, escolas,
                               postos de saúde, templos, estabelecimentos agropecuários)
- data/localidades.geojson     localidades com nome (levantamento de campo / base cartográfica)
- data/area_projeto.geojson, data/municipios.geojson, data/hidrografia.geojson, data/rodovias.geojson

Códigos de espécie do endereço (como no CNEFE 2022): 1 domicílio particular, 3 estabelecimento
agropecuário, 4 ensino, 5 saúde, 8 religioso."""
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import voronoi_diagram

RNG = np.random.default_rng(1212)
BASE = Path(__file__).resolve().parents[1] / "data"
UTM = "EPSG:31980"  # SIRGAS 2000 / UTM 20S
C = (420_000, 8_950_000)  # ~ -9,5° / -63,7° (Rondônia)

COMUNIDADES = [  # (nome ou None, dx km, dy km, domicílios)
    ("Comunidade São Raimundo", -17, 6, 64), ("Vila Boa Vista do Jacundá", -15, -7, 112),
    ("Comunidade Nossa Senhora de Nazaré", -14, 15, 38), ("Ramal do Cupuí", 20, 4, 47),
    ("Vila Nova Aliança", 22, -10, 95), ("Comunidade Santa Luzia", 16, 18, 26),
    ("Comunidade Bom Jesus do Tapiri", -2, -21, 33), (None, 9, -19, 21), (None, -24, -1, 14),
    ("Colocação Seringal Arara", 3, 2, 9), (None, 26, 15, 12), ("Comunidade Igarapé Preto", -6, 24, 18),
]
LOCALIDADES_SEM_DOMICILIO = [("Antigo Seringal Paxiúba", 12, 12), ("Porto do Cedro", -19, -15)]


def sinuosa(pontos, amp, n=60):
    linha = LineString(pontos)
    d = np.linspace(0, linha.length, n)
    base = np.array([linha.interpolate(x).coords[0] for x in d])
    desvio = np.convolve(RNG.normal(0, amp, n), np.ones(5) / 5, mode="same")
    return LineString(base + np.c_[desvio, -desvio * 0.5])


def main() -> None:
    BASE.mkdir(exist_ok=True)
    ang = np.linspace(0, 2 * np.pi, 36, endpoint=False)
    raio = 11_500 * (1 + 0.2 * np.sin(2 * ang + 1) + 0.07 * RNG.normal(size=ang.size))
    projeto = Polygon(zip(C[0] + raio * np.cos(ang), C[1] + raio * np.sin(ang))).buffer(600).buffer(-600)

    rios = gpd.GeoDataFrame({"nome": ["Rio Jacundá", "Igarapé Tapiri"], "ordem": [1, 2]}, geometry=[
        sinuosa([(C[0] - 30_000, C[1] + 45_000), (C[0] - 16_000, C[1] + 8_000), (C[0] - 15_000, C[1] - 10_000), (C[0] - 26_000, C[1] - 45_000)], 900),
        sinuosa([(C[0] + 15_000, C[1] + 30_000), (C[0] + 2_000, C[1] + 2_000), (C[0] - 15_500, C[1] - 4_000)], 600),
    ], crs=UTM)
    rodovias = gpd.GeoDataFrame({"nome": ["RO-000", "Ramal do Cupuí"], "tipo": ["estadual", "ramal"]}, geometry=[
        sinuosa([(C[0] + 32_000, C[1] - 45_000), (C[0] + 21_000, C[1] - 8_000), (C[0] + 19_000, C[1] + 12_000), (C[0] + 28_000, C[1] + 45_000)], 500),
        sinuosa([(C[0] + 21_000, C[1] + 3_000), (C[0] + 12_000, C[1] + 4_000)], 200),
    ], crs=UTM)

    regiao = box(C[0] - 90_000, C[1] - 80_000, C[0] + 90_000, C[1] + 80_000)
    sementes = MultiPoint([(C[0] - 28_000, C[1] + 20_000), (C[0] + 35_000, C[1] + 10_000), (C[0] - 5_000, C[1] - 50_000),
                           (C[0] + 60_000, C[1] - 55_000), (C[0] - 70_000, C[1] - 40_000), (C[0] + 10_000, C[1] + 65_000)])
    celulas = [c.intersection(regiao) for c in voronoi_diagram(sementes, envelope=regiao).geoms]
    municipios = gpd.GeoDataFrame({"municipio": ["Nova Itapirema", "Santo Antônio do Urucum", "Igarapé do Sol",
                                                 "Rio Claro do Norte", "Serra Azul", "Bom Futuro do Jacundá"][:len(celulas)]},
                                  geometry=celulas, crs=UTM)

    enderecos, localidades = [], []

    def ponto(x, y, especie):
        enderecos.append((especie, x, y))

    for nome, dx, dy, n in COMUNIDADES:
        cx, cy = C[0] + dx * 1000, C[1] + dy * 1000
        espalhamento = 120 + 22 * np.sqrt(n)
        for _ in range(n):
            ponto(cx + RNG.normal(0, espalhamento), cy + RNG.normal(0, espalhamento), 1)
        if n >= 25:
            ponto(cx + RNG.normal(0, 60), cy + RNG.normal(0, 60), 4)
        if n >= 60:
            ponto(cx + RNG.normal(0, 60), cy + RNG.normal(0, 60), 5)
        if RNG.random() < 0.75:
            ponto(cx + RNG.normal(0, 60), cy + RNG.normal(0, 60), 8)
        if nome:
            localidades.append((nome, Point(cx + RNG.normal(0, 250), cy + RNG.normal(0, 250))))
    for nome, dx, dy in LOCALIDADES_SEM_DOMICILIO:
        localidades.append((nome, Point(C[0] + dx * 1000, C[1] + dy * 1000)))

    # moradias isoladas e sítios ao longo dos rios e estradas
    for linha, qtd in [(rios.geometry[0], 70), (rios.geometry[1], 30), (rodovias.geometry[0], 90)]:
        for d in RNG.uniform(0, linha.length, qtd):
            p = linha.interpolate(d)
            ponto(p.x + RNG.normal(0, 600), p.y + RNG.normal(0, 600), RNG.choice([1, 3], p=[0.6, 0.4]))

    cnefe = gpd.GeoDataFrame({"cod_especie": [e for e, _, _ in enderecos]},
                             geometry=gpd.points_from_xy([x for _, x, _ in enderecos], [y for _, _, y in enderecos]), crs=UTM).to_crs("EPSG:4674")
    tabela = pd.DataFrame({"COD_UNICO_ENDERECO": RNG.choice(10**12, len(cnefe), replace=False) + 11 * 10**12,
                           "COD_ESPECIE": cnefe["cod_especie"], "LATITUDE": cnefe.geometry.y.round(6), "LONGITUDE": cnefe.geometry.x.round(6)})
    tabela.sample(frac=1, random_state=1).to_csv(BASE / "enderecos_cnefe.csv", index=False)

    gpd.GeoDataFrame({"nome": [n for n, _ in localidades]}, geometry=[g for _, g in localidades], crs=UTM).to_crs("EPSG:4674").to_file(BASE / "localidades.geojson")
    gpd.GeoDataFrame({"nome": ["Projeto Florestal Jacundá"]}, geometry=[projeto], crs=UTM).to_crs("EPSG:4674").to_file(BASE / "area_projeto.geojson")
    for nome, gdf in [("municipios", municipios), ("hidrografia", rios), ("rodovias", rodovias)]:
        gdf.to_crs("EPSG:4674").to_file(BASE / f"{nome}.geojson")
    print(f"{len(tabela)} endereços, {len(localidades)} localidades com nome")


if __name__ == "__main__":
    main()
