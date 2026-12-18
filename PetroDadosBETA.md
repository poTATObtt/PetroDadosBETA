# PetroDados — Produção de petróleo e gás natural no Brasil

**Arthur Ueoka** · Engenharia de Petróleo · Computação II

## 1. Introdução

A análise de dados de produção de petróleo e gás natural é uma atividade fundamental para o acompanhamento do desempenho de campos produtores, poços e bacias sedimentares.

Diversas instituições disponibilizam informações sobre a produção de hidrocarbonetos, como a Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP). Entretanto, a diversidade de formatos, a quantidade de informações e a distribuição dos dados entre diferentes plataformas podem dificultar sua interpretação e comparação.

Nesse contexto, o projeto PetroDados propõe o desenvolvimento de uma aplicação em Python capaz de coletar, organizar, processar e apresentar dados provenientes de fontes oficiais, permitindo uma análise integrada das informações do setor petrolífero.

Uma das perguntas que orientaram o desenvolvimento foi quanto a produção de petróleo operada pela Petrobras variou de setembro para outubro de 2026. Para responder, o programa identifica a mesma operadora nos dois boletins, compara as vazões médias diárias e calcula a variação percentual.

## 2. Como executar o projeto

Extraia todo o ZIP em uma pasta nova. Mantenha os arquivos Python, as planilhas e a pasta de configuração juntos. No Windows com Python instalado, dê dois cliques em `iniciar.bat`. O arquivo instala as bibliotecas e inicia o painel no navegador.

Para executar pelo VS Code, abra a pasta que contém `app.py` e use o terminal integrado.

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Se o navegador não abrir automaticamente, acesse o endereço local exibido no terminal. Para encerrar o servidor, pressione **Ctrl+C** no terminal.

A primeira instalação requer internet. Depois dela, o painel pode consultar localmente oito meses já processados, abril e maio de 2024 e maio a outubro de 2026. Para consultar outras datas ou obter os PDFs originais, o programa precisa de internet quando os arquivos ainda não estão na pasta `dados`.

## 3. Escolha das fontes

A ANP é a fonte dos dados de produção. Usar os boletins de uma única agência permite comparar os resultados calculados com os totais nacionais do mesmo documento. Mesmo dentro dessa série, a apresentação das tabelas mudou entre 2024 e 2026. A integração de outras instituições exigiria conferir também as definições dos indicadores e as unidades de cada fonte. O IBGE fornece apenas os limites geográficos dos estados.

## 4. Organização do código

O programa separa a leitura dos arquivos, o tratamento das tabelas e a apresentação no navegador. Essa divisão permitiu corrigir a leitura dos boletins antigos sem alterar as fórmulas da calculadora.

| Arquivo | Responsabilidade |
|---|---|
| `app.py` | Exibe as nove páginas com Streamlit e os gráficos interativos com Plotly. |
| `base.py` | Coordena a consulta mensal, valida os resultados e gera planilhas com pandas e openpyxl. |
| `leitor_dados.py` | Abre arquivos locais. A leitura dos PDFs usa pdfplumber. |
| `tratamento_dados.py` | Limpa tabelas, organiza cabeçalhos e converte números brasileiros. |
| `petro_anp.py` | Localiza boletins, extrai operadoras e poços e calcula rankings e variações. |
| `mapa.py` e `mapa.json` | Associam os estados à malha geográfica do IBGE. |
| `engenharia.py` | Reúne conversões de unidades e o modelo de declínio exponencial. |

### 4.1 Diagrama de classes

As setas tracejadas indicam dependências de uso. O diagrama inclui os módulos de integração para mostrar onde as classes são chamadas.

