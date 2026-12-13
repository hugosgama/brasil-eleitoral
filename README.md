# Brasil Eleitoral

Observatório aberto de dados eleitorais, demográficos e territoriais brasileiros, com aprofundamento no Rio de Janeiro. Projeto de engenharia de dados em Python e SQL, arquitetura medalhão e publicação em Streamlit. Não é um sistema de apuração em tempo real.

[Dashboard](https://brasil-eleitoral.streamlit.app/) · [Pipelines](../../actions) · [Issues](../../issues) · [Estado e evidências](docs/status.md)

## Escopo e estado verificável

Snapshot documental de 13/12/2026; os manifestos vinculados prevalecem sobre números estáticos.

| Área | Cobertura e situação |
|---|---|
| Detalhamento eleitoral 2018–2026 | 133 recortes domésticos UF/ano processados; 120 integralmente aprovados; 13 pendentes |
| Controles do detalhamento | 644/665 aprovados (96,84%); apuração por zona 133/133 |
| Matriz municipal histórica 1994–2026 | 17 anos; 1994 e 2022 OK; oito divergentes; sete com medida não comparável |
| Acervo histórico | Inventário principal: 1.861 recursos e 36 anos de resultados (1933–2026); 56 ZIPs históricos verificados em 19 anos |
| Catálogo integral TSE | 190 conjuntos, 6.115 recursos; não equivale à ingestão |
| dados.gov.br | 695 conjuntos; 287/287 detalhes selecionados consultados; 6.602 recursos catalogados; 10 em quarentena |
| Censo 2022 | 5.570 municípios, 27 UFs e Brasil; 5.598 verificações aprovadas |
| Contexto IBGE e ISP/RJ | Manifestos OK; PIB, alfabetização, rendimento e séries municipais de segurança RJ 2014–2025 |
| Capital RJ | 5 APs, 33 RAs, 165 bairros; 79 verificações aprovadas no Censo 2022 |
| Perfil, locais, correspondência territorial, BD/FGV | Cobertura parcial; consultar relatórios e limites por fonte |

O horizonte de pesquisa é 1889–2026, não uma série contínua conciliada. O DF não tem eleição municipal; o exterior é excluído do novo agregado doméstico. Dados históricos, cadastrais e votos por seção têm critérios distintos. O sucesso de CI não implica aprovação integral de dados nem deploy confirmado.

## Como utilizar

A entrada pública é `public_app.py`. Selecione Resultados eleitorais, ano, turno, região, UF, município, zona e seção. Escolha a eleição e o cargo; partido e candidatura restringem a votação, não o denominador oficial. As abas incluem perfil, Censo, território RJ e qualidade. A seção exibe votos brutos de urna quando aprovados; não presume validade jurídica individual. Componentes completos são exibidos independentemente dos demais; recortes não disponíveis ficam sinalizados.

[Exemplo: RJ 2024, primeiro turno](https://brasil-eleitoral.streamlit.app/?pagina=resultados&ano=2024&uf=RJ&turno=1)

## Execução local

Python 3.12 ou 3.13 (CI em 3.12). Docker: `docker compose up --build` publica a interface pública em http://127.0.0.1:8501.
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run public_app.py
```

Engenharia de dados (os downloads podem ser grandes):
```sh
python pipeline.py seed
python pipeline.py censo
python pipeline.py parquet
dbt build --project-dir analytics --profiles-dir analytics
python build_explorer_detail.py --ano 2024 --uf RJ --out data/detail/2024/RJ
python national_detail_batch.py --ano 2024 --regiao Sudeste --out data/national-work
python catalog_govbr.py
```
O lote nacional local escreve em `--out`; o workflow publica em `public_data/explorer_detail`. `python build_national_summary.py` lê as partições já publicadas. Não mover partições reprovadas para Gold manualmente. O SQLite Gold é etapa interna do pipeline (`public_snapshot.py`).

## Databricks

O projeto também roda no Databricks: dados no Unity Catalog (`brasil_eleitoral`), app no Databricks Apps e jobs serverless. Configuração e funcionamento em [docs/databricks.md](docs/databricks.md).

## Camada visual

`charts.py` concentra a apresentação: tema Altair único (tipografia, paleta neutra sem cores partidárias, números e eixos no padrão pt-BR via `config.locale`), `ranked_bars` (ranking com rótulos de valor e participação; cauda longa agrupada ou citada na legenda), `share_bar` (composição 100%), `status_bar` e `table` (tabelas com códigos sem separador, contagens localizadas e percentuais). Mapas coropléticos (`dashboard_analytics.map_chart`) usam classes por quintil para contagens muito assimétricas e escala contínua para percentuais. A cobertura do detalhamento eleitoral aparece como matriz UF × ano. Todo gráfico novo deve passar por `charts.show()`.

## Documentação

| Documento | Conteúdo |
|---|---|
| [Arquitetura](docs/arquitetura.md) | Medalhão, componentes e fluxos |
| [Dicionário](docs/dicionario.md) | Chaves, medidas, arquivos e contratos |
| [Fontes](docs/fontes.md) | Proveniência e limites |
| [Catálogo dados.gov.br](docs/govbr.md) | Autenticação, recursos e quarentena |
| [Filtros e granularidade](docs/granularidade.md) | Hierarquia e compatibilidade |
| [Conciliação](docs/reconciliacao.md) | Testes, estados e interpretação |
| [TSE e turnos](docs/tse_turnos.md) | Catálogo integral e apuração |
| [Histórico](docs/historico.md) | Acervo e lacunas |
| [Base dos Dados](docs/basedosdados.md) | Triangulação e BigQuery |
| [Deploy e operação](docs/deploy.md) | CI/CD, recuperação e segurança |
| [Status](docs/status.md) | Indicadores, pendências e evidências |
| [Roadmap](docs/roadmap.md) | Critérios de aceite para 100% |
| [Data mart de qualidade](docs/data_quality_mart.md) | 18 tabelas e 14 regras |
| [Data mart de validação](docs/mart_validacao.md) | Conciliação por chave e candidatura |
| [Auditoria de schemas](docs/auditoria_schemas.md) | Contratos e drift |
| [Auditoria de seções](docs/auditoria_secoes.md) | Seção, zona e cadastro |
| [Auditoria demográfica](docs/auditoria_demografica_candidaturas.md) | Perfil e candidaturas |
| [Pendências e saneamento](docs/pendencias.md) | Evidências, prioridades e critérios de fechamento |

## Relatórios vivos

[Conciliação nacional](public_data/national_detail/manifest.json) · [Cobertura por UF/ano](public_data/national_detail/cobertura.csv) · [Matriz histórica](public_data/results/summary.csv) · [Perfil e Censo](public_data/reconciliation_summary.csv) · [Auditoria seção/candidatura](public_data/section_audit/) · [Catálogo governamental](public_data/govbr/manifest.json).

Bronze registra fontes e hashes, Silver normaliza chaves e medidas, Gold disponibiliza fatos analíticos; Governança mantém diagnósticos. Não somar fontes sobrepostas, cargos ou turnos. Não inferir voto individual de características demográficas. Credenciais ficam fora do Git; `DADOS_GOV_BR_TOKEN` é um secret de Actions. O GitHub não substitui um data lake durável.

Fontes estaduais adicionais: [Dados Abertos RJ e validação territorial](docs/dados_abertos_rj.md). [Governança e release](docs/governanca.md).

## Camadas medalhão

[Catálogo por camada e materialização local](lakehouse/README.md). Execute `python build_medallion.py --materialize --db data/lakehouse/catalog.duckdb` para organizar os snapshots existentes sem duplicação de dados. A pasta `public_data` continua como interface de publicação compatível.

## Data Quality local

```sh
python build_quality_mart.py --out data/quality_mart
python build_validation_mart.py --ano 2024 --uf RJ --out data/validation_mart/2024
python audit_schema_contracts.py --out data/schema_audit --strict
python audit_section_grain.py --ano 2024 --out data/section_grain --strict
```
A execução verificada do mart de qualidade gerou 18 tabelas, 1.862 controles (1.661 OK, 63 divergentes, 138 sem referência), 1.360 ocorrências e 201 entradas na fila de saneamento. O gate reprovou corretamente. Consulte status.md para evidências.

**Recuperação cadastral:** 28.386 chaves município/ano/UF nos cinco anos, conciliadas com o total da seção. Veja [evidência e limitações](docs/recuperacao_eleitorado.md). Os relatórios de tentativa e as publicações aprovadas são separados; um erro de fonte não sobrescreve dados aprovados.
