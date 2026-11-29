# 🏘️ Comunidades no Entorno + Série de Mapas Padronizada

🇧🇷 Português · [🇺🇸 English](README.en.md)

Diagnóstico de **quem vive no entorno de 20 km** de um projeto florestal: os núcleos de domicílios são identificados automaticamente a partir de pontos de endereço (estilo CNEFE/IBGE), nomeados, medidos e classificados por distância e direção. Na sequência, uma **série de mapas com layout cartográfico padronizado** é gerada por código: grade UTM, escala, norte, legenda, mapa de localização e quadro de informações, tudo num caderno PDF.

![Comunidades no entorno](outputs/mapas/02_comunidades_entorno.png)

## 🎯 Desafio
Projetos de carbono, licenciamento e estudos socioambientais precisam mapear as **comunidades afetadas** para planejar consulta (CLPI), engajamento e salvaguardas. Na prática:
- a base oficial de endereços traz **pontos soltos**, não "comunidades";
- os nomes vêm de **outra base** (localidades, levantamento de campo), que nem sempre coincide;
- o relatório exige **vários mapas com a mesma identidade visual**, refeitos a cada atualização.

## ⚙️ Método
1. **Pontos de endereço → UTM.** O CSV com lat/lon (SIRGAS 2000) vira pontos em **UTM 20S**. Ficam só os endereços até 20 km do limite.
2. **Agrupamento com DBSCAN** (`scikit-learn`): um núcleo é um grupo de **≥ 6 domicílios a até 400 m** uns dos outros. O que sobra é classificado como domicílio isolado. O contorno do núcleo é o fecho convexo com 150 m de *buffer*.
3. **Nome por vizinho mais próximo** (`sjoin_nearest`, até 1,5 km) na base de localidades:
   - núcleos **sem nome** são marcados para **verificação em campo**;
   - localidades **sem domicílios** também são listadas, porque podem ter sido abandonadas ou estar mal posicionadas.
4. **Indicadores por comunidade:**
   - domicílios e população estimada (domicílios × 2,8 moradores, média do Censo 2022);
   - escolas, unidades de saúde e templos (*join* espacial);
   - distância ao limite, faixa (dentro / 0–5 / 5–10 / 10–20 km) e direção (N, NE, ...).
5. **Série de mapas** ([`src/cartografia.py`](src/cartografia.py)): um layout A4 reaproveitável. Cada mapa é só uma **lista de camadas** em [`src/mapas.py`](src/mapas.py), e a legenda se monta a partir do estilo de cada camada. Saem os PNGs e o `caderno_de_mapas.pdf`.

## 🔍 Resultados
- **12 comunidades** (489 domicílios, **~1.370 pessoas**) e **64 domicílios isolados** no entorno de 20 km.
- **1 núcleo dentro do projeto** (Colocação Seringal Arara, 9 domicílios) e **2 comunidades a menos de 5 km**, incluindo a maior, a Vila Boa Vista do Jacundá com 111 domicílios. São a prioridade de consulta.
- **3 núcleos sem nome** na base vão para checagem de campo, e **2 localidades** da base não têm nenhum domicílio por perto.
- As comunidades se concentram a **oeste (rio)** e a **leste (rodovia)**, padrão típico de ocupação ribeirinha e de beira de estrada.

| ID | Comunidade | Domicílios | Pop. estimada | Escola | Saúde | Faixa | Direção |
|---|---|---|---|---|---|---|---|
| C01 | Colocação Seringal Arara | 9 | 25 | – | – | Dentro do projeto | NE |
| C02 | Vila Boa Vista do Jacundá | 111 | 311 | ✔ | ✔ | 0–5 km | SO |
| C03 | Comunidade São Raimundo | 64 | 179 | ✔ | ✔ | 0–5 km | O |
| C04 | Ramal do Cupuí | 47 | 132 | ✔ | – | 5–10 km | L |

Tabela completa: [`outputs/comunidades.csv`](outputs/comunidades.csv). Também saem `comunidades.kml` para campo e `comunidades.geojson`.

| Localização | Equipamentos sociais | Direção × distância |
|---|---|---|
| ![](outputs/mapas/01_localizacao.png) | ![](outputs/mapas/03_equipamentos_sociais.png) | ![](outputs/direcao_distancia.png) |

## 📐 Metodologias de referência
A caracterização das comunidades do entorno alimenta a parte socioambiental do documento de projeto (PD):
- **Verra (VCS):** projetos sob [VM0048 v1.0 — Reducing Emissions from Deforestation and Forest Degradation](https://verra.org/documents/methodology-for-reducing-emissions-from-deforestation-and-forest-degradation) precisam identificar as **partes interessadas locais**, consultá-las e descrever os impactos sociais. A série de mapas padronizada é a base dos mapas exigidos no PD.
- **[Cercarbono](https://www.cercarbono.com/):** a certificação de projetos de uso da terra inclui **salvaguardas sociais e ambientais**, que dependem de saber quem vive no entorno e a que distância.

> Este repositório é uma **simplificação didática** com dados sintéticos: mostra a lógica geoespacial por trás dessas etapas, mas não substitui a aplicação integral das metodologias, das ferramentas oficiais nem da validação/verificação por terceiros.

## 🗂️ Dados
| Arquivo | Conteúdo |
|---|---|
| `data/enderecos_cnefe.csv` | Pontos de endereço com espécie (1 domicílio, 3 agropecuário, 4 ensino, 5 saúde, 8 religioso) |
| `data/localidades.geojson` | Localidades com nome |
| `data/area_projeto.geojson`, `municipios`, `hidrografia`, `rodovias` | Bases de referência |

> ⚠️ **Dados sintéticos** (`src/gerar_dados.py`), com nomes de lugares fictícios. Para dados reais:
> [CNEFE – Censo 2022 (IBGE)](https://www.ibge.gov.br/estatisticas/sociais/populacao/38734-cadastro-nacional-de-enderecos-para-fins-estatisticos.html) · [Localidades e malhas (IBGE)](https://www.ibge.gov.br/geociencias/downloads-geociencias.html) · [Base Hidrográfica (ANA)](https://metadados.snirh.gov.br/).

## ▶️ Como rodar
```bash
pip install -r requirements.txt
python src/gerar_dados.py
python src/comunidades.py
python src/mapas.py
```

## 🛠️ Tecnologias
Python · GeoPandas · scikit-learn (DBSCAN) · Shapely · Matplotlib (layout cartográfico) · KML · SIRGAS 2000 / UTM
