# Catálogo de fontes e granularidade

- TSE SIG: https://sig.tse.jus.br/ords/dwapr/seai/r/sig-eleicao/home (consulta estatística)
- TSE dados abertos: https://dadosabertos.tse.jus.br/ (ZIP perfil por zona; votos por candidato/município/zona; apuração e locais catalogados para próxima etapa).
- FGV: https://cpdoc.fgv.br/banco-de-dados-eleitorais (acervo histórico).
- Base dos Dados: https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6?table=2e204854-e453-4257-9fef-5e10f3ff1f56 (BigQuery; conferir esquema e custos).
- IBGE: https://sidra.ibge.gov.br/tabela/4714 (população 2022; código IBGE de sete dígitos). Outros indicadores de raça/cor, renda e idade devem ter unidade, universo e ano explícitos.
- IPP: https://www.data.rio/ (limites AP, RA e bairros; versão temporal obrigatória).
- ISP: https://www.ispdados.rj.gov.br/ (estatísticas agregadas de segurança pública).
- Geni/UFF: https://geni.uff.br/ (pesquisas históricas de controle territorial; verificar licença e metodologia antes de importar).

## Contrato de referência CSV
UTF-8, cabeçalho ano,territorio,indicador,valor,referencia. Exemplo sintético: 2022,3304557,POPULACAO_RESIDENTE,123,URL. Unidade e universo devem estar identificados no indicador e documentação. Importar com python pipeline.py importar FGV 2022 arquivo.csv --origem URL (ou BD, IBGE, IPP, ISP). Não somar fontes concorrentes.

## Geografia
O código municipal TSE não é o código IBGE. Construir dimensão de correspondência oficial com validade temporal e cardinalidade controlada antes de cruzar dados. Para o mapa de locais, fornecer CSV de IDs e coordenadas públicas e GeoJSON do IPP com ap,ra,bairro. Executar python geo_rj.py locais.csv limites.geojson. Pontos sem correspondência permanecem nulos. O mapa não identifica residência nem preferência eleitoral de pessoas. Dados de segurança apenas agregados por território e período, sem inferência individual.

## Base dos Dados
Consultar via BigQuery com projeto de faturamento próprio e limite de bytes. O arquivo sql/bigquery_perfil.sql oferece consulta de inspeção; adaptar ao contrato antes de importar. FGV exige exportação e validação de esquema/licença. Nenhuma credencial é versionada.
