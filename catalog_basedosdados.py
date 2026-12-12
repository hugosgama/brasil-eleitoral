"""Inventory BD's public metadata and download ONLY openly downloadable small tables.
No authentication or paid-tier bypass. Record restrictions, not empty data.
"""
import base64,csv,gzip,hashlib,io,json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import pandas as pd
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'basedosdados'
API='https://backend.basedosdados.org/api/v1/graphql'
DATASETS=['eef764df-bde8-4905-b115-6fc23b6ba9d6','33b49786-fb5f-496f-bb7c-9811c985af8e']
WANTED={'resultados_candidato','resultados_candidato_municipio','resultados_candidato_municipio_zona','resultados_candidato_secao','resultados_partido_municipio','resultados_partido_municipio_zona','resultados_partido_secao','detalhes_votacao_municipio','detalhes_votacao_municipio_zona','detalhes_votacao_secao','perfil_eleitorado_municipio_zona','perfil_eleitorado_secao','local_secao','candidatos','partidos','dicionario','municipio','uf','regiao'}
# Metadata fields exposed by the provider website's own public getDataset/getTable.
QUERY="""query GetDataset($id: ID!) { allDataset(id:$id) {edges{node{_id name tables{edges{node{_id name isClosed uncompressedFileSize numberRows temporalCoverage cloudTables{edges{node{gcpProjectId gcpDatasetId gcpTableId}}}}}}}}}}"""
def request(url,data=None):
    try:
        with urlopen(Request(url,data=data,headers={'User-Agent':'BrasilEleitoral/4.0','Content-Type':'application/json','Accept':'application/json, */*'}),timeout=90) as f:return f.read()
    except HTTPError as e:
        raise ValueError(f'HTTP {e.code}: {e.read(1200).decode(errors="replace")}') from e
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    inventory=[]
    for id in DATASETS:
        raw=request(API,json.dumps({'query':QUERY,'variables':{'id':id}}).encode())
        d=json.loads(raw)
        if d.get('errors'):raise ValueError(d['errors'])
        node=d['data']['allDataset']['edges'][0]['node']
        for e in node['tables']['edges']:
            t=e['node']; clouds=t['cloudTables']['edges']
            for c in clouds:
                g=c['node'];name=g['gcpTableId']
                if name not in WANTED:continue
                size=t.get('uncompressedFileSize');n=t.get('numberRows')
                row=dict(dataset=node['name'],tabela=g['gcpDatasetId']+'.'+name,id=t['_id'],periodo=t.get('temporalCoverage'),bytes=size,linhas=n,status='BIGQUERY_NECESSARIO',sha256='',registros='',motivo='')
                if t.get('isClosed') is False and size and int(size)<100*1024**2 and n and int(n)<=200000 and name in {'municipio','uf','regiao','partidos','dicionario','resultados_candidato'}:
                    # Use the same public download endpoint and parameters as the website,
                    # only after the metadata confirms this table meets the public limits.
                    enc=lambda s:base64.b64encode(s.encode()).decode()
                    url='https://basedosdados.org/api/tables/downloadTable?'+urlencode({'p':enc(g['gcpDatasetId']),'q':enc(name),'d':enc('true'),'s':enc('free')})
                    try:
                        blob=request(url)
                        df=pd.read_csv(io.BytesIO(gzip.decompress(blob)),dtype=str)
                        if df.empty:raise ValueError('Tabela vazia')
                        row.update(status='DOWNLOAD_VALIDADO',sha256=hashlib.sha256(blob).hexdigest(),registros=len(df))
                        # Only retain non-personal reference data; candidate-level national rows
                        # are not copied to the public repo.
                        if name=='municipio':
                            cols=['sigla_uf','id_municipio','id_municipio_tse','nome']
                            ref=df[cols].dropna(subset=['id_municipio_tse']).copy()
                            ref['codigo_tse']=ref.id_municipio_tse.map(lambda x:str(int(x)))
                            ref=ref.rename(columns={'sigla_uf':'uf','id_municipio':'codigo_ibge'})
                            tse=pd.read_csv(ROOT/'public_data/crosswalk.csv',dtype=str)
                            tse['codigo_tse']=tse.codigo_tse.map(lambda x:str(int(x)))
                            if ref.duplicated(['uf','codigo_tse']).any():raise ValueError('Diretório possui chave ambígua')
                            q=tse.merge(ref[['uf','codigo_tse','codigo_ibge','nome']],on=['uf','codigo_tse'],how='outer',suffixes=('_tse','_bd'),indicator=True,validate='one_to_one')
                            q['status']='SEM_PAR'
                            q.loc[q._merge=='both','status']='DIVERGENTE'
                            q.loc[(q._merge=='both')&(q.codigo_ibge_tse==q.codigo_ibge_bd),'status']='IGUAL'
                            q.to_csv(OUT/'diretorio_comparacao.csv',index=False)
                            print('Diretório:',q.status.value_counts().to_dict(),flush=True)
                    except Exception as exc:row.update(status='ERRO_DOWNLOAD',motivo=str(exc)[:300])
                elif t.get('isClosed') is not False:row['motivo']='Acesso aberto não confirmado'
                else:row['motivo']='Consulta agregada autenticada ou confirmação do limite necessária'
                inventory.append(row)
                print(row['tabela'],row['status'],row['bytes'],flush=True)
    if not inventory:raise ValueError('Catálogo vazio')
    pd.DataFrame(inventory).to_csv(OUT/'catalogo.csv',index=False)
if __name__=='__main__':run()
