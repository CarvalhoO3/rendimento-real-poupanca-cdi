"""
Rendimento real da poupança e do CDI nos últimos 10 anos, descontando o IPCA.

O que faz:
1. Baixa (se ainda não estiverem em dados/) três séries mensais da API SGS do
   Banco Central: poupança (196), CDI (4391) e IPCA (433).
2. Confere os dados e carrega num banco SQLite (em memória).
3. Roda as consultas da pasta sql/ e salva cada resultado em resultados/.
4. Gera os gráficos em graficos/, resultados/numeros.json,
   resultados/conclusoes.md e painel.html.

Como rodar:  python -I analise.py
Para baixar os dados de novo, apague a pasta dados/.

Análise de dados históricos. Não é recomendação de investimento.
"""
import html
import json
import math
import sqlite3
import urllib.request
from datetime import date
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter, MultipleLocator

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"

API = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial={inicio}&dataFinal={fim}"
# código SGS: (nome oficial no SGS, unidade)
SERIES = {
    196: ("Depósitos de poupança a partir de 04.05.2012 - Rentabilidade no período (1º dia do mês)", "% a.m."),
    4391: ("Taxa de juros - CDI acumulada no mês", "% a.m."),
    433: ("Índice nacional de preços ao consumidor-amplo (IPCA)", "Var. % mensal"),
}
BAIXAR_DESDE = "01/01/2012"
ANOS = 10
IR_LONGO_PRAZO = 0.15  # alíquota de IR para aplicações de renda fixa com mais de 2 anos

# paleta da skill de gráficos: azul e laranja (posições 1 e 2), inflação em cinza
AZUL = "#257de0"
LARANJA = "#f47230"
CINZA = "#6b7480"
GRADE = "#e6e9ed"
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#b0b8c1",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": "#222222",
    "axes.labelcolor": "#444444",
    "xtick.color": "#444444",
    "ytick.color": "#444444",
})


# ---------- formatação no padrão brasileiro ----------

def br(valor, casas=1):
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def reais(valor, casas=2):
    return "R$ " + br(valor, casas)


def pct(valor, casas=1):
    return br(valor, casas) + "%"


def rotulo_mes(mes):
    ano, numero = mes.split("-")
    return f"{MESES[int(numero) - 1]}/{ano}"


# ---------- 1. dados ----------

def baixar_series():
    DADOS.mkdir(exist_ok=True)
    hoje = date.today().strftime("%d/%m/%Y")
    for codigo in SERIES:
        arquivo = DADOS / f"sgs_{codigo}.json"
        if arquivo.exists():
            continue
        url = API.format(codigo=codigo, inicio=BAIXAR_DESDE, fim=hoje)
        print(f"Baixando série {codigo}...")
        with urllib.request.urlopen(url, timeout=120) as resposta:
            arquivo.write_bytes(resposta.read())


def ler_serie(codigo):
    """Lê o JSON baixado (dado não confiável) e devolve mes (AAAA-MM) e valor."""
    bruto = json.loads((DADOS / f"sgs_{codigo}.json").read_text(encoding="utf-8"))
    df = pd.DataFrame(bruto)
    datas = pd.to_datetime(df["data"], format="%d/%m/%Y", errors="coerce")
    valores = pd.to_numeric(df["valor"], errors="coerce")
    df = pd.DataFrame({"codigo": codigo, "mes": datas.dt.strftime("%Y-%m"),
                       "dia": datas.dt.day, "valor": valores})
    return df


def conferir(df, codigo, mes_atual):
    linha = f"  série {codigo}: {len(df)} linhas, de {df['mes'].min()} a {df['mes'].max()}"
    invalidos = int(df[["mes", "valor"]].isna().any(axis=1).sum())
    repetidos = int(df["mes"].duplicated().sum())
    fora_do_dia_1 = int((df["dia"] != 1).sum())
    linha += f", {invalidos} inválidos, {repetidos} meses repetidos, {fora_do_dia_1} fora do dia 1º"
    print(linha)
    if invalidos or repetidos or fora_do_dia_1:
        raise SystemExit(f"Série {codigo} com problema; veja a conferência acima.")
    if not df["valor"].between(-5, 5).all():
        raise SystemExit(f"Série {codigo} tem valor mensal fora de -5% a 5%.")
    # o mês corrente ainda não fechou (o CDI do mês atual vem parcial)
    return df[df["mes"] < mes_atual]