```mermaid
classDiagram
    direction TB

    class App {
        <<module>>
        +carregar_interface()
    }

    class Base {
        <<module>>
        +extrair(data)
        +mensal(data)
        +comparar(atual, antigo)
        +planilha(abas)
    }

    class ColetorANP {
        +str portal
        +periodo(data)
        +localizar(html, data)
        +obter(data, pasta)
    }

    class Links {
        +list urls
        +__init__()
        +handle_starttag(tag, attrs)
    }

    class HTMLParser {
        <<library>>
        +feed(data)
    }

    class LeitorDados {
        +Path caminho
        +__init__(caminho)
        +ler()
        +ler_pdf()
        +ler_csv()
        +ler_excel()
        +ler_json()
        +ler_txt()
    }

    class TratamentoDados {
        +DataFrame dados
        +__init__(dados)
        +remover_vazios()
        +definir_cabecalho(linha)
        +converter_numeros(colunas)
        +tratar_producao_estados()
    }

    class Operadora {
        +extrair(texto) DataFrame
    }

    class Poco {
        +extrair(paginas) DataFrame
    }

    class Analise {
        +ranking(df, coluna)
        +comparar(anterior, atual, chave, coluna)
    }

    class ConversorUnidades {
        +float M3_BBL
        +metros(barris)
        +barris(metros)
        +rgo(gas_mil, oleo)
    }

    class CurvaDeclinio {
        +float inicial
        +float taxa
        +vazao(anos)
        +acumulado(anos)
    }

    App ..> Base : consulta dados
    App ..> ConversorUnidades : realiza conversoes
    App ..> CurvaDeclinio : simula declinio
    App ..> ColetorANP : consulta boletins

    Base ..> ColetorANP : solicita arquivos
    Base ..> LeitorDados : realiza leitura
    Base ..> TratamentoDados : trata dados
    Base ..> Analise : compara periodos
    Base ..> Operadora : via processar
    Base ..> Poco : via processar

    ColetorANP ..> Links : identifica links
    HTMLParser <|-- Links

    style App fill:#14532d,color:#ffffff,stroke:#4ade80
    style Base fill:#14532d,color:#ffffff,stroke:#4ade80
    style ColetorANP fill:#064e3b,color:#ffffff
    style LeitorDados fill:#064e3b,color:#ffffff
    style TratamentoDados fill:#064e3b,color:#ffffff
    style Operadora fill:#064e3b,color:#ffffff
    style Poco fill:#064e3b,color:#ffffff
    style Analise fill:#064e3b,color:#ffffff
    style ConversorUnidades fill:#064e3b,color:#ffffff
    style CurvaDeclinio fill:#064e3b,color:#ffffff
    style Links fill:#064e3b,color:#ffffff
    style HTMLParser fill:#374151,color:#ffffff
```

A classe `LeitorDados` armazena o caminho do arquivo. A classe `TratamentoDados` mantém uma cópia da tabela para preservar os dados originais. Já `CurvaDeclinio` armazena a vazão inicial e a taxa de cada cenário. As operações que independem de uma instância específica, como comparar duas tabelas, usam métodos estáticos.

### 4.2 Exemplo de consulta mensal

O trecho abaixo pertence a `base.py`. Quando a planilha já existe, a função evita repetir o download e a extração do PDF. O parâmetro `sheet_name=None` permite ler todas as abas em um dicionário.

```python
def mensal(data):
    ColetorANP.periodo(data)
    caminho = BASE / "cache_anp" / (data + ".xlsx")
    if not caminho.exists():
        dados = extrair(data)
        caminho.parent.mkdir(exist_ok=True)
        caminho.write_bytes(planilha(dados))
    return pd.read_excel(caminho, sheet_name=None)
```

## 5. Como usar o painel

| Página | Exemplo de uso |
|---|---|
| Visão geral | Escolher outubro de 2026 e conferir o total nacional e o estado líder. |
| Evolução histórica | Selecionar maio a outubro de 2026, escolher o indicador e clicar em **Gerar histórico**. |
| Mapa do Brasil | Selecionar o Rio de Janeiro para consultar sua participação nacional. |
| Operadoras | Consultar a Petrobras e verificar sua posição no ranking. |
| Poços | Localizar um poço pelo código e consultar o campo e as vazões disponíveis. |
| Comparação mensal | Comparar outubro com setembro de 2026, filtrar por operadora e exportar a análise. |
| Calculadora | Converter barris em metros cúbicos ou estimar o volume mensal a vazão constante. |
| Curvas de declínio | Alterar a taxa nominal anual e observar o efeito na vazão e na produção acumulada. |
| Central de dados | Pesquisar registros, baixar o CSV filtrado ou exportar a planilha mensal completa. |

