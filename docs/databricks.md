# Databricks

O projeto é implantado no workspace `https://dbc-9eda9fb0-7e0a.cloud.databricks.com` por um Declarative Automation Bundle (`databricks.yml`) e pelo workflow `.github/workflows/databricks.yml`.

## O que é criado

| Recurso | Nome | Função |
|---|---|---|
| Catálogo | `brasil_eleitoral` | Criado pelo workflow se não existir |
| Schemas | `arquivos`, `silver`, `gold`, `governanca` | Camadas do `lakehouse/rules.json` |
| Volume | `brasil_eleitoral.arquivos.public_data` | Espelho de `public_data/` com `_indice.json` (sha256 por arquivo) |
| App | `brasil-eleitoral` | O mesmo Streamlit (`public_app.py`), lendo o volume |
| Job | `carga_lakehouse` | Volume → 81 tabelas Delta, com relatório em `governanca.carga_tabelas` e `governanca.carga_arquivos` |
| Job | `detalhamento` | Etapa 2: baixa o TSE, reconstrói zona/seção de uma UF e publica no volume com a proteção de regressão |

Os dois jobs são serverless com `performance_target: STANDARD` (lotes sem prazo).

## Configuração única

1. No Databricks: **Settings → Developer → Access tokens → Generate new token**. O usuário dono do token precisa de `CREATE CATALOG` no metastore (ou crie o catálogo `brasil_eleitoral` antes) e de permissão para criar apps.
2. No GitHub: **Settings → Secrets and variables → Actions → New repository secret**, nome `DATABRICKS_TOKEN`, valor = token.
3. Em **Actions → Deploy Databricks → Run workflow**.

Sem o segredo, o workflow termina com um aviso e não falha. Depois de configurado, todo push em `main` que altere dados ou código republica.

## Como os dados chegam ao app

O código do app vai para o workspace sem `public_data/` (excluído em `sync`). Em `app.yaml`, `BRASIL_ELEITORAL_VOLUME` vem do recurso `dados` (volume com `READ_VOLUME` para o service principal do app). `datastore.py`:

- na partida, baixa os arquivos leves listados no índice (~285 MB);
- baixa `explorer_detail/ANO/UF` (1,4 GB no total) só quando o recorte é aberto;
- compara sha256 e não baixa de novo o que não mudou.

Localmente e no Streamlit Cloud a variável não existe e nada muda.

## Sincronização e quem é dono de cada arquivo

`databricks/sync_volume.py` envia só arquivos novos ou alterados, publica o índice e depois remove os arquivos que saíram do repositório. Pastas `explorer_detail/ANO/UF` publicadas pelo job `detalhamento` ficam marcadas com `origem: databricks` no índice e o sync do repositório não as sobrescreve.

## Carga das tabelas

`databricks/jobs/carga_lakehouse.py` aplica `lakehouse/rules.json`:

- Parquet mantém os tipos; CSV entra como texto.
- Arquivos só são unidos com esquema compatível. Parquet antigo sem uma coluna (ex.: `nao_instaladas` em `silver.fato_apuracao_secao`) entra com NULL e o nome da coluna em `_colunas_ausentes`.
- Relatórios de governança com cabeçalhos distintos viram uma tabela por família (`governanca.diagnosticos__diagnostico_partidos_zona`, …).
- `_arquivo` guarda o caminho de origem de cada linha.

```sql
SELECT * FROM brasil_eleitoral.governanca.carga_tabelas ORDER BY status, tabela;
SELECT * FROM brasil_eleitoral.gold.fato_candidato_zona WHERE uf = 'RJ' AND ano = 2024;
```

## Etapa 2: ingestão no Databricks

```sh
databricks bundle run detalhamento -t prod --params uf=AM,anos=2018,2022
```

Equivale ao workflow `explorer_detail.yml`, mas publica no volume e recarrega as tabelas. Requer saída de rede do serverless para `cdn.tse.jus.br`; se a política de rede do workspace bloquear, o job falha no download e nada é publicado. Os demais workflows de ingestão (perfil, seções, histórico, IBGE, ISP) continuam no GitHub Actions e chegam ao Databricks pelo sync. O projeto dbt (`analytics/`) usa DuckDB e não foi portado.