def definir_periodo(series):
    """10 últimos anos completos + meses já fechados do ano atual."""
    fim = min(df["mes"].max() for df in series)
    ano_fim, mes_fim = int(fim[:4]), int(fim[5:])
    ultimo_ano_completo = ano_fim if mes_fim == 12 else ano_fim - 1
    inicio = f"{ultimo_ano_completo - ANOS + 1}-01"
    # sem buracos: todo mês do período precisa existir nas três séries
    meses = pd.period_range(inicio, fim, freq="M").strftime("%Y-%m")
    for df in series:
        faltando = sorted(set(meses) - set(df["mes"]))
        if faltando:
            raise SystemExit(f"Série {df['codigo'].iloc[0]} sem os meses: {faltando}")
    return inicio, fim, ultimo_ano_completo


def carregar_banco():
    baixar_series()
    mes_atual = date.today().strftime("%Y-%m")
    print("Conferência dos dados")
    series = [conferir(ler_serie(c), c, mes_atual) for c in SERIES]
    inicio, fim, ultimo_ano_completo = definir_periodo(series)
    print(f"  período analisado: {inicio} a {fim}")

    con = sqlite3.connect(":memory:")
    # LN, EXP e POWER existem no SQLite recente, mas nem todo Python traz essa
    # versão; registro as funções para o script rodar em qualquer máquina.
    con.create_function("LN", 1, math.log)
    con.create_function("EXP", 1, math.exp)
    con.create_function("POWER", 2, math.pow)
    pd.DataFrame([(c, n, u) for c, (n, u) in SERIES.items()],
                 columns=["codigo", "nome", "unidade"]).to_sql("series", con, index=False)
    pd.concat(series)[["codigo", "mes", "valor"]].to_sql("valores", con, index=False)
    pd.DataFrame([{"inicio": inicio, "fim": fim}]).to_sql("periodo", con, index=False)
    return con, ultimo_ano_completo


def rodar_consultas(con):
    RESULTADOS.mkdir(exist_ok=True)
    con.executescript((SQL / "00_view_mensal.sql").read_text(encoding="utf-8"))
    resultados = {}
    for arquivo in sorted(SQL.glob("*.sql")):
        if arquivo.stem.startswith("00_"):
            continue
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        resultados[arquivo.stem] = df
        if arquivo.stem != "05_mensal":
            print(f"\n{arquivo.name}\n{df.to_string(index=False)}")
    return resultados


def evolucao_1000(mensal, total):
    """Valor de R$ 1.000 mês a mês (pandas cumprod) e conferência com o SQL."""
    ev = pd.DataFrame({"mes": mensal["mes"]})
    for coluna in ["poupanca", "cdi", "ipca"]:
        ev[coluna] = 1000 * (1 + mensal[f"{coluna}_pct"] / 100).cumprod()
    for aplicacao, coluna in [("Poupança", "poupanca"), ("CDI (bruto)", "cdi")]:
        sql = total.loc[total["aplicacao"] == aplicacao, "valor_final"].iloc[0]
        if abs(ev[coluna].iloc[-1] - sql) > 0.01:
            raise SystemExit(f"Conferência falhou: pandas {ev[coluna].iloc[-1]} x SQL {sql}")
    ev.round(2).to_csv(RESULTADOS / "06_evolucao_1000.csv", index=False, encoding="utf-8-sig")
    return ev


# ---------- 2. gráficos ----------

def salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def grafico_evolucao(ev):
    fig, ax = plt.subplots(figsize=(11, 4.6))
    x = list(range(len(ev)))
    linhas = [("cdi", "CDI (bruto)", AZUL, "-"),
              ("poupanca", "Poupança", LARANJA, "-"),
              ("ipca", "Só repor a inflação (IPCA)", CINZA, "--")]
    for coluna, nome, cor, estilo in linhas:
        ax.plot(x, ev[coluna], color=cor, linewidth=2, linestyle=estilo, label=nome)
        final = ev[coluna].iloc[-1]
        ax.annotate(f"{nome}\n{reais(final, 0)}", xy=(x[-1], final), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=9.5, color="#222222")
    janeiros = [i for i, m in enumerate(ev["mes"]) if m.endswith("-01")]
    ax.set_xticks(janeiros)
    ax.set_xticklabels([ev["mes"][i][:4] for i in janeiros])
    ax.set_xlim(0, len(ev) + 14)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: reais(v, 0)))
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False)
    ax.set_title(f"Quanto viraram R$ 1.000 aplicados em {rotulo_mes(ev['mes'].iloc[0])} "
                 f"(valores nominais até {rotulo_mes(ev['mes'].iloc[-1])})")
    salvar(fig, "evolucao_1000.png")


