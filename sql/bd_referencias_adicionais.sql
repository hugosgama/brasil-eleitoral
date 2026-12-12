-- Execute cada SELECT separadamente no BigQuery, com estimativa de bytes.
-- A semântica de votos_nominais depende do leiaute/ano.
SELECT ano, id_eleicao AS eleicao, turno, sigla_uf AS uf,
 CAST(SAFE_CAST(id_municipio_tse AS INT64) AS STRING) AS codigo_tse, cargo,
 IF(COUNT(votos_nominais)=COUNT(*),SUM(votos_nominais),NULL) AS nominais_bd,
 IF(COUNT(votos_legenda)=COUNT(*),SUM(votos_legenda),NULL) AS legenda_bd
FROM `basedosdados.br_tse_eleicoes.resultados_partido_municipio`
WHERE ano IN (1996,1998,2000,2016,2018,2020,2024,2026)
GROUP BY 1,2,3,4,5,6;

-- Apuração: não somar turnos/cargos como se fossem eleitores distintos.
SELECT ano,id_eleicao AS eleicao,turno,sigla_uf AS uf,
 CAST(SAFE_CAST(id_municipio_tse AS INT64) AS STRING) AS codigo_tse,cargo,
 IF(COUNT(aptos)=COUNT(*),SUM(aptos),NULL) AS aptos,
 IF(COUNT(comparecimento)=COUNT(*),SUM(comparecimento),NULL) AS comparecimento,
 IF(COUNT(abstencoes)=COUNT(*),SUM(abstencoes),NULL) AS abstencoes,
 IF(COUNT(votos_nominais)=COUNT(*),SUM(votos_nominais),NULL) AS nominais_bd,
 IF(COUNT(votos_validos)=COUNT(*),SUM(votos_validos),NULL) AS validos_bd
FROM `basedosdados.br_tse_eleicoes.detalhes_votacao_municipio`
WHERE ano BETWEEN 1994 AND 2026
GROUP BY 1,2,3,4,5,6;

-- Perfil cadastral; não misturar com eleitorado no local de votação.
SELECT ano,sigla_uf AS uf,CAST(SAFE_CAST(id_municipio_tse AS INT64) AS STRING) AS codigo_tse,zona,
 IF(COUNT(eleitores)=COUNT(*),SUM(eleitores),NULL) AS eleitores
FROM `basedosdados.br_tse_eleicoes.perfil_eleitorado_municipio_zona`
WHERE ano IN (2018,2020,2022,2024,2026)
GROUP BY 1,2,3,4;

-- Correspondência territorial atual, não substitui histórico de municípios.
SELECT sigla_uf AS uf,id_municipio AS codigo_ibge,
 CAST(SAFE_CAST(id_municipio_tse AS INT64) AS STRING) AS codigo_tse,nome
FROM `basedosdados.br_bd_diretorios_brasil.municipio`;
