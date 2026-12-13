# Arquitetura de engenharia de dados

## Fluxo público

```mermaid
flowchart TD
 T[TSE: arquivos oficiais] --> B[Bronze: ZIPs, URL, SHA-256]
 I[IBGE / SIDRA / IPP / ISP] --> B
 C[dados.gov.br / CKAN / BD] --> M[Catálogos de metadados]
 B --> S[Silver: Python, pandas, DuckDB, SQL]
 S --> Q{Controle por grão e componente}
 Q -->|Aprovado| G[Gold: Parquet / CSV por UF e ano]
 Q -->|Divergente| R[Manifestos e diagnósticos]
 G --> A[Agregados regionais e domésticos completos]
 G --> D[Streamlit public_app.py]
 A --> D
 R --> D
 M --> D
```

## Implementação

| Módulo | Responsabilidade |
|---|---|
| pipeline.py, sql/, analytics/ | Ingestão Bronze, SQLite local, Parquet e dbt (fluxo legado/local) |
| historical_catalog.py, historical_archive.py, catalog_tse_all.py | Inventário TSE e integridade de arquivos históricos |
| build_results.py, publish_results.py, build_approved_rounds.py | Matriz municipal histórica e publicação por ano/turno aprovado |
| build_explorer_detail.py | Cinco componentes por UF/ano; DuckDB, partições Parquet, diagnósticos por chave |
| national_detail_batch.py | Lotes por ano/região; pula recortes já integralmente aprovados por padrão |
| build_national_summary.py | Cobertura e agregados compactos por UF; não certifica total incompleto |
| audit_section_candidate.py | Auditoria de identidade cadastral, seção/zona, votos nominais e nulos |
| build_candidate_registry.py | Cadastro de candidaturas e controles de identidade |
| reconcile.py, publish_reconciliation.py | Perfil, marginais, Censo e comparações territoriais |
| build_zones.py, build_sections.py | Eleitorado cadastral por zona/local/seção (não votos) |
| municipios.py, crosswalk.py, build_maps.py | Dimensão municipal, correspondência TSE–IBGE, malhas |
| build_rio.py, geo_rj.py, build_context.py | AP/RA/bairros, contexto IBGE e ISP; ponte espacial ainda a validar |
| catalog_govbr.py, catalog_basedosdados.py | Descoberta e validação de metadados; não ingestão automática |
| public_app.py, integrated_explorer.py | Entrada pública e exploração integrada |
| filter_contract.py, election_result_panel.py, national_coverage.py, section_quality_panel.py | Contratos de recorte, apresentação, cobertura e auditoria |

## Publicação e isolamento

- Bronze preserva arquivos locais com hash; CI pode usar artefatos temporários. Não existe backup durável de todos os microdados em nuvem.
- Silver conserva chaves, medidas ausentes e classificações da fonte. DuckDB agrega sem imputação.
- Interface de publicação detalhada: `public_data/explorer_detail/ANO/UF/`, com famílias Silver (seções e índices) e Gold (agregados de zona). Cada componente possui status próprio. Índices territoriais podem existir mesmo se uma medida falhar.
- O workflow nacional usa 25 lotes (cinco anos × cinco regiões). DF municipal é não aplicável. Publicação por UF, tentativas de push sem sobrescrever um recorte integralmente aprovado com um reprovado.
- `public_data/national_detail/` contém cobertura e agregados por UF. A interface exige todas as UFs aplicáveis do recorte para cada componente usado como total regional/doméstico. O exterior não está incluído.
- Parquet de seção grande é repartido por zona, com verificação de conservação de linhas e votos. Limite operacional de 90 MiB por arquivo; o GitHub não é um data lake.
- A interface não baixa microdados durante a navegação. O Streamlit público (`public_app.py`) usa snapshots; o SQLite Gold permanece apenas como etapa do pipeline que gera esses snapshots.

## Modelo e segurança

Fatos de votação, perfil, Censo e segurança têm grãos e universos diferentes. Códigos TSE/IBGE não são equivalentes. Limites 2022 não representam todos os pleitos. Não imputar valores, não inferir voto individual, não cruzar dados pessoais de eleitores. Secrets são disponibilizados apenas ao job que precisa deles. Ver [dicionário](dicionario.md), [conciliação](reconciliacao.md) e [operação](deploy.md).

## Catálogo e materialização das camadas

Consultar [organização medalhão](../lakehouse/README.md). `public_data` é a interface de publicação, não uma camada homogênea. O inventário classifica cada arquivo por tratamento e conserva o status da fonte. `build_medallion.py` gera a estrutura física local por links e schemas DuckDB separados. Governança é transversal, fora das três camadas.

## Marts de qualidade e validação

`build_quality_mart.py` materializa 18 tabelas em DuckDB e Parquet: dimensões Silver, fatos de controle Governança e agregados/fila Gold. `build_validation_mart.py` gera controles detalhados por zona, seção e candidatura em Parquet por ano/UF. Os marts são complementares: não somar chaves de testes distintos como votos. Os gates distinguem execução, aprovação e ausência de fonte. Consultar [qualidade](data_quality_mart.md), [validação](mart_validacao.md) e [pendências](pendencias.md).
