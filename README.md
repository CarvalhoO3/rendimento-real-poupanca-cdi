# Poupança e CDI descontando a inflação: quanto o dinheiro cresceu de verdade

Projeto de análise de dados com séries oficiais do Banco Central: rendimento da poupança, do CDI e da inflação (IPCA), mês a mês, de jan/2016 a out/2026.

**[Ver o painel](https://carvalhoo3.github.io/rendimento-real-poupanca-cdi/painel.html)**

![Evolução de R$ 1.000 na poupança, no CDI e corrigidos pela inflação](graficos/evolucao_1000.png)

> **Aviso:** é uma análise de dados históricos. Não é recomendação de investimento, e rendimento passado não garante rendimento futuro.

## Pergunta

Quanto cresceu, de verdade, o dinheiro deixado na poupança ou numa aplicação que rende 100% do CDI, depois de descontar a inflação?

1. Rendimento nominal e real de cada ano e do período inteiro.
2. Em quais meses e anos a poupança perdeu para a inflação.
3. Em quanto R$ 1.000 aplicados no começo teriam virado, em valor nominal e em poder de compra de hoje.

## Dados

- **Fonte:** API pública do SGS (Sistema Gerenciador de Séries Temporais) do Banco Central do Brasil, no endereço `https://api.bcb.gov.br/dados/serie/bcdata.sgs.<código>/dados?formato=json`.
- **Séries usadas** (nomes conforme o SGS):

| Código | Nome oficial no SGS | Unidade |
|---|---|---|
| 196 | Depósitos de poupança a partir de 04.05.2012 - Rentabilidade no período (1º dia do mês) | % ao mês |
| 4391 | Taxa de juros - CDI acumulada no mês | % ao mês |
| 433 | Índice nacional de preços ao consumidor-amplo (IPCA) | variação % mensal |

- **Termos de uso:** a [Política de Privacidade e Termos de Uso do BC](https://www.bcb.gov.br/acessoinformacao/politicaprivacidade) permite a reprodução total ou parcial do conteúdo dos serviços digitais do BC, desde que a integridade das informações seja preservada e a fonte citada. No [Portal de Dados Abertos do BC](https://dadosabertos.bcb.gov.br/dataset/195-depositos-de-poupanca-a-partir-de-04052012---rentabilidade-no-periodo), as séries do SGS aparecem com a licença Open Data Commons Open Database License (ODbL) (exemplo: série 195, a versão diária da poupança). O IPCA é calculado pelo IBGE; o SGS só republica.
- **Período:** os 10 últimos anos completos (2016 a 2025) e os meses de 2026 já fechados nas três séries (até out/2026, último IPCA publicado quando o script rodou). O script calcula o período sozinho; se rodar depois, ele anda junto.
- **Filtro:** o mês corrente fica de fora, porque o CDI do mês ainda não fechou.
- Os dados baixados ficam em `dados/` e não vão para o repositório; os resultados agregados ficam em `resultados/`.

## O que foi feito

1. **Download e conferência:** o `analise.py` baixa as três séries, confere datas e valores inválidos, meses repetidos, valores fora do esperado e se falta algum mês no período.
2. **Banco SQLite:** as séries viram uma tabela `valores` (código, mês, valor). A view `mensal` ([`sql/00_view_mensal.sql`](sql/00_view_mensal.sql)) põe poupança, CDI e IPCA lado a lado, um mês por linha.
3. **Consultas SQL comentadas** na pasta [`sql/`](sql/):
   - `01_rendimento_anual.sql`: rendimento nominal e real de cada ano
   - `02_periodo_total.sql`: rendimento do período inteiro e quanto viraram R$ 1.000
   - `03_poupanca_x_inflacao_por_ano.sql`: meses de cada ano em que a poupança e o CDI perderam para a inflação
   - `04_meses_poupanca_perdeu.sql`: lista desses meses na poupança
   - `05_mensal.sql`: a série mês a mês, base do gráfico de evolução
4. **Acumulado mês a mês em pandas:** a curva de R$ 1.000 usa `cumprod()` do pandas, que faz o produto corrido de forma direta. O script confere se o valor final do pandas bate com o do SQL e para se não bater (`resultados/06_evolucao_1000.csv`).
5. **Gráficos** em [`graficos/`](graficos/) e **painel** de uma página em [`painel.html`](painel.html), gerado a partir de [`modelo_painel.html`](modelo_painel.html). O painel traz um simulador (valor, mês de início e de fim, visão nominal ou real) que refaz no navegador as contas do `02_periodo_total.sql` com as taxas mensais de `05_mensal.sql`; com R$ 1.000 no período todo, ele mostra os mesmos números das conclusões abaixo. Tem ainda gráficos interativos ano a ano e mês a mês e a tabela ordenável. Sem JavaScript, mostra os gráficos em PNG e os números.

### Cuidados nas contas

- **Juros compostos:** o rendimento do ano é o produto de (1 + taxa de cada mês), menos 1. Como SQL não tem função de produto, a consulta usa `EXP(SUM(LN(1 + taxa)))`, que dá o mesmo resultado.
- **Rendimento real:** (1 + nominal) / (1 + IPCA) - 1. Subtrair a inflação do rendimento ("nominal menos IPCA") exagera o ganho quando as taxas são altas.
- **Poupança:** a série 196 é o rendimento de quem tem aniversário da poupança no dia 1º, do dia 1º de um mês até o dia 1º do seguinte. Quem tem outra data de aniversário teve números um pouco diferentes. Como o período começa em 2016, vale a regra nova da poupança (depósitos desde 04/05/2012).
- **CDI bruto, sem imposto e sem taxas:** o CDI aparece como um investimento que rende 100% do CDI, antes do imposto de renda. A poupança é isenta de IR para pessoa física, então a comparação bruta favorece o CDI. Para mostrar o efeito, as conclusões trazem uma ilustração com IR de 15% sobre o ganho no resgate (alíquota da tabela regressiva para aplicações de renda fixa com mais de 2 anos). Taxa de administração, custódia e o "come-cotas" de fundos não foram considerados.
- **Reais de hoje:** "reais de hoje" quer dizer reais de out/2026, o último mês do período. O valor final nominal já está em reais de out/2026; para saber o ganho de verdade, comparo com quanto seria preciso ter só para comprar o mesmo que R$ 1.000 compravam em jan/2016.
- **Arredondamento:** o CDI mensal (4391) e o IPCA mensal (433) vêm com duas casas decimais. Por isso o IPCA de um ano calculado aqui pode diferir em 0,01 ponto do número oficial anual do IBGE.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md` e `resultados/numeros.json`):

<!-- CONCLUSOES:INICIO -->
1. Período todo (jan/2016 a out/2026, 130 meses): a inflação (IPCA) somou 71,5%. A poupança rendeu 91,2% no nominal e 11,5% de ganho real (1,01% ao ano). O CDI bruto rendeu 172,7% no nominal e 59,0% de ganho real (4,37% ao ano).
2. R$ 1.000 aplicados em jan/2016: na poupança viraram R$ 1.911,80; no CDI bruto, R$ 2.726,78. Só para comprar o mesmo que em jan/2016 seria preciso ter R$ 1.715,17. O ganho real, em reais de out/2026, foi de R$ 196,63 na poupança e R$ 1.011,61 no CDI.
3. Anos completos (2016 a 2025): a poupança perdeu para a inflação em 3 deles (2019, 2020, 2021). O pior foi 2021: rendeu 2,99% com IPCA de 10,06%, perda real de 6,43%. O CDI bruto perdeu em 2 (2020, 2021).
4. Mês a mês: a poupança rendeu menos que a inflação do mês em 44 dos 130 meses (33,8%). O CDI bruto rendeu mais que a poupança em 10 dos 10 anos completos; o melhor ano do CDI foi 2025, com ganho real de 9,66%.
5. Imposto: a poupança é isenta de IR para pessoa física; o CDI aqui é bruto. Como ilustração, com IR de 15% sobre o ganho no resgate (alíquota para mais de 2 anos), os R$ 1.000 no CDI viram R$ 2.467,76, ganho real de 43,9% no período, acima da poupança (11,5%). Taxas de banco ou corretora não foram consideradas.
6. 2026 até agora (10 meses fechados): ganho real de 2,65% na poupança e 7,29% no CDI bruto.
<!-- CONCLUSOES:FIM -->

![Rendimento real por ano](graficos/rendimento_real_anual.png)

![Meses em que a poupança perdeu para a inflação](graficos/meses_poupanca_perdeu.png)

## Como rodar

Precisa de Python 3.9 ou mais novo, com pandas e matplotlib:

```
python -m pip install pandas matplotlib
```

Depois, dentro da pasta do projeto:

```
python -I analise.py
```

O script baixa as séries para `dados/` na primeira vez (precisa de internet) e gera `resultados/`, `graficos/` e `painel.html`. Para baixar os dados de novo, apague a pasta `dados/`.

O `-I` faz o Python ignorar pacotes instalados só para o seu usuário. Se aparecer "No module named pandas", instale num ambiente virtual (`python -m venv .venv`, ative e rode o pip de novo) ou rode sem o `-I`.

Se preferir baixar os arquivos à mão (PowerShell):

```powershell
mkdir dados
foreach ($c in 196, 4391, 433) {
  curl.exe -L -o "dados\sgs_$c.json" "https://api.bcb.gov.br/dados/serie/bcdata.sgs.$c/dados?formato=json&dataInicial=01/01/2012&dataFinal=31/12/2030"
}
```

## Ferramentas

SQL (SQLite), Python, pandas, matplotlib, HTML/CSS.
