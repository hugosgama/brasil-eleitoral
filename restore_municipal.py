"""Restore missing municipal partitions without changing the approved nationwide snapshot."""
import json,shutil,tempfile
from pathlib import Path
import duckdb
from build_results import run,COMMON,VOTES,DETAIL,MEAS
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'results'
def restore(year):
    old=json.loads((OUT/f'manifest_{year}.json').read_text())
    if old['status']!='OK':return
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        tmp=Path(tmp);run(year,tmp)
        new=json.loads((tmp/f'manifest_{year}.json').read_text())
        if new['status']!='OK' or old['fontes']!=new['fontes']:raise ValueError('Fonte ou aprovação mudou')
        with duckdb.connect() as con:
            for prefix in ('votos','apuracao'):
                name=f'{prefix}_uf_{year}.parquet'
                a,b=str(OUT/name),str(tmp/name)
                n=con.execute('SELECT COUNT(*) FROM ((SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM read_parquet(?)) UNION ALL (SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM read_parquet(?)))',[a,b,b,a]).fetchone()[0]
                if n:raise ValueError(f'Agregado por UF divergente: {name}, {n}')
        expected=[tmp/f'{prefix}_{year}_{uf}.parquet' for prefix in ('votos','apuracao') for uf in new['ufs_publicadas']]
        if not all(p.exists() and p.stat().st_size<95*1024**2 for p in expected):raise ValueError('Partição ausente ou grande demais')
        for p in expected:shutil.copy2(p,OUT/p.name)
        old['ufs_publicadas']=new['ufs_publicadas'];old['particoes_municipais_verificadas']=len(expected)
        (OUT/f'manifest_{year}.json').write_text(json.dumps(old,ensure_ascii=False,indent=2))
        print(year,len(expected),'partições restauradas',flush=True)
if __name__=='__main__':
    for f in sorted(OUT.glob('manifest_*.json')):
        m=json.loads(f.read_text())
        if m['status']=='OK':restore(m['ano'])