## 6. Cálculos e resultados

### 6.1 Produção operada pela Petrobras

A comparação dos boletins de setembro e outubro de 2026 mostrou uma redução aproximada de **6,16%** na vazão média diária de petróleo operada pela Petrobras.

| Indicador | Resultado |
|---|---:|
| Setembro de 2026 | 4.076.763,42 bbl/d |
| Outubro de 2026 | 3.825.747,74 bbl/d |
| Diferença | −251.015,68 bbl/d |

A variação percentual é a diferença dividida pelo valor anterior e multiplicada por 100. O painel deixa o percentual em branco quando a base é zero ou falta um registro. A produção operada mede a produção sob responsabilidade da operadora. A participação societária de cada consorciado é uma informação distinta.

### 6.2 Engenharia de petróleo

O programa converte barris em metros cúbicos usando 0,158987294928 m³ por barril. Para estimar a razão gás-óleo em m³/m³, multiplica a vazão de gás em milhares de m³/d por 1.000 e divide pela vazão de óleo convertida para m³/d. O cálculo pressupõe condições de referência compatíveis.

O simulador considera declínio exponencial com vazão inicial de óleo $q_i$, taxa nominal anual $D$ em fração e tempo $t$ em anos de 365 dias.

$$q(t)=q_i e^{-Dt}$$

Para $D>0$, a produção acumulada em barris é $365 q_i(1-e^{-Dt})/D$. Com taxa zero, a vazão permanece constante e a produção acumulada é $365 q_i t$. O cenário é didático e não foi ajustado ao histórico de um poço real.

## 7. Testes e limitações

Para verificar a interface, os dados locais e os cálculos básicos, execute o primeiro comando. O segundo teste reprocessa os PDFs de setembro e outubro de 2026 e pode exigir acesso à internet.

```powershell
python testar_painel.py
python testar_anp.py
```

Os testes do painel passaram nas nove páginas e verificaram os oito meses incluídos no pacote. Dois problemas encontrados durante o desenvolvimento ilustram a importância de conferir a extração.

- **Cabeçalhos fragmentados.** Em outubro de 2026, o PDF dividiu palavras entre colunas e deslocou o total nacional. A leitura prioriza linhas completas e mantém o tratamento da grade como alternativa.
- **Precisão numérica.** Em maio de 2024, a ANP publicou o petróleo em números inteiros. O primeiro leitor exigia duas casas decimais. A versão corrigida aceita os dois formatos e confere as somas considerando a precisão publicada. Para esse mês, o painel recuperou 3.317.932 bbl/d e 271 campos produtores.

Os boletins apresentam os 30 primeiros poços de cada indicador. A ausência de um poço em uma lista não permite concluir que sua produção foi zero. Outros períodos podem exigir adaptações de leitura. Os oito meses incluídos formam dois intervalos separados.

## 8. Conclusão

O PetroDados permite acompanhar a produção brasileira desde o boletim original até a comparação entre períodos. A conferência dos totais revelou como mudanças nos cabeçalhos e na precisão numérica afetam a extração. Para ampliar a série histórica, a próxima prioridade é validar cada novo formato de boletim antes de incorporar os resultados ao painel.

## 9. Fontes

- [ANP — Boletim Mensal da Produção de Petróleo e Gás Natural](https://www.gov.br/anp/pt-br/centrais-de-conteudo/publicacoes/boletins-anp/boletim-mensal-da-producao-de-petroleo-e-gas-natural). Edições de abril e maio de 2024 e de maio a outubro de 2026, páginas 11, 14 e 20 a 22.
- [IBGE — Malha simplificada do Brasil por unidade da federação](https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=UF).