def grafico_real_anual(anual):
    fig, ax = plt.subplots(figsize=(11, 4.6))
    n = len(anual)
    largura = 0.38
    rotulos = [a if m == 12 else f"{a}*" for a, m in zip(anual["ano"], anual["meses"])]
    for desloc, coluna, nome, cor in [(-largura / 2, "poupanca_real_pct", "Poupança", LARANJA),
                                      (largura / 2, "cdi_real_pct", "CDI (bruto)", AZUL)]:
        xs = [i + desloc for i in range(n)]
        ax.bar(xs, anual[coluna], width=largura - 0.03, color=cor, label=nome)
        for xi, v in zip(xs, anual[coluna]):
            ax.text(xi, v + (0.15 if v >= 0 else -0.15), br(v, 1), ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=8.5, color="#222222")
    ax.axhline(0, color="#444444", linewidth=1)
    ax.set_xticks(range(n))
    ax.set_xticklabels(rotulos)
    ax.yaxis.set_major_locator(MultipleLocator(2))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: br(v, 0) + "%"))
    ax.set_ylim(min(anual[["poupanca_real_pct", "cdi_real_pct"]].min().min() - 1.5, -1),
                anual[["poupanca_real_pct", "cdi_real_pct"]].max().max() + 1.5)
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False)
    ax.set_title("Rendimento real por ano (já descontado o IPCA)")
    if anual["meses"].iloc[-1] < 12:
        fig.text(0.01, -0.02, f"* {anual['ano'].iloc[-1]}: só os meses fechados "
                 f"({anual['meses'].iloc[-1]} meses).", fontsize=9, color="#555555")
    salvar(fig, "rendimento_real_anual.png")


def grafico_meses_perdidos(por_ano):
    fig, ax = plt.subplots(figsize=(11, 3.8))
    rotulos = [a if m == 12 else f"{a}*" for a, m in zip(por_ano["ano"], por_ano["meses"])]
    barras = ax.bar(range(len(por_ano)), por_ano["meses_poupanca_perdeu"], color=LARANJA, width=0.6)
    for barra, perdeu, meses in zip(barras, por_ano["meses_poupanca_perdeu"], por_ano["meses"]):
        ax.text(barra.get_x() + barra.get_width() / 2, perdeu + 0.15, f"{perdeu} de {meses}",
                ha="center", fontsize=9.5)
    ax.set_xticks(range(len(por_ano)))
    ax.set_xticklabels(rotulos)
    ax.set_ylim(0, 12.5)
    ax.set_ylabel("Meses")
    ax.grid(axis="y", color=GRADE)
    ax.set_axisbelow(True)
    ax.set_title("Meses em que a poupança rendeu menos que a inflação do mês")
    salvar(fig, "meses_poupanca_perdeu.png")


# ---------- 3. números e conclusões ----------

