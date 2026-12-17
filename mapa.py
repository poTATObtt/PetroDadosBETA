"""Polígonos simplificados do IBGE, incorporados para uso offline."""

import json
from pathlib import Path
import plotly.graph_objects as go

UFS = dict(
    zip(
        "11 12 13 14 15 16 17 21 22 23 24 25 26 27 28 29 31 32 33 35 41 42 43 50 51 52 53".split(),
        "Rondônia|Acre|Amazonas|Roraima|Pará|Amapá|Tocantins|Maranhão|Piauí|Ceará|Rio Grande do Norte|Paraíba|Pernambuco|Alagoas|Sergipe|Bahia|Minas Gerais|Espírito Santo|Rio de Janeiro|São Paulo|Paraná|Santa Catarina|Rio Grande do Sul|Mato Grosso do Sul|Mato Grosso|Goiás|Distrito Federal".split(
            "|"
        ),
    )
)


def mapa(df, medida, unidade, formatar):
    estados = df.set_index("Estado")
    fig = go.Figure()
    malha = json.loads(Path(__file__).with_name("mapa.json").read_text(encoding="utf8"))
    for f in malha["features"]:
        nome = UFS[f["properties"]["codarea"]]
        geom = f["geometry"]
        poligonos = (
            geom["coordinates"]
            if geom["type"] == "MultiPolygon"
            else [geom["coordinates"]]
        )
        cor = "#233932"
        texto = f"<b>{nome}</b><br>Sem registro no boletim"
        if nome in estados.index:
            r = estados.loc[nome]
            pct = r[medida] / df[medida].sum() * 100
            cor = ["#125846", "#138260", "#32b577", "#74de8f", "#cbf79d"][
                sum(pct >= n for n in [0.1, 1, 5, 20])
            ]
            texto = (
                f"<b>{nome}</b><br>{formatar(r[medida])} {unidade}<br>{formatar(pct)}% da soma estadual"
                f"<br>{int(r.Campos_produtores)} campos<br>Óleo: {formatar(r.Petroleo_bbl_d)} bbl/d"
                f"<br>Gás: {formatar(r.Gas_Mm3_d)} Mm³/d"
            )
        for p in poligonos:
            x, y = zip(*p[0])
            fig.add_scatter(
                x=x,
                y=y,
                mode="lines",
                line=dict(width=1, color="#0a1714"),
                fill="toself",
                fillcolor=cor,
                hoveron="fills",
                name=texto,
                hoverinfo="name",
                hoverlabel=dict(namelength=-1),
            )
    fig.update_layout(
        showlegend=False,
        height=475,
        margin=dict(l=0, r=0, b=0, t=0),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False, scaleanchor="x"),
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig
