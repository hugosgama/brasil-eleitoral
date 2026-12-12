"""Malhas IBGE 2022 simplificadas para visualização, sem alteração dos dados de população."""
import json, hashlib, zipfile
from pathlib import Path
import geopandas as gpd
import pandas as pd
import pipeline as p
ROOT=Path(__file__).resolve().parent
BASE='https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2022'
OUT=ROOT/'public_data'/'maps'
def build():
    OUT.mkdir(parents=True,exist_ok=True)
    pop=pd.read_csv(ROOT/'public_data/populacao.csv',dtype={'territorio':str})
    manifest=[]
    def fetch_map(url,filename,key,expected,tolerance):
        raw=p.fetch(ROOT,url,filename)
        raw,sha=p.save_bronze(ROOT,raw,'malhas_ibge',2022,url)
        d=gpd.read_file('zip://'+str(raw))
        d[key]=d[key].astype(str)
        d=d[d[key].isin(expected)].copy()
        if set(d[key])!=expected or d[key].duplicated().any(): raise ValueError(f'Cobertura geométrica incorreta: {filename}')
        d=d.to_crs(4326)
        d.geometry=d.geometry.simplify(tolerance,preserve_topology=True)
        if d.geometry.is_empty.any() or d.geometry.isna().any(): raise ValueError('Geometria vazia')
        d=d[[key,'geometry']].rename(columns={key:'codigo'})
        target=OUT/(filename.replace('.zip','.geojson'))
        target.write_text(d.to_json(drop_id=True),encoding='utf-8')
        manifest.append(dict(arquivo=target.name,fonte=url,sha256=sha,geometrias=len(d),ano=2022))
        print(target.name,len(d),flush=True)
    fetch_map(BASE+'/Brasil/BR/BR_UF_2022.zip','BR_UF_2022.zip','CD_UF',set(pop.territorio.str[:2]),0.025)
    # Source names use UF abbreviations; use 2022 membership from the population snapshot.
    pairs=dict(zip('11 12 13 14 15 16 17 21 22 23 24 25 26 27 28 29 31 32 33 35 41 42 43 50 51 52 53'.split(),'RO AC AM RR PA AP TO MA PI CE RN PB PE AL SE BA MG ES RJ SP PR SC RS MS MT GO DF'.split()))
    for code,uf in pairs.items():
        fetch_map(f'{BASE}/UFs/{uf}/{uf}_Municipios_2022.zip',f'{uf}_Municipios_2022.zip','CD_MUN',set(pop[pop.territorio.str.startswith(code)].territorio),0.012)
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__': build()
