# PetroDados — Produção de petróleo e gás natural no Brasil

**Computação II · Arthur Ueoka**

O projeto reúne dados dos boletins mensais da ANP para analisar a distribuição da produção entre estados, operadoras e poços. A escolha de uma fonte comum facilita a comparação de unidades e a conferência dos resultados com os totais nacionais. O mapa usa o IBGE apenas para delimitar as unidades da federação.

## Execução

Extraia o pacote inteiro em uma pasta nova, mantendo a subpasta .streamlit. No Windows com Python instalado, abra iniciar.bat. Esse arquivo instala as dependências e inicia o servidor local. Outra opção é abrir a pasta que contém app.py no VS Code e executar no terminal:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Para encerrar, pressione Ctrl+C no terminal. O projeto inclui oito meses de tabelas processadas em cache_anp. Após instalar as dependências, a demonstração de abril e maio de 2024 e de maio a outubro de 2026 funciona sem baixar os boletins. A consulta dos PDFs originais e de novas competências requer internet se os arquivos não estiverem em dados. Para atualizar uma edição, mova a planilha daquele mês e o PDF local para outra pasta e reinicie a aplicação.

## Roteiro de demonstração

1. Na visão geral de outubro, observe os indicadores nacionais e alterne entre petróleo, gás e produção total. O estado com maior vazão de petróleo é o Rio de Janeiro.
2. Em Evolução histórica, selecione maio a outubro e clique em Gerar histórico. Compare a série nacional com a de uma operadora. A média móvel usa apenas janelas completas. A variação acumulada exige os dois extremos e base positiva.
3. No mapa, consulte a participação por estado. As faixas de cor começam em 0%, 0,1%, 1%, 5% e 20% da soma estadual. Valores ausentes ficam em cinza.
4. Abra os perfis de operadoras e poços. Na comparação mensal, observe a mudança da produção operada pela Petrobras entre setembro e outubro. Na central, pesquise uma empresa e exporte os resultados.
5. Na calculadora, converta barris em metros cúbicos. No simulador, ajuste o declínio nominal e compare a vazão final e o volume acumulado com o caso de taxa zero.

## Implementação e validação

- leitor_dados.py contém LeitorDados, que lê PDF, CSV, Excel, JSON e TXT. tratamento_dados.py contém TratamentoDados, que limpa a tabela estadual e corrige cabeçalhos fragmentados.
- petro_anp.py concentra a coleta e o processamento das operadoras e poços. base.py valida os totais, guarda planilhas mensais e prepara as comparações. mapa.py desenha os polígonos locais. app.py reúne a navegação e as visualizações.
- engenharia.py reúne ConversorUnidades e CurvaDeclinio. A razão gás-óleo é calculada em m³/m³, convertendo mil m³/d e bbl/d. Nos poços, as vazões publicadas são arredondadas. A estimativa exige ambas as medições e vazão de óleo positiva.
- O modelo exponencial usa q(t) = qi exp(−Dt). Para D maior que zero, o acumulado é 365 qi (1 − exp(−Dt))/D. Para D igual a zero, é 365 qi t. O tempo está em anos e D é a taxa nominal anual em fração. Trata-se de um cenário didático sem ajuste aos dados da ANP.

Execute `python testar_painel.py` para verificar as nove páginas, cálculos básicos e cobertura das oito planilhas. Para reprocessar setembro e outubro diretamente dos PDFs, execute `python testar_anp.py` com conexão à internet ou com os PDFs locais. Esse teste adicional cria uma planilha de comparação em resultados.

## Limites e fontes

O leitor depende do formato das páginas 11, 14 e 20 a 22. Outras edições podem exigir ajustes. A participação por operadora usa o nome publicado e o total nacional. A produção operada não representa a participação societária de cada empresa. Cada ranking reúne 30 poços por indicador. Ausência na tabela não significa produção nula. O boletim de outubro apresenta um aviso de filtro na página 14. A soma das linhas foi confrontada com os totais publicados, com pequenas diferenças compatíveis com arredondamento.

- [Boletins mensais da ANP](https://www.gov.br/anp/pt-br/centrais-de-conteudo/publicacoes/boletins-anp/boletim-mensal-da-producao-de-petroleo-e-gas-natural), abril e maio de 2024 e maio a outubro de 2026.
- [Malha simplificada do Brasil por UF — IBGE](https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json&qualidade=minima&intrarregiao=UF).

## Boletins de abril e maio de 2024

A leitura aceita valores inteiros e decimais em português. A tabela estadual é identificada pelas linhas completas de texto. Se necessário, o leitor tenta usar a grade da página 11. A tolerância das somas é calculada por indicador a partir da precisão publicada no total nacional. A conferência preserva o total nacional da ANP mesmo quando a soma dos valores arredondados por estado ou operadora difere ligeiramente.

O histórico sugere até seis meses consecutivos disponíveis localmente. Para maio de 2024 o início sugerido é abril de 2024. As edições fora dos oito meses incluídos dependem do formato e da disponibilidade do PDF.
