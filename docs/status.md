# Estado do projeto — 13/12/2026

Snapshot documental baseado nos manifestos versionados; não é monitoramento em tempo real. Os números abaixo refletem o consolidado publicado e os logs de execução consultados.

## Detalhamento nacional (2018–2026)

133 recortes aplicáveis, 120 OK (90,23%), 13 pendentes, 2 não aplicáveis (DF 2020 e 2024). 644/665 controles OK (96,84%). Todos os recortes foram processados na primeira execução nacional; o workflow terminou com reprovação de qualidade, não com ausência total dos dados.

| Ano | Aprovados | Aplicáveis | Pendentes |
|---|---:|---:|---:|
| 2018 | 24 | 27 | 3 |
| 2020 | 24 | 26 | 2 |
| 2022 | 25 | 27 | 2 |
| 2024 | 21 | 26 | 5 |
| 2026 | 26 | 27 | 1 |

| Componente | Aprovados / 133 |
|---|---:|
| Apuração por zona | 133 |
| Candidatos por zona | 125 |
| Partidos/legenda por zona | 124 |
| Apuração por seção | 132 |
| Votos brutos por seção | 130 |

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
| 2024 | PA | Candidatos, partidos |
| 2024 | MA | Candidatos, partidos |
| 2024 | PI | Candidatos, partidos |
| 2024 | SE | Candidatos, partidos |
| 2024 | GO | Candidatos, partidos |
| 2026 | AP | Candidatos, partidos |