def calcular_numeros(r, ultimo_ano_completo):
    anual = r["01_rendimento_anual"]
    total = r["02_periodo_total"].set_index("aplicacao")
    por_ano = r["03_poupanca_x_inflacao_por_ano"]
    meses_perdidos = r["04_meses_poupanca_perdeu"]
    poup, cdi = total.loc["Poupança"], total.loc["CDI (bruto)"]

    completos = anual[anual["meses"] == 12]
    anos_completos = por_ano[por_ano["meses"] == 12]
    anos_poup_perdeu = anos_completos[anos_completos["poupanca_perdeu_no_ano"] == "sim"]["ano"].tolist()
    anos_cdi_perdeu = anos_completos[anos_completos["cdi_perdeu_no_ano"] == "sim"]["ano"].tolist()
    pior = completos.loc[completos["poupanca_real_pct"].idxmin()]
    melhor_cdi = completos.loc[completos["cdi_real_pct"].idxmax()]
    anos_cdi_ganhou = int((completos["cdi_real_pct"] > completos["poupanca_real_pct"]).sum())

    # ilustração do IR: 15% sobre o ganho nominal, cobrado no resgate
    cdi_liquido = 1000 + (cdi["valor_final"] - 1000) * (1 - IR_LONGO_PRAZO)
    cdi_liquido_real_pct = 100 * (cdi_liquido / poup["valor_para_empatar"] - 1)

    comparacao_ir = "acima" if cdi_liquido > poup["valor_final"] else "abaixo"
    parcial = anual.iloc[-1] if anual["meses"].iloc[-1] < 12 else None
    t = {
        "inicio": rotulo_mes(poup["mes_inicial"]),
        "fim": rotulo_mes(poup["mes_final"]),
        "meses": int(poup["meses"]),
        "primeiro_ano": str(completos["ano"].iloc[0]),
        "ultimo_ano_completo": str(ultimo_ano_completo),
        "anos_completos": len(completos),
        "poup_nominal": pct(poup["rendimento_nominal_pct"]),
        "cdi_nominal": pct(cdi["rendimento_nominal_pct"]),
        "ipca_total": pct(poup["ipca_pct"]),
        "poup_real": pct(poup["rendimento_real_pct"]),
        "cdi_real": pct(cdi["rendimento_real_pct"]),
        "poup_real_ano": pct(poup["rendimento_real_ao_ano_pct"], 2),
        "cdi_real_ano": pct(cdi["rendimento_real_ao_ano_pct"], 2),
        "poup_final": reais(poup["valor_final"]),
        "cdi_final": reais(cdi["valor_final"]),
        "empatar": reais(poup["valor_para_empatar"]),
        "poup_ganho_real": reais(poup["ganho_real_reais_hoje"]),
        "cdi_ganho_real": reais(cdi["ganho_real_reais_hoje"]),
        "cdi_liquido": reais(cdi_liquido),
        "cdi_liquido_real": pct(cdi_liquido_real_pct),
        "anos_poup_perdeu": ", ".join(anos_poup_perdeu) or "nenhum",
        "n_anos_poup_perdeu": len(anos_poup_perdeu),
        "anos_cdi_perdeu": ", ".join(anos_cdi_perdeu) or "nenhum",
        "n_anos_cdi_perdeu": len(anos_cdi_perdeu),
        "meses_poup_perdeu": len(meses_perdidos),
        "meses_poup_perdeu_pct": pct(100 * len(meses_perdidos) / poup["meses"]),
        "pior_ano": str(pior["ano"]),
        "pior_ano_perda": pct(abs(pior["poupanca_real_pct"]), 2),
        "pior_ano_ipca": pct(pior["ipca_pct"], 2),
        "pior_ano_poup_nominal": pct(pior["poupanca_nominal_pct"], 2),
        "pior_ano_meses_perdeu": int(por_ano.loc[por_ano["ano"] == pior["ano"], "meses_poupanca_perdeu"].iloc[0]),
        "melhor_ano_cdi": str(melhor_cdi["ano"]),
        "melhor_ano_cdi_real": pct(melhor_cdi["cdi_real_pct"], 2),
        "anos_cdi_ganhou": anos_cdi_ganhou,
        "parcial_ano": str(parcial["ano"]) if parcial is not None else "",
        "parcial_meses": int(parcial["meses"]) if parcial is not None else 0,
        "parcial_poup_real": pct(parcial["poupanca_real_pct"], 2) if parcial is not None else "",
        "parcial_cdi_real": pct(parcial["cdi_real_pct"], 2) if parcial is not None else "",
    }

    conclusoes = [
        f"Período todo ({t['inicio']} a {t['fim']}, {t['meses']} meses): a inflação (IPCA) "
        f"somou {t['ipca_total']}. A poupança rendeu {t['poup_nominal']} no nominal e "
        f"{t['poup_real']} de ganho real ({t['poup_real_ano']} ao ano). O CDI bruto rendeu "
        f"{t['cdi_nominal']} no nominal e {t['cdi_real']} de ganho real ({t['cdi_real_ano']} ao ano).",
        f"R$ 1.000 aplicados em {t['inicio']}: na poupança viraram {t['poup_final']}; "
        f"no CDI bruto, {t['cdi_final']}. Só para comprar o mesmo que em {t['inicio']} "
        f"seria preciso ter {t['empatar']}. O ganho real, em reais de {t['fim']}, foi de "
        f"{t['poup_ganho_real']} na poupança e {t['cdi_ganho_real']} no CDI.",
        f"Anos completos ({t['primeiro_ano']} a {t['ultimo_ano_completo']}): a poupança "
        f"perdeu para a inflação em {t['n_anos_poup_perdeu']} deles ({t['anos_poup_perdeu']}). "
        f"O pior foi {t['pior_ano']}: rendeu {t['pior_ano_poup_nominal']} com IPCA de "
        f"{t['pior_ano_ipca']}, perda real de {t['pior_ano_perda']}. O CDI bruto perdeu "
        f"em {t['n_anos_cdi_perdeu']} ({t['anos_cdi_perdeu']}).",
        f"Mês a mês: a poupança rendeu menos que a inflação do mês em {t['meses_poup_perdeu']} "
        f"dos {t['meses']} meses ({t['meses_poup_perdeu_pct']}). O CDI bruto rendeu mais que a "
        f"poupança em {t['anos_cdi_ganhou']} dos {t['anos_completos']} anos completos; o melhor ano do CDI "
        f"foi {t['melhor_ano_cdi']}, com ganho real de {t['melhor_ano_cdi_real']}.",
        f"Imposto: a poupança é isenta de IR para pessoa física; o CDI aqui é bruto. Como "
        f"ilustração, com IR de 15% sobre o ganho no resgate (alíquota para mais de 2 anos), "
        f"os R$ 1.000 no CDI viram {t['cdi_liquido']}, ganho real de {t['cdi_liquido_real']} "
        f"no período, {comparacao_ir} da poupança ({t['poup_real']}). Taxas de banco ou corretora "
        f"não foram consideradas.",
    ]
    if parcial is not None:
        conclusoes.append(
            f"{t['parcial_ano']} até agora ({t['parcial_meses']} meses fechados): ganho real de "
            f"{t['parcial_poup_real']} na poupança e {t['parcial_cdi_real']} no CDI bruto.")
    return t, conclusoes


