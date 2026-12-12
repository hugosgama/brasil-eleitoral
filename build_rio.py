"""IPP Censo 2022 administrative areas, preserving official values and source lineage."""
import csv,json,hashlib
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen,Request
from collections import Counter
import geopandas as gpd
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'rio'
BASE='https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Censo/Limites_administrativos_Censo_2022/MapServer'
def fetch(url):
    with urlopen(Request(url,headers={'User-Agent':'BrasilEleitoral/4.0'}),timeout=90) as f: return f.read()
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    manifests=[]; records={}
    for level,idx,key,fields in [('ap',0,'area_plane',['area_plane']),('ra',1,'codra',['codra','regiao_adm','area_plane']),('bairro',2,'codbairro',['codbairro','nome','codra','regiao_adm','area_plane'])]:
        url=BASE+'/'+str(idx)+'/query?'+urlencode({'where':'1=1','outFields':','.join(fields+['Total_de_pessoas_2022','Total_de_domicilios_2022']),'outSR':'4326','returnGeometry':'true','f':'geojson'})
        raw=fetch(url);data=json.loads(raw)
        if data.get('type')!='FeatureCollection' or data.get('exceededTransferLimit'): raise ValueError(f'Resposta incompleta: {level}')
        g=gpd.GeoDataFrame.from_features(data['features'],crs=4326)
        if g.empty or g[key].isna().any() or g[key].duplicated().any() or g.geometry.is_empty.any(): raise ValueError(f'Chaves/geometrias inválidas: {level}')
        g['codigo']=g[key].astype(str)
        g['ap']=g.area_plane.astype(str)
        g['ra']=g.codra.astype(str) if 'codra' in g else ''
        g['nome']=g['nome'] if level=='bairro' else g.regiao_adm if level=='ra' else 'AP '+g.ap
        g['valor']=g.Total_de_pessoas_2022
        g['domicilios']=g.Total_de_domicilios_2022
        if g[['valor','domicilios']].isna().any().any() or (g[['valor','domicilios']]<0).any().any(): raise ValueError(f'Medidas inválidas: {level}')
        records[level]=g[['codigo','nome','ap','ra','valor','domicilios']].copy()
        g.geometry=g.geometry.simplify(.00015,preserve_topology=True)
        (OUT/f'{level}.geojson').write_text(g[['codigo','geometry']].to_json(drop_id=True),encoding='utf-8')
        records[level].to_csv(OUT/f'{level}.csv',index=False)
        manifests.append(dict(nivel=level,fonte=url,sha256=hashlib.sha256(raw).hexdigest(),territorios=len(g),populacao=int(g.valor.sum())))
    a,r,b=(records[k] for k in ('ap','ra','bairro'))
    checks=[]
    for parent,child,key in [(a,r,'ap'),(r,b,'ra')]:
        for m in ('valor','domicilios'):
            obs=child.groupby(key)[m].sum().to_dict()
            ref=parent.set_index('codigo')[m].to_dict()
            for k in sorted(obs.keys()|ref.keys()):
                checks.append(dict(nivel=key,codigo=k,medida=m,observado=obs.get(k),referencia=ref.get(k),status='OK' if obs.get(k)==ref.get(k) else 'DIVERGENTE'))
    with (ROOT/'public_data/populacao.csv').open(encoding='utf-8') as f:
        cap=next(int(float(r['valor'])) for r in csv.DictReader(f) if r['territorio']=='3304557')
    for level,d in records.items():
        checks.append(dict(nivel='municipio',codigo=level,medida='populacao',observado=int(d.valor.sum()),referencia=cap,status='OK' if d.valor.sum()==cap else 'DIVERGENTE'))
    with (OUT/'quality.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(checks[0]));w.writeheader();w.writerows(checks)
    manifest=dict(ano=2022,fontes=manifests,verificacoes=len(checks),divergencias=sum(c['status']!='OK' for c in checks),status='OK' if all(c['status']=='OK' for c in checks) else 'DIVERGENTE')
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print(manifest,flush=True)
if __name__=='__main__':run()
