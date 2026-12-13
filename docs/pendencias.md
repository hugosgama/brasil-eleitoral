# Registro de pendências e saneamento — 13/12/2026

Este registro distingue erro técnico, divergência, ausência de referência e não aplicabilidade. Aprovação exige evidência de nova execução; nenhuma correção por imputação ou alteração manual de votos.

## P0 — Bloqueios técnicos

| Pendência | Ação | Aceite |
|---|---|---|
| CI e medalhão: teste duplicado de manifesto | Remover branch inalcançável, distinguir testes, preservar status INVENTARIADO_COM_HASH | CI verde; catálogo materializado e views descritas |
| Mart validação: erros técnicos em vários recortes | Registrar detalhes de erro no log, revisar contrato e comparação | Zero erros técnicos; manifestos completos por ano/UF |
| Auditoria de seção | Registrar resumo por ano e erro por controle | Relatórios gerados; divergências e ausência explicitadas |
| Schema integral | Avaliar inventário e variantes, completar contratos | Zero erros inexplicados em medidas comparáveis |

## P1 — Divergências eleitorais

13 recortes, 21 componentes pendentes: 2018 AM (partidos), PE (candidatos e seção), MT (seção); 2020 BA (candidatos/partidos), SP (partidos); 2022 AM (apuração seção), PE (votação seção); 2024 GO, MA, PA, PI, SE (candidatos/partidos); 2026 AP (candidatos/partidos). Consultar [cobertura](../public_data/national_detail/cobertura.csv).

- PE Fernando de Noronha: eleições 2018/2022, cargo distrital 25, universos das fontes não coincidem; localizar referência distrital independente.
- MT 2018: zona 43, Sorriso (-1.287), Nova Ubiratã (-844) votos Senado; verificar seções e representação fonte.
- AM 2022: Manaus, seção 797, sete chaves com aptos 81/84 e zero comparecimento/abstenção; validar instalação/agregação, não imputar.
- RJ: 2018/2020/2022 ainda têm pendências de destinação nula e candidatos sem totalização; 2024/2026 passaram controles específicos, não certificação individual.

## P1 — Fila de qualidade e cadastro

Mart 49084332316: 1.862 regras/recorte executadas, 1.661 OK, 63 divergentes, 138 sem referência, 201 entradas na fila, 1.360 ocorrências. A fila não é 201 votos ou 201 recortes. Consultar artefato quality-mart. Auditoria independente: 44 testes OK, cobertura parcial.

Perfil versus locais: 2018 5.030 chaves municipais divergentes; 2022 5.569; 2026 5.567. 2020 e 2024 têm igualdade municipal, mas 597 e 676 divergências por zona (RJ 99 e 107). Perfil por zona e cadastro por seção de 2018/2022/2026 não publicados nesse fluxo. Validar raça/gênero, nomes de urna e histórico de partido com fontes oficiais; não inferir identidade longitudinal por nome.

## P2 — Dados complementares e produção

Histórico municipal: 2 anos OK, 8 divergentes, 7 não comparáveis; leiautes anteriores a 1994 pendentes de interpretação. Quarentena: GovBR 10, RJ 72. Ponte espacial seção/local/AP/RA/bairro, temporal TSE/IBGE, BigQuery autenticado, armazenamento e backup durável, histórico de execução, integração dos marts ao dashboard e testes de navegador/deploy continuam abertos.

## Procedimento de aceite

Preservar hash, chave original, versão, valor observado e referência; classificar causa raiz; corrigir somente transformação comprovadamente errada; reexecutar teste unitário, controle de granularidade e conciliação; registrar antes/depois e manifestos; publicar apenas componente aprovado. Exceções de fonte precisam de evidência, não ser convertidas em OK. O gate de dados continua reprovando pendências.

## Revisão posterior

CI e materialização medalhão aprovadas (100 testes e 37 views). Os 115 erros técnicos do mart de validação foram associados ao campo opcional `nao_instaladas`, ausente em snapshots históricos. Corrigida a leitura para registrar `MEDIDA_NAO_DISPONIVEL` e `SEM_REFERENCIA` quando a comparação não é possível; não significa que o controle foi aprovado. Novos diagnósticos de cobertura por chave e composição partidária acompanham o reprocessamento. Não reatribuir votos entre eleições, municípios, zonas ou partidos para forçar igualdade. Não substituir um recorte parcialmente aprovado por uma versão que perca algum componente aprovado.

## Diagnóstico de causa raiz — 13/12/2026

Extração somente leitura das linhas originais do TSE (`diagnose_detail_keys.py`, workflow `diagnose_detail.yml`) para cada chave divergente.

| Recorte | Causa | Classe | Tratamento |
|---|---|---|---|
| 2018 AM partidos | PDT listado duas vezes por zona (Partido isolado e Coligação "EU VOTO NO AMAZONAS I") com a mesma legenda; excesso de 7.048 = legenda do PDT | Transformação | `agg_party` conta a legenda repetida uma vez, só se zerar as divergências. Revalidado: 0 divergências |
| 2022 AM apuração por seção | Seção 797 (Manaus, zona 68) não instalada: aptos 81/84 iguais ao total de não instaladas da zona; o arquivo por seção não tem a coluna | Transformação | `classify_not_installed`, com igualdade exata contra a zona. Revalidado: 0 divergências |
| 2020 SP partidos (Itajobi) | MDB com 784 votos nominais convertidos em legenda no arquivo de partidos; o detalhe da apuração os registra como anulados sub judice (807 = 784 + 23) | Fonte | Pendente; arquivos do TSE classificam os mesmos votos de forma diferente |
| 2020 BA, 2024 GO/MA/PA/PI, 2026 AP | Arquivo de candidatos sem nenhuma linha para as chaves com votos nominais na apuração; arquivo de partidos com nominal 0 | Fonte | Pendente; reprocessar quando o TSE republicar |
| 2024 SE | Linhas de candidatos ausentes em 4 de 7 chaves | Fonte | Pendente |
| 2018/2022 PE (Fernando de Noronha, cargo 25) | Universos diferentes: a chave existe só na apuração (2018) ou só nos votos por seção (2022) | Fonte | Pendente; exige referência distrital independente |
| 2018 MT Senado, zona 43 | Soma bruta por seção abaixo do total oficial em Sorriso e Nova Ubiratã; a zona tem 28.973 votos anulados | Em análise | Pendente |

Ponte local de votação → bairro IPP (capital RJ): 2020 e 2024 com 100% das seções localizadas (`audit_rio_locations.py`). O workflow `complementary_audits.yml` passa a publicar a ponte aprovada em `public_data/rio/ponte/ANO`, e a aba AP, RA e bairros mostra eleitorado e votos brutos por local de votação.

Dependem de credenciais ou contas do mantenedor: validação BigQuery autenticada da Base dos Dados (secret de conta de serviço) e armazenamento durável fora do Git para `public_data` (por exemplo, bucket de objetos ou dataset versionado).
