"""Boletins mensais da ANP. Execute com --help para ver as opções."""

import argparse
import re
import unicodedata
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote
from urllib.request import urlopen
from html.parser import HTMLParser
import pandas as pd
from leitor_dados import LeitorDados

BASE = Path(__file__).resolve().parent
METRICAS = ["Petroleo_bbl_d", "Gas_Mm3_d", "Producao_total_boe_d"]
NUM = r"(\d+(?:\.\d{3})*(?:,\d{1,2})?)(?![\d.,])"


def tolerancias(texto, quantidade):
    """Soma dos erros máximos de arredondamento da tabela e do total."""
    total = re.search(r"Total\s+" + r"\s+".join([NUM] * 3), texto)
    if not total:
        raise ValueError("Total nacional ausente na tabela estadual.")
    return pd.Series([
        (quantidade + 1) * 0.5 * 10 ** (-len(v.partition(",")[2])) + 1e-6
        for v in total.groups()
    ], index=METRICAS)
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()


def numero(valor):
    return float(valor.replace(".", "").replace(",", "."))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        url = dict(attrs).get("href")
        if tag == "a" and url:
            self.urls.append(url)


class ColetorANP:
    portal = (
        "https://www.gov.br/anp/pt-br/centrais-de-conteudo/publicacoes/"
        "boletins-anp/boletim-mensal-da-producao-de-petroleo-e-gas-natural"
    )

    @staticmethod
    def periodo(data):
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", data):
            raise ValueError("Use AAAA-MM, por exemplo 2026-10")
        return data[:4], MESES[int(data[-2:]) - 1]

    @classmethod
    def localizar(cls, html, data):
        ano, mes = cls.periodo(data)
        pagina = Links()
        pagina.feed(html)
        encontrados = set()
        for link in pagina.urls:
            url = urljoin(cls.portal, link)
            partes = urlparse(url)
            if partes.scheme != "https" or partes.hostname != "www.gov.br":
                continue
            nome = unquote(partes.path).lower().split(".pdf")[0].split("/")[-1]
            if ".pdf" not in partes.path.lower():
                continue
            nome = re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", nome))
            if (
                re.search(mes + r"[a-z]*(?:20)?" + ano[-2:] + r"(?!\d)", nome)
                or ano + data[-2:] in nome
                or data[-2:] + ano in nome
                or (ano in partes.path and mes in nome)
            ):
                encontrados.add(url)
        if len(encontrados) != 1:
            raise ValueError(
                f"{data}: {len(encontrados)} PDFs possíveis. Use o arquivo local de {cls.portal}"
            )
        return encontrados.pop()

    @classmethod
    def obter(cls, data, pasta=BASE / "dados"):
        ano, mes = cls.periodo(data)
        destino = pasta / f"boletimANP{mes}{ano[-2:]}.pdf"
        if destino.is_file():
            return destino
        with urlopen(cls.portal, timeout=40) as resposta:
            url = cls.localizar(resposta.read().decode("utf-8", "replace"), data)
        print("Fonte:", url)
        with urlopen(url, timeout=60) as resposta:
            pdf = resposta.read()
        if not pdf.startswith(b"%PDF-"):
            raise ValueError("A resposta da ANP não é um PDF")
        pasta.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(pdf)
        return destino


class Operadora:

    def __init__(self, texto):
        self.texto = texto
        self.dados = None

    def extrair(self):
        texto = self.texto
        """Lê os dois blocos da página, preservando nomes repetidos."""
        padrao = r"\uf164\s*([^\uf164\n]+?)\s+" + r"\s+".join([NUM] * 3)
        linhas = re.findall(padrao, texto)
        if not linhas or len(linhas) != texto.count("\uf164"):
            raise ValueError("Operadoras incompletas. Confira o layout da página 14.")
        self.dados = pd.DataFrame(
            [[nome.strip(), *map(numero, valores)]
             for nome, *valores in linhas],
            columns=["Operadora", *METRICAS]
        )

        return self.dados
class Poco:

    def __init__(self, paginas):
        self.paginas = paginas
        self.dados = None

    def extrair(self):
        paginas = self.paginas
        """Uma linha por poço e indicador. Ausência em ranking não significa zero."""
        quadros = []
        for pagina, medida, unidade in zip(
            [20, 21, 22], METRICAS, ["bbl/d", "Mm³/d", "boe/d"]
        ):
            linhas = []
            for tabela in paginas[pagina - 1]["tabelas"]:
                cab = str(tabela.head(3).values.tolist()).lower()
                if "poço" not in cab or unidade.lower() not in cab:
                    continue
                for linha in tabela.values:
                    itens = [
                        " ".join(str(x).split())
                        for x in linha
                        if pd.notna(x) and str(x).strip()
                    ]
                    if len(itens) == 5 and re.fullmatch(r"[\d.]+(?:,\d+)?", itens[-1]):
                        linhas.append([*itens[:-1], numero(itens[-1])])
            df = pd.DataFrame(
                linhas, columns=["Poco", "Campo", "Bacia", "Localizacao", medida]
            )
            if len(df) != 30 or not df.Poco.is_unique:
                raise ValueError(
                    f"Ranking inesperado na página {pagina}. Confira o boletim."
                )
            quadros.append(df)
        todos = pd.concat(quadros, ignore_index=True)
        if (
            todos.groupby("Poco")[["Campo", "Bacia", "Localizacao"]]
            .nunique()
            .gt(1)
            .any()
            .any()
        ):
            raise ValueError("Metadados divergentes para o mesmo poço")
       self.dados = todos.groupby("Poco", as_index=False).first()

        return self.dados

