"""Votação e apuração por zona para anos integralmente aprovados.
Recalcula a partir da fonte e compara com cada agregado municipal publicado.
"""
import json,argparse
from pathlib import Path
import duckdb
import pipeline as p
from build_results import aggregate,COMMON,VOTES,DETAIL,MEAS,candidate_mode
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'public_data'/'results'
OUT=ROOT/'public_data'/'zones'
def run(year):
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((BASE/f'manifest_{year}.json').read_text())
    if manifest.get('status')!='OK': raise ValueError('Ano não aprovado')
    inputs={}
    for name in ('votacao_candidato_munzona','detalhe_votacao_munzona'):
        url=p.URL+f'/{name}/{name}_{year}.zip'
        raw=p.fetch(ROOT,url,f'{name}_{year}.zip');raw,sha=p.save_bronze(ROOT,raw,name,year,url)
        if sha!=manifest['fontes'][name]['sha256']: raise ValueError('Fonte mudou desde aprovação municipal')
        inputs[name]=raw
    if candidate_mode(inputs['votacao_candidato_munzona'],year)!='validos': raise ValueError('Votos nominais válidos indisponíveis')
    work=ROOT/'data'/'results_work';work.mkdir(parents=True,exist_ok=True)
    db=work/f'zones_{year}.duckdb';db.unlink(missing_ok=True)
    report=[]
    with duckdb.connect(str(db)) as con:
        con.execute("SET memory_limit='3GB'");con.execute('SET threads=2')
        audit={}
        common=COMMON|{'NR_ZONA':'zona'}
        aggregate(con,inputs['votacao_candidato_munzona'],'v',common|VOTES,['votos'],year,audit)
        extra={'QT_ELEITORES_SECOES_NAO_INSTALADAS':'eleitores_secoes_nao_instaladas'}
        aggregate(con,inputs['detalhe_votacao_munzona'],'d',common|DETAIL|extra,MEAS+list(extra.values()),year,audit,optional=tuple(extra))
        # Normalize zone number and compare the two independent measures at the zone grain.
        for table in ('v_gold','d_gold'):
            if con.execute(f"SELECT COUNT(*) FROM {table} WHERE TRY_CAST(zona AS INTEGER) IS NULL OR TRY_CAST(zona AS INTEGER)<=0").fetchone()[0]:
                bad=con.execute(f"SELECT zona,COUNT(*) FROM {table} WHERE TRY_CAST(zona AS INTEGER) IS NULL OR TRY_CAST(zona AS INTEGER)<=0 GROUP BY zona").fetchall()
                result=dict(ano=year,status='GRANULARIDADE_INDISPONIVEL',motivo='Códigos de zona não positivos/ausentes na fonte; não inventar localização',tabela=table,codigos=bad,fontes=manifest['fontes'])
                (OUT/f'results_manifest_{year}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
                for old in OUT.glob(f'*_zona_{year}_*.parquet'):old.unlink()
                print(result,flush=True)
                return
        zkeys='ano,eleicao,turno,cargo_id,uf,codigo_tse,CAST(zona AS INTEGER) AS zona'
        bad=con.execute(f"""WITH v AS (SELECT {zkeys},SUM(votos) observado,COUNT(*) n,COUNT(votos) known FROM v_gold GROUP BY ALL),
        d AS (SELECT {zkeys},SUM(nominais_validos) referencia,COUNT(*) n,COUNT(nominais_validos) known FROM d_gold GROUP BY ALL)
        SELECT COUNT(*) FROM v FULL JOIN d USING(ano,eleicao,turno,cargo_id,uf,codigo_tse,zona)
        WHERE d.referencia IS NULL OR d.n<>d.known OR (v.n IS NOT NULL AND v.n<>v.known) OR COALESCE(v.observado,0)<>d.referencia""").fetchone()[0]
        turnout=con.execute("SELECT COUNT(*) FROM d_gold WHERE aptos IS NULL OR comparecimento IS NULL OR abstencoes IS NULL OR aptos-comparecimento-abstencoes<>COALESCE(eleitores_secoes_nao_instaladas,0)").fetchone()[0]
        ufs=[r[0] for r in con.execute('SELECT DISTINCT uf FROM d_gold ORDER BY uf').fetchall()]
        for uf in ufs:
            for table,prefix,mapping,measures in [('v_gold','votos',COMMON|VOTES,['votos']),('d_gold','apuracao',COMMON|DETAIL,MEAS)]:
                ref=BASE/f'{prefix}_{year}_{uf}.parquet'
                if not ref.exists(): raise ValueError(f'Agregado municipal ausente: {ref.name}')
                keys=[x for x in mapping.values() if x not in measures]
                ks=','.join(keys);sums=','.join(f'SUM({m})::BIGINT AS {m}' for m in measures)
                # EXCEPT ALL in both directions catches missing rows and measures.
                query=f"SELECT {ks},{sums} FROM {table} WHERE uf=? GROUP BY {ks}"
                reference=f"SELECT {ks},{','.join(measures)} FROM read_parquet(?)"
                diff=con.execute(f"SELECT COUNT(*) FROM (({query} EXCEPT ALL {reference}) UNION ALL ({reference} EXCEPT ALL {query}))",[uf,str(ref),str(ref),uf]).fetchone()[0]
                report.append({'uf':uf,'base':prefix,'divergencias':diff})
        missing=con.execute('SELECT COUNT(*) FROM d_gold WHERE '+' OR '.join(f'{m} IS NULL' for m in MEAS)).fetchone()[0]
        ok=not bad and not turnout and not missing and all(r['divergencias']==0 for r in report)
        result=dict(ano=year,status='OK' if ok else 'DIVERGENTE',divergencias_zona=bad,divergencias_comparecimento=turnout,medidas_ausentes=missing,comparacao_municipal=report,sentinelas=audit,fontes=manifest['fontes'])
        (OUT/f'results_manifest_{year}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        print(result,flush=True)
        for old in OUT.glob(f'*_zona_{year}_*.parquet'): old.unlink()
        if ok:
            for uf in ufs:
                for table,prefix in [('v_gold','votos'),('d_gold','apuracao')]:
                    con.execute(f"COPY (SELECT * EXCLUDE(zona),CAST(zona AS INTEGER) zona FROM {table} WHERE uf=?) TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[uf,str(OUT/f'{prefix}_zona_{year}_{uf}.parquet')])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);run(a.parse_args().ano)