# ---------- 4. painel ----------

PAINEL = Template("""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rendimento real da poupança e do CDI | $inicio a $fim</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #f3f5f8; color: #1d2733;
         font-family: "Segoe UI", Roboto, Arial, sans-serif; line-height: 1.45; }
  .pagina { max-width: 1200px; margin: 0 auto; padding: 36px 40px 28px; background: #fff; }
  header { border-bottom: 3px solid #257de0; padding-bottom: 16px; margin-bottom: 22px; }
  .rotulo { font-size: 13px; letter-spacing: .08em; text-transform: uppercase; color: #5b6b7c; }
  h1 { margin: 6px 0; font-size: 28px; line-height: 1.2; }
  .sub { margin: 0; color: #4a5a6a; font-size: 16px; }
  .aviso { background: #fff7e8; border: 1px solid #f0d9a8; border-radius: 6px;
           padding: 10px 14px; font-size: 14px; margin-bottom: 22px; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }
  .kpi { background: #f6f8fb; border-left: 4px solid #257de0; padding: 14px 16px; border-radius: 4px; }
  .kpi.poup { border-left-color: #f47230; }
  .kpi.inf { border-left-color: #6b7480; }
  .kpi .valor { font-size: 25px; font-weight: 700; }
  .kpi .nome { font-size: 13px; color: #5b6b7c; margin-top: 4px; }
  .achados { background: #fbfcfd; border: 1px solid #e3e7ec; border-radius: 6px;
             padding: 12px 22px; margin-bottom: 24px; }
  .achados h2, h2 { font-size: 17px; margin: 6px 0 8px; }
  .achados li { margin: 6px 0; font-size: 15px; }
  .graficos img { width: 100%; height: auto; border: 1px solid #edf0f3; border-radius: 6px;
                  margin-bottom: 18px; display: block; }
  .tabela { overflow-x: auto; margin-bottom: 8px; }
  table { border-collapse: collapse; width: 100%; font-size: 14px; }
  th, td { padding: 7px 10px; text-align: right; border-bottom: 1px solid #e3e7ec; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { background: #f6f8fb; font-weight: 600; }
  td.neg { color: #b23a3a; font-weight: 600; }
  .nota { font-size: 13px; color: #5b6b7c; }
  footer { margin-top: 24px; padding-top: 14px; border-top: 1px solid #e3e7ec;
           font-size: 12.5px; color: #5b6b7c; display: flex; flex-wrap: wrap;
           gap: 8px; justify-content: space-between; }
  @media (max-width: 760px) {
    .pagina { padding: 22px 16px; }
    h1 { font-size: 22px; }
    .kpis { grid-template-columns: 1fr 1fr; gap: 10px; }
    .kpi .valor { font-size: 20px; }
  }
</style>
</head>
<body>
<div class="pagina">
  <header>
    <div class="rotulo">Projeto de análise de dados</div>
    <h1>Quanto a poupança e o CDI renderam de verdade, descontada a inflação</h1>
    <p class="sub">$inicio a $fim ($meses meses), com dados oficiais do Banco Central (séries SGS 196, 4391 e 433)</p>
  </header>

  <div class="aviso"><strong>Aviso:</strong> análise de dados históricos, não é recomendação de investimento.
  O CDI aparece bruto (sem imposto de renda e sem taxas); a poupança é isenta de IR para pessoa física.</div>

  <section class="kpis">
    <div class="kpi inf"><div class="valor">$ipca_total</div><div class="nome">Inflação (IPCA) no período</div></div>
    <div class="kpi poup"><div class="valor">$poup_real</div><div class="nome">Ganho real da poupança no período</div></div>
    <div class="kpi"><div class="valor">$cdi_real</div><div class="nome">Ganho real do CDI bruto no período</div></div>
    <div class="kpi poup"><div class="valor">$n_anos_poup_perdeu de $anos_completos</div><div class="nome">Anos em que a poupança perdeu da inflação</div></div>
  </section>

  <section class="achados">
    <h2>O que os dados mostram</h2>
    <ul>
$achados
    </ul>
  </section>

  <section class="graficos">
    <img src="graficos/evolucao_1000.png" alt="Evolução de R$$ 1.000 na poupança, no CDI e corrigidos só pela inflação">
    <img src="graficos/rendimento_real_anual.png" alt="Rendimento real por ano da poupança e do CDI">
    <img src="graficos/meses_poupanca_perdeu.png" alt="Meses por ano em que a poupança perdeu para a inflação">
  </section>

  <h2>Tabela ano a ano (em %)</h2>
  <div class="tabela">
  <table>
    <thead><tr><th>Ano</th><th>Meses</th><th>IPCA</th><th>Poupança nominal</th><th>Poupança real</th>
    <th>CDI nominal</th><th>CDI real</th><th>Meses em que a poupança perdeu</th></tr></thead>
    <tbody>
$linhas
    </tbody>
  </table>
  </div>
  <p class="nota">Real = (1 + nominal) / (1 + IPCA) - 1. Valores negativos em vermelho. IPCA anual calculado a partir das taxas mensais com 2 casas; pode diferir 0,01 ponto do número oficial do IBGE.</p>

  <footer>
    <span>Fonte: Banco Central do Brasil, SGS (api.bcb.gov.br). IPCA calculado pelo IBGE.</span>
    <span>Luan Carvalho · SQL (SQLite) · Python (pandas, matplotlib)</span>
  </footer>
</div>
</body>
</html>
""")


