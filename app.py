"""Painel local do PetroDados. Execute com python -m streamlit run app.py."""

from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from petro_anp import ColetorANP, METRICAS, executar

st.set_page_config(page_title="PetroDados | Produção nacional", layout="wide")
st.html("""
<style>
.block-container {padding-top:3.8rem;max-width:1540px}
[data-testid="stSidebarUserContent"] {padding-top:2.6rem}
[data-testid="stMetric"] {background:linear-gradient(115deg,#16352a,#10241e);border:1px solid #305444;color:#f1fff6}
[data-testid="stMetric"] [data-testid="stMetricValue"] {font-size:clamp(1.3rem,2.3vw,2.25rem);font-weight:650;letter-spacing:-.04em}
[data-testid="stMetricLabel"] p {color:#a4e6c2!important}
.pd-brand {display:flex;align-items:center;font-size:1.55rem;font-weight:750;letter-spacing:-1px;gap:.6rem}
.pd-brand b {color:#50de9b}
.pd-kicker {color:#65dbab;font-size:.76rem;font-weight:700;letter-spacing:.13em}
h1 {letter-spacing:-.04em;font-size:clamp(1.8rem,3vw,2.55rem)!important;padding-top:0!important}
h3 {letter-spacing:-.025em}
[data-testid="stBaseButton-primary"] {background:#52db98!important;border-color:#52db98!important;color:#082117!important;font-weight:700}
[data-testid="stDownloadButton"] button {border-color:#429b70}
</style>""")
MESES = "Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split()
INDICADORES = ["Petróleo (bbl/d)", "Gás natural (Mm³/d)", "Produção total (boe/d)"]
GRUPOS = {"Operadoras": "Operadora", "Poços": "Poco"}


def numero(valor):
    return f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def periodo(mes):
    return MESES[int(mes[-2:]) - 1] + "/" + mes[:4]


import calendar
from base import mensal, comparar, planilha, BASE
from engenharia import CurvaDeclinio, ConversorUnidades as Conversor
from mapa import mapa

VERDE = "#54df9d"
PAGINAS = [
    "Visão geral",
    "Evolução histórica",
    "Mapa do Brasil",
    "Operadoras",
    "Poços",
    "Comparação mensal",
    "Calculadora",
    "Curvas de declínio",
    "Central de dados",
]
UNIDADES = ["bbl/d", "Mm³/d", "boe/d"]
ROTULOS = dict(zip(METRICAS, INDICADORES))
ROTULOS.update(
    {
        "Poco": "Poço",
        "Localizacao": "Localização",
        "Campos_produtores": "Campos produtores",
    }
)
ROTULOS.update(
    {
        m + "_pct": "Participação em " + t.split(" (")[0].lower() + " (%)"
        for m, t in zip(METRICAS, INDICADORES)
    }
)


@st.cache_data(show_spinner=False, max_entries=30)
def ler(mes):
    return mensal(mes)


def obter(mes):
    try:
        with st.spinner("Lendo " + periodo(mes) + "…"):
            return ler(mes)
    except Exception as e:
        st.error(f"Não foi possível validar {periodo(mes)}. {e}")
        st.stop()


def download(df, nome):
    st.download_button(
        "Baixar CSV",
        df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        nome + ".csv",
        "text/csv",
    )


def painel(df):
    dados = df.rename(columns=ROTULOS)
    formatos = {
        c: numero for c in dados.select_dtypes("number") if c != "Campos produtores"
    }
    st.dataframe(
        dados.style.format(formatos, na_rep="—"), hide_index=True, width="stretch"
    )


def linha(x, y, titulo):
    fig = go.Figure(
        go.Scatter(
            x=x,
            y=y,
            mode="lines+markers",
            line=dict(width=3, color=VERDE),
            marker=dict(size=6),
            fill="tozeroy",
            fillcolor="rgba(84,223,157,.08)",
            connectgaps=False,
        )
    )
    fig.update_layout(
        height=345,
        margin=dict(t=18, b=25, l=10, r=10),
        yaxis_title=titulo,
        separators=",.",
    )
    return fig


def cards(serie):
    for c, m, r in zip(st.columns(3), METRICAS, INDICADORES):
        c.metric(r, numero(serie[m]) if pd.notna(serie[m]) else "—", border=True)


def indicador():
    i = INDICADORES.index(st.selectbox("Indicador", INDICADORES))
    return METRICAS[i], UNIDADES[i]


