# Base dos Dados — validação cruzada

Fonte: [Eleições Brasileiras](https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6?table=2e204854-e453-4257-9fef-5e10f3ff1f56), catálogo 1945–2026. O conteúdo da tabela indicada não ficou disponível na consulta pública da página (carregamento dinâmico). O contrato abaixo foi conferido no [modelo público](https://github.com/basedosdados/pipelines/blob/main/models/br_tse_eleicoes/br_tse_eleicoes__resultados_candidato_municipio.sql) e no [builder](https://github.com/basedosdados/pipelines/blob/main/models/br_tse_eleicoes/code/python/sub/results_mun_zone.py). Não se executou consulta BigQuery autenticada nesta revisão.

## Medidas e chaves
A tabela `basedosdados.br_tse_eleicoes.resultados_candidato_municipio` contém ano, eleição, turno, UF, código TSE/IBGE, cargo, partido, identificador de candidatura e votos. A semântica de votos depende do ano e da versão do builder: nos anos 1994, 1998, 2000, 2018, 2020, 2022 e 2026 o código prefere nominais válidos; em 1996, 2002–2016 e 2024 prefere nominais brutos, com fallback conforme cabeçalho. Não usar bruto como válido. Em 1996, 2016 e 2024 o comparador deixa a medida em confirmação. Nos anos 2002–2014 compara somente os relatórios brutos já gerados. As classificações dependem da versão materializada; confirmar metadados e atualizações antes de qualquer substituição.

## Como executar
1. Abrir [BigQuery Sandbox](https://console.cloud.google.com/bigquery) com projeto autorizado. Conferir estimativa de bytes antes de executar. Não habilitar faturamento para esta tarefa.
2. Executar [consulta municipal](../sql/bd_resultados_municipais.sql) e exportar CSV como `data/bd/candidato_municipio.csv`. Se necessário limitar ano e UF e reunir exportações não sobrepostas.
3. `python reconcile_basedosdados.py data/bd/candidato_municipio.csv`
4. Conferir `public_data/basedosdados/summary.csv`, relatórios anuais e SHA-256 do CSV. O comparador faz FULL OUTER JOIN por ano/eleição/turno/UF/código TSE/cargo, sem imputação e sem alterar resultados publicados. Comparação de agregados não comprova identidade das votações de cada candidato.

## Correção demonstrada
Em 2010, o log do pipeline TSE registrou 364 linhas com UF VT, voto em trânsito, código especial documentado. O validador aceita VT apenas para esse ano, sem incluí-lo na lista de 27 UFs nem associá-lo a malhas IBGE. A nova execução deve validar os resultados, que ainda podem ter diferenças de medida. 
Referência: https://cepesp.fgv.br/dados e https://www.tse.jus.br/eleicoes/eleicoes-anteriores/eleicoes-2014/votacao-e-resultados/parceria-divulgacao-resultados-2014

## Limites
Base dos Dados e Brasil Eleitoral usam TSE como origem. Diferenças de versão, leiaute, eleições suplementares e semântica devem ser investigadas. O código da BD tem regras especiais para arquivos presidenciais de 1998, 2002, 2006 e 2010; auditar a composição dos arquivos atuais antes de reproduzi-las. Não substituir resultados oficiais por coincidência parcial, nem publicar dados pessoais de eleitores.

## Fontes adicionais
O script `catalog_basedosdados.py` consulta metadados públicos e só solicita downloads explicitamente abertos com tamanho inferior a 100 MiB e até 200 mil linhas. O `audit_party_reference.py` usa os arquivos originais TSE indicados pela BD como terceira referência para a votação nominal válida, sem redistribuir votos a candidatos. Relatórios em `public_data/basedosdados/`. Consultas adicionais de apuração, partidos, perfil e diretórios em [SQL](../sql/bd_referencias_adicionais.sql). Uma coincidência agregada não comprova igualdade por candidato. O catálogo BD e os resultados de triangulação são distintos da consulta autenticada ao BigQuery.

## Estado documental atual

A triangulação via arquivos originais TSE e os manifestos em `public_data/basedosdados/` não demonstram ingestão integral da tabela materializada do BigQuery. O novo detalhe nacional usa as fontes diretas TSE e não agrega automaticamente resultados BD ou GovBR como fatos adicionais. Qualquer comparação precisa registrar data de extração, versão, medida e chaves, sem imputar diferenças. Ver [status](status.md).
