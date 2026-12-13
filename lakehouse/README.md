# Organização medalhão

Os catálogos versionados em bronze/, silver/, gold/ e governanca/ são um inventário por família no momento desta alteração. O comando build_medallion.py atualiza o catálogo por arquivo a partir do checkout real; arquivos não reconhecidos reprovam a execução. Não confundir tratamento com aprovação. A coluna status_origem mantém a evidência disponível, sem promover pendências.

- Bronze: ZIPs e respostas originais com hash em data/bronze, gerenciados pelo pipeline. Os originais não são versionados no Git. Catálogos de descoberta não são dados brutos.
- Silver: dados normalizados, chaves territoriais, candidaturas e votação bruta por seção, apuração detalhada por seção, dimensões e malhas.
- Gold: fatos agregados/curados para análise, separados por fonte e granularidade. Agregado parcial por UF não é total nacional; consultar cobertura. Votos brutos não se transformam em válidos.
- Governança: manifestos, qualidade, catálogos, conciliação, quarentena.

## Materialização local
```sh
python build_medallion.py --materialize --db data/lakehouse/catalog.duckdb
```
Gera data/lakehouse/{bronze,silver,gold,governanca}/ com catálogos e links simbólicos por tabela. Não duplica os arquivos de 1,7 GB, nem remove snapshots em public_data, interface de compatibilidade para o dashboard e pipelines. Os links são para leitura; não editar por eles. Windows pode exigir modo de desenvolvedor/permissão para links; omita --materialize para apenas catálogo e DuckDB. O banco utiliza caminhos absolutos do checkout; recriar em outro ambiente ou após mudanças nas partições. Usar um novo nome de banco ao reexecutar. Não une famílias com grãos diferentes.

```sql
SELECT * FROM silver.dim_candidatura WHERE uf = 'RJ';
SELECT * FROM gold.fato_candidato_zona WHERE uf = 'RJ' AND ano = 2024;
SELECT * FROM gold.catalogo WHERE status_origem = 'PARCIAL';
```

CSV é exposto como texto para preservar códigos e zeros à esquerda; converter medidas explicitamente. Parquet usa tipos da fonte. Não habilitar union_by_name para ocultar schema drift; views que não podem ser criadas ficam no manifesto como pendentes. JSON e GeoJSON são catalogados, não transformados em tabelas SQL neste passo. As tabelas SQLite/Parquet já existentes em data/silver e data/gold permanecem; este catálogo organiza o fluxo publicado adicional.

O workflow medallion.yml verifica a classificação e publica catálogos atualizados como artefatos; não publica nova aprovação eleitoral.

Relatórios de Governança têm schemas distintos e não são unidos em uma única view de fatos: `governanca.catalogo` mantém seus caminhos individuais e permite localizar cada evidência.

## Data mart de qualidade

O comando `python build_quality_mart.py --out data/quality_mart` cria dimensões e fatos auxiliares em schemas Silver, Gold e Governança, com exportações Parquet. Ver [contratos](../docs/data_quality_mart.md).
