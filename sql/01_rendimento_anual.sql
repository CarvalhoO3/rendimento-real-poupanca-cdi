-- Pergunta: quanto a poupança e o CDI renderam em cada ano, antes e depois
-- de descontar a inflação?
-- Juros compostos: o acumulado do ano é o produto de (1 + taxa do mês) - 1.
-- SQL não tem função de produto, então uso a identidade
--   produto(1 + x) = EXP(SOMA(LN(1 + x))).
-- Rendimento real = (1 + nominal) / (1 + IPCA) - 1, que em logaritmo vira
-- uma subtração. Isso é diferente de "nominal menos IPCA", que exagera o ganho.
-- CDI bruto: sem imposto de renda e sem taxas (ver README).
SELECT
    substr(mes, 1, 4)                                                   AS ano,
    COUNT(*)                                                            AS meses,
    ROUND(100 * (EXP(SUM(LN(1 + poupanca))) - 1), 2)                    AS poupanca_nominal_pct,
    ROUND(100 * (EXP(SUM(LN(1 + cdi))) - 1), 2)                         AS cdi_nominal_pct,
    ROUND(100 * (EXP(SUM(LN(1 + ipca))) - 1), 2)                        AS ipca_pct,
    ROUND(100 * (EXP(SUM(LN(1 + poupanca)) - SUM(LN(1 + ipca))) - 1), 2) AS poupanca_real_pct,
    ROUND(100 * (EXP(SUM(LN(1 + cdi)) - SUM(LN(1 + ipca))) - 1), 2)      AS cdi_real_pct
FROM mensal
GROUP BY ano
ORDER BY ano;
