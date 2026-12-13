"""Materializa os snapshots do volume como tabelas Delta no Unity Catalog.

Cada arquivo de public_data é classificado por lakehouse/rules.json (mesma regra do
build_medallion.py) em <catalogo>.<camada>.<tabela>. Regras preservadas:
- Parquet mantém os tipos da fonte; CSV entra como texto (códigos com zeros à esquerda).
- Arquivos de uma tabela só são unidos se o esquema for idêntico. Sem union_by_name:
  esquema divergente vira PENDENTE no catálogo de carga, nunca coluna nula silenciosa.
- JSON/GeoJSON são catalogados, não tabulados.
- Cada linha carrega _arquivo (caminho relativo de origem) para rastreabilidade.
Resultado: <catalogo>.governanca.carga_tabelas e <catalogo>.governanca.carga_arquivos.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timezone

import pyarrow.parquet as pq
from pyspark.sql import SparkSession, functions as F

LAYERS = ('silver', 'gold', 'governanca')


def classify(rel, rules):
    for rule in rules:
        if re.search(rule['pattern'], rel):
            return rule
    return None


def parquet_signature(path):
    return frozenset((f.name, str(f.type)) for f in pq.read_schema(path))


def csv_signature(path):
    with open(path, encoding='utf-8', newline='') as f:
        return frozenset((c, 'string') for c in next(csv.reader(f)))


def compatible(signatures):
    """Parquet: aceita colunas ausentes em parte dos arquivos, nunca o mesmo nome com tipos diferentes."""
    types = defaultdict(set)
    for sig in signatures:
        for name, typ in sig:
            types[name].add(typ)
    return all(len(t) == 1 for t in types.values())


def safe_columns(cols):
    """Delta não aceita ' ,;{}()\\n\\t=' em nomes de coluna; troca por _ e evita colisões."""
    out, seen = [], set()
    for c in cols:
        n = re.sub(r'[ ,;{}()\n\t=]+', '_', c.strip()) or 'coluna'
        base, i = n, 2
        while n.lower() in seen:
            n, i = f'{base}_{i}', i + 1
        seen.add(n.lower())
        out.append(n)
    return out


def report_family(rel):
    """Nome estável de um relatório, sem ano nem UF: diagnostico_candidatos_zona, etc."""
    stem = rel.rsplit('/', 1)[-1].rsplit('.', 1)[0]
    stem = re.sub(r'(?:^|_)(?:19|20)\d{2}(?=_|$)', '', stem)
    stem = re.sub(r'_[A-Z]{2}(?=_|$)', '', stem)
    return re.sub(r'[^0-9a-z_]+', '_', stem.lower()).strip('_') or 'relatorio'


def split_reports(groups, signature):
    """CSV de governança com cabeçalhos distintos vira uma tabela por família de relatório
    (<tabela>__<familia>), em vez de uma união esparsa ou de ficar fora do catálogo."""
    out = {}
    for (layer, table, ext), rows in groups.items():
        if ext != 'csv' or len({signature(r['caminho']) for r in rows}) == 1:
            out[(layer, table, ext)] = rows
            continue
        sub = {}
        for row in rows:
            sub.setdefault(report_family(row['caminho']), []).append(row)
        for family, members in sub.items():
            if len({signature(r['caminho']) for r in members}) == 1:
                out[(layer, f'{table}__{family}', ext)] = members
                continue
            # Mesmo nome de arquivo em pastas diferentes: a pasta de origem desambigua.
            for row in members:
                folder = re.sub(r'[^0-9a-z_]+', '_', row['caminho'].split('/', 1)[0].lower())
                out.setdefault((layer, f'{table}__{folder}_{family}', ext), []).append(row)
    return out


def plan(volume, rules):
    index = json.load(open(f'{volume}/_indice.json', encoding='utf-8'))['arquivos']
    files, groups = [], defaultdict(list)
    for item in index:
        rel = item['caminho']
        rule = classify(rel, rules)
        ext = rel.rsplit('.', 1)[-1].lower()
        row = dict(caminho=rel, bytes=item['bytes'], sha256=item['sha256'],
                   camada=rule['layer'] if rule else None, tabela=rule['table'] if rule else None,
                   formato=ext, status='CATALOGADO')
        if rule is None:
            row['status'] = 'SEM_CLASSIFICACAO'
        elif rule['layer'] in LAYERS and ext in ('parquet', 'csv'):
            groups[(rule['layer'], rule['table'], ext)].append(row)
        files.append(row)
    groups = split_reports(groups, lambda rel: csv_signature(f'{volume}/{rel}'))
    return files, groups


def load_group(spark, volume, catalog, layer, table, ext, rows):
    sig = parquet_signature if ext == 'parquet' else csv_signature
    signatures = {}
    for r in rows:
        signatures.setdefault(sig(f"{volume}/{r['caminho']}"), []).append(r)
    name = f'`{catalog}`.`{layer}`.`{table}`'
    # CSV de governança com cabeçalhos distintos não é unido (relatórios diferentes).
    # Parquet pode ter colunas ausentes em arquivos antigos: entra com NULL e a lista
    # dessas colunas fica em _colunas_ausentes, para a ausência nunca ser silenciosa.
    if len(signatures) > 1 and (ext != 'parquet' or not compatible(signatures)):
        for r in rows:
            r['status'] = 'PENDENTE_ESQUEMA_DIVERGENTE'
        return dict(tabela=name, status='PENDENTE_ESQUEMA_DIVERGENTE', arquivos=len(rows), esquemas=len(signatures), linhas=None)
    every = sorted({n for sig in signatures for n, _ in sig})
    df = None
    for sig, group in signatures.items():
        gpaths = [f"{volume}/{r['caminho']}" for r in group]
        if ext == 'parquet':
            part = spark.read.parquet(*gpaths)
        else:
            part = (spark.read.option('header', True).option('inferSchema', False).option('multiLine', True)
                    .option('escape', '"').option('encoding', 'UTF-8').csv(gpaths))
        missing = [n for n in every if n not in {c for c, _ in sig}]
        part = part.withColumn('_colunas_ausentes', F.lit(','.join(missing) if missing else None).cast('string'))
        df = part if df is None else df.unionByName(part, allowMissingColumns=True)
    df = df.toDF(*safe_columns(df.columns))
    prefix = volume.rstrip('/') + '/'
    df = df.withColumn('_arquivo', F.regexp_replace(F.col('_metadata.file_path'), r'^(dbfs:)?' + re.escape(prefix), ''))
    (df.write.mode('overwrite').option('overwriteSchema', True).saveAsTable(name))
    n = spark.table(name).count()
    status = 'CARREGADO' if len(signatures) == 1 else 'CARREGADO_COLUNAS_AUSENTES'
    for r in rows:
        r['status'] = status
    return dict(tabela=name, status=status, arquivos=len(rows), esquemas=len(signatures), linhas=n)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--volume', required=True)
    a.add_argument('--catalog', required=True)
    a.add_argument('--rules', required=True)
    x = a.parse_args()
    spark = SparkSession.builder.getOrCreate()
    rules = json.load(open(x.rules, encoding='utf-8'))
    files, groups = plan(x.volume.rstrip('/'), rules)
    report = []
    for (layer, table, ext), rows in sorted(groups.items()):
        try:
            r = load_group(spark, x.volume.rstrip('/'), x.catalog, layer, table, ext, rows)
        except Exception as e:  # registra e segue: uma família quebrada não derruba as outras
            for row in rows:
                row['status'] = 'ERRO_CARGA'
            r = dict(tabela=f'{x.catalog}.{layer}.{table}', status='ERRO_CARGA', arquivos=len(rows), esquemas=None, linhas=None, erro=str(e)[:2000])
        r.setdefault('erro', None)
        r['formato'] = ext
        report.append(r)
        print(json.dumps(r, ensure_ascii=False), flush=True)
    stamp = datetime.now(timezone.utc).isoformat()
    spark.createDataFrame([dict(r, carregado_em=stamp) for r in report],
                          'tabela string, status string, arquivos long, esquemas long, linhas long, erro string, formato string, carregado_em string') \
        .write.mode('overwrite').option('overwriteSchema', True).saveAsTable(f'`{x.catalog}`.governanca.carga_tabelas')
    spark.createDataFrame([dict(f, carregado_em=stamp) for f in files],
                          'caminho string, bytes long, sha256 string, camada string, tabela string, formato string, status string, carregado_em string') \
        .write.mode('overwrite').option('overwriteSchema', True).saveAsTable(f'`{x.catalog}`.governanca.carga_arquivos')
    erros = [r for r in report if r['status'] == 'ERRO_CARGA']
    print(f"tabelas={len(report)} carregadas={sum(r['status'].startswith('CARREGADO') for r in report)} "
          f"pendentes={sum(r['status'].startswith('PENDENTE') for r in report)} erros={len(erros)}", flush=True)
    if erros:
        raise SystemExit('Falha de carga: ' + ', '.join(r['tabela'] for r in erros))


if __name__ == '__main__':
    main()
