"""Enriquecimento espacial para locais de votação públicos, sem dados pessoais."""
import argparse
from pathlib import Path
import geopandas as gpd
import pandas as pd

def enrich(locais,limites,output):
    d=pd.read_csv(locais,dtype={'local_id':str})
    required={'local_id','latitude','longitude'}
    if not required.issubset(d): raise ValueError('Campos obrigatórios: local_id,latitude,longitude')
    if d.local_id.duplicated().any(): raise ValueError('Local duplicado')
    if not d.latitude.between(-90,90).all() or not d.longitude.between(-180,180).all(): raise ValueError('Coordenadas inválidas')
    areas=gpd.read_file(limites)
    if not {'ap','ra','bairro'}.issubset(areas): raise ValueError('Limites precisam de ap,ra,bairro')
    points=gpd.GeoDataFrame(d,geometry=gpd.points_from_xy(d.longitude,d.latitude),crs='EPSG:4326')
    result=gpd.sjoin(points,areas[['ap','ra','bairro','geometry']].to_crs(points.crs),how='left',predicate='within')
    if result.local_id.duplicated().any(): raise ValueError('Sobreposição ambígua de polígonos')
    output.parent.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(result.drop(columns=['geometry','index_right'])).to_parquet(output,index=False)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('locais',type=Path);p.add_argument('limites',type=Path);p.add_argument('--output',type=Path,default=Path('data/gold/locais_rj.parquet'));a=p.parse_args();enrich(a.locais,a.limites,a.output)
