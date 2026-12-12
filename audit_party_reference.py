"""Third reference: official party-by-municipality/zone files documented by BD.
Only compare explicit nominal-valid counts; raw nominal counts remain separate."""
import json,argparse,zipfile
from pathlib import Path
import pandas as pd
import duckdb
import pipeline as p
from build_results import aggregate,files,COMMON,KEY
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'basedosdados'
def run(year):
    OUT.mkdir(parents=True,exist_ok=True)
    ref=ROOT/'public_data/results'/f'quality_{year}.csv'
    if not ref.exists():raise ValueError('Relatório nominal válido ausente')
    url=p.URL+f'/votacao_partido_munzona/votacao_partido_munzona_{year}.zip'
    raw=p.fetch(ROOT,url,f'votacao_partido_munzona_{year}.zip')
    raw,sha=p.save_bronze(ROOT,raw,'votacao_partido_munzona',year,url)
    with zipfile.ZipFile(raw) as z:
        cols=[set(pd.read_csv(z.open(n),sep=';',encoding='latin-1',nrows=0).columns.str.strip().str.replace('ï»¿','',regex=False)) for n in files(z,year)]
    if not all('QT_VOTOS_NOMINAIS_VALIDOS' in c for c in cols):
        result={'ano':year,'status':'MEDIDA_NAO_COMPARAVEL','fonte':url,'sha256':sha,'motivo':'Votos nominais válidos não disponíveis em todos os arquivos de partido'}
        (OUT/f'partido_manifest_{year}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result,flush=True);return
    with duckdb.connect() as con:
        con.execute("SET memory_limit='3GB'")
        audit={}
        count=aggregate(con,raw,'party',COMMON|{'SG_PARTIDO':'partido','QT_VOTOS_NOMINAIS_VALIDOS':'nominais_partido'},['nominais_partido'],year,audit)
        key=','.join(KEY)
        q=con.execute(f"SELECT {key},CASE WHEN COUNT(nominais_partido)=COUNT(*) THEN SUM(nominais_partido) END votos_partido FROM party_gold GROUP BY {key}").df()
    d=pd.read_csv(ref,dtype={k:str for k in KEY})
    for k in KEY:q[k]=q[k].astype(str)
    j=d.merge(q,on=KEY,how='outer',validate='one_to_one')
    j['status']='SEM_REFERENCIA'
    known=j.votos_partido.notna()&j.referencia.notna()
    j.loc[known,'status']='PARTIDO_DIVERGE_APURACAO'
    j.loc[known&j.votos_partido.eq(j.referencia),'status']='PARTIDO_CONFIRMA_APURACAO'
    j.loc[known&j.observado.notna()&j.votos_partido.eq(j.observado)&j.votos_partido.eq(j.referencia),'status']='TRES_FONTES_IGUAIS'
    j.loc[known&j.observado.notna()&j.votos_partido.eq(j.observado)&j.votos_partido.ne(j.referencia),'status']='PARTIDO_CONFIRMA_CANDIDATOS'
    j.to_csv(OUT/f'partido_comparacao_{year}.csv',index=False)
    counts={str(k):int(v) for k,v in j.status.value_counts().items()}
    pending=j.observado.isna()|j.referencia.isna()|j.observado.ne(j.referencia)
    result=dict(ano=year,status='DIAGNOSTICO_EXECUTADO',fonte=url,sha256=sha,linhas=count,contagens=counts,pendencias_originais=int(pending.sum()),pendencias_por_status={str(k):int(v) for k,v in j[pending].status.value_counts().items()},sentinelas=audit,observacao='Fonte primária TSE de partido indicada pelo pipeline BD; não representa consulta ao BigQuery da BD. Não redistribuir votos a candidatos.')
    (OUT/f'partido_manifest_{year}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2));print(result,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);run(a.parse_args().ano)
