"""Diagnóstico de comunidades no entorno de 20 km de um projeto.

1. Converte os endereços (CSV com lat/lon) em pontos e reprojeta para UTM
2. Agrupa domicílios em comunidades com DBSCAN (núcleos com >= 6 casas a até 400 m umas das outras)
3. Dá nome a cada agrupamento cruzando com a base de localidades (vizinho mais próximo, até 1,5 km)
4. Calcula domicílios, população estimada, escolas/saúde/templos, distância, faixa e direção
5. Exporta CSV, GeoJSON, KML e um gráfico de direção × distância

Uso:  python src/comunidades.py
"""
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

RAIZ = Path(__file__).resolve().parents[1]
DATA, OUT = RAIZ / "data", RAIZ / "outputs"
UTM = "EPSG:31980"  # SIRGAS 2000 / UTM 20S
RAIO_KM = 20
FAIXAS = [(0, "Dentro do projeto"), (5, "0–5 km"), (10, "5–10 km"), (20, "10–20 km")]
MORADORES_POR_DOMICILIO = 2.8  # média aproximada do Censo 2022; ajuste com o dado do município
DBSCAN_EPS_M, DBSCAN_MIN = 400, 6
ESPECIES = {1: "domicilio", 3: "agropecuario", 4: "escola", 5: "saude", 8: "religioso"}
DIRECOES = ["N", "NE", "L", "SE", "S", "SO", "O", "NO"]


def carregar():
    cnefe = pd.read_csv(DATA / "enderecos_cnefe.csv")
    pontos = gpd.GeoDataFrame(cnefe, geometry=gpd.points_from_xy(cnefe["LONGITUDE"], cnefe["LATITUDE"]), crs="EPSG:4674").to_crs(UTM)
    pontos["tipo"] = pontos["COD_ESPECIE"].map(ESPECIES)
    projeto = gpd.read_file(DATA / "area_projeto.geojson").to_crs(UTM)
    localidades = gpd.read_file(DATA / "localidades.geojson").to_crs(UTM)
    return pontos, projeto, localidades


def faixa(dist_km, dentro):
    if dentro:
        return FAIXAS[0][1]
    return next(nome for limite, nome in FAIXAS[1:] if dist_km <= limite)