def comparacao(abas, mes, anterior):
    st.subheader("Ranking de produção")
    a, b, c, d = st.columns([2.4, 2.6, 1.7, 3])
    grupo = a.radio("Ranking", list(GRUPOS), horizontal=True)
    chave = GRUPOS[grupo]
    indicador = b.selectbox("Indicador", INDICADORES)
    i = INDICADORES.index(indicador)
    medida = METRICAS[i]
    limite = c.selectbox("Posições", [5, 10, 15, 20], index=0)
    tabela = abas[chave].dropna(subset=[medida]).sort_values(medida, ascending=False)
    if chave == "Poco":
        st.caption(
            "A ANP lista os 30 primeiros poços por indicador. Ausência em um ranking não significa produção zero."
        )
    else:
        st.caption(
            "Registros com o mesmo nome de operadora são somados. A participação usa o total nacional da ANP."
        )
    busca = d.text_input(
        "Buscar operadora" if chave == "Operadora" else "Buscar poço ou campo",
        placeholder="Digite um nome…",
    )
    if busca.strip():
        filtro = tabela[chave].str.contains(
            busca.strip(), case=False, regex=False, na=False
        )
        if chave == "Poco":
            filtro |= tabela.Campo.str.contains(
                busca.strip(), case=False, regex=False, na=False
            )
        tabela = tabela[filtro]
    if tabela.empty:
        st.info("Nenhum registro encontrado. Tente outro nome.")
        st.stop()

    grafico = tabela.head(limite)[[chave, medida]].rename(
        columns={medida: periodo(mes)}
    )
    colunas = [periodo(mes)]
    if anterior:
        sigla = ["oleo", "gas", "total"][i]
        variacoes = abas[f"Var_{chave}_{sigla}"]
        grafico = grafico.merge(variacoes[[chave, "Anterior"]], how="left", on=chave)
        grafico.rename(columns={"Anterior": periodo(anterior)}, inplace=True)
        colunas.append(periodo(anterior))
    unidade = indicador.split("(")[1][:-1]
    with st.container(border=True):
        st.markdown(f"**{grupo} · {indicador}**")
        st.caption(
            f"{len(tabela)} registros no filtro  ·  Média de {numero(tabela[medida].mean())} {unidade}"
        )
        fig = go.Figure()
        for rotulo, cor in zip(colunas, ["#55df9e", "#829e97"]):
            valores = grafico[rotulo]
            fig.add_bar(
                y=grafico[chave],
                x=valores,
                orientation="h",
                name=rotulo,
                marker_color=cor,
                text=[numero(v) if pd.notna(v) else "" for v in valores],
                textposition="outside",
                textfont=dict(color="#e2f6eb", size=12),
                cliponaxis=False,
                hovertemplate="%{y}<br>%{text} "
                + unidade
                + "<extra>"
                + rotulo
                + "</extra>",
            )
        fig.update_layout(
            template="plotly_dark",
            barmode="group",
            bargap=0.32,
            bargroupgap=0.14,
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            height=max(205, (64 if anterior else 46) * len(grafico) + 52),
            legend=dict(orientation="h", y=1.025, yanchor="bottom", x=0),
            showlegend=True,
            margin=dict(t=42, b=5, l=0, r=95),
            separators=",.",
            font=dict(color="#e1f5e9", size=12),
        )
        fig.update_yaxes(
            categoryorder="array",
            categoryarray=grafico[chave].tolist()[::-1],
            automargin=True,
            showgrid=False,
            ticksuffix="  ",
            fixedrange=True,
        )
        fig.update_xaxes(visible=False, rangemode="tozero", fixedrange=True)
        st.plotly_chart(
            fig, width="stretch", theme=None, config={"displayModeBar": False}
        )

    def variacao(valor):
        if pd.isna(valor):
            return "—"
        return ("+" if valor > 0 else "") + numero(valor)

    def cor_variacao(valor):
        if pd.isna(valor) or valor == 0:
            return ""
        return "color: #62e8a2" if valor > 0 else "color: #ff8989"

    campos = [chave, medida]
    formatos = {medida: numero}
    if anterior:
        st.subheader(f"Variação de {periodo(anterior)} a {periodo(mes)}")
        tabela = tabela.merge(
            variacoes[[chave, "Anterior", "Diferenca", "Variacao_pct"]],
            on=chave,
            how="left",
        )
        st.caption(
            "O traço indica dado ausente ou percentual sem base de cálculo. As barras seguem a ordem do mês de referência."
        )
        campos += ["Anterior", "Diferenca", "Variacao_pct"]
        formatos.update(
            Anterior=numero,
            Diferenca=variacao,
            Variacao_pct=lambda v: variacao(v) + "%",
        )
    else:
        st.subheader("Detalhamento mensal")
    if chave == "Poco":
        campos += ["Campo", "Bacia", "Localizacao"]
    else:
        campos.append(medida + "_pct")
        formatos[medida + "_pct"] = lambda v: numero(v) + "%"

    # A formatação visual preserva as colunas numéricas para ordenação.
    titulos = {
        medida: f"{periodo(mes)} ({unidade})",
        "Poco": "Poço",
        "Diferenca": "Diferença",
        "Variacao_pct": "Variação",
        medida + "_pct": "Participação",
        "Localizacao": "Localização",
    }
    if anterior:
        titulos["Anterior"] = periodo(anterior)
    exibicao = tabela[campos].rename(columns=titulos)
    estilo = exibicao.style.format(
        {titulos[c]: f for c, f in formatos.items()}, na_rep="—"
    )
    if anterior:
        estilo = estilo.map(cor_variacao, subset=["Diferença", "Variação"])
    st.dataframe(estilo, hide_index=True, width="stretch")
    with st.expander("Conferência dos totais"):
        st.write("Soma das operadoras menos o total nacional publicado pela ANP.")
        controle = abas["Controle"].copy()
        controle["Medida"] = controle["Medida"].replace(
            dict(zip(METRICAS, INDICADORES))
        )
        controle = controle.rename(columns={"Diferenca": "Diferença"})
        st.dataframe(
            controle.style.format({"ANP": numero, "Diferença": variacao}),
            hide_index=True,
            width="stretch",
        )


