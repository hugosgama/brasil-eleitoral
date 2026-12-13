# Estado do projeto — 13/12/2026

Snapshot documental baseado nos manifestos versionados; não é monitoramento em tempo real. O relatório nacional anterior ao novo reprocessamento permanece como referência até publicação de novo consolidado.

## Detalhamento nacional (2018–2026)

133 recortes aplicáveis, 119 OK (89,47%), 14 pendentes, 2 não aplicáveis (DF 2020 e 2024). 643/665 controles OK (96,69%). Todos os recortes foram processados na primeira execução nacional; o workflow terminou com reprovação de qualidade, não com ausência total dos dados.

| Ano | Aprovados | Aplicáveis | Pendentes |
|---|---:|---:|---:|
| 2018 | 24 | 27 | 3 |
| 2020 | 24 | 26 | 2 |
| 2022 | 24 | 27 | 3 |
| 2024 | 21 | 26 | 5 |
| 2026 | 26 | 27 | 1 |

| Componente | Aprovados / 133 |
|---|---:|
| Apuração por zona | 133 |
| Candidatos por zona | 125 |
| Partidos/legenda por zona | 124 |
| Apuração por seção | 132 |
| Votos brutos por seção | 129 |

### Recortes pendentes no consolidado

| Ano | UF | Componentes pendentes |
|---|---|---|
| 2018 | AM | Partidos |
| 2018 | PE | Candidatos, votos brutos por seção |
| 2018 | MT | Votos brutos por seção |
| 2020 | BA | Candidatos, partidos |
| 2020 | SP | Partidos |
| 2022 | AM | Apuração por seção |
| 2022 | PE | Votos brutos por seção |
| 2022 | SP | Votos brutos por seção (erro técnico DuckDB) |
| 2024 | PA | Candidatos, partidos |
| 2024 | MA | Candidatos, partidos |
| 2024 | PI | Candidatos, partidos |
| 2024 | SE | Candidatos, partidos |
| 2024 | GO | Candidatos, partidos |
| 2026 | AP | Candidatos, partidos |

Correção de exportação de SP, conservação de votos após particionamento e novos diagnósticos foram publicados em [c9f0bef](https://github.com/hugosgama/brasil-eleitoral/commit/c9f0bef056979e4ec5b59ba8d5fce91e6ee542ab); CI aprovou as correções. Reprocessamento nacional [49068752492](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49068752492): ainda não havia novo consolidado no snapshot. Não declarar o dado reprocessado como aprovado antes da publicação.

## Outras fontes

- dados.gov.br: 695 conjuntos, 287/287 detalhes selecionados consultados, zero erros de consulta de detalhe, 6.602 recursos catalogados, 10 recursos em quarentena. Consulta de 13/12/2026 às 04:52 UTC. São metadados, não 6.602 arquivos ingeridos.
- TSE: 190 conjuntos, 6.115 recursos no catálogo integral; matriz municipal histórica com 2 anos OK, 8 divergentes, 7 não comparáveis.
- Perfil: diferenças contra locais de votação em 2018, 2022, 2026; perfil/locais por zona ainda não integralmente reconciliados.
- Censo: 5.598 testes aprovados; RJ AP/RA/bairro: 79 testes, zero divergências.
- IBGE contexto e ISP RJ 2014–2025: manifestos OK nos controles próprios; não implica cruzamento com zona/seção.
- Base dos Dados: catálogo e triangulação com arquivos TSE; validação BigQuery autenticada integral não demonstrada.
- CI: [49068878580](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49068878580) aprovado. Deploy público em navegador e desempenho nacional não verificados nesta revisão.
- Volume: árvore de public_data observada em torno de 1,61 GB (soma de tamanhos de blobs atuais, não tamanho comprimido do clone). Planejar armazenamento externo antes de crescer indefinidamente.

## Evidências dinâmicas

[Consolidado nacional](../public_data/national_detail/manifest.json) · [Cobertura](../public_data/national_detail/cobertura.csv) · [Manifestos estaduais](../public_data/explorer_detail/) · [GovBR](../public_data/govbr/manifest.json) · [TSE integral](../public_data/tse/catalogo_manifest.json) · [Histórico municipal](../public_data/results/summary.csv) · [Perfil/Censo](../public_data/reconciliation_summary.csv) · [RJ](../public_data/rio/manifest.json) · [Contexto IBGE](../public_data/context/ibge_manifest.json) · [ISP](../public_data/context/isp_manifest.json). Ver [critérios de aceite](roadmap.md).
