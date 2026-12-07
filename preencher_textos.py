"""
Preenche o README.md (parte "Conclusões") e o linkedin.txt com os números
que o analise.py salvou em resultados/numeros.json. Assim nenhum número
é digitado à mão.

Como rodar (depois do analise.py):  python -I preencher_textos.py
"""
import json
from pathlib import Path

PASTA = Path(__file__).resolve().parent
INICIO, FIM = "<!-- CONCLUSOES:INICIO -->", "<!-- CONCLUSOES:FIM -->"
LINK = "https://github.com/CarvalhoO3/rendimento-real-poupanca-cdi"
PAINEL = "https://carvalhoo3.github.io/rendimento-real-poupanca-cdi/painel.html"

dados = json.loads((PASTA / "resultados" / "numeros.json").read_text(encoding="utf-8"))
t = dados["texto"]

# README: troca só o trecho entre os dois marcadores
readme_arq = PASTA / "README.md"
readme = readme_arq.read_text(encoding="utf-8")
antes, resto = readme.split(INICIO)
_, depois = resto.split(FIM)
lista = "\n".join(f"{i}. {c}" for i, c in enumerate(dados["conclusoes"], start=1))
readme_arq.write_text(f"{antes}{INICIO}\n{lista}\n{FIM}{depois}", encoding="utf-8")

# "... com dados do BC" passaria de 70 caracteres; por isso "dados BC"
titulo = f"Poupança x CDI descontando a inflação: {t['inicio']} a {t['fim']}, dados BC"

descricao = (
    f"Análise do rendimento real da poupança e do CDI de {t['inicio']} a {t['fim']}, "
    f"com três séries oficiais da API do Banco Central (poupança, CDI e IPCA). "
    f"No período, a inflação somou {t['ipca_total']}. A poupança teve ganho real de "
    f"{t['poup_real']} e o CDI bruto, de {t['cdi_real']}. A poupança perdeu para a inflação "
    f"em {t['n_anos_poup_perdeu']} dos {t['anos_completos']} anos completos e em "
    f"{t['meses_poup_perdeu']} dos {t['meses']} meses.\n\n"
    f"O que pratiquei: consumo de API pública, conferência de dados, banco SQLite, "
    f"consultas SQL com juros compostos (EXP e LN), rendimento real com a fórmula correta, "
    f"pandas para o acumulado mês a mês, gráficos e um painel de uma página.\n\n"
    f"Tecnologias: Python, SQL (SQLite), pandas, matplotlib, HTML/CSS.\n\n"
    f"Análise de dados históricos, não é recomendação de investimento."
)

post = (
    f"Quanto a poupança rendeu de verdade nos últimos 10 anos?\n\n"
    f"Peguei as séries oficiais do Banco Central (poupança, CDI e IPCA) de {t['inicio']} "
    f"a {t['fim']} e fiz as contas com a inflação descontada.\n\n"
    f"R$ 1.000 deixados na poupança viraram {t['poup_final']}. Parece bom, mas só para "
    f"comprar o mesmo que em {t['inicio']} era preciso ter {t['empatar']}. Sobrou um ganho "
    f"real de {t['poup_ganho_real']} em mais de 10 anos. No CDI bruto (antes do imposto), "
    f"os mesmos R$ 1.000 viraram {t['cdi_final']}; com IR de 15% no resgate, {t['cdi_liquido']}.\n\n"
    f"O pior ano foi {t['pior_ano']}: a poupança rendeu {t['pior_ano_poup_nominal']} e a "
    f"inflação foi de {t['pior_ano_ipca']}. Naquele ano ela perdeu para a inflação em {t['pior_ano_meses_perdeu']} dos 12 meses.\n\n"
    f"Fiz o projeto com Python, SQLite e pandas. As contas de juros compostos estão em SQL "
    f"comentado. É uma análise de dados históricos, não recomendação de investimento.\n\n"
    f"Painel: {PAINEL}\n"
    f"Código: {LINK}\n\n"
    f"#AnaliseDeDados #SQL #Python #DadosAbertos"
)

(PASTA / "linkedin.txt").write_text(
    f"TÍTULO DO PROJETO\n\n{titulo}\n\n\nDESCRIÇÃO (SEÇÃO PROJETOS)\n\n{descricao}\n\n\nPOST\n\n{post}\n",
    encoding="utf-8")

palavras = len(post.split())
print(f"README.md atualizado. Título: {len(titulo)} caracteres; descrição: {len(descricao)} "
      f"caracteres; post: {palavras} palavras.")
if len(titulo) > 70 or not 600 <= len(descricao) <= 900 or not 120 <= palavras <= 200:
    print("ATENÇÃO: algum texto do linkedin.txt está fora do tamanho combinado.")