def direcao(dx, dy):
    azimute = (np.degrees(np.arctan2(dx, dy)) + 360) % 360
    return DIRECOES[int(((azimute + 22.5) % 360) // 45)], azimute


def main() -> None:
    OUT.mkdir(exist_ok=True)
    pontos, projeto_gdf, localidades = carregar()
    projeto = projeto_gdf.union_all()
    entorno = projeto.buffer(RAIO_KM * 1000)
    pontos = pontos[pontos.within(entorno)].copy()

    # 2. agrupamento espacial de domicílios
    dom = pontos[pontos["tipo"] == "domicilio"].copy()
    dom["grupo"] = DBSCAN(eps=DBSCAN_EPS_M, min_samples=DBSCAN_MIN).fit_predict(np.c_[dom.geometry.x, dom.geometry.y])
    agrup = dom[dom["grupo"] >= 0].dissolve("grupo", aggfunc={"COD_ESPECIE": "size"}).rename(columns={"COD_ESPECIE": "domicilios"})
    agrup["geometry"] = agrup.convex_hull.buffer(150)  # contorno do núcleo
    agrup = agrup.reset_index()

    # equipamentos sociais dentro de cada núcleo
    equip = gpd.sjoin(pontos[pontos["tipo"].isin(["escola", "saude", "religioso"])], agrup[["grupo", "geometry"]], predicate="within")
    contagem = equip.pivot_table(index="grupo", columns="tipo", values="COD_ESPECIE", aggfunc="size")
    agrup = agrup.join(contagem.reindex(columns=["escola", "saude", "religioso"]), on="grupo").fillna(0)
    agrup[["escola", "saude", "religioso"]] = agrup[["escola", "saude", "religioso"]].astype(int)

    # 3. nome pela localidade mais próxima (até 1,5 km)
    centroides = agrup.set_geometry(agrup.centroid)
    nomes = gpd.sjoin_nearest(centroides[["grupo", "geometry"]], localidades, max_distance=1500, distance_col="dist_nome_m")
    nomes = nomes.sort_values("dist_nome_m").drop_duplicates("grupo")
    agrup = agrup.merge(nomes[["grupo", "nome"]], on="grupo", how="left")
    agrup["verificar_campo"] = agrup["nome"].isna()
    sem_domicilio = localidades[~localidades["nome"].isin(agrup["nome"])]

    # 4. indicadores
    c_proj = projeto.centroid
    linhas = []
    for _, r in agrup.iterrows():
        cen = r.geometry.centroid
        dist = r.geometry.distance(projeto.boundary) / 1000
        dentro = projeto.contains(cen)
        d, az = direcao(cen.x - c_proj.x, cen.y - c_proj.y)
        linhas.append({"dist_limite_km": 0.0 if dentro else round(dist, 1), "faixa": faixa(dist, dentro), "direcao": d, "azimute": round(az)})
    agrup = agrup.join(pd.DataFrame(linhas))
    agrup["populacao_estimada"] = (agrup["domicilios"] * MORADORES_POR_DOMICILIO).round().astype(int)
    isolados = dom[dom["grupo"] < 0]
    agrup = agrup.sort_values(["dist_limite_km", "domicilios"], ascending=[True, False]).reset_index(drop=True)
    agrup.insert(0, "id", [f"C{i + 1:02d}" for i in range(len(agrup))])
    agrup["nome"] = agrup["nome"].fillna("Núcleo sem nome (" + agrup["id"] + ")")

    cols = ["id", "nome", "domicilios", "populacao_estimada", "escola", "saude", "religioso", "faixa", "dist_limite_km",
            "direcao", "azimute", "verificar_campo"]
    agrup[cols].to_csv(OUT / "comunidades.csv", index=False)
    agrup[cols + ["geometry"]].to_crs("EPSG:4326").to_file(OUT / "comunidades.geojson")
    agrup.assign(Name=agrup["id"] + " · " + agrup["nome"],
                 Description=agrup["domicilios"].astype(str) + " domicílios · " + agrup["faixa"])[["Name", "Description", "geometry"]] \
        .to_crs("EPSG:4326").to_file(OUT / "comunidades.kml", driver="KML")
    isolados[["COD_UNICO_ENDERECO", "geometry"]].to_file(OUT / "domicilios_isolados.geojson")

    # 5. gráfico polar: direção e distância de cada comunidade
    fig = plt.figure(figsize=(6.5, 6.5))
    ax = fig.add_subplot(projection="polar")
    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    cores = {"Dentro do projeto": "#c0392b", "0–5 km": "#e67e22", "5–10 km": "#f1c40f", "10–20 km": "#7f8c8d"}
    for f, cor in cores.items():
        g = agrup[agrup["faixa"] == f]
        ax.scatter(np.radians(g["azimute"]), g["dist_limite_km"], s=g["domicilios"] * 6, color=cor, alpha=0.75,
                   edgecolor="black", linewidth=0.5)
        ax.scatter([], [], s=60, color=cor, edgecolor="black", linewidth=0.5, label=f)  # símbolo de tamanho fixo na legenda
    for _, r in agrup.iterrows():
        ax.annotate(r["id"], (np.radians(r["azimute"]), r["dist_limite_km"]), fontsize=7, ha="center", va="center")
    ax.set_xticks(np.radians(np.arange(0, 360, 45)), DIRECOES)
    ax.set_rlim(0, RAIO_KM)
    ax.set_rticks([5, 10, 15, 20], ["5 km", "10 km", "15 km", "20 km"], fontsize=7)
    ax.set_title("Comunidades por direção e distância do limite\n(tamanho = nº de domicílios)", fontsize=10)
    ax.legend(loc="lower left", bbox_to_anchor=(-0.12, -0.12), fontsize=8)
    fig.savefig(OUT / "direcao_distancia.png", dpi=130, bbox_inches="tight")
    plt.close(fig)

    print(agrup[cols].drop(columns=["azimute"]).to_string(index=False))
    print(f"\n{len(agrup)} comunidades, {agrup['domicilios'].sum()} domicílios agrupados "
          f"(~{agrup['populacao_estimada'].sum()} pessoas); {len(isolados)} domicílios isolados")
    print(f"Sem nome na base (verificar em campo): {agrup['verificar_campo'].sum()}")
    print(f"Localidades da base sem domicílios no entorno: {', '.join(sem_domicilio['nome'])}")


if __name__ == "__main__":
    main()