class Analise:
    @staticmethod
    def ranking(df, coluna):
        return (
            df.dropna(subset=[coluna])
            .sort_values(coluna, ascending=False)
            .reset_index(drop=True)
        )

    @staticmethod
    def comparar(anterior, atual, chave, coluna):
        """Variação atual menos anterior. Base zero não admite percentual."""
        a = anterior.set_index(chave)[coluna]
        b = atual.set_index(chave)[coluna]
        dados = pd.DataFrame({"Anterior": a, "Atual": b})
        dados["Diferenca"] = b - a
        dados["Variacao_pct"] = (b - a).div(a.where(a != 0)) * 100
        return dados.reset_index()


def processar(paginas, data):
    if len(paginas) < 22 or f"{data[5:]}/{data[:4]}" not in paginas[0]["texto"]:
        raise ValueError("Confira o período e o layout do boletim")
    total = re.search(r"Total\s+" + r"\s+".join([NUM] * 3), paginas[10]["texto"])
    if not total:
        raise ValueError("Total nacional não encontrado na página 11")
    nacional = pd.Series(list(map(numero, total.groups())), index=METRICAS)
    operadora = Operadora(paginas[13]["texto"])
    brutas = operadora.extrair()
    operadoras = brutas.groupby("Operadora", as_index=False)[METRICAS].sum()
    diferenca = operadoras[METRICAS].sum() - nacional
    if (diferenca.abs() > tolerancias(paginas[10]["texto"], len(brutas))).any():
        raise ValueError(f"Totais divergentes na página 14: {diferenca}")
    for medida in METRICAS:
        operadoras[medida + "_pct"] = 100 * operadoras[medida] / nacional[medida]
       poco = Poco(paginas)
    pocos = poco.extrair()
    print(
        data,
        len(brutas),
        "registros,",
        len(operadoras),
        "nomes,",
        len(pocos),
        "poços distintos",
    )
    print("Diferenças frente à ANP:", diferenca.round(3).to_dict())
    return {
        "Operadora": operadoras,
        "Poco": pocos,
        "Originais_p14": brutas,
        "Controle": pd.DataFrame({"ANP": nacional, "Diferenca": diferenca})
        .rename_axis("Medida")
        .reset_index(),
    }


def executar(data, anterior=None, pasta=BASE / "dados", saida=BASE / "resultados"):
    if anterior and anterior >= data:
        raise ValueError("O período anterior deve preceder o atual")

    def ler(mes):
        return processar(LeitorDados(ColetorANP.obter(mes, pasta)).ler(), mes)

    atual = ler(data)
    antigo = ler(anterior) if anterior else None
    saida.mkdir(parents=True, exist_ok=True)
    destino = saida / (data + (f"_vs_{anterior}" if anterior else "") + ".xlsx")
    medias = []
    with pd.ExcelWriter(destino, engine="openpyxl") as excel:
        for nome, tabela in atual.items():
            tabela.to_excel(excel, sheet_name=nome, index=False)
        for chave in ["Operadora", "Poco"]:
            for medida, sigla in zip(METRICAS, ["oleo", "gas", "total"]):
                ranking = Analise.ranking(atual[chave], medida)
                medias.append([chave, medida, len(ranking), ranking[medida].mean()])
                ranking.to_excel(excel, sheet_name=f"{chave}_{sigla}", index=False)
                if antigo:
                    comp = Analise.comparar(antigo[chave], atual[chave], chave, medida)
                    comp.to_excel(excel, sheet_name=f"Var_{chave}_{sigla}", index=False)
        pd.DataFrame(
            medias, columns=["Grupo", "Indicador", "Quantidade", "Media"]
        ).to_excel(excel, sheet_name="Medias", index=False)
        for aba in excel.book.worksheets:
            aba.freeze_panes = "B2"
            aba.auto_filter.ref = aba.dimensions
            for col in aba.columns:
                aba.column_dimensions[col[0].column_letter].width = min(
                    55, max(len(str(c.value)) for c in col) + 3
                )
    print("Planilha:", destino)
    return destino


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mes", nargs="?", default="2026-10")
    parser.add_argument("--anterior")
    args = parser.parse_args()
    executar(args.mes, args.anterior)