fim = max(date.today(), date(2026, 10, 1))
opcoes = [str(d) for d in pd.period_range("2010-09", fim, freq="M")[::-1]]
with st.sidebar:
    st.html("""<div class="pd-brand"><svg width="38" height="44" viewBox="0 0 40 44">
    <path fill="#54df9d" d="M20 1C14 11 3 20 3 27a17 17 0 0034 0C37 20 26 11 20 1"/>
    <path stroke="#093226" stroke-width="4" d="M12 32v-7m8 7V15m8 17V21"/></svg>
    <span>Petro<b>Dados</b></span></div>""")
    st.caption("BRASIL  /  BOLETIM MENSAL")
    pagina = st.radio("Navegação", PAGINAS, label_visibility="collapsed")
    st.divider()
    if pagina not in PAGINAS[6:8]:
        mes = st.selectbox(
            "Mês de referência",
            opcoes,
            opcoes.index(st.session_state.get("escolha", "2026-10")),
            format_func=periodo,
        )
        st.session_state.escolha = mes
    st.markdown(f"[Boletins oficiais da ANP ↗]({ColetorANP.portal})")

ferramenta = pagina in PAGINAS[6:8]
st.html(
    '<div class="pd-kicker">PETRODADOS &nbsp; / &nbsp; '
    + ("ENGENHARIA" if ferramenta else "BRASIL &nbsp; / &nbsp; " + periodo(mes).upper())
    + "</div>"
)
st.title("Produção de petróleo e gás natural" if pagina == PAGINAS[0] else pagina)
if not ferramenta:
    abas = obter(mes)
    ops, pocos, estados = abas["Operadora"], abas["Poco"], abas["Estados"]
    totais = abas["Controle"].set_index("Medida").ANP
    anteriores = [m for m in opcoes if m < mes]

