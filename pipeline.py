"""Pipeline Medalhão: Bronze imutável, Silver transacional, Gold independente."""
from pathlib import Path
import argparse, csv, hashlib, io, json, shutil, sqlite3, zipfile, math, tempfile
from datetime import datetime, timezone
from urllib.request import urlopen, Request
from urllib.error import HTTPError, URLError
import time

ROOT=Path(__file__).resolve().parent
YEARS=(2018,2020,2022,2024,2026)
UF=set('AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO ZZ'.split())
URL='https://cdn.tse.jus.br/estatistica/sead/odsele'
PATTERNS={'perfil':'perfil_eleitorado/perfil_eleitorado_{year}.zip','votos':'votacao_candidato_munzona/votacao_candidato_munzona_{year}.zip'}
REFS=('FGV','BD','IBGE','IPP','ISP')
TABLES=('gold_nacional','gold_perfil','gold_votos','gold_referencia','gold_cobertura')
def now(): return datetime.now(timezone.utc).isoformat()
def sha256(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def save_bronze(root,path,dataset,year,origem):
    sha=sha256(path)
    target=root/'data'/'bronze'/dataset/str(year)/sha/path.name
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists(): shutil.copy2(path,target)
    if sha256(target)!=sha: raise ValueError('Bronze corrompido')
    meta=target.parent/'manifest.json'
    if not meta.exists(): meta.write_text(json.dumps(dict(dataset=dataset,ano=year,origem=origem,sha256=sha,bytes=target.stat().st_size,coletado_em=now()),ensure_ascii=False),encoding='utf-8')
    return target,sha
def fetch(root,url,name):
    target=root/'data'/'downloads'/name
    target.parent.mkdir(parents=True,exist_ok=True)
    for attempt in range(3):
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as f:
            tmp=Path(f.name)
        try:
            with urlopen(Request(url,headers={'User-Agent':'BrasilEleitoral/2.0'}),timeout=120) as src,tmp.open('wb') as dst: shutil.copyfileobj(src,dst)
            if target.suffix=='.zip' and not zipfile.is_zipfile(tmp): raise ValueError('Resposta não é ZIP')
            tmp.replace(target)
            return target
        except (HTTPError,URLError,TimeoutError,ConnectionError) as exc:
            if isinstance(exc,HTTPError) and exc.code not in (403,408,429,500,502,503,504):raise
            if attempt==2:raise
            delay=2**(attempt+1)
            print(f'Falha temporária ao obter {name}: {exc}; tentativa {attempt+2}/3',flush=True)
            time.sleep(delay)
        finally: tmp.unlink(missing_ok=True)
    raise RuntimeError('Download não concluído')
def download(root,dataset,year):
    url=URL+'/'+PATTERNS[dataset].format(year=year)
    return fetch(root,url,Path(url).name),url
def read_rows(path,dataset):
    tse=dataset in PATTERNS
    def parse(stream,name):
        with io.TextIOWrapper(stream,encoding='latin-1' if tse else 'utf-8-sig',newline='') as t:
            reader=csv.DictReader(t,delimiter=';' if tse else ',')
            if not reader.fieldnames: raise ValueError('Cabeçalho ausente')
            reader.fieldnames=[n.strip().replace('ï»¿','') for n in reader.fieldnames]
            if len(set(reader.fieldnames))!=len(reader.fieldnames): raise ValueError('Cabeçalho duplicado')
            for i,r in enumerate(reader,2):
                if None in r or any(v is None for v in r.values()): raise ValueError(f'Linha inválida {name}:{i}')
                yield name,i,r
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names=[n for n in z.namelist() if n.lower().endswith('.csv') and not Path(n).name.lower().startswith('leiame')]
            suffix=lambda n: Path(n).stem.split('_')[-1].upper()
            regional=[n for n in names if suffix(n) in UF]
            national=[n for n in names if suffix(n) in ('BR','BRASIL')]
            domestic=UF-{'ZZ'}
            if len({suffix(n) for n in regional})!=len(regional): raise ValueError('Mais de um arquivo por UF')
            # BR and BRASIL are national candidates, never add to state files.
            if regional and (not national or domestic.issubset({suffix(n) for n in regional})):
                chosen=regional
            elif len(national)==1: chosen=national
            elif not regional and not national and len(names)==1: chosen=names
            else: raise ValueError(f'ZIP vazio ou ambíguo: {names}')
            print(f'ZIP {path.name}: selected {chosen}; ignored {sorted(set(names)-set(chosen))}',flush=True)
            for n in sorted(chosen):
                with z.open(n) as f:
                    for name,i,r in parse(f,n):
                        if n in regional and r.get('SG_UF') and r['SG_UF'].strip().upper()!=suffix(n):
                            raise ValueError(f'UF divergente no arquivo {name}:{i}')
                        yield name,i,r
    else:
        with path.open('rb') as f: yield from parse(f,path.name)
def req(r,k):
    v=r.get(k,'').strip()
    if not v: raise ValueError(f'Campo obrigatório: {k}; colunas disponíveis: {sorted(r)}')
    return v
def label(r,k):
    v=r.get(k,'').strip()
    return 'NÃO INFORMADO' if v in ('','#NULO#','#NE#','-1','-3') else v.upper()
def integer(r,k):
    v=int(req(r,k))
    if v<0: raise ValueError(f'Valor negativo: {k}')
    return v
def connect(root):
    p=root/'data'/'silver'/'eleitoral.sqlite';p.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(p);c.executescript((ROOT/'sql'/'silver.sql').read_text());return c
def ingest(c,root,path,dataset,year,origem,*,deduplicate_exact=False):
    if deduplicate_exact and dataset!='perfil': raise ValueError('Deduplicação explícita permitida apenas para perfil')
    raw,sha=save_bronze(root,path,dataset,year,origem)
    previous=c.execute('SELECT sha FROM ingestao WHERE dataset=? AND ano=?',(dataset,year)).fetchone()
    if previous and previous[0]==sha: return
    table={'nacional':'silver_nacional','perfil':'silver_perfil','votos':'silver_votos'}.get(dataset,'silver_referencia')
    count=0
    source_total=0
    inserted=0
    with c:
        if dataset=='nacional': c.execute('DELETE FROM silver_nacional')
        elif dataset in REFS: c.execute('DELETE FROM silver_referencia WHERE fonte=? AND ano=?',(dataset,year))
        else: c.execute(f'DELETE FROM {table} WHERE ano=?',(year,))
        batch=[]
        def flush(rows):
            nonlocal inserted
            before=c.total_changes
            statement=f'INSERT INTO {table} VALUES ('+','.join('?' for _ in rows[0])+')'
            if deduplicate_exact: statement+=' ON CONFLICT(ano,row_hash) DO NOTHING'
            try:
                c.executemany(statement,rows)
                inserted+=c.total_changes-before
            except sqlite3.IntegrityError as err:
                if dataset in ('perfil','votos'):
                    print(f'Falha de integridade em {dataset}/{year}; lote {rows[0][-3]}:{rows[0][-2]} a {rows[-1][-3]}:{rows[-1][-2]}: {err}',flush=True)
                raise
        for name,line,r in read_rows(raw,dataset):
            if dataset=='nacional': values=(integer(r,'ano'),req(r,'tipo'),integer(r,'eleitores'),req(r,'fonte_url'),sha)
            elif dataset in REFS:
                if integer(r,'ano')!=year: raise ValueError('Ano divergente')
                v=float(req(r,'valor'))
                if not math.isfinite(v) or v<0: raise ValueError('Medida inválida')
                values=(dataset,year,req(r,'territorio'),req(r,'indicador'),v,req(r,'referencia'),sha)
            else:
                year_col=next((k for k in ('ANO_ELEICAO','AA_ELEICAO','ANO') if k in r),None)
                if year_col is None: raise ValueError(f'Coluna de ano ausente: {sorted(r)}')
                if integer(r,year_col)!=year: raise ValueError('Ano divergente')
                uf=req(r,'SG_UF').upper()
                if uf not in UF: raise ValueError('UF inválida')
                mun=req(r,'CD_MUNICIPIO');nome=req(r,'NM_MUNICIPIO').upper();zona=integer(r,'NR_ZONA')
                h=hashlib.sha256(json.dumps(r,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                if dataset=='perfil': values=(year,uf,mun,nome,zona,label(r,'DS_GENERO'),label(r,'DS_FAIXA_ETARIA'),label(r,'DS_GRAU_ESCOLARIDADE'),(label(r,'DS_COR_RACA') if 'DS_COR_RACA' in r else label(r,'DS_RACA_COR')),integer(r,'QT_ELEITORES' if 'QT_ELEITORES' in r else 'QT_ELEITORES_PERFIL'),sha,name,line,h)
                else: values=(year,req(r,'CD_ELEICAO'),integer(r,'NR_TURNO'),uf,mun,nome,zona,req(r,'DS_CARGO').upper(),req(r,'SQ_CANDIDATO'),req(r,'NM_URNA_CANDIDATO').upper(),label(r,'SG_PARTIDO'),integer(r,'QT_VOTOS_NOMINAIS'),sha,name,line,h)
            if dataset=='perfil': source_total+=values[9]
            batch.append(values);count+=1
            if len(batch)>=10000:
                flush(batch);batch=[]
        if batch: flush(batch)
        if not inserted: raise ValueError('Partição vazia')
        if dataset=='perfil':
            loaded_total=c.execute('SELECT SUM(eleitores) FROM silver_perfil WHERE ano=?',(year,)).fetchone()[0]
            print(f'Qualidade perfil/{year}: lidas={count}, inseridas={inserted}, duplicadas_exatas={count-inserted}, eleitores_lidos={source_total}, eleitores_inseridos={loaded_total}, medida_descartada={source_total-loaded_total}',flush=True)
            c.execute('CREATE TABLE IF NOT EXISTS qualidade_perfil (ano INTEGER PRIMARY KEY, sha TEXT NOT NULL, lidas INTEGER NOT NULL, inseridas INTEGER NOT NULL, duplicadas INTEGER NOT NULL, medida_lida INTEGER NOT NULL, medida_inserida INTEGER NOT NULL)')
            c.execute('INSERT OR REPLACE INTO qualidade_perfil VALUES (?,?,?,?,?,?,?)',(year,sha,count,inserted,count-inserted,source_total,loaded_total))
        c.execute('INSERT OR REPLACE INTO ingestao VALUES (?,?,?,?,?,?)',(dataset,year,sha,origem,inserted,now()))
    print(f'Silver {dataset}/{year}: {inserted} linhas')
def gold(c,root):
    c.executescript('BEGIN;\n'+(ROOT/'sql'/'gold.sql').read_text()+'\nCOMMIT;')
    for s,g,m in [('silver_perfil','gold_perfil','eleitores'),('silver_votos','gold_votos','votos')]:
        a,b=[c.execute(f'SELECT COALESCE(SUM({m}),0) FROM {t}').fetchone()[0] for t in (s,g)]
        if a!=b: raise ValueError('Reconciliação falhou')
    out=root/'data'/'gold';out.mkdir(parents=True,exist_ok=True)
    tmp=out/'eleitoral.tmp';tmp.unlink(missing_ok=True)
    dest=sqlite3.connect(tmp)
    try:
        for t in TABLES:
            dest.execute(c.execute('SELECT sql FROM sqlite_master WHERE name=?',(t,)).fetchone()[0])
            cur=c.execute(f'SELECT * FROM {t}');n=len(cur.description)
            while rows:=cur.fetchmany(10000): dest.executemany(f'INSERT INTO {t} VALUES ('+','.join('?' for _ in range(n))+')',rows)
        dest.execute('CREATE INDEX ix_p ON gold_perfil(ano,uf,municipio_id)')
        dest.execute('CREATE INDEX ix_v ON gold_votos(ano,eleicao,turno,cargo,uf,municipio_id)')
        dest.commit()
    finally: dest.close()
    tmp.replace(out/'eleitoral.sqlite')
def parquet(root):
    import duckdb
    for layer,tables in [('silver',('silver_nacional','silver_perfil','silver_votos','silver_referencia','ingestao')),('gold',TABLES)]:
        folder=root/'data'/layer
        with sqlite3.connect(folder/'eleitoral.sqlite') as s, duckdb.connect() as d:
            import pandas as pd
            for t in tables:
                cur=s.execute(f'SELECT * FROM {t}')
                cols=[x[0] for x in cur.description]
                # Stream chunks into DuckDB, including empty tables with declared types.
                types={'INTEGER':'BIGINT','REAL':'DOUBLE','TEXT':'VARCHAR','INT':'BIGINT','':'VARCHAR'}
                declared={r[1]:types.get(r[2].upper(),'VARCHAR') for r in s.execute(f'PRAGMA table_info({t})')}
                for col in cols:
                    if col in ('ano','turno','zona','linha','linhas','eleitores','votos'): declared[col]='BIGINT'
                    if col in ('valor','variacao_4_anos_pct'): declared[col]='DOUBLE'
                d.execute('CREATE OR REPLACE TABLE stage ('+','.join('"'+col+'" '+declared[col] for col in cols)+')')
                while rows:=cur.fetchmany(50000):
                    frame=pd.DataFrame.from_records(rows,columns=cols)
                    d.register('batch',frame);d.execute('INSERT INTO stage SELECT * FROM batch');d.unregister('batch')
                tmp=folder/(t+'.tmp.parquet')
                d.execute('COPY stage TO ? (FORMAT PARQUET, COMPRESSION ZSTD)',[str(tmp)])
                tmp.replace(folder/(t+'.parquet'))
def censo(c,root):
    # SIDRA tabela 4714: população residente, municípios, Censo 2022.
    url='https://apisidra.ibge.gov.br/values/t/4714/n6/all/v/93/p/2022'
    raw=fetch(root,url,'ibge_4714_2022.json')
    raw,sha=save_bronze(root,raw,'IBGE_RAW',2022,url)
    records=json.loads(raw.read_text(encoding='utf-8-sig'))
    if not isinstance(records,list) or len(records)<2: raise ValueError('Resposta SIDRA inválida')
    path=root/'data'/'downloads'/'ibge_2022.csv'
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['ano','territorio','indicador','valor','referencia'])
        for r in records[1:]:
            code=r['D1C']
            if len(code)!=7 or not code.isdigit(): raise ValueError('Código IBGE inválido')
            w.writerow([2022,code,'POPULACAO_RESIDENTE',int(r['V']),url+'#sha256='+sha])
    ingest(c,root,path,'IBGE',2022,url)
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=ROOT)
    sub=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('seed','gold','parquet','censo'): sub.add_parser(cmd)
    d=sub.add_parser('download');d.add_argument('--anos',nargs='+',type=int,choices=YEARS,default=list(YEARS));d.add_argument('--datasets',nargs='+',choices=list(PATTERNS),default=list(PATTERNS))
    d.add_argument('--deduplicar-perfil-exato',action='store_true',help='Descartar somente linhas integrais idênticas; registra auditoria')
    i=sub.add_parser('importar');i.add_argument('dataset',choices=['perfil','votos',*REFS]);i.add_argument('ano',type=int);i.add_argument('arquivo',type=Path);i.add_argument('--origem',required=True)
    a=p.parse_args();root=a.root.resolve()
    if a.cmd=='parquet': parquet(root);return
    c=connect(root)
    try:
        if a.cmd=='seed': ingest(c,root,ROOT/'data/seed/eleitorado_nacional.csv','nacional',0,'Publicações TSE')
        elif a.cmd=='download':
            for year in a.anos:
                for dataset in a.datasets:
                    path,url=download(root,dataset,year);ingest(c,root,path,dataset,year,url,deduplicate_exact=a.deduplicar_perfil_exato and dataset=='perfil')
        elif a.cmd=='importar': ingest(c,root,a.arquivo,a.dataset,a.ano,a.origem)
        elif a.cmd=='censo': censo(c,root)
        gold(c,root)
    finally: c.close()
if __name__=='__main__': main()
