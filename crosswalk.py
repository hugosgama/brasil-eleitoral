"""Correspondência territorial oficial TSE–IBGE; sem inferência por nomes."""
from pathlib import Path
import csv,zipfile,io
import pipeline as p
ROOT=Path(__file__).resolve().parent
URL=p.URL+'/municipio_tse_ibge/municipio_tse_ibge.zip'
def run():
    raw=p.fetch(ROOT,URL,'municipio_tse_ibge.zip')
    raw,sha=p.save_bronze(ROOT,raw,'crosswalk',2025,URL)
    with zipfile.ZipFile(raw) as z:
        names=[n for n in z.namelist() if n.lower().endswith('.csv')]
        if len(names)!=1: raise ValueError(f'Arquivo ambíguo: {names}')
        with z.open(names[0]) as b,io.TextIOWrapper(b,encoding='latin-1',newline='') as t:
            r=csv.DictReader(t,delimiter=';')
            r.fieldnames=[k.strip().replace('ï»¿','') for k in r.fieldnames]
            print('Colunas:',r.fieldnames,flush=True)
            def col(*aliases):
                return next((k for k in aliases if k in r.fieldnames),None)
            uf=col('SG_UF','SG_UF_TSE','SG_UF_IBGE')
            tse=col('CD_MUNICIPIO_TSE','CD_MUN_TSE','CD_MUNICIPIO')
            ibge=col('CD_MUNICIPIO_IBGE','CD_MUN_IBGE','CD_IBGE')
            if not all((uf,tse,ibge)): raise ValueError('Leiaute não reconhecido')
            rows={}
            for row in r:
                u=row[uf].strip().upper();t=row[tse].strip();i=row[ibge].strip()
                if u not in p.UF-{'ZZ'} or not i.isdigit() or len(i)!=7 or not t.isdigit(): continue
                key=(u,t.lstrip('0') or '0')
                if key in rows and rows[key]!=i: raise ValueError(f'Correspondência ambígua: {key}')
                rows[key]=i
    if len(rows)<5500 or len(set(rows.values()))!=len(rows): raise ValueError('Cobertura/cardinalidade inválida')
    with (ROOT/'public_data/crosswalk.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['uf','codigo_tse','codigo_ibge','fonte','sha256'])
        for (u,t),i in sorted(rows.items()): w.writerow([u,t,i,URL,sha])
    print(f'Correspondências oficiais: {len(rows)}')
if __name__=='__main__': run()