if pagina == PAGINAS[0]:
    cards(totais)
    a, b, c = st.columns(3)
     campos_brasil = int(estados.Campos_produtores.sum())

    if "Controle_UF" in abas:
        controle = abas["Controle_UF"].set_index("Indicador")

        campos_brasil = int(
            controle.loc["Campos_produtores", "Brasil"]
        )

        with st.expander("Divergências nos dados publicados pela ANP"):
            st.caption(
                "A soma estadual difere do total nacional publicado."
            )
            st.dataframe(controle)

    a.metric("Campos produtores", campos_brasil)
    b.metric("Operadoras por nome", len(ops))
    c.metric(
        "Petrobras · participação no petróleo",
        numero(ops.loc[ops.Operadora == "PETROBRAS", METRICAS[0] + "_pct"].sum()) + "%",
    )
    st.divider()
    m, u = indicador()
    a, b = st.columns([1.6, 1])
    with a:
        st.subheader("Produção por estado")
        tab = estados.sort_values(m)
        fig = go.Figure(
            go.Bar(
                x=tab[m],
                y=tab.Estado,
                orientation="h",
                marker_color=VERDE,
                text=tab[m].map(numero),
                textposition="outside",
                cliponaxis=False,
            )
        )
        fig.update_layout(
            height=380,
            xaxis_visible=False,
            yaxis_automargin=True,
            margin=dict(l=0, r=100, t=0, b=0),
        )
        st.plotly_chart(fig)
    with b:
        st.subheader("Líderes do mês")
        for df, chave, titulo in [
            (ops, "Operadora", "Operadora"),
            (pocos, "Poco", "Poço"),
            (estados, "Estado", "Estado"),
        ]:
            r = df.loc[df[m].idxmax()]
            with st.container(border=True):
                st.caption(titulo.upper())
                st.markdown(f"**{r[chave]}** · {numero(r[m])} {u}")

elif pagina == PAGINAS[1]:
    st.caption(
        "O mês de referência encerra o intervalo. A primeira consulta de cada PDF pode levar alguns minutos."
    )
    # Priorizar somente os meses consecutivos que já estão no computador.
    alcance = 0
    for anterior_local in anteriores[:5]:
        if not (BASE / "cache_anp" / (anterior_local + ".xlsx")).exists():
            break
        alcance += 1
    inicio = st.selectbox(
        "Primeiro mês",
        [mes] + anteriores,
        index=alcance,
        format_func=periodo,
    )
    grupo = st.radio("Série", ["Brasil", "Operadora", "Estado"], horizontal=True)
    nome = (
        st.selectbox(grupo, sorted((ops if grupo == "Operadora" else estados)[grupo]))
        if grupo != "Brasil"
        else "Brasil"
    )
    m, u = indicador()
    janela = st.slider("Média móvel em meses", 2, 6, 3)
    if not st.button("Gerar histórico", type="primary") and st.session_state.get(
        "intervalo"
    ) != (inicio, mes):
        st.stop()
    st.session_state.intervalo = (inicio, mes)
    registros = []
    meses = pd.period_range(inicio, mes, freq="M")
    barra = st.progress(0)
    for k, p in enumerate(meses):
        chave = str(p)
        try:
            dados = ler(chave)
            if grupo == "Brasil":
                v = dados["Controle"].set_index("Medida").loc[m, "ANP"]
            else:
                df = dados["Operadora" if grupo == "Operadora" else "Estados"]
                v = df.set_index(grupo)[m].get(nome, float("nan"))
        except Exception as exc:
            st.warning(f"{periodo(chave)} sem dados válidos. {exc}")
            v = float("nan")
        registros.append([chave, v])
        barra.progress((k + 1) / len(meses))
    barra.empty()
    hist = pd.DataFrame(registros, columns=["Mês", m])
    y = hist[m]
    if y.isna().all():
        st.warning("Sem observações nesse intervalo.")
        st.stop()
    hist["Variação mensal (%)"] = (
        y.pct_change(fill_method=None).where(y.shift() != 0) * 100
    )
    hist["Média móvel"] = y.rolling(janela).mean()
    a, b, c = st.columns(3)
    for col, rot, idx in [(a, "Mínimo", y.idxmin()), (b, "Máximo", y.idxmax())]:
        col.metric(rot + " · " + periodo(hist.loc[idx, "Mês"]), numero(y[idx]))
    c.metric(
        "Variação acumulada",
        (
            numero(100 * (y.iloc[-1] / y.iloc[0] - 1)) + "%"
            if len(y) > 1 and y.iloc[0] > 0 and pd.notna(y.iloc[-1])
            else "—"
        ),
    )
    fig = linha(hist["Mês"], y, u)
    fig.data[0].name = nome
    fig.add_scatter(
        x=hist["Mês"],
        y=hist["Média móvel"],
        name=f"Média de {janela} meses",
        line=dict(color="#eec071"),
    )
    fig.update_xaxes(type="category")
    st.plotly_chart(fig)
    painel(hist)
    download(hist, "historico")
