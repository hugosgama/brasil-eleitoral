"""Exporta agregados Gold, preservando partições antigas e sem registros individuais."""
from pathlib import Path
import csv, sqlite3, argparse, tempfile, os
ROOT=Path(__file__).resolve().parent
QUERIES={
 'nacional':('SELECT ano,tipo,eleitores,fonte_url FROM gold_nacional',('ano',)),
 'perfil':("""SELECT ano,uf,'genero' dimensao,genero categoria,SUM(eleitores) eleitores FROM gold_perfil GROUP BY ano,uf,genero
 UNION ALL SELECT ano,uf,'idade',idade,SUM(eleitores) FROM gold_perfil GROUP BY ano,uf,idade
 UNION ALL SELECT ano,uf,'escolaridade',escolaridade,SUM(eleitores) FROM gold_perfil GROUP BY ano,uf,escolaridade
 UNION ALL SELECT ano,uf,'raca',raca,SUM(eleitores) FROM gold_perfil GROUP BY ano,uf,raca""",('ano',)),
 'populacao':("SELECT ano,territorio,indicador,valor,referencia FROM gold_referencia WHERE fonte='IBGE' AND indicador='POPULACAO_RESIDENTE'",('ano',)),
 'cobertura':('SELECT dataset,ano,sha,origem,linhas,carregado_em FROM gold_cobertura',('dataset','ano')),
}
def export(db,out):
    out.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        for name,(sql,keys) in QUERIES.items():
            cur=c.execute(sql)
            cols=[d[0] for d in cur.description]
            rows=[dict(r) for r in cur]
            if not rows: continue
            if name=='perfil':
                for year in {r['ano'] for r in rows}:
                    ref=c.execute('SELECT tipo,eleitores FROM gold_nacional WHERE ano=?',(year,)).fetchone()
                    if ref is None: raise ValueError(f'Perfil {year} incompleto: sem referência oficial')
                    expected=set('AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split())
                    if ref['tipo']=='Municipal': expected-={'DF'}
                    ufs={r['uf'] for r in rows if r['ano']==year}
                    if not expected.issubset(ufs): raise ValueError(f'Perfil {year} incompleto: {sorted(expected-ufs)}')
                    # Municipal elections exclude DF and overseas; general elections include ZZ.
                    allowed=expected | ({'ZZ'} if ref['tipo']=='Geral' else set())
                    scoped=[r for r in rows if r['ano']==year and r['uf'] in allowed]
                    totals={dim:sum(r['eleitores'] for r in scoped if r['dimensao']==dim)
                            for dim in ('genero','idade','escolaridade','raca')}
                    print(f'Perfil {year}: totais por dimensão {totals}; referência {ref["eleitores"]}',flush=True)
                    if any(v!=ref['eleitores'] for v in totals.values()):
                        raise ValueError(f'Perfil {year}: divergência do total oficial; publicação bloqueada')
                    rows=[r for r in rows if r['ano']!=year or r['uf'] in allowed]
            target=out/(name+'.csv')
            partition=lambda r: tuple(str(r[k]) for k in keys)
            replaced={partition(r) for r in rows}
            prev=[]
            if target.exists():
                with target.open(encoding='utf-8',newline='') as f:
                    reader=csv.DictReader(f)
                    if reader.fieldnames!=cols: raise ValueError(f'Esquema incompatível: {target}')
                    prev=[r for r in reader if partition(r) not in replaced]
            if name=='cobertura' and target.exists():
                with target.open(encoding='utf-8',newline='') as f:
                    saved={(r['dataset'],r['ano'],r['sha']):r for r in csv.DictReader(f)}
                rows=[saved.get((str(r['dataset']),str(r['ano']),str(r['sha'])),r) for r in rows]
            combined=sorted(prev+rows,key=lambda r:tuple(str(r[k]) for k in cols))
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='',dir=out,delete=False) as f:
                writer=csv.DictWriter(f,fieldnames=cols);writer.writeheader();writer.writerows(combined)
                tmp=Path(f.name)
            os.replace(tmp,target)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,default=ROOT/'data/gold/eleitoral.sqlite');p.add_argument('--out',type=Path,default=ROOT/'public_data');a=p.parse_args();export(a.db.resolve(),a.out)
