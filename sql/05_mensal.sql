-- Série mensal usada no gráfico de evolução de R$ 1.000.
-- O acumulado mês a mês (produto corrido) é feito no pandas com cumprod(),
-- que é mais direto que uma soma corrida de logaritmos em SQL. O valor do
-- último mês é conferido contra o 02_periodo_total.sql.
SELECT
    mes,
    ROUND(100 * poupanca, 4) AS poupanca_pct,
    ROUND(100 * cdi, 4)      AS cdi_pct,
    ROUND(100 * ipca, 4)     AS ipca_pct
FROM mensal
ORDER BY mes;
