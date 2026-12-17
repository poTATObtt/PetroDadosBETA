import pandas as pd


class TratamentoDados:
    def __init__(self, dados):
        self.dados = dados.copy()

    def remover_vazios(self):
        self.dados = self.dados.replace(r"^\s*$", pd.NA, regex=True)
        self.dados = self.dados.dropna(axis=0, how="all")
        self.dados = self.dados.dropna(axis=1, how="all")
        self.dados = self.dados.reset_index(drop=True)
        return self.dados

    def definir_cabecalho(self, linha=0):
        self.dados.columns = self.dados.iloc[linha]
        self.dados = self.dados.iloc[linha + 1 :].copy()
        self.dados = self.dados.reset_index(drop=True)
        self.dados.columns.name = None
        return self.dados

    def converter_numeros(self, colunas):
        for coluna in colunas:
            valores = self.dados[coluna].astype("string")
            valores = valores.str.strip()
            valores = valores.str.replace(".", "", regex=False)
            valores = valores.str.replace(",", ".", regex=False)
            self.dados[coluna] = pd.to_numeric(valores, errors="coerce")
        return self.dados

    def tratar_producao_estados(self):
        if self.dados.shape[1] != 7:
            raise ValueError("Estrutura de tabela incompatível")
        if not str(self.dados.columns[1]).startswith("Estado"):
            raise ValueError("Tabela de estados não identificada")
        self.dados.iloc[:, 4] = self.dados.iloc[:, 4].combine_first(
            self.dados.iloc[:, 5]
        )
        self.dados = self.dados.iloc[:, [1, 2, 3, 4, 6]].copy()
        self.dados.columns = [
            "Estado",
            "Petroleo_bbl_d",
            "Gas_Mm3_d",
            "Producao_total_boe_d",
            "Campos_produtores",
        ]
        return self.dados
