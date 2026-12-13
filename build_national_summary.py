"""Compact, explicitly domestic aggregates. Publish no incomplete regional totals."""
import json
from pathlib import Path
import pandas as pd
import duckdb
from build_results import MEAS
from national_detail_batch import GROUPS,expected
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'public_data'
OUT=DATA/'national_detail'
COMP={'apuracao_zona':'apuracao_zona.parquet','candidatos_zona':'candidatos_zona.parquet','partidos_zona':'partidos_zona.parquet','apuracao_secao':'apuracao_secao.parquet','votos_secao_brutos':'votos_secao_brutos.parquet'}
KEY=['ano','eleicao','turno','cargo_id','uf','cargo']
def available(root,name):
    p=root/'manifest.json'
    if not p.exists():return False
    m=json.loads(p.read_text())
    if not m.get('componentes',{}).get(name,{}).get('status','').startswith('OK'):return False
    f=root/COMP[name]
    return f.exists() or (name=='votos_secao_brutos' and any((root/'votos_secao_brutos').glob('zona_*.parquet')))
def aggregate(paths,keys,measures,out):
    with duckdb.connect() as c:
        c.execute('CREATE VIEW source AS SELECT * FROM read_parquet('+str([str(p) for p in paths])+')')
        sums=','.join(f'CASE WHEN COUNT({m})=COUNT(*) THEN SUM({m})::BIGINT END AS {m}' for m in measures)
        k=','.join(keys)
        c.execute(f'COPY (SELECT {k},{sums} FROM source GROUP BY {k}) TO ? (FORMAT PARQUET,COMPRESSION ZSTD)',[str(out)])
def build():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[];annual={}
    for year in (2018,2020,2022,2024,2026):
        folder=OUT/str(year);folder.mkdir(exist_ok=True)
        ufs=[u for g in GROUPS for u in expected(year,g)]
        roots={u:DATA/'explorer_detail'/str(year)/u for u in ufs}
        for group,all_ufs in GROUPS.items():
            for uf in all_ufs:
                if uf not in roots:
                    rows.append(dict(ano=year,regiao=group,uf=uf,status='NAO_APLICAVEL',**{x:'NAO_APLICAVEL' for x in COMP}));continue
                flags={x:available(roots[uf],x) for x in COMP}
                rows.append(dict(ano=year,regiao=group,uf=uf,status='OK' if all(flags.values()) else 'PENDENTE',**{x:'OK' if v else 'PENDENTE' for x,v in flags.items()}))
        report={}
        specs=[('apuracao_zona','apuracao',KEY,MEAS+['total','nao_instaladas']),('candidatos_zona','votos',KEY+['candidato_id','candidato','partido'],['votos']),('partidos_zona','partidos',KEY+['numero_partido','partido'],['nominais_validos','legenda_validos'])]
        for comp,name,keys,measures in specs:
            ok=[u for u in ufs if available(roots[u],comp)]
            path=folder/f'{name}_uf.parquet'
            if ok:aggregate([roots[u]/COMP[comp] for u in ok],keys,measures,path)
            else:path.unlink(missing_ok=True)
            report[name]={'ufs':ok,'pendentes':sorted(set(ufs)-set(ok))}
        annual[str(year)]={'ufs_esperadas':ufs,'componentes':report}
        (folder/'manifest.json').write_text(json.dumps(annual[str(year)],ensure_ascii=False,indent=2))
    pd.DataFrame(rows).to_csv(OUT/'cobertura.csv',index=False)
    pending=sum(r['status']=='PENDENTE' for r in rows)
    m=dict(status='OK_NACIONAL' if not pending else 'PARCIAL',recortes_esperados=sum(r['status']!='NAO_APLICAVEL' for r in rows),recortes_pendentes=pending,anos=annual,observacao='Agregado doméstico por UF. Exterior não incluído; recortes incompletos não são total nacional.')
    (OUT/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2));print(m['status'],pending,flush=True)
if __name__=='__main__':build()
