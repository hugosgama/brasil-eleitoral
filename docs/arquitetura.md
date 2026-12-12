# Arquitetura de engenharia de dados

## Fluxo público
```mermaid
flowchart TD
 T[TSE: CKAN e arquivos oficiais] --> B[Bronze: ZIPs e SHA-256]
 I[IBGE: SIDRA, localidades e malhas] --> B
 B --> S[Silver: chaves normalizadas e medidas tipadas]
 S --> Q{Testes de cobertura e conciliação}
 Q -->|Aprovado| G[Gold: CSV e Parquet]
 Q -->|Divergente| R[Relatórios de qualidade]
 G --> D[Streamlit public_app.py]
 R --> D
 T --> C[Catálogo histórico]
 C --> D
```

## Implementação
- `historical_catalog.py`: inventário CKAN dos conjuntos anuais principais; preserva URL, ID, formato e licença.
- `historical_archive.py`: integridade ZIP/CRC e hash dos resultados históricos anteriores a 1994. Não interpreta TXT legado.
- `pipeline.py`, `sql/`, `analytics/`: base local SQLite, exportação Parquet e modelos dbt; não é a publicação automática do perfil.
- `reconcile.py` e `publish_reconciliation.py`: perfil do eleitorado e Censo; publicação de marginais estaduais e totais municipais após testes.
- `build_results.py` e `publish_results.py`: agregação DuckDB, conciliação da votação nominal válida e apuração por ano/UF/município/cargo/turno, exportação por UF e ano.
- `municipios.py`, `build_maps.py`, `crosswalk.py`: dimensão de municípios, geometrias 2022 e correspondência oficial.
- `public_app.py`, `dashboard_analytics.py`: interface pública e visualizações; lê apenas arquivos versionados.
- GitHub Actions: aquisição, testes e publicação. Partições divergentes não são divulgadas como completas. Não há servidor pago nem armazenamento durável de Bronze/Silver em nuvem. Artefatos de Actions expiram em 7 dias quando configurados.

## Modelo
Fatos de votação, apuração, perfil marginal e população têm grãos diferentes. Códigos TSE e IBGE são distintos; a correspondência atual não resolve mudanças territoriais históricas. Mapas 2022 são referência visual, não fronteiras de cada pleito. Não substituir medidas ausentes por zero. Ver dicionário e regras de conciliação.