elif pagina == PAGINAS[2]:
    m, u = indicador()
    a, b = st.columns([1.1, 1])
    with a:
        st.plotly_chart(mapa(estados, m, u, numero))
        st.caption(
            "Verde mais claro indica maior participação. Cinza indica ausência de registro. Malha simplificada do IBGE."
        )
    with b:
        uf = st.selectbox("Estado", estados.Estado)
        r = estados.set_index("Estado").loc[uf]
        st.metric("Produção · " + u, numero(r[m]), border=True)
        st.metric("Participação nacional", numero(r[m] / totais[m] * 100) + "%")
        st.metric("Campos produtores", int(r.Campos_produtores))
        st.caption(
            f"Petróleo · {numero(r[METRICAS[0]])} bbl/d  |  Gás · {numero(r[METRICAS[1]])} Mm³/d"
        )
    painel(estados.sort_values(m, ascending=False))
elif pagina in PAGINAS[3:5]:
    operador = pagina == PAGINAS[3]
    chave = "Operadora" if operador else "Poco"
    df = abas[chave]
    opcoes_nome = df.sort_values(METRICAS[0], ascending=False)[chave].tolist()
    nome = st.selectbox(
        "Operadora" if operador else "Identificação do poço", opcoes_nome
    )
    r = df.set_index(chave).loc[nome]
    if not operador:
        st.markdown(f"**{r.Campo}** · Bacia de {r.Bacia} · {r.Localizacao}")
        st.caption(
            "O boletim publica os 30 líderes de cada indicador. Traços indicam valores ausentes no ranking."
        )
    cards(r)
    if operador:
        st.caption("As entradas com o mesmo nome foram somadas.")
    elif pd.notna(r[METRICAS[0]]) and r[METRICAS[0]] > 0 and pd.notna(r[METRICAS[1]]):
        st.metric(
            "RGO estimada (m³/m³)",
            numero(Conversor.rgo(r[METRICAS[1]], r[METRICAS[0]])),
        )
        st.caption(
            "Estimativa com vazões arredondadas do boletim. Pressupõe condições de referência compatíveis."
        )
    st.subheader("Posição no mês")
    for m, t in zip(METRICAS, INDICADORES):
        if pd.isna(r[m]):
            continue
        pos = int(df[m].rank(ascending=False, method="min")[df[chave] == nome].iloc[0])
        pct = 100 * r[m] / totais[m]
        st.markdown(
            f"**{pos}º · {t}**  ·  {numero(pct)}% do Brasil  ·  Média do grupo publicado {numero(df[m].mean())}"
        )
        st.progress(min(1.0, float(r[m] / df[m].max())))
    st.caption("As barras mostram a proporção em relação ao líder de cada indicador.")
    if anteriores and st.checkbox(
        "Comparar períodos",
        value=(BASE / "cache_anp" / (anteriores[0] + ".xlsx")).exists(),
    ):
        ref = st.selectbox("Comparar com", anteriores, format_func=periodo)
        ant = obter(ref)[chave].set_index(chave)
        antes = ant.reindex([nome]).iloc[0][METRICAS].astype(float)
        atual = r[METRICAS].astype(float)
        painel(
            pd.DataFrame(
                {
                    "Indicador": INDICADORES,
                    periodo(ref): antes.values,
                    periodo(mes): atual.values,
                    "Variação (%)": (
                        (atual - antes) / antes.where(antes != 0) * 100
                    ).values,
                }
            )
        )
elif pagina == PAGINAS[5]:
    anterior = (
        st.selectbox("Comparar com", anteriores, format_func=periodo)
        if anteriores
        and st.checkbox(
            "Comparar períodos",
            value=(BASE / "cache_anp" / (anteriores[0] + ".xlsx")).exists(),
        )
        else None
    )
    if anterior:
        abas = comparar(abas, obter(anterior))
    comparacao(abas, mes, anterior)
    st.download_button(
        "Exportar comparação em Excel", planilha(abas), f"{mes}_vs_{anterior}.xlsx"
    )
