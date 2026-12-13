"""Auditoria independente seção -> zona -> candidatura, sem promover votos brutos a válidos."""
import argparse,json,zipfile
from pathlib import Path
import duckdb
import pandas as pd
import pipeline as p
from build_results import files

ROOT=Path(__file__).resolve().parent
KEY=['ano','eleicao','turno','cargo','uf','municipio','zona']
COMMON=dict(zip(['ANO_ELEICAO','CD_ELEICAO','NR_TURNO','CD_CARGO','SG_UF','CD_MUNICIPIO','NR_ZONA'],KEY))
def acquire(year,folder,name,sources):
    url=f'{p.URL}/{folder}/{name}.zip'
    sources[name]={'url':url,'status':'DOWNLOAD_PENDENTE'}
    raw=p.fetch(ROOT,url,name+'.zip')
    raw,sha=p.save_bronze(ROOT,raw,folder,year,url)
    sources[name]={'url':url,'sha256':sha}
    return raw
def load(con,path,year,uf,table,mapping,section=False,append=False):
    count=0
    with zipfile.ZipFile(path) as z:
        selected=([n for n in z.namelist() if Path(n).name.lower().startswith('votacao_secao') and n.lower().endswith('.csv')] if section else files(z,year))
        if not selected or (section and len(selected)!=1):raise ValueError(f'ZIP ambíguo: {path}')
        for n in selected:
            with z.open(n) as f:
                for d in pd.read_csv(f,sep=';',encoding='latin-1',dtype=str,keep_default_na=False,chunksize=200000,usecols=lambda c:c.strip().replace('ï»¿','') in mapping):
                    d.columns=d.columns.str.strip().str.replace('ï»¿','',regex=False)
                    missing=set(mapping)-set(d)
                    if missing:raise ValueError(f'{n}: colunas ausentes {missing}')
                    d=d[list(mapping)].rename(columns=mapping)
                    d=d[d.uf.eq(uf)].copy()
                    if d.empty:continue
                    for k in d.columns:
                        if k=='uf':continue
                        if not d[k].str.fullmatch(r'-?\d+').all():raise ValueError(f'{n}: código ou medida inválida {k}')
                        d[k]=d[k].astype('int64')
                    if not d.ano.eq(year).all() or not d.turno.isin([1,2]).all():raise ValueError('Ano ou turno inválido')
                    con.register('batch',d)
                    con.execute(('INSERT INTO '+table if count or append else 'CREATE TABLE '+table+' AS')+' SELECT * FROM batch')
                    con.unregister('batch')
                    count+=len(d)
    return count

