"""Inventário histórico do catálogo oficial CKAN do TSE, sem presumir eleições em anos ausentes."""
import csv,json,re
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parent
API='https://dadosabertos.tse.jus.br/api/3/action/package_search'
OUT=ROOT/'public_data'/'historico'
def get(group):
    start=0
    while True:
        url=API+'?'+urlencode({'fq':'groups:'+group,'rows':100,'start':start})
        with urlopen(Request(url,headers={'User-Agent':'BrasilEleitoral/3.0'}),timeout=90) as r: data=json.load(r)
        if not data.get('success'): raise ValueError('Falha CKAN')
        result=data['result']; items=result['results']
        if not items and start<result['count']: raise ValueError('Paginação incompleta')
        yield from items
        start+=len(items)
        if start>=result['count']: break
def write(path,rows,cols):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[];seen=set()
    for group in ('resultados','eleitorado','candidatos','prestacao-de-contas'):
        for d in get(group):
            # Only the main annual datasets, not supplementary-election or log packages.
            title=d.get('title','')
            m=re.fullmatch(r'(Resultados|Eleitorado|Candidatos|Prestação de contas(?: eleitorais)?)\s*[-–]\s*(\d{4})',title,re.I)
            if not m: continue
            year=int(m[2])
            if not 1889<=year<=2026: continue
            for r in d.get('resources',[]):
                k=(group,r.get('id'))
                if k in seen: continue
                seen.add(k)
                rows.append(dict(ano=year,grupo=group,dataset=title,recurso=r.get('name',''),formato=r.get('format',''),url=r.get('url',''),pagina='https://dadosabertos.tse.jus.br/dataset/'+d['name'],id_recurso=r.get('id',''),atualizado=r.get('last_modified') or d.get('metadata_modified',''),licenca=d.get('license_id','')))
    if not rows: raise ValueError('Catálogo vazio')
    years={r['ano'] for r in rows if r['grupo']=='resultados'}
    if not {1933,1945,1994,2024,2026}.issubset(years): raise ValueError(f'Cobertura de resultados insuficiente: {sorted(years)}')
    write(OUT/'recursos_tse.csv',sorted(rows,key=lambda r:(r['ano'],r['grupo'],r['recurso'])),list(rows[0]))
    print(f'{len(rows)} recursos; anos com resultados: {sorted(years)}',flush=True)
    counts=[]
    for year in sorted({r['ano'] for r in rows}):
        counts.append(dict(ano=year,**{g:sum(r['ano']==year and r['grupo']==g for r in rows) for g in ('resultados','eleitorado','candidatos','prestacao-de-contas')},status='CATALOGADO'))
    write(OUT/'cobertura_tse.csv',counts,list(counts[0]))
if __name__=='__main__': run()
