"""Publish independently reconciled turns, not a claim of annual approval."""
import argparse,json
from pathlib import Path
import duckdb
import pipeline as p
from build_results import aggregate,COMMON,VOTES,DETAIL,MEAS,KEY,candidate_mode,export_approved
ROOT=Path(__file__).resolve().parent
def run(year,out):
    out.mkdir(parents=True,exist_ok=True)
    previous=json.loads((ROOT/'public_data/results'/f'manifest_{year}.json').read_text())
    inputs={}
    for name in ('votacao_candidato_munzona','detalhe_votacao_munzona'):
        url=p.URL+f'/{name}/{name}_{year}.zip'
        raw=p.fetch(ROOT,url,f'{name}_{year}.zip');raw,sha=p.save_bronze(ROOT,raw,name,year,url)
        if sha!=previous['fontes'][name]['sha256']:raise ValueError('Fonte alterada desde auditoria anual; revalidar ano')
        inputs[name]=raw
    if candidate_mode(inputs['votacao_candidato_munzona'],year)!='validos':raise ValueError('Medida nominal válida indisponível')
    extra={'QT_ELEITORES_SECOES_NAO_INSTALADAS':'eleitores_secoes_nao_instaladas'}
    with duckdb.connect() as con:
        con.execute("SET memory_limit='3GB'");con.execute("SET threads=2")
        audit={}
        aggregate(con,inputs['votacao_candidato_munzona'],'v',COMMON|VOTES,['votos'],year,audit)
        aggregate(con,inputs['detalhe_votacao_munzona'],'d',COMMON|DETAIL|extra,MEAS+list(extra.values()),year,audit,optional=tuple(extra))
        # Keep full source tables; each turn receives an independent view and denominator.
        con.execute('ALTER TABLE v_gold RENAME TO v_full')
        con.execute('ALTER TABLE d_gold RENAME TO d_full')
        for turn in ('1','2'):
            dest=out/str(year)/turn;dest.mkdir(parents=True,exist_ok=True)
            for f in dest.glob('*.parquet'):f.unlink()
            for t in ('v','d'):
                con.execute(f"CREATE OR REPLACE VIEW {t}_gold AS SELECT * FROM {t}_full WHERE turno='{turn}'")
            keys=','.join(KEY);join=' AND '.join(f'v.{k}=d.{k}' for k in KEY)
            con.execute(f"""CREATE OR REPLACE TEMP TABLE checks AS
                WITH v AS (SELECT {keys},CASE WHEN COUNT(votos)=COUNT(*) THEN SUM(votos) END observado,COUNT(*) linhas FROM v_gold GROUP BY {keys}),
                d AS (SELECT {keys},CASE WHEN COUNT(nominais_validos)=COUNT(*) THEN SUM(nominais_validos) END referencia FROM d_gold GROUP BY {keys})
                SELECT {','.join(f'COALESCE(v.{k},d.{k}) AS {k}' for k in KEY)},CASE WHEN v.linhas IS NULL AND d.referencia=0 THEN 0 ELSE observado END observado,referencia
                FROM v FULL JOIN d ON {join}""")
            total,bad=con.execute("SELECT COUNT(*),COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL OR observado<>referencia) FROM checks").fetchone()
            turnout=con.execute("SELECT COUNT(*) FROM d_gold WHERE aptos IS NULL OR comparecimento IS NULL OR abstencoes IS NULL OR aptos-comparecimento-abstencoes<>COALESCE(eleitores_secoes_nao_instaladas,0)").fetchone()[0]
            unknown=con.execute('SELECT COUNT(*) FROM d_gold WHERE '+' OR '.join(f'{m} IS NULL' for m in MEAS)).fetchone()[0]+con.execute('SELECT COUNT(*) FROM v_gold WHERE votos IS NULL').fetchone()[0]
            ufs={r[0] for r in con.execute('SELECT DISTINCT uf FROM d_gold').fetchall()}
            # Compare independent audit keys from the prior official report, not a guessed list of second-round UFs.
            expected=ROOT/'public_data/results'/f'quality_{year}.csv'
            if not expected.exists():raise ValueError('Referência anual ausente')
            cols=','.join(f'CAST({k} AS VARCHAR) AS {k}' for k in KEY)
            ref=con.read_csv(str(expected),all_varchar=True).filter(f"turno='{turn}'").project(','.join(KEY)).distinct()
            con.register('audit_keys',ref)
            coverage=con.execute(f"SELECT COUNT(*) FROM ((SELECT {keys} FROM checks EXCEPT SELECT {keys} FROM audit_keys) UNION ALL (SELECT {keys} FROM audit_keys EXCEPT SELECT {keys} FROM checks))").fetchone()[0]
            con.unregister('audit_keys')
            m=dict(ano=year,turno=int(turn),status='SEM_REGISTROS' if not total else 'DIVERGENTE',chaves=total,divergencias_nominais=bad,divergencias_comparecimento=turnout,medidas_ausentes=unknown,divergencias_cobertura=coverage,ufs=sorted(ufs),fontes=previous['fontes'])
            if total and not any((bad,turnout,unknown,coverage)):
                try:
                    m['particoes']=export_approved(con,dest,year,ufs)
                    m['status']='OK_TURNO'
                except Exception as exc:
                    m['status']='ERRO_TECNICO';m['motivo']=str(exc)
                    for f in dest.glob('*.parquet'):f.unlink()
            (dest/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
            print('TURNO',year,turn,m['status'],total,bad,turnout,coverage,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);a.add_argument('--out',type=Path,default=ROOT/'public_data/tse/turnos');x=a.parse_args();run(x.ano,x.out)
