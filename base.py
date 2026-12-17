"""Extração por competência e cache local por mês."""

import pandas as pd
import re
from petro_anp import NUM, tolerancias
from petro_anp import BASE, ColetorANP, LeitorDados, METRICAS, processar, Analise
from tratamento_dados import TratamentoDados
from io import BytesIO


def extrair(data):
    paginas = LeitorDados(ColetorANP.obter(data)).ler()
    abas = processar(paginas, data)
    texto = paginas[10]["texto"]
    # Em 2024 a grade do PDF divide as colunas de cabeçalho e de valores.
    # Priorizar as linhas completas e usar a grade como alternativa.
    padrao = r"^([A-Za-zÀ-ÿ ]+?) +" + " +".join([NUM] * 3) + r" +(\d+) *$"
    linhas = re.findall(padrao, texto, re.M)
    if linhas and linhas[-1][0] == "Total" and any(r[0]=="Rio de Janeiro" for r in linhas):
        tratar = TratamentoDados(pd.DataFrame(linhas, columns=["Estado", *METRICAS, "Campos_produtores"]))
    else:
        tabela = next((t for t in paginas[10]["tabelas"] if t.isin(["Rio de Janeiro"]).any().any()), None)
        if tabela is None:
            raise ValueError("Tabela estadual incompatível com este formato de boletim.")
        tratar = TratamentoDados(tabela)
        tratar.remover_vazios()
        tratar.definir_cabecalho()
        tratar.tratar_producao_estados()
    df = tratar.converter_numeros(METRICAS + ["Campos_produtores"])
    if df.isna().any().any() or (df.Estado == "Total").sum() != 1:
        raise ValueError("Confira a tabela estadual da página 11.")
    estados = df[df.Estado != "Total"].reset_index(drop=True)
    delta = estados[METRICAS].sum().to_numpy() - abas["Controle"].ANP.to_numpy()
    if (
        (abs(delta) > tolerancias(texto, len(estados)).to_numpy()).any()
        or estados.Campos_produtores.sum() != df.iloc[-1].Campos_produtores
    ):
        grade = next(
            (t for t in paginas[10]["tabelas"]
             if t.isin(["Rio de Janeiro"]).any().any()),
            None
        )

        if grade is None or estados.Estado.duplicated().any():
            raise ValueError("Tabela estadual inválida.")

        registros = []

        for row in grade.values:
            itens = [
                str(x).strip() for x in row
                if pd.notna(x) and str(x).strip()
            ]

            if not itens or itens[0] == "Estado":
                continue

            if itens[:2] == ["Total", "Total"]:
                itens = itens[1:]

            registros.append(tuple(itens))

        if registros != linhas or len(estados) < 2:
            raise ValueError("Inconsistência na extração estadual.")

        colunas = [*METRICAS, "Campos_produtores"]

        controle = pd.DataFrame({
            "Indicador": colunas,
            "Brasil": [df.iloc[-1][c] for c in colunas],
            "Soma estadual": [estados[c].sum() for c in colunas]
        })

        controle["Diferença"] = (
            controle["Brasil"] - controle["Soma estadual"]
        ).round(5)

        abas["Controle_UF"] = controle
    abas["Estados"] = estados
    return abas


def planilha(abas):
    saida = BytesIO()
    with pd.ExcelWriter(saida, engine="openpyxl") as writer:
        for nome, df in abas.items():
            df.to_excel(writer, sheet_name=nome, index=False)
            aba = writer.sheets[nome]
            aba.freeze_panes = "B2"
            aba.auto_filter.ref = aba.dimensions
            for col in aba.columns:
                aba.column_dimensions[col[0].column_letter].width = min(
                    56, max(len(str(c.value)) for c in col) + 4
                )
    return saida.getvalue()


def mensal(data):
    ColetorANP.periodo(data)
    caminho = BASE / "cache_anp" / (data + ".xlsx")
    if not caminho.exists():
        dados = extrair(data)
        caminho.parent.mkdir(exist_ok=True)
        caminho.write_bytes(planilha(dados))
    return pd.read_excel(caminho, sheet_name=None)


def comparar(atual, antigo):
    abas = atual.copy()
    for grupo in ["Poco", "Operadora"]:
        for medida, sigla in zip(METRICAS, ["oleo", "gas", "total"]):
            abas[f"Var_{grupo}_{sigla}"] = Analise.comparar(
                antigo[grupo], atual[grupo], grupo, medida
            )
    return abas