Correção de exportação de SP, conservação de votos após particionamento e novos diagnósticos foram publicados em [c9f0bef](https://github.com/hugosgama/brasil-eleitoral/commit/c9f0bef056979e4ec5b59ba8d5fce91e6ee542ab); CI aprovou as correções. Reprocessamento nacional [49068752492](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49068752492): novo manifesto SP 2022 aprovado; o consolidado registra 120 recortes aprovados.

## Outras fontes

- dados.gov.br: 695 conjuntos, 287/287 detalhes selecionados consultados, zero erros de consulta de detalhe, 6.602 recursos catalogados, 10 recursos em quarentena. Consulta de 13/12/2026 às 04:52 UTC. São metadados, não 6.602 arquivos ingeridos.
- TSE: 190 conjuntos, 6.115 recursos no catálogo integral; matriz municipal histórica com 2 anos OK, 8 divergentes, 7 não comparáveis.
- Perfil: diferenças contra locais de votação em 2018, 2022, 2026; perfil/locais por zona ainda não integralmente reconciliados.
- Censo: 5.598 testes aprovados; RJ AP/RA/bairro: 79 testes, zero divergências.
- IBGE contexto e ISP RJ 2014–2025: manifestos OK nos controles próprios; não implica cruzamento com zona/seção.
- Base dos Dados: catálogo e triangulação com arquivos TSE; validação BigQuery autenticada integral não demonstrada.
- CI [49084332327](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332327): 96 testes, uma falha por expectativa duplicada de manifesto; correção publicada, nova execução a confirmar. Deploy público em navegador e desempenho nacional não verificados nesta revisão.
- Volume: 2.898 arquivos em public_data, aproximadamente 1,70 GB (soma de tamanhos de blobs atuais, não tamanho comprimido do clone). Planejar armazenamento externo antes de crescer indefinidamente.

## Evidências dinâmicas

[Consolidado nacional](../public_data/national_detail/manifest.json) · [Cobertura](../public_data/national_detail/cobertura.csv) · [Manifestos estaduais](../public_data/explorer_detail/) · [GovBR](../public_data/govbr/manifest.json) · [TSE integral](../public_data/tse/catalogo_manifest.json) · [Histórico municipal](../public_data/results/summary.csv) · [Perfil/Censo](../public_data/reconciliation_summary.csv) · [RJ](../public_data/rio/manifest.json) · [Contexto IBGE](../public_data/context/ibge_manifest.json) · [ISP](../public_data/context/isp_manifest.json). Ver [critérios de aceite](roadmap.md).

## Qualidade e materialização

- [Mart de qualidade 49084332316](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332316): 18 tabelas geradas; 1.862 controles, 1.661 OK (89,20%), 63 divergentes, 138 sem referência, zero erros técnicos registrados; 1.360 ocorrências, 201 entradas na fila. Gate reprovado, artefato gerado.
- [Auditoria independente de release 49084332412](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332412): 44 testes independentes OK, mas status global PENDENTE por cobertura incompleta. Inventário de fontes executado nos cinco anos; auditoria integral dos snapshots ainda em execução na consulta.
- [Auditoria granular 49084332382](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332382): cinco anos executados, gate reprovado; não confundir com o erro de importação anterior.
- [Mart de validação 49084332379](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332379): cinco artefatos gerados, gates reprovados; erros técnicos exigem diagnóstico por recorte (2026: 25 erros). 
- [Medalhão 49084332308](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332308): bloqueado por teste de manifesto duplicado. Corrigido o teste e adicionados controles de views; nova execução a confirmar.
- [Demografia 49071589395](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49071589395): seis jobs OK; conteúdo e cobertura dos atributos ainda exigem validação.
- RJ: 325 conjuntos estaduais, 3.334 recursos catalogados, 72 em quarentena. Catálogo não é ingestão.

[Registro de pendências e critérios de saneamento](pendencias.md).

## Verificação posterior — correções técnicas

- CI [49085510126](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49085510126): 100 testes aprovados, dbt 8/8 e demais passos OK.
- Medalhão [49085510101](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49085510101): 2.898 arquivos catalogados, 37 views DuckDB descritas, zero views pendentes.
- Mart de qualidade [49085510136](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49085510136): mesmos 1.661 OK, 63 divergentes e 138 sem referência; zero erros técnicos; gate reprovado corretamente.
- Mart de validação [49085510110](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49085510110): 115 erros técnicos nos cinco anos (23+23+24+20+25), todos associados à coluna opcional `nao_instaladas` ausente. A auditoria granular apresenta o mesmo erro. Corrigido o contrato para registrar medida indisponível explicitamente sem imputar zero; reexecução necessária.
- Reprocessamento nacional: acrescida evidência de chaves sem par, códigos alternativos de eleição e composição de legenda; publicação impede regressão de qualquer componente previamente aprovado, inclusive em recorte parcial. Nenhum dado eleitoral alterado no commit de código. Os 13 recortes continuam pendentes até novo manifesto.

## Diagnóstico de divergências — artefatos da rodada concluída

O consolidado c0bf446 manteve 120/133 recortes e 644/665 componentes. CI 103 testes e 8 dbt OK. Mart de validação: 1.369 OK, 458 divergentes, 115 medidas indisponíveis, 53 componentes sem aprovação, zero erros técnicos. Mart de qualidade: 1.661 OK, 63 divergentes, 138 sem referência. Auditoria de schemas: 2.493 contratos OK, 405 arquivos sem contrato, cinco famílias com variantes, 359 conciliações OK e 27 divergentes. Testes de navegador público falharam por timeout; screenshot mostra tela de inicialização demorada do Streamlit, sem erro JS. Local e segurança OK.

Correções publicadas nesta revisão: comparação de medidas opcionais totalmente nulas agora indica indisponibilidade; a correspondência TSE–IBGE distingue instalação pós-Censo 2022; equivalências documentadas de sigla em 2018 são restritas ao mesmo número e à mesma candidatura, sem fusões/incorporações e sem reescrever o dado. Os resultados novos ainda exigem execução. Não confundir correção semântica com votos conciliados.

## Reestruturação de contratos e publicação (13/12/2026)

Última rodada concluída: CI 106 testes, dbt 8/8, mart de validação 1.395 OK, 19 divergentes, 528 medidas indisponíveis, 53 componentes não aprovados, zero erros técnicos. Auditoria granular 768 OK, 70 pendentes, 614 sem referência. Schemas: 2.905 arquivos, 2.493 contratos de fatos OK, 412 sem contrato, cinco famílias variantes, 413/413 conciliações OK. Auditoria original 2020/2026 recebeu HTTP 403 em sete fontes por ano; não tratar bloqueio remoto como schema inválido.

Reestruturação: contratos explícitos para metadados/diagnósticos e malhas, variantes versionadas (sem coerção), evidência de seção com zero votos e comparecimento, proteção de publicação estadual e nacional, validação física de partições e logs de HTTP. Resultados da nova execução pendentes. Não converter ausência em voto. A estrutura de evidência aprovada não significa que os fatos nela relatados estejam aprovados.

## Recuperação do eleitorado municipal — publicação confirmada

[Recuperação e evidências](recuperacao_eleitorado.md): 28.386 chaves de eleitorado municipal, 17.249 chaves recuperadas (2018/2022/2026), 16.166 divergências municipais corrigidas (16.252 contando UF e Brasil). Os 44 grupos de reconciliação publicados estão OK ou não aplicáveis. Não confundir com conclusão das marginais demográficas, zonas, seções ou apuração. O mart de qualidade da rodada anterior a esta publicação registrou 1.661 OK, 3 OK_COM_EXCECOES, 60 divergentes e 138 sem referência (198 entradas na fila); CI 110 testes e 8 dbt OK. Reprocessamentos de perfil e zona iniciados após recuperação, sem confirmação de conclusão nesta revisão.
