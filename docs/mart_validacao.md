# Data mart de validação

O mart é independente dos snapshots públicos. Materializa Parquet por ano e UF, em Silver (dimensões e pontes), Governança (fatos de controle) e Gold (agregados de qualidade). Executar:

```sh
python build_validation_mart.py --ano 2024 --uf RJ --out data/validation_mart/2024
```

Sem --uf percorre todas as UFs domésticas aplicáveis. Workflow validation_mart publica artefatos, mesmo quando strict reprova. Não altera dados oficiais nem promove componente reprovado.

| Camada | Tabela | Grão |
|---|---|---|
| Silver | dim_uf | UF |
| Silver | dim_ano_eleitoral | ano |
| Silver | dim_eleicao_cargo_turno | ano/eleição/turno/cargo/UF |
| Silver | dim_municipio_pleito | ano/UF/código TSE e nome observado |
| Silver | dim_zona_pleito | ano/eleição/turno/UF/município/zona |
| Silver | dim_secao_pleito | mesma chave + seção |
| Silver | dim_partido_pleito | ano/eleição/número partido; variantes de sigla |
| Silver | ponte_candidatura_partido_pleito | ano/eleição/UF/unidade eleitoral/cargo/candidatura/atributos observados |
| Governança | fato_cobertura_componente | ano/UF/componente |
| Governança | fato_execucao_controle | ano/UF/teste |
| Governança | fato_conciliacao_zona | ano/eleição/turno/cargo/UF/município/zona/teste |
| Governança | fato_conciliacao_secao | mesma chave + seção/teste |
| Governança | fato_integridade_candidatura_zona | chave zona + candidatura |
| Gold | agg_qualidade_{zona,secao,candidatura}_{municipio,uf} | ano/eleição/turno/cargo/UF/[município]/teste/status |
| Gold | agg_cobertura_uf | ano/UF |
| Gold | agg_execucao_controle_uf | ano/UF/status |

Comparações preservam observado, referência, diferença, número de linhas e status. Full outer join distingue chaves sem par, medidas ausentes, duplicações e divergências. Nenhuma falta vira zero, exceto ausência de linha em agregado esparso nominal/partidário quando a referência oficial única é explicitamente zero. As categorias brutas por seção só são comparadas a medidas brutas; votos de senador não equivalem a pessoas. A identidade da seção é comparada separadamente. A ponte partidária descreve o pleito, não identifica indivíduos entre eleições e não é uma SCD histórica. As dimensões de município/partido preservam variantes; não resolvem identidade temporal. Não somar fatos de controle por teste como se fossem votos. Não somar turnos ou cargos para obter pessoas. Status OK_CONTROLES_EXECUTADOS não é aprovação de todo o projeto; verificar a cobertura.

Dados locais: data/validation_mart/ANO. Em CI: artefatos por ano. Os novos fatos não são publicados automaticamente em public_data nem no dashboard. Dados de perfil e locais permanecem em auditorias próprias.

O teste de comparação esparsa não é aplicado a votos brutos, identidade territorial ou apuração. Siglas conflitantes ficam nulas e a quantidade de variantes é preservada. Erros técnicos são registrados também nos logs por UF/ano, além dos manifestos.
