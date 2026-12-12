# Reconciliação e qualidade

## Censo e perfil
Censo 2022: comparação de população residente com SIDRA 4714, variável 93, níveis N6/N3/N1. 5.570 municípios + 27 UFs + Brasil = 5.598 verificações aprovadas (12/12/2026). Reconsulta da mesma fonte, não auditoria independente do censo.
Perfil (2018, 2020, 2022, 2024, 2026): preservar multiplicidade, normalizar código municipal, comparar nacional/UF quando disponíveis, categorias marginais, total nacional e eleitorado por seção de primeiro turno (medida federal ou municipal). Diferenças são reportadas. Não somar os turnos. Publicação depende dos testes obrigatórios. Em 2024, remover 113.826 linhas idênticas reduzia indevidamente 132.020 eleitores; a multiplicidade foi preservada no reconciliador. Em execução corrigida, o perfil 2020 teve 5.622 testes OK e 2 não aplicáveis; os relatórios ainda dependem da etapa de publicação. 2018 e 2022 apresentaram divergências contra locais de votação.

## Votação e apuração
Matriz de 1994 a 2026 (17 anos): confronta votos nominais válidos por ano/eleição/turno/cargo/UF/município com a apuração. Chaves numéricas são normalizadas; verifica aptos = comparecimento + abstenções, cobertura de UFs e cargos. A falta de medida nominal válida não permite substituição automática por nominal bruto. Sentinelas negativos exigem investigação do leiaute.
Cada ano é aprovado separadamente. Manifesto OK e agregados efetivamente presentes são necessários para exibição de resultados. A execução que retorna sucesso no processamento pode gerar um relatório DIVERGENTE; não confundir com aprovação dos dados.

## Evidências publicadas antes da nova matriz
| Ano | Chaves conciliadas | Total | Pendências nominais | Comparecimento |
|---|---:|---:|---:|---:|
| 2018 | 25.414 | 25.415 | 1 | 0 |
| 2020 | 11.310 | 11.311 | 1 | 0 |
| 2022 | 25.005 | 25.005 | 0 | 5 |
| 2024 | 11.209 | 11.239 | 30 | 0 |
| 2026 | 22.721 | 22.753 | 32 | 0 |

Fonte: snapshot public_data/results/summary.csv consultado em 12/12/2026, anterior à consolidação da nova matriz. 100% nominal em 2022 não significa aprovação integral. Em 2024, as 30 chaves sem votação nominal correspondente somam 1.165.086 votos da referência; não imputar. O painel lê os relatórios atualizados automaticamente.

## Estados
OK: igualdade no teste; DIVERGENTE: diferença; AUSENTE: observado ausente; SEM_REFERENCIA: referência ausente; NAO_APLICAVEL: teste não pertinente; ERRO_TECNICO: execução ou contrato falhou; SEM_RELATORIO: sem relatório publicado. Catalogado e BRONZE_VALIDADA descrevem aquisição, não aprovação analítica. Relatórios: public_data/reconciliation/, public_data/results/ e public_data/historico/. Limitações: sem auditoria independente por candidato/partido; FGV/BD ainda não importadas; malhas históricas não integradas.
