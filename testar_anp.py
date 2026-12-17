"""Teste de integração dos dois boletins e da planilha gerada."""

import pandas as pd
from petro_anp import executar, METRICAS, Analise

import sys

arquivo = sys.argv[1] if len(sys.argv) > 1 else executar("2026-10", "2026-09")
abas = pd.read_excel(arquivo, sheet_name=None)
assert len(abas["Originais_p14"]) == 50
assert len(abas["Operadora"]) == 49
assert len(abas["Poco"]) == 37
assert abas["Controle"]["Diferenca"].abs().max() < 0.06
assert abas["Operadora_oleo"].iloc[0]["Operadora"] == "PETROBRAS"
assert abas["Operadora_oleo"].iloc[0][METRICAS[0]] == 3825747.74
assert abas["Poco_oleo"].iloc[0]["Poco"] == "7-BAC-1-SPS"
assert abas["Poco_oleo"].iloc[0][METRICAS[0]] == 58849
for coluna, sigla in zip(METRICAS, ["oleo", "gas", "total"]):
    for chave in ["Operadora", "Poco"]:
        ranking = abas[chave + "_" + sigla]
        assert ranking[coluna].is_monotonic_decreasing
        if chave == "Poco":
            assert len(ranking) == 30
        assert (
            abs(
                ranking[coluna].mean()
                - abas["Medias"]
                .query("Grupo == @chave and Indicador == @coluna")["Media"]
                .iloc[0]
            )
            < 1e-6
        )
        variacoes = abas["Var_" + chave + "_" + sigla].dropna()
        assert len(variacoes) > 0
        assert (
            (variacoes.Atual - variacoes.Anterior - variacoes.Diferenca).abs() < 1e-6
        ).all()
        assert (
            (
                variacoes.Diferenca / variacoes.Anterior * 100 - variacoes.Variacao_pct
            ).abs()
            < 1e-6
        ).all()
print("OK - Operadoras, poços, totais, rankings, médias e variações.")
