"""Join public polling-place coordinates to IPP 2022 limits, never infer voter residence."""
import argparse,csv,hashlib,json,zipfile
from pathlib import Path
import pandas as pd, geopandas as gpd
import pipeline as p
from reconcile import members,suffix,read,required,number
ROOT=Path(__file__).resolve().parent
K=['uf','codigo_tse','zona','local']
SK=K+['secao']
def integer_code(x):return str(int(str(x).strip()))
def coordinate(x):
    try:return float(str(x).strip().replace(',','.'))
    except (ValueError,TypeError):return None
def spatial_join(points,areas):
    if points.empty:return points.assign(bairro=pd.Series(dtype=str),ap=pd.Series(dtype=str),ra=pd.Series(dtype=str),status=pd.Series(dtype=str))
    valid=points.latitude.between(-90,90)&points.longitude.between(-180,180)&points.latitude.ne(0)&points.longitude.ne(0)
    q=points.loc[valid].copy()
    g=gpd.GeoDataFrame(q,geometry=gpd.points_from_xy(q.longitude,q.latitude),crs=4326)
    joined=gpd.sjoin(g,areas[['bairro','ap','ra','geometry']].to_crs(4326),how='left',predicate='within')
    ambiguous=set(joined.loc[joined.index.duplicated(keep=False),'id'])
    q=joined.loc[~joined.id.isin(ambiguous),['id','bairro','ap','ra']].copy()
    result=points.merge(q,on='id',how='left',validate='one_to_one')
    result['status']='SEM_CORRESPONDENCIA_IPP'
    result.loc[result.bairro.notna(),'status']='OK_LOCAL_IPP'
    result.loc[result.id.isin(ambiguous),'status']='POLIGONO_AMBIGUO'
    result.loc[~valid.to_numpy(),'status']='COORDENADA_AUSENTE_OU_INVALIDA'
    return result
def run(year,out):
    out.mkdir(parents=True,exist_ok=True)
    report=dict(ano=year,ano_limites=2022,status='PENDENTE',observacao='Local público de votação, não residência. Limites IPP 2022 são referência espacial, não malha histórica do pleito.')
    try:
        mf=ROOT/'public_data/sections'/f'manifest_{year}.json'
        if not mf.exists() or json.loads(mf.read_text()).get('status') not in ('OK','OK_MUNICIPAL'):raise ValueError('Cadastro de locais sem igualdade municipal aprovada')
        w=pd.read_csv(ROOT/'public_data/crosswalk.csv',dtype=str)
        codes=w.loc[(w.uf=='RJ')&(w.codigo_ibge=='3304557'),'codigo_tse'].map(integer_code).unique()
        if len(codes)!=1:raise ValueError('Ponte TSE–IBGE da capital ambígua')
        mun=codes[0]
        known=pd.read_csv(ROOT/'public_data/sections'/f'secoes_{year}_RJ.csv',dtype=str)
        for k in ('codigo_tse','zona','local','secao'):known[k]=known[k].map(integer_code)
        known=known[known.codigo_tse==mun].copy()
        if known.empty or known.duplicated(SK).any():raise ValueError('Identidade cadastral inválida')
        url=p.URL+f'/eleitorado_locais_votacao/eleitorado_local_votacao_{year}.zip'
        raw=p.fetch(ROOT,url,f'eleitorado_local_votacao_{year}.zip')
        raw,sha=p.save_bronze(ROOT,raw,'locais_secoes',year,url)
        report.update(fonte=url,sha256=sha,codigo_tse=mun,secoes_referencia=len(known))
        records={};seen=set();cols=set()
        with zipfile.ZipFile(raw) as z:
            names=members(z);national=[n for n in names if suffix(n) in ('BRASIL','BR')];regional=[n for n in names if suffix(n)=='RJ']
            chosen=national if len(national)==1 else regional if len(regional)==1 else names if len(names)==1 else []
            if not chosen:raise ValueError('Arquivos de locais ambíguos')
            for n in chosen:
                for r in read(z,n):
                    cols.update(r.keys())
                    if r.get('SG_UF')!='RJ' or integer_code(required(r,'CD_MUNICIPIO'))!=mun or number(r,'NR_TURNO')!=1:continue
                    key=('RJ',mun,integer_code(required(r,'NR_ZONA')),integer_code(required(r,'NR_LOCAL_VOTACAO')))
                    sec=key+(integer_code(required(r,'NR_SECAO')),)
                    seen.add(sec)
                    lat=next((coordinate(r[k]) for k in ('NR_LATITUDE','LATITUDE') if k in r),None)
                    lon=next((coordinate(r[k]) for k in ('NR_LONGITUDE','LONGITUDE') if k in r),None)
                    if lat is not None and lon is not None:records.setdefault(key,set()).add((lat,lon))
                    else:records.setdefault(key,set())
        report['colunas_origem']=sorted(cols)
        expected=set(map(tuple,known[SK].itertuples(index=False,name=None)))
        report.update(secoes_ausentes=len(expected-seen),secoes_extras=len(seen-expected))
        if expected!=seen:raise ValueError('Identidade seção/local diferente do snapshot cadastral; não cruzar versões')
        rows=[]
        for key in sorted(set(map(tuple,known[K].itertuples(index=False,name=None)))):
            vals=records.get(key,set());lat,lon=next(iter(vals)) if len(vals)==1 else (None,None)
            rows.append(dict(zip(K,key))|{'id':'/'.join(key),'latitude':lat,'longitude':lon,'coord_conflitante':len(vals)>1})
        points=pd.DataFrame(rows);points['latitude']=pd.to_numeric(points.latitude,errors='coerce');points['longitude']=pd.to_numeric(points.longitude,errors='coerce')
        area=gpd.read_file(ROOT/'public_data/rio/bairro.geojson')
        attrs=pd.read_csv(ROOT/'public_data/rio/bairro.csv',dtype=str).rename(columns={'codigo':'bairro'})
        area=area.rename(columns={'codigo':'bairro'});area['bairro']=area.bairro.astype(str)
        area=area.merge(attrs[['bairro','ap','ra']],on='bairro',validate='one_to_one')
        result=spatial_join(points,area)
        result.loc[result.coord_conflitante,'status']='COORDENADA_CONFLITANTE'
        result.insert(0,'ano',year);result.to_csv(out/'locais_ipp.csv',index=False)
        bridge=known[SK].merge(result[K+['bairro','ap','ra','status']],on=K,how='left',validate='many_to_one')
        if len(bridge)!=len(known):raise ValueError('Join não conserva seções')
        bridge.insert(0,'ano',year);bridge.to_csv(out/'secoes_ipp.csv',index=False)
        counts=result.status.value_counts().to_dict()
        approved=int(result.status.eq('OK_LOCAL_IPP').sum())
        report.update(locais=len(result),locais_ok=approved,status_locais=counts,secoes_ok=int(bridge.status.eq('OK_LOCAL_IPP').sum()),status='OK_PONTE_LOCAL' if approved==len(result) else 'PARCIAL' if approved else 'COORDENADAS_INDISPONIVEIS')
    except Exception as e:report.update(status='PENDENTE',motivo=str(e))
    (out/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(json.dumps(report,ensure_ascii=False),flush=True);return report
if __name__=='__main__':
    p1=argparse.ArgumentParser();p1.add_argument('--ano',type=int,required=True,choices=[2020,2024]);p1.add_argument('--out',type=Path,required=True)
    x=p1.parse_args();m=run(x.ano,x.out)
    if m['status']!='OK_PONTE_LOCAL':raise SystemExit(1)
