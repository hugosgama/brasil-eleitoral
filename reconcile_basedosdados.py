"""Compare BD municipal export with TSE reports; no automatic replacement."""
import argparse,json,hashlib
from pathlib import Path
import pandas as pd
import unicodedata
ROOT=Path(__file__).resolve().parent
RESULTS=ROOT/'public_data'/'results'
OUT=ROOT/'public_data'/'basedosdados'
KEY=['ano','eleicao','turno','uf','codigo_tse','cargo_id']
CARGO={'presidente':'1','governador':'3','senador':'5','deputado federal':'6','deputado estadual':'7','deputado distrital':'8','prefeito':'11','vereador':'13'}
# From BD's results_mun_zone.py (header path), with fallback to the other column.
# In years with both measures, BD prefers nominal raw for 1996, 2002-16 and 2024.
VALID={1994,1998,2000,2018,2020,2022,2026}
RAW={2002,2004,2006,2008,2010,2012,2014}
AMBIG={1996,2016,2024}
def norm(x):return ''.join(c for c in unicodedata.normalize('NFKD',str(x).strip().lower()) if not unicodedata.combining(c))
def canonical(d):
    d=d.copy()
    for c in ('ano','eleicao','turno','codigo_tse'):
        if d[c].isna().any() or not d[c].astype(str).str.fullmatch(r'-?\d+').all():raise ValueError(f'Chave inválida {c}')
        d[c]=d[c].astype(str).map(lambda x:str(int(x)))
    d['uf']=d.uf.str.strip().str.upper()
    return d
def compare(frame,local,measure):
    b=canonical(frame);t=canonical(local)
    if b.duplicated(KEY).any() or t.duplicated(KEY).any():raise ValueError('Chaves duplicadas após normalização')
    d=t[KEY+['observado','referencia']].merge(b[KEY+['votos_bd','linhas_bd']],on=KEY,how='outer',indicator=True,validate='one_to_one')
    for col in ('observado','referencia','votos_bd'):
        d[col]=pd.to_numeric(d[col],errors='raise').astype('Int64')
        if d[col].lt(0).any():raise ValueError('Contagem negativa')
    d['medida']=measure
    d['diferenca_bd_tse']=d.votos_bd-d.observado
    d['diferenca_bd_apuracao']=d.votos_bd-d.referencia
    d['status']='DIVERGENTE'
    d.loc[d.votos_bd.isna()|d.observado.isna(),'status']='SEM_PAR'
    d.loc[d.votos_bd.notna()&d.observado.notna()&d.diferenca_bd_tse.eq(0).fillna(False),'status']='IGUAL'
    return d
def run(path):
    raw=path.read_bytes()
    b=pd.read_csv(path,dtype=str,keep_default_na=True)
    required={'ano','eleicao','turno','uf','codigo_tse','cargo','votos_bd','linhas_bd'}
    if not required.issubset(b):raise ValueError(f'Colunas ausentes: {required-set(b)}')
    b['cargo_id']=b.cargo.map(lambda x:CARGO.get(norm(x)))
    OUT.mkdir(parents=True,exist_ok=True)
    summary=[]
    for year in range(1994,2027,2):
        q=b[b.ano==str(year)].copy()
        measure='nominais_validos' if year in VALID else 'nominais_brutos' if year in RAW else 'SEMANTICA_A_CONFIRMAR'
        row=dict(ano=year,medida=measure,status='SEM_EXPORTACAO',chaves_bd=len(q),chaves_comparadas=0,iguais=0,divergentes=0,sem_par=0)
        if q.empty:summary.append(row);continue
        if q.cargo_id.isna().any():
            row['status']='CARGO_NAO_MAPEADO';summary.append(row);continue
        if year in AMBIG:
            row['status']='MEDIDA_NAO_COMPARAVEL';summary.append(row);continue
        f=RESULTS/(f'quality_brutos_{year}.csv' if year in RAW else f'quality_{year}.csv')
        if not f.exists():row['status']='SEM_RELATORIO_TSE';summary.append(row);continue
        t=pd.read_csv(f,dtype=str)
        try: d=compare(q,t,measure)
        except ValueError as exc:
            row['status']='CONTRATO_INVALIDO';row['motivo']=str(exc);summary.append(row);continue
        d.to_csv(OUT/f'comparacao_{year}.csv',index=False)
        counts=d.status.value_counts()
        row.update(status='OK' if (d.status=='IGUAL').all() else 'DIVERGENTE',chaves_comparadas=int((d.status!='SEM_PAR').sum()),iguais=int(counts.get('IGUAL',0)),divergentes=int(counts.get('DIVERGENTE',0)),sem_par=int(counts.get('SEM_PAR',0)))
        summary.append(row)
    pd.DataFrame(summary).to_csv(OUT/'summary.csv',index=False)
    (OUT/'manifest.json').write_text(json.dumps({'status':'COMPARACAO_EXECUTADA','sha256_exportacao':hashlib.sha256(raw).hexdigest(),'fonte':'basedosdados.br_tse_eleicoes.resultados_candidato_municipio','observacao':'Exportação externa fornecida pelo operador; igualdade com TSE não constitui apuração independente nem aprovação integral.'},ensure_ascii=False,indent=2))
    print(pd.DataFrame(summary).to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('csv',type=Path);run(p.parse_args().csv)
