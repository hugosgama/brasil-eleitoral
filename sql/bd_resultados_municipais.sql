-- BigQuery Standard SQL: agregado municipal da Base dos Dados.
-- A coluna votos NÃO tem semântica uniforme entre anos.
-- Exportar em CSV para data/bd/candidato_municipio.csv.
SELECT ano, CAST(id_eleicao AS STRING) AS eleicao, turno,
  UPPER(TRIM(sigla_uf)) AS uf,
  CAST(SAFE_CAST(id_municipio_tse AS INT64) AS STRING) AS codigo_tse,
  cargo,
  IF(COUNT(votos)=COUNT(*), SUM(votos), NULL) AS votos_bd,
  COUNT(*) AS linhas_bd
FROM `basedosdados.br_tse_eleicoes.resultados_candidato_municipio`
WHERE ano BETWEEN 1994 AND 2026
GROUP BY 1,2,3,4,5,6
ORDER BY 1,2,3,4,5,6
