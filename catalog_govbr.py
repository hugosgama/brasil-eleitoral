"""Discover official open-data metadata; no automatic ingestion or double counting."""
import argparse,csv,hashlib,json,os,re,tempfile,time
from pathlib import Path
from urllib.parse import urlencode,quote,urlsplit
from urllib.request import Request,urlopen
from urllib.error import HTTPError,URLError
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parent
BASE='https://dados.gov.br'
API=BASE+'/dados/api/publico/conjuntos-dados'
TERMS=('eleitorado','resultados eleitorais','resultados -','votação','candidatos','censo demográfico','população','rendimento','segurança pública','orçamento público')
ELECTORAL_TERMS={'eleitorado','resultados eleitorais','resultados -','votação','candidatos'}
COLS=['id','tema_busca','titulo','orgao','pagina','situacao','temas_busca']
RESOURCE_COLS=['dataset_id','dataset','recurso','formato','url','situacao']
def atomic(path,content):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name);f.write(content)
    try:tmp.replace(path)
    finally:tmp.unlink(missing_ok=True)
def get(url,token=''):
    headers={'Accept':'application/json','User-Agent':'BrasilEleitoral/2.0'}
    if token:headers['chave-api-dados-abertos']=token.strip()
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers=headers),timeout=45) as r:
                return json.load(r)
        except (HTTPError,URLError,TimeoutError) as e:
            if attempt==2 or (isinstance(e,HTTPError) and e.code not in (408,429,500,502,503,504)):raise
            time.sleep(2**attempt)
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
def write_csv(out,cols,rows):
    import io
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=cols);w.writeheader();w.writerows(rows)
    raw=buf.getvalue().encode('utf-8')
    atomic(out,raw)
    return hashlib.sha256(raw).hexdigest()
def resource_rows(dataset,body,quarantine=None):
    if not isinstance(body,dict):raise ValueError('Detalhe não é objeto')
    raw=body.get('recursos')
    if not isinstance(raw,list):raise ValueError('Detalhe sem lista recursos')
    result=[]
    for idx,row in enumerate(raw):
        try:
            if not isinstance(row,dict):raise ValueError('Recurso inválido')
            url=str(row.get('link') or row.get('url') or '').strip()
            title=str(row.get('titulo') or row.get('nome') or '').strip()
            parsed=urlsplit(url)
            if not title or parsed.scheme not in ('http','https') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('Recurso sem título ou URL HTTP(S) pública válida')
            result.append(dict(dataset_id=dataset['id'],dataset=dataset['titulo'],recurso=title,formato=str(row.get('formato') or ''),url=url,situacao='RECURSO_CATALOGADO_NAO_BAIXADO'))
        except ValueError as e:
            if quarantine is None:raise
            # Do not publish or activate malformed URLs; keep row identity and reason.
            quarantine.append(dict(dataset_id=dataset['id'],dataset=dataset['titulo'],posicao=idx,recurso_id=str(row.get('id','')) if isinstance(row,dict) else '',motivo=str(e)))
    return result
def run(out,max_pages=100,max_details=1000):
    token=os.environ.get('DADOS_GOV_BR_TOKEN','')
    now=datetime.now(timezone.utc).isoformat()
    report=dict(fonte=API,consultado_em=now,escopo='Metadados públicos, sem ingestão dos recursos',consultas=[],status='ERRO_TECNICO')
    all_rows={};matches={}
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
                for row in norm:
                    ident=row['id'];all_rows.setdefault(ident,row);matches.setdefault(ident,set()).add(term)
            report['consultas'].append(dict(termo=term,registros=len(ids),paginacao_completa=complete))
        if not all_rows:raise ValueError('Nenhum dataset retornado')
        for ident,row in all_rows.items():row['temas_busca']=' | '.join(sorted(matches[ident]))
        sha=write_csv(out/'catalogo_api.csv',COLS,sorted(all_rows.values(),key=lambda r:(r['tema_busca'],r['titulo'],r['id'])))
        report.update(status='CATALOGO_API_ATUALIZADO' if all(q['paginacao_completa'] for q in report['consultas']) else 'CATALOGO_API_PARCIAL',registros=len(all_rows),sha256=sha)
        # Retrieve resource metadata only for explicitly electoral matches, with a bounded budget.
        selected=sorted((r for ident,r in all_rows.items() if matches[ident]&ELECTORAL_TERMS),key=lambda r:(r['titulo'],r['id']))
        resources=[];errors=[];seen=set();quarantine=[]
        for dataset in selected[:max_details]:
            try:
                body=get(API+'/'+quote(dataset['id'],safe=''),token)
                raw=json.dumps(body,ensure_ascii=False,sort_keys=True).encode('utf-8')
                h=hashlib.sha256(raw).hexdigest()
                bronze=ROOT/'data/bronze/govbr'/h/'response.json'
                if not bronze.exists():atomic(bronze,raw)
                for r in resource_rows(dataset,body,quarantine):
                    k=(r['dataset_id'],r['url'],r['recurso'])
                    if k not in seen:resources.append(r);seen.add(k)
            except Exception as e:
                errors.append({'id':dataset['id'],'motivo':str(e)})
        qsha=write_csv(out/'recursos_quarentena.csv',['dataset_id','dataset','posicao','recurso_id','motivo'],quarantine)
        report.update(recursos_quarentena=len(quarantine),quarentena_sha256=qsha)
        report.update(detalhes_elegiveis=len(selected),detalhes_consultados=min(max_details,len(selected)),detalhes_com_erro=len(errors),erros_detalhes=errors,recursos_catalogados=len(resources),recursos_sha256=write_csv(out/'recursos_api.csv',RESOURCE_COLS,resources))
    except (HTTPError,URLError,TimeoutError) as e:
        report.update(status='AUTENTICACAO_OU_ACESSO_RESTRITO' if isinstance(e,HTTPError) and e.code in (401,403) else 'FONTE_INDISPONIVEL',motivo=str(e),credencial_configurada=bool(token))
    except Exception as e:report.update(motivo=str(e))
    atomic(out/'manifest.json',json.dumps(report,ensure_ascii=False,indent=2).encode('utf-8'))
    print(json.dumps(report,ensure_ascii=False),flush=True)
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'public_data/govbr');p.add_argument('--max-pages',type=int,default=100);p.add_argument('--max-details',type=int,default=1000)
    x=p.parse_args();run(x.out,x.max_pages,x.max_details)
