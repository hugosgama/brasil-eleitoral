"""State CKAN discovery and municipal IPP reference comparison; never mix their geographies."""
import csv,hashlib,json,re,time,unicodedata
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
import pandas as pd
ROOT=Path(__file__).resolve().parent
API='https://dadosabertos.rj.gov.br/api/3/action/'
IPP='https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Cartografia/Limites_administrativos/MapServer'
TERMS=('território','municípios','bairros','área de planejamento','região administrativa','segurança pública','população','rendimento','educação','saúde','transporte')
PINNED=('https-www-rj-gov-br-ceperj-perfilmunicipal','isp-divisao-territorial')
def get(url):
    for i in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'BrasilEleitoral/4.2','Accept':'application/json'}),timeout=90) as f:raw=f.read()
            return json.loads(raw),hashlib.sha256(raw).hexdigest()
        except (URLError,TimeoutError) as e:
            if i==2 or isinstance(e,HTTPError) and e.code not in (408,429,500,502,503,504):raise
            time.sleep(2**i)
def ckan(action,params):
    url=API+action+'?'+urlencode(params);body,sha=get(url)
    if not body.get('success'):raise ValueError('CKAN sem sucesso')
    return body['result'],dict(url=url,sha256=sha)
def normalized(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(s)) if not unicodedata.combining(c)).casefold().strip()
def code(x):
    s=str(x).strip()
    if not re.fullmatch(r'\d+(?:\.0+)?',s):raise ValueError('Código territorial inválido: '+s)
    return str(int(s.split('.')[0]))
def write(path,rows,cols):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
def valid_url(s):
    try:
        p=urlsplit(s);return p.scheme in ('http','https') and bool(p.hostname) and not p.username and not p.password
    except ValueError:return False
def catalog(out):
    datasets={};queries=[];sources=[]
    def add(item,term):
        if item.get('private') or item.get('state','active')!='active':return
        ident=item.get('id');name=item.get('name')
        if not ident or not name:raise ValueError('Dataset sem identidade')
        if ident not in datasets:datasets[ident]=(item,set())
        datasets[ident][1].add(term)
    # Search all matching pages, not just the first page.
    for term in TERMS:
        start=0
        while True:
            result,src=ckan('package_search',dict(q=term,rows=100,start=start));sources.append(src)
            batch=result['results'];total=int(result['count'])
            if not batch and start<total:raise ValueError('Paginação incompleta')
            for item in batch:add(item,term)
            start+=len(batch)
            if start>=total:break
        queries.append(dict(termo=term,registros=start))
    for slug in PINNED:
        item,src=ckan('package_show',{'id':slug});sources.append(src);add(item,'referência prioritária')
    rows=[];resources=[];rejected=[]
    for ident,(item,terms) in sorted(datasets.items()):
        title=item.get('title') or item['name'];org=(item.get('organization') or {}).get('title','')
        rows.append(dict(id=ident,titulo=title,orgao=org,temas=' | '.join(sorted(terms)),licenca=item.get('license_id',''),atualizado=item.get('metadata_modified',''),pagina='https://dadosabertos.rj.gov.br/dataset/'+item['name']))
        for r in item.get('resources',[]):
            url=str(r.get('url') or '');rid=r.get('id');name=r.get('name') or ''
            if not rid or not name or not valid_url(url):
                rejected.append(dict(dataset_id=ident,recurso_id=rid or '',motivo='Identidade, título ou URL inválida'));continue
            resources.append(dict(dataset_id=ident,recurso_id=rid,recurso=name,formato=r.get('format',''),url=url,situacao='CATALOGADO_NAO_INGERIDO'))
    if not rows:raise ValueError('Catálogo vazio')
    write(out/'catalogo.csv',rows,['id','titulo','orgao','temas','licenca','atualizado','pagina'])
    write(out/'recursos.csv',resources,['dataset_id','recurso_id','recurso','formato','url','situacao'])
    write(out/'quarentena.csv',rejected,['dataset_id','recurso_id','motivo'])
    return dict(status='CATALOGADO' if not rejected else 'CATALOGADO_COM_QUARENTENA',conjuntos=len(rows),recursos=len(resources),quarentena=len(rejected),consultas=queries,fontes=sources)
