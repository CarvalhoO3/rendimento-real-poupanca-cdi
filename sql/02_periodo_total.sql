-- Pergunta: no período inteiro, quanto rendeu cada aplicação e em quanto
-- R$ 1.000 aplicados no primeiro mês teriam virado?
-- fator = produto de (1 + taxa do mês) no período (ver 01_rendimento_anual.sql).
--   valor_final           = 1000 x fator da aplicação (em reais do último mês)
--   valor_para_empatar    = 1000 x fator do IPCA: quanto seria preciso ter no
--                           fim só para comprar o mesmo que R$ 1.000 compravam
--                           no início
--   ganho_real_reais_hoje = valor_final - valor_para_empatar
-- A taxa real ao ano reparte o ganho real igualmente pelos anos do período.
WITH fatores AS (
    SELECT
        MIN(mes)                  AS mes_inicial,
        MAX(mes)                  AS mes_final,
        COUNT(*)                  AS meses,
        EXP(SUM(LN(1 + poupanca))) AS f_poupanca,
        EXP(SUM(LN(1 + cdi)))      AS f_cdi,
        EXP(SUM(LN(1 + ipca)))     AS f_ipca
    FROM mensal
),
aplicacoes AS (
    SELECT 'Poupança' AS aplicacao, mes_inicial, mes_final, meses, f_poupanca AS fator, f_ipca FROM fatores
    UNION ALL
    SELECT 'CDI (bruto)',          mes_inicial, mes_final, meses, f_cdi,                f_ipca FROM fatores
)
SELECT
    aplicacao,
    mes_inicial,
    mes_final,
    meses,
    ROUND(100 * (fator - 1), 2)                                  AS rendimento_nominal_pct,
    ROUND(100 * (f_ipca - 1), 2)                                 AS ipca_pct,
    ROUND(100 * (fator / f_ipca - 1), 2)                         AS rendimento_real_pct,
    ROUND(100 * (POWER(fator / f_ipca, 12.0 / meses) - 1), 2)    AS rendimento_real_ao_ano_pct,
    ROUND(1000 * fator, 2)                                       AS valor_final,
    ROUND(1000 * f_ipca, 2)                                      AS valor_para_empatar,
    ROUND(1000 * fator - 1000 * f_ipca, 2)                       AS ganho_real_reais_hoje
FROM aplicacoes;
