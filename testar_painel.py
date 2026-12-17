"""Testes locais das nove telas, sem precisar abrir um navegador."""

from streamlit.testing.v1 import AppTest
from engenharia import CurvaDeclinio, ConversorUnidades
from math import isclose

assert isclose(ConversorUnidades.barris(ConversorUnidades.metros(42)), 42)
assert CurvaDeclinio(100, 0).acumulado(1) == 36500
assert isclose(CurvaDeclinio(100, 0.1).vazao(1), 90.4837418)
a = AppTest.from_file("app.py", default_timeout=120).run()
for i, n in enumerate(a.sidebar.radio[0].options):
    a.sidebar.radio[0].set_value(n).run()
    if i == 1:
        a.button[0].click().run()
    assert not a.exception and not a.error, (a.exception, a.error)
    if i == 0:
        assert a.metric[0].value == "4.488.458,49"
    if i == 5:
        assert len(a.dataframe[0].value) == 49
    print("OK", n)
from base import mensal, METRICAS

for numero in range(5, 11):
    mes = f"2026-{numero:02d}"
    dados = mensal(mes)
    assert len(dados["Estados"]) == 11
    assert dados["Controle"].Diferenca.abs().max() < 0.10
    assert (dados["Poco"][METRICAS].count() == 30).all()
    print("OK", mes)

a.sidebar.radio[0].set_value("Visão geral").run()
a.sidebar.selectbox[0].set_value("2024-05").run()
assert not a.exception and not a.error
assert a.metric[0].value == "3.317.932,00"
assert a.metric[3].value == "271"
a.sidebar.radio[0].set_value("Comparação mensal").run()
assert not a.exception and not a.error
assert len(a.dataframe[0].value) == 53
for mes in ["2024-04","2024-05"]:
    abas = mensal(mes)
    assert len(abas["Estados"])==11
    assert (abas["Poco"][METRICAS].count()==30).all()
    print("OK",mes)
