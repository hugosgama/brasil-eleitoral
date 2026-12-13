# Reconciliação e qualidade

## Escopos independentes

Não confundir a matriz municipal histórica (1994–2026), o novo detalhe nacional (2018–2026), a auditoria seção/candidatura e o perfil cadastral. Uma aprovação em um não certifica os demais.

## Detalhamento nacional

Chave base: ano, eleição, turno, cargo_id, UF, código TSE do município e zona. Candidatura usa candidato_id; partido usa numero_partido; seção adiciona secao. A comparação é feita com os campos oficiais da mesma medida.

| Componente | Controle implementado |
|---|---|
| apuracao_zona | Chaves positivas, medidas obrigatórias não ausentes; aptos - comparecimento - abstenções = eleitores de seções não instaladas (quando informado) |
| candidatos_zona | Soma nominal válida por chave igual à apuração; IDs inválidos/medidas ausentes bloqueiam |
| partidos_zona | Para cargos proporcionais, soma nominal válida e legenda válida conferidas separadamente; legenda direta + convertidos somente quando ambas conhecidas e total ausente |
| apuracao_secao | Identidade aptos = comparecimento + abstenções; chaves e medidas de participação válidas |
| votos_secao_brutos | Chaves positivas, votos não negativos, sem duplicidade por votável/seção; soma bruta por zona igual ao total oficial; conservação do particionamento |

Os cinco controles não comprovam, sozinhos, identidade de todas as seções cadastrais, destinação jurídica individual dos votos, igualdade por candidato entre seção e zona ou validação de cada categoria de legenda na urna. Diagnósticos `diagnostico_*.csv` preservam chave, observado, referência e diferença. A auditoria adicional em `public_data/section_audit/` mantém esses escopos separados.

## Auditoria de seção e identidade

`audit_section_candidate.py` preserva SQ_CANDIDATO quando disponível e verifica correspondência com cadastro e zona, separa votos especiais e nulos técnicos. Igualdade de nulos técnicos no agregado não atribui destino individual. `OK_AGREGADO_HISTORICO` indica igualdade do saldo agregado de nulos, sem certificar decomposição técnica; quantidade de seções principais é diagnóstico, não identificação de seções.

## Matriz histórica municipal

`public_data/results/summary.csv` (snapshot 13/12/2026):
- 1994 e 2022: OK (28.745 e 36.507 chaves respectivamente).
- 1996, 1998, 2000, 2016, 2018, 2020, 2024, 2026: DIVERGENTE; 4.497 ocorrências nominais somadas e sete de comparecimento.
- 2002–2014 (sete eleições pares): MEDIDA_NAO_COMPARAVEL, fonte nominal bruta não pode substituir válida.

As partições por turno aprovado e apuração direta têm portas de qualidade próprias. Não imputar diferenças, nem assumir que fonte antiga representa a última totalização.

## Perfil e Censo

Censo 2022: 5.570 municípios + 27 UFs + Brasil = 5.598 comparações SIDRA aprovadas. Reconsulta da mesma fonte não é auditoria independente. Perfil: preservar multiplicidade, códigos oficiais, marginais e universo de primeiro turno. Em 2024 a deduplicação indevida de 113.826 linhas eliminava 132.020 eleitores; preservar multiplicidade original. No relatório atual 2020 e 2024 passaram nas comparações publicadas com locais por município; 2018, 2022 e 2026 ainda apresentam divergências territoriais. Locais/seções cadastrais 2020 e 2024 têm igualdade municipal, mas 597 e 676 chaves de zona divergentes. Não confundir com votos de urna.

## Estados

| Estado | Significado |
|---|---|
| OK / OK_COMPONENTES | Igualdade nos controles definidos (cinco componentes no detalhe) |
| OK_APURACAO / OK_NOMINAIS_VALIDOS / OK_PARTIDOS / OK_APURACAO_SECAO / OK_BRUTOS_ZONA | Aprovação específica do componente |
| PUBLICADO_PARCIAL / PARCIAL | Há componentes não aprovados; não é total integral |
| DIVERGENTE | Diferença em teste de dados |
| MEDIDA_NAO_COMPARAVEL | Medidas distintas/indisponíveis |
| ERRO_TECNICO / FONTE_INDISPONIVEL | Falha de execução/contrato ou aquisição |
| OK_MUNICIPAL | Igualdade municipal, sem certificação da zona |
| NAO_APLICAVEL | Teste não pertinente (DF municipal, por exemplo) |
| AUSENTE / SEM_REFERENCIA / SEM_RELATORIO | Falta observação, referência ou relatório |

Catalogação e hash não certificam conteúdo analítico. Consulte [cobertura nacional](../public_data/national_detail/cobertura.csv), [manifesto nacional](../public_data/national_detail/manifest.json), [matriz histórica](../public_data/results/summary.csv), [perfil](../public_data/reconciliation_summary.csv) e [status](status.md).