def audit(con,year,uf,out):
    k=','.join(KEY)
    # SQ_CANDIDATO is the registry identity; the ballot number is scoped by zone/cargo/election.
    con.execute(f'CREATE TABLE ref AS SELECT {k},numero,candidato_id,CASE WHEN MIN(brutos)>=0 THEN SUM(brutos)::BIGINT END brutos,CASE WHEN COUNT(validos)=COUNT(*) AND MIN(validos)>=0 THEN SUM(validos)::BIGINT END validos FROM vz GROUP BY ALL')
    con.execute(f'CREATE TABLE mapping AS SELECT {k},numero,COUNT(*) n,MIN(candidato_id) candidato_id FROM ref GROUP BY ALL')
    con.execute(f'CREATE TABLE registry_match AS SELECT r.*, (SELECT COUNT(*) FROM registry c WHERE TRY_CAST(c.ano AS BIGINT)=r.ano AND TRY_CAST(c.eleicao AS BIGINT)=r.eleicao AND TRY_CAST(c.cargo_id AS BIGINT)=r.cargo AND TRY_CAST(c.candidato_id AS BIGINT)=r.candidato_id AND TRY_CAST(c.numero AS BIGINT)=r.numero AND (c.uf=r.uf OR (r.cargo=1 AND c.uf IN (\'BR\',\'ZZ\'))) AND (r.cargo NOT IN (11,12,13) OR TRY_CAST(c.unidade_eleitoral AS BIGINT)=r.municipio)) cadastro_pares FROM ref r')
    # Keep every ballot number, including special votes; classify only after establishing candidate mapping.
    con.execute(f'CREATE TABLE sec AS SELECT {k},secao,numero,CASE WHEN MIN(votos)>=0 THEN SUM(votos)::BIGINT END votos,COUNT(*) linhas FROM sv GROUP BY ALL')
    con.execute(f'CREATE TABLE sec_zone AS SELECT {k},numero,CASE WHEN COUNT(votos)=COUNT(*) THEN SUM(votos)::BIGINT END observado FROM sec GROUP BY ALL')
    con.execute(f"""CREATE TABLE checks AS
        SELECT {','.join('COALESCE(s.'+x+',r.'+x+') AS '+x for x in KEY)},COALESCE(s.numero,r.numero) numero,r.candidato_id,s.observado,r.brutos referencia,r.validos,
        CASE WHEN r.candidato_id IS NULL THEN 'SEM_CANDIDATO_NA_ZONA'
             WHEN m.n<>1 THEN 'NUMERO_AMBIGUO'
             WHEN r.brutos IS NULL OR r.candidato_id<=0 THEN 'MEDIDA_OU_ID_INVALIDO'
             WHEN r.cadastro_pares=0 THEN 'SEM_CORRESPONDENCIA_CADASTRAL'
             WHEN r.cadastro_pares>1 THEN 'CADASTRO_AMBIGUO'
             WHEN s.observado IS NULL AND r.brutos=0 THEN 'OK_ZERO'
             WHEN s.observado IS NULL THEN 'SEM_SECAO'
             WHEN s.observado=r.brutos THEN 'OK'
             ELSE 'DIVERGENTE' END status
        FROM sec_zone s FULL JOIN registry_match r USING({k},numero)
        LEFT JOIN mapping m ON {' AND '.join('m.'+x+'=r.'+x for x in KEY+['numero'])}""")
    # Unmatched two-digit legislative numbers are party votes; special numbers are not candidates.
    # Keep them in the audit, never count them as missing nominal votes.
    con.execute("""UPDATE checks SET status='NAO_NOMINAL' WHERE status='SEM_CANDIDATO_NA_ZONA'
        AND (numero IN (95,96,97) OR (cargo IN (6,7,8,13) AND numero BETWEEN 10 AND 99))""")
    con.execute(f'CREATE TABLE detail AS SELECT {k},CASE WHEN MIN(nominais)>=0 THEN SUM(nominais)::BIGINT END nominais FROM dz GROUP BY ALL')
    con.execute(f"""CREATE TABLE zone_check AS WITH v AS (SELECT {k},CASE WHEN COUNT(validos)=COUNT(*) THEN SUM(validos)::BIGINT END observado FROM ref GROUP BY {k})
        SELECT {','.join('COALESCE(v.'+x+',d.'+x+') AS '+x for x in KEY)},CASE WHEN v.ano IS NULL AND d.nominais=0 THEN 0 ELSE v.observado END observado,d.nominais referencia
        FROM v FULL JOIN detail d USING({k})""")
    def write(query,name):
        con.execute('COPY ('+query+') TO ? (FORMAT CSV,HEADER)',[str(out/name)])
    write("SELECT * FROM checks WHERE status NOT IN ('OK','OK_ZERO','NAO_NOMINAL') ORDER BY ano,eleicao,turno,cargo,municipio,zona,numero",'pendencias_candidato_zona.csv')
    write("SELECT * FROM zone_check WHERE observado IS NULL OR referencia IS NULL OR observado<>referencia ORDER BY ano,eleicao,turno,cargo,municipio,zona",'pendencias_nominais_validos_zona.csv')
    write("SELECT ano,eleicao,turno,cargo,uf,status,COUNT(*) chaves,SUM(observado) observado,SUM(referencia) referencia FROM checks GROUP BY ALL ORDER BY ALL",'resumo_candidato_zona.csv')
    write("SELECT ano,eleicao,turno,cargo,uf,COUNT(*) chaves,COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL OR observado<>referencia) divergencias FROM zone_check GROUP BY ALL ORDER BY ALL",'resumo_nominais_validos_zona.csv')
    invalid=con.execute('SELECT COUNT(*) FROM sv WHERE zona<=0 OR secao<=0 OR votos<0').fetchone()[0]
    dup=con.execute('SELECT COUNT(*) FROM sec WHERE linhas>1').fetchone()[0]
    bad=con.execute("SELECT COUNT(*) FROM checks WHERE status NOT IN ('OK','OK_ZERO','NAO_NOMINAL')").fetchone()[0]
    zonebad=con.execute('SELECT COUNT(*) FROM zone_check WHERE zona<=0 OR observado IS NULL OR referencia IS NULL OR observado<>referencia').fetchone()[0]
    sections=con.execute('SELECT COUNT(*) FROM (SELECT DISTINCT ano,eleicao,turno,uf,municipio,zona,secao FROM sec)').fetchone()[0]
    status_counts={k:int(n) for k,n in con.execute('SELECT status,COUNT(*) FROM checks GROUP BY status ORDER BY status').fetchall()}
    return dict(chaves_por_status=status_counts,status='OK_COMPARACOES' if not any([invalid,dup,bad,zonebad]) and sections else 'DIVERGENTE',secoes_por_turno_eleicao=sections,linhas_secao_invalidas=invalid,chaves_secao_repetidas=dup,pendencias_candidato_zona=bad,pendencias_nominais_validos_zona=zonebad)

