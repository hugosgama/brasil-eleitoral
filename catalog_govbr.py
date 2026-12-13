"""Discover official open-data metadata; no automatic ingestion or double counting."""
import argparse,csv,hashlib,json,os,re,tempfile
from pathlib import Path
from urllib.parse import urlencode,quote
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parent
BASE='https://dados.gov.br'
API=BASE+'/dados/api/publico/conjuntos-dados'
TERMS=('eleitorado','resultados eleitorais','candidatos','censo demográfico','população','rendimento','segurança pública','orçamento público')
COLS=['id','tema_busca','titulo','orgao','pagina','situacao']
def atomic(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(content)
    try:tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)
def get(url,token=''):
    headers={'Accept':'application/json','User-Agent':'BrasilEleitoral/2.0'}
    if token:headers['chave-api-dados-abertos']=token.strip()
    with urlopen(Request(url,headers=headers),timeout=45) as r:
        return json.load(r)
def page_rows(body):
    if not isinstance(body,list) or any(not isinstance(row,dict) for row in body):
        raise ValueError('API de listagem retornou esquema inesperado')
    return body
def normalize(row,term):
    ident=str(row.get('id') or '').strip()
    title=str(row.get('titulo') or row.get('nomeConjuntoDados') or row.get('nome') or '').strip()
    if not ident or not title:raise ValueError('Dataset sem identificador ou título')
    slug=str(row.get('nome') or '').strip()
    page=BASE+'/dados/conjuntos-dados/'+quote(slug,safe='') if slug and re.fullmatch(r'[a-z0-9_-]+',slug) else API+'/'+quote(ident,safe='')
    org=row.get('organizacao') or row.get('nomeOrganizacao') or ''
    if isinstance(org,dict):org=org.get('titulo') or org.get('nome') or ''
    return dict(id=ident,tema_busca=term,titulo=title,orgao=str(org),pagina=page,situacao='CATALOGADO_API')
def run(out,max_pages=10):
    token=os.environ.get('DADOS_GOV_BR_TOKEN','')
    now=datetime.now(timezone.utc).isoformat()
    report=dict(fonte=API,consultado_em=now,escopo='Metadados públicos, sem ingestão dos recursos',consultas=[],status='ERRO_TECNICO')
    all_rows={}
    try:
        for term in TERMS:
            ids=set();complete=False
            for page in range(1,max_pages+1):
                query=urlencode(dict(nomeConjuntoDados=term,dadosAbertos='true',isPrivado='false',pagina=page))
                rows=page_rows(get(API+'?'+query,token))
                # Preserve exact API response in immutable Bronze.
                raw=json.dumps(rows,ensure_ascii=False,sort_keys=True).encode('utf-8')
                sha=hashlib.sha256(raw).hexdigest()
                bronze=ROOT/'data/bronze/govbr'/sha/'response.json'
                if not bronze.exists():atomic(bronze,raw)
                if not rows:complete=True;break
                norm=[normalize(r,term) for r in rows]
                current={r['id'] for r in norm}
                if current<=ids:raise ValueError('Paginação repetida; catálogo não certificado')
                ids.update(current)
                for row in norm:all_rows.setdefault(row['id'],row)
            report['consultas'].append(dict(termo=term,registros=len(ids),paginacao_completa=complete))
        if not all_rows:raise ValueError('Nenhum dataset retornado')
        import io
        buf=io.StringIO(newline='')
        w=csv.DictWriter(buf,fieldnames=COLS);w.writeheader();w.writerows(sorted(all_rows.values(),key=lambda r:(r['tema_busca'],r['titulo'],r['id'])))
        raw=buf.getvalue().encode('utf-8')
        atomic(out/'catalogo_api.csv',raw)
        report.update(status='CATALOGO_API_ATUALIZADO' if all(q['paginacao_completa'] for q in report['consultas']) else 'CATALOGO_API_PARCIAL',registros=len(all_rows),sha256=hashlib.sha256(raw).hexdigest())
    except (HTTPError,URLError,TimeoutError) as e:
        report.update(status='AUTENTICACAO_OU_ACESSO_RESTRITO' if isinstance(e,HTTPError) and e.code in (401,403) else 'FONTE_INDISPONIVEL',motivo=str(e),credencial_configurada=bool(token))
    except Exception as e:report.update(motivo=str(e))
    atomic(out/'manifest.json',json.dumps(report,ensure_ascii=False,indent=2).encode('utf-8'))
    print(json.dumps(report,ensure_ascii=False),flush=True)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'public_data/govbr');p.add_argument('--max-pages',type=int,default=10)
    x=p.parse_args();run(x.out,x.max_pages)
