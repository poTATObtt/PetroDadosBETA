from pathlib import Path
import json
import pandas as pd
import pdfplumber


class LeitorDados:
    def __init__(self, caminho):
        self.caminho = Path(caminho)

    def ler_pdf(self):
        paginas = []
        with pdfplumber.open(self.caminho) as pdf:
            for numero, pagina in enumerate(pdf.pages, start=1):
                texto = pagina.extract_text()
                tabelas = pagina.extract_tables()
                tabelas_convertidas = []
                for tabela in tabelas:
                    df = pd.DataFrame(tabela)
                    tabelas_convertidas.append(df)
                paginas.append(
                    {"pagina": numero, "texto": texto, "tabelas": tabelas_convertidas}
                )
        return paginas

    def ler_csv(self):
        for cod in ("utf-8-sig", "cp1252"):
            try:
                return pd.read_csv(
                    self.caminho,
                    sep=None,
                    engine="python",
                    dtype=str,
                    encoding=cod,
                    keep_default_na=False,
                )
            except UnicodeDecodeError:
                if cod == "cp1252":
                    raise

    def ler_excel(self):
        return pd.read_excel(
            self.caminho, sheet_name=None, dtype=str, keep_default_na=False
        )

    def ler_json(self):
        return json.loads(self.caminho.read_text(encoding="utf-8-sig"))

    def ler_txt(self):
        try:
            return self.caminho.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            return self.caminho.read_text(encoding="cp1252")

    def ler(self):
        """Seleciona a leitura conforme o formato."""
        leitores = {
            ".pdf": self.ler_pdf,
            ".xlsx": self.ler_excel,
            ".csv": self.ler_csv,
            ".txt": self.ler_txt,
            ".json": self.ler_json,
        }
        ext = self.caminho.suffix.lower()
        if ext not in leitores:
            raise ValueError("Formato de arquivo não suportado")
        return leitores[ext]()
