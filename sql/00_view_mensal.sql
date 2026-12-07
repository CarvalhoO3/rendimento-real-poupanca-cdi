-- Base de todas as consultas: uma linha por mês, com as três taxas lado a lado.
-- As taxas vêm em % ao mês na API; aqui viram fração (0,5% -> 0.005).
-- A tabela periodo (uma linha: inicio, fim no formato AAAA-MM) é preenchida
-- pelo analise.py com os 10 últimos anos completos mais os meses já fechados
-- do ano atual.
--   196  = poupança (regra a partir de 04/05/2012), aniversário no dia 1º
--   4391 = CDI acumulado no mês
--   433  = IPCA, variação mensal
-- INNER JOIN de propósito: só entra o mês que tem as três séries.
DROP VIEW IF EXISTS mensal;
CREATE VIEW mensal AS
SELECT
    p.mes,
    p.valor / 100.0 AS poupanca,
    c.valor / 100.0 AS cdi,
    i.valor / 100.0 AS ipca
FROM valores p
JOIN valores c ON c.mes = p.mes AND c.codigo = 4391
JOIN valores i ON i.mes = p.mes AND i.codigo = 433
JOIN periodo   ON p.mes BETWEEN periodo.inicio AND periodo.fim
WHERE p.codigo = 196;
