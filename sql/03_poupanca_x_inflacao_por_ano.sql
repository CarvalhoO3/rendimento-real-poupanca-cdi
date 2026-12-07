-- Pergunta: em quantos meses de cada ano a poupança (e o CDI) rendeu menos
-- que a inflação do mês? E o ano fechou no prejuízo real?
-- "Perdeu no mês" = taxa do mês menor que o IPCA do mesmo mês.
-- "Perdeu no ano" = rendimento real acumulado do ano negativo.
SELECT
    substr(mes, 1, 4)                                                  AS ano,
    COUNT(*)                                                           AS meses,
    SUM(CASE WHEN poupanca < ipca THEN 1 ELSE 0 END)                   AS meses_poupanca_perdeu,
    SUM(CASE WHEN cdi      < ipca THEN 1 ELSE 0 END)                   AS meses_cdi_perdeu,
    CASE WHEN SUM(LN(1 + poupanca)) < SUM(LN(1 + ipca))
         THEN 'sim' ELSE 'não' END                                     AS poupanca_perdeu_no_ano,
    CASE WHEN SUM(LN(1 + cdi)) < SUM(LN(1 + ipca))
         THEN 'sim' ELSE 'não' END                                     AS cdi_perdeu_no_ano
FROM mensal
GROUP BY ano
ORDER BY ano;
