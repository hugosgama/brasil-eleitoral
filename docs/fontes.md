# Catálogo de fontes e granularidade

- TSE SIG: https://sig.tse.jus.br/ords/dwapr/seai/r/sig-eleicao/home (consulta estatística)
- TSE dados abertos: https://dadosabertos.tse.jus.br/ (ZIP perfil por zona; votos por candidato/município/zona; apuração, partidos, locais e votos por seção; detalhe 2018–2026 publicado com cobertura parcial).
- FGV: https://cpdoc.fgv.br/banco-de-dados-eleitorais (acervo histórico).
- Base dos Dados: https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6?table=2e204854-e453-4257-9fef-5e10f3ff1f56 (BigQuery; conferir esquema e custos).
- IBGE: https://sidra.ibge.gov.br/tabela/4714 (população 2022; código IBGE de sete dígitos). PIB, alfabetização e rendimento 2022 publicados em contexto; demais indicadores exigem unidade, universo e ano explícitos.
- IPP: https://www.data.rio/ (limites AP, RA e bairros; versão temporal obrigatória).
- ISP: https://www.ispdados.rj.gov.br/ (estatísticas agregadas de segurança pública).
- Geni/UFF: https://geni.uff.br/ (pesquisas históricas de controle territorial; verificar licença e metodologia antes de importar).

## Contrato de referência CSV
UTF-8, cabeçalho ano,territorio,indicador,valor,referencia. Exemplo sintético: 2022,3304557,POPULACAO_RESIDENTE,123,URL. Unidade e universo devem estar identificados no indicador e documentação. Importar com python pipeline.py importar FGV 2022 arquivo.csv --origem URL (ou BD, IBGE, IPP, ISP). Não somar fontes concorrentes.

## Geografia
O código municipal TSE não é o código IBGE. Construir dimensão de correspondência oficial com validade temporal e cardinalidade controlada antes de cruzar dados. Para o mapa de locais, fornecer CSV de IDs e coordenadas públicas e GeoJSON do IPP com ap,ra,bairro. Executar python geo_rj.py locais.csv limites.geojson. Pontos sem correspondência permanecem nulos. O mapa não identifica residência nem preferência eleitoral de pessoas. Dados de segurança apenas agregados por território e período, sem inferência individual.

## Base dos Dados
Consultar via BigQuery com projeto de faturamento próprio e limite de bytes. O arquivo sql/bigquery_perfil.sql oferece consulta de inspeção; adaptar ao contrato antes de importar. FGV exige exportação e validação de esquema/licença. Nenhuma credencial é versionada.

## Estado de integração (13/12/2026)

| Fonte | Evidência | Limite |
|---|---|---|
| TSE | [Catálogo integral](../public_data/tse/catalogo_manifest.json), [detalhe nacional](../public_data/national_detail/manifest.json) | Nem todo recurso catalogado foi ingerido |
| dados.gov.br | [Manifesto](../public_data/govbr/manifest.json), [conector](govbr.md) | Metadados autenticados, ingestão de conteúdo seletiva ainda pendente |
| IBGE/SIDRA | [Contexto](../public_data/context/ibge_manifest.json), Censo | Ano e universo específicos; não média simples de taxas |
| IPP | [Limites administrativos 2022](../public_data/rio/manifest.json) | Não há ponte validada de votos por zona/seção para AP/RA/bairro |
| ISP/RJ | [Manifesto](../public_data/context/isp_manifest.json) | 92 municípios, 2014–2025 completos; não mede risco individual |
| BD/FGV | [Metodologia](basedosdados.md) e acervos | Consulta BigQuery integral e normalização histórica ainda pendentes |

Geni/UFF é referência de pesquisa, não uma base de controle territorial já certificada no dashboard. O catálogo governamental pode espelhar TSE/IBGE; evitar duplicar fatos.

## Portal de Dados Abertos do Estado do RJ
Ver [dados_abertos_rj.md](dados_abertos_rj.md). CEPERJ e ISP são fontes estaduais complementares; IPP é referência municipal de AP/RA/RP/bairros. A validação por código e a ponte espacial são controles independentes.
