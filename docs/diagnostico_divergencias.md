# Diagnóstico de causa raiz — 13/12/2026

Evidências: artefatos dos workflows [validação](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49087730679), [qualidade](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49087730760), [schemas e leiautes](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49084332412), [navegador](https://github.com/hugosgama/brasil-eleitoral/actions/runs/49087730792). Manifestos e CSVs baixados e examinados. Não altera votos oficiais.

## Causas das 458 divergências no mart de validação
- 396 controles (132 recortes × 3): nulos totalizados, nominais válidos e legenda válida por seção. Nenhum dos 143 cabeçalhos oficiais inventariados (2018:30, 2020:27, 2022:29, 2024:27, 2026:30) contém QT_TOTAL_VOTOS_NULOS, QT_VOTOS_NOMINAIS_VALIDOS, QT_TOTAL_VOTOS_LEG_VALIDOS nem QT_ELEITORES_SECOES_NAO_INSTALADAS. Campos ausentes ou integralmente nulos são MEDIDA_NAO_DISPONIVEL, não igualdade nem divergência numérica. Medidas parcialmente nulas mantêm pendência por chave. Não converter bruto em válido.
- 26 controles de integridade cadastral 2018: divergências de sigla, não de identidade nem nome de urna na auditoria de schemas. A equivalência de siglas documentadas pelo TRE-RJ é restrita à candidatura, ano 2018 e número oficial do cadastro; preserva os dois rótulos. Fusões, incorporações e reutilização de número não são aliases. Resultado a conferir, não declarar todos resolvidos.
- 36 demais controles: seção/zona em aptos, comparecimento, abstenções, brancos, não instaladas, identidade e votos brutos. Continuam pendentes de investigação de chave e fonte; ausência integral de medida não será divergência.
- 115 medidas indisponíveis e 53 controles sem componente aprovado já eram estados separados.

## Data mart de qualidade
63 controles divergentes: 51 recortes de cadastro local vs zona (1.273 chaves), 6 controles de aptos/comparecimento/abstenção por seção vs zona (6 chaves ausentes), 6 controles de votos brutos por seção (10 diferenças e 71 chaves/medidas ausentes). 138 controles sem referência: 81 de cadastro local/zona, 57 de outros componentes. Total 1.360 ocorrências e 201 entradas na fila. O cadastro local e o perfil têm versões diferentes; igualdade municipal não prova igualdade por zona. Não distribuir saldo entre zonas.

## Contratos e territorialidade
A única chave crosswalk sem dimensão Censo 2022 é MT/73709/5101837 (Boa Esperança do Norte, instalado 01/01/2025, [IBGE](https://www.ibge.gov.br/cidades-e-estados/mt/boa-esperanca-do-norte.html)). O crosswalk atual não deve ser truncado pelo universo censitário. A exceção temporal específica foi documentada no controle; outros códigos órfãos continuam divergentes. Cinco famílias com variantes e 405 arquivos sem contrato permanecem para análise, não são erros de conteúdo automaticamente.

## Pendências nacionais
13 recortes, 21 componentes. Os diagnósticos de chave 2018 PE, 2020 BA, 2024 PA, 2026 AP demonstram chaves ausentes sem código alternativo identificado; não reatribuir votos. AM 2018 e SP 2020: divergências de legenda mesmo com total nominal igual. O cabeçalho partidário de 2018 traz QT_VOTOS_NOMINAIS_CONVR_LEG, sem o qualificador VALIDOS: preservar como medida bruta distinta, nunca substituir QT_VOTOS_NOM_CONVR_LEG_VALIDOS. Divergências de fonte ainda exigem extração independente e comprovação de destinação. 