def gerar_painel(t, conclusoes, anual, por_ano):
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    valores["achados"] = "\n".join(f"      <li>{html.escape(c)}</li>" for c in conclusoes)
    linhas = []
    perdidos = dict(zip(por_ano["ano"], por_ano["meses_poupanca_perdeu"]))
    for _, a in anual.iterrows():
        celulas = [a["ano"], str(a["meses"])]
        for coluna in ["ipca_pct", "poupanca_nominal_pct", "poupanca_real_pct",
                       "cdi_nominal_pct", "cdi_real_pct"]:
            celulas.append((br(a[coluna], 2), a[coluna] < 0))
        celulas.append(str(perdidos[a["ano"]]))
        tds = []
        for c in celulas:
            if isinstance(c, tuple):
                tds.append(f'<td class="neg">{c[0]}</td>' if c[1] else f"<td>{c[0]}</td>")
            else:
                tds.append(f"<td>{html.escape(c)}</td>")
        linhas.append("      <tr>" + "".join(tds) + "</tr>")
    valores["linhas"] = "\n".join(linhas)
    (PASTA / "painel.html").write_text(PAINEL.substitute(valores), encoding="utf-8")


def main():
    GRAFICOS.mkdir(exist_ok=True)
    con, ultimo_ano_completo = carregar_banco()
    r = rodar_consultas(con)
    con.close()

    ev = evolucao_1000(r["05_mensal"], r["02_periodo_total"])
    grafico_evolucao(ev)
    grafico_real_anual(r["01_rendimento_anual"])
    grafico_meses_perdidos(r["03_poupanca_x_inflacao_por_ano"])

    t, conclusoes = calcular_numeros(r, ultimo_ano_completo)
    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"texto": t, "conclusoes": conclusoes}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1)) + "\n",
        encoding="utf-8")
    gerar_painel(t, conclusoes, r["01_rendimento_anual"], r["03_poupanca_x_inflacao_por_ano"])

    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    print("\nPronto: graficos/, resultados/ e painel.html atualizados.")


if __name__ == "__main__":
    main()