def compare_level(level,features,ref):
    fields={'ap':('codap',None,None),'ra':('codra','codap',None),'bairro':('codbairro','area_plane','codra')}
    ident,ap,ra=fields[level]
    observed={}
    for f in features:
        p=f['properties'];k=code(p[ident])
        if k in observed:raise ValueError(f'{level}: código duplicado {k}')
        observed[k]={'ap':code(p[ap]) if ap else None,'ra':code(p[ra]) if ra else None}
    expected={}
    for r in ref.to_dict('records'):
        k=code(r['codigo'])
        if k in expected:raise ValueError(f'{level}: referência duplicada {k}')
        expected[k]={'ap':code(r['ap']) if ap else None,'ra':code(r['ra']) if ra else None}
    checks=[]
    for k in sorted(observed.keys()|expected.keys(),key=int):
        o=observed.get(k);e=expected.get(k)
        checks.append(dict(nivel=level,codigo=k,ap_atual=o['ap'] if o else '',ra_atual=o['ra'] if o else '',ap_censo2022=e['ap'] if e else '',ra_censo2022=e['ra'] if e else '',status='OK_CODIGO_HIERARQUIA' if o==e else 'NOVO_OU_AUSENTE_2022' if e is None else 'AUSENTE_ATUAL' if o is None else 'HIERARQUIA_DIVERGENTE'))
    return checks
def territory(out):
    checks=[];sources=[];counts={}
    for level,idx,fields in [('ap',1,'codap'),('ra',3,'codra,codap,nomera'),('bairro',4,'codbairro,codra,area_plane,nome,cod_rp')]:
        url=f'{IPP}/{idx}/query?'+urlencode(dict(where='1=1',outFields=fields,returnGeometry='false',f='geojson'))
        data,sha=get(url)
        if data.get('type')!='FeatureCollection' or data.get('exceededTransferLimit') or not data.get('features'):raise ValueError(f'{level}: resposta incompleta')
        ref=pd.read_csv(ROOT/'public_data/rio'/f'{level}.csv',dtype=str,keep_default_na=False)
        checks.extend(compare_level(level,data['features'],ref));counts[level]={'atual':len(data['features']),'censo2022':len(ref)}
        sources.append(dict(nivel=level,url=url,sha256=sha))
    write(out/'validacao_ipp.csv',checks,['nivel','codigo','ap_atual','ra_atual','ap_censo2022','ra_censo2022','status'])
    bad=sum(r['status']!='OK_CODIGO_HIERARQUIA' for r in checks)
    return dict(status='OK_CODIGOS_HIERARQUIA' if not bad else 'DIFERENCAS_DE_VERSAO',comparacoes=len(checks),diferencas=bad,contagens=counts,fontes=sources,observacao='Compara códigos e hierarquia; não prova igualdade de geometria nem validade histórica. Fonte municipal IPP distinta do portal estadual.')
def run(out):
    out.mkdir(parents=True,exist_ok=True)
    m=dict(consultado_em=datetime.now(timezone.utc).isoformat(),componentes={})
    for name,fn in [('catalogo_estadual',catalog),('territorio_municipal_ipp',territory)]:
        try:m['componentes'][name]=fn(out)
        except Exception as e:m['componentes'][name]=dict(status='ERRO_TECNICO',motivo=str(e)[:800])
    m['status']='OK_CONTROLES' if m['componentes']['catalogo_estadual']['status']=='CATALOGADO' and m['componentes']['territorio_municipal_ipp']['status']=='OK_CODIGOS_HIERARQUIA' else 'PARCIAL'
    (out/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(m,ensure_ascii=False),flush=True)
    return m
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'public_data/rj_open_data');a=p.parse_args()
    if run(a.out)['status']!='OK_CONTROLES':raise SystemExit(1)