elif pagina == PAGINAS[6]:
    op = st.selectbox(
        "Cálculo",
        [
            "Barris para m³",
            "m³ para barris",
            "Volume mensal e anual",
            "Razão gás-óleo",
            "Variação percentual",
        ],
    )
    if op in ["Barris para m³", "m³ para barris"]:
        b = op == "Barris para m³"
        v = st.number_input("Volume em " + ("barris" if b else "m³"), 0.0, value=1000.0)
        st.metric(
            "Volume convertido",
            numero(Conversor.metros(v) if b else Conversor.barris(v))
            + (" m³" if b else " bbl"),
            border=True,
        )
        st.caption("1 barril de petróleo = 0,158987294928 m³.")
    elif op == "Volume mensal e anual":
        q = st.number_input("Vazão constante (bbl/d)", 0.0, value=10000.0)
        dia = st.date_input("Escolha uma data do mês", format="DD/MM/YYYY")
        a, b = st.columns(2)
        a.metric(
            "Volume no mês (bbl)",
            numero(q * calendar.monthrange(dia.year, dia.month)[1]),
        )
        b.metric(
            "Volume no ano (bbl)",
            numero(q * (366 if calendar.isleap(dia.year) else 365)),
        )
    elif op == "Razão gás-óleo":
        gas = st.number_input("Gás (mil m³/d)", 0.0, value=120.0)
        oleo = st.number_input("Petróleo (bbl/d)", 0.0, value=10000.0)
        st.metric(
            "RGO (m³/m³)", numero(Conversor.rgo(gas, oleo)) if oleo else "Indefinida"
        )
        st.caption(
            "Razão entre os volumes de gás e óleo em condições de referência compatíveis."
        )
    else:
        a = st.number_input("Valor inicial", 0.0, value=100.0)
        b = st.number_input("Valor final", 0.0, value=130.0)
        st.metric("Variação", numero((b - a) / a * 100) + "%" if a else "Indefinida")
elif pagina == PAGINAS[7]:
    st.caption(
        "Simulação didática de declínio exponencial de Arps com taxa nominal constante. Parâmetros ilustrativos, sem ajuste a poços reais."
    )
    a, b, c = st.columns(3)
    q = a.number_input("Vazão inicial (bbl/d)", 0.0, value=10000.0)
    d = b.number_input("Declínio nominal anual (%)", 0.0, 200.0, 15.0)
    anos = c.slider("Horizonte (anos)", 1, 30, 10)
    curva = CurvaDeclinio(q, d / 100)
    serie = pd.DataFrame(
        [
            [k, k / 12, curva.vazao(k / 12), curva.acumulado(k / 12)]
            for k in range(anos * 12 + 1)
        ],
        columns=["Mês", "Ano", "Vazão (bbl/d)", "Acumulado (bbl)"],
    )
    a, b = st.columns(2)
    a.metric("Vazão final (bbl/d)", numero(curva.vazao(anos)), border=True)
    b.metric("Produção acumulada (bbl)", numero(curva.acumulado(anos)), border=True)
    eixo = st.radio("Exibir", list(serie.columns[2:]), horizontal=True)
    fig = linha(serie.Ano, serie[eixo], eixo)
    fig.update_traces(mode="lines")
    fig.update_xaxes(title="Tempo (anos)")
    st.plotly_chart(fig)
    st.latex(r"q(t)=q_i e^{-Dt}")
    st.caption(
        "D é o percentual nominal dividido por 100. Cada ano tem 365 dias. O modelo desconsidera paradas, intervenções e limite econômico."
    )
    download(serie, "declinio")
else:
    grupo = st.selectbox(
        "Tabela",
        list(abas),
        format_func=lambda x: {
            "Originais_p14": "Operadoras antes do agrupamento",
            "Poco": "Poços",
            "Operadora": "Operadoras",
            "Controle": "Conferência nacional",
        }.get(x, x),
    )
    df = abas[grupo]
    filtro = st.text_input("Pesquisar em todas as colunas")
    if filtro.strip():
        df = df[
            df.astype(str)
            .apply(lambda c: c.str.contains(filtro.strip(), case=False, regex=False))
            .any(axis=1)
        ]
    st.caption(
        f"{len(df)} linhas · O CSV segue a pesquisa. O Excel contém todas as tabelas do mês."
    )
    painel(df)
    download(df, f"{grupo}_{mes}")
    st.download_button("Baixar Excel completo", planilha(abas), mes + ".xlsx")
    if st.button("Consultar PDF original"):
        try:
            pdf = ColetorANP.obter(mes)
            st.download_button(
                "Baixar boletim PDF",
                pdf.read_bytes(),
                pdf.name,
                "application/pdf",
                on_click="ignore",
            )
        except Exception as e:
            st.error(str(e))
    st.markdown(f"[Ver publicações da ANP]({ColetorANP.portal})")