def run(year,uf,out):
    out.mkdir(parents=True,exist_ok=True)
    sources={}
    manifest=dict(ano=year,uf=uf,fontes=sources,status='ERRO_TECNICO',observacao='Comparação de votos brutos seção/zona e válidos zona/apuração. Não certifica votos válidos por seção nem cobertura de seções sem votação.')
    try:
        raw=acquire(year,'votacao_candidato_munzona',f'votacao_candidato_munzona_{year}',sources)
        detail=acquire(year,'detalhe_votacao_munzona',f'detalhe_votacao_munzona_{year}',sources)
        registry=ROOT/'public_data/tse/candidaturas'
        rm=json.loads((registry/f'manifest_{year}.json').read_text())
        if rm['status']!='VALIDACAO_CADASTRAL_OK':raise ValueError('Cadastro não aprovado')
        sources['cadastro']=rm
        paths=[str(x) for x in registry.glob(f'cadastro_{year}_*.parquet') if x.stem.split('_')[-1] in {uf,'BR','ZZ'}]
        if not paths:raise ValueError('Cadastro ausente')
        work=ROOT/'data/results_work';work.mkdir(parents=True,exist_ok=True)
        db=work/f'integral_{year}_{uf}.duckdb';db.unlink(missing_ok=True)
        with duckdb.connect(str(db)) as con:
            con.execute("SET memory_limit='3GB'");con.execute("SET threads=2")
            con.execute('CREATE TABLE registry AS SELECT * FROM read_parquet(?)',[paths])
            nv=load(con,raw,year,uf,'vz',COMMON|{'NR_CANDIDATO':'numero','SQ_CANDIDATO':'candidato_id','QT_VOTOS_NOMINAIS':'brutos','QT_VOTOS_NOMINAIS_VALIDOS':'validos'})
            nd=load(con,detail,year,uf,'dz',COMMON|{'QT_VOTOS_NOMINAIS_VALIDOS':'nominais'})
            if not nv or not nd:raise ValueError('Referência por zona vazia')
            ns=0
            for part in ([uf,'BR'] if year%4==2 else [uf]):
                sec=acquire(year,'votacao_secao',f'votacao_secao_{year}_{part}',sources)
                ns+=load(con,sec,year,uf,'sv',COMMON|{'NR_SECAO':'secao','NR_VOTAVEL':'numero','QT_VOTOS':'votos'},section=True,append=bool(ns))
            if not ns:raise ValueError('Votação por seção vazia')
            manifest.update(audit(con,year,uf,out))
            manifest.update(linhas_votacao_zona=nv,linhas_apuracao_zona=nd,linhas_votacao_secao=ns)
    except Exception as e:
        manifest['motivo']=str(e)
        for f in out.glob('*.csv'):f.unlink()
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print(manifest,flush=True)
    return manifest
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);a.add_argument('--uf',required=True);a.add_argument('--out',type=Path,required=True)
    x=a.parse_args()
    if x.uf not in p.UF:raise ValueError('UF inválida')
    run(x.ano,x.uf,x.out)
