-- Pergunta: quais foram os meses em que a poupança perdeu para a inflação,
-- e por quanto?
-- perda_real_pct = rendimento real do mês: (1 + poupança) / (1 + IPCA) - 1.
SELECT
    mes,
    ROUND(100 * poupanca, 4)                      AS poupanca_pct,
    ROUND(100 * ipca, 2)                          AS ipca_pct,
    ROUND(100 * ((1 + poupanca) / (1 + ipca) - 1), 3) AS rendimento_real_pct
FROM mensal
WHERE poupanca < ipca
ORDER BY mes;
