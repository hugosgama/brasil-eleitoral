"""Public TSE detail by UF, independent component gates, no inferred valid section votes."""
import argparse,json,zipfile,traceback,shutil
from pathlib import Path
import duckdb,pandas as pd
from audit_section_candidate import acquire
from build_results import files,COMMON,VOTES,DETAIL,MEAS
import pipeline as p
ROOT=Path(__file__).resolve().parent
K=['ano','eleicao','turno','cargo_id','uf','codigo_tse','zona']
TEXT={'uf','municipio','cargo','candidato','partido','nome_votavel'}
def regional_members(path,year,uf):
    """An alternative to BRASIL, never an addition to the consolidated mirror."""
    with zipfile.ZipFile(path) as z:
        names=[x for x in z.namelist() if x.lower().endswith('.csv') and not Path(x).name.lower().startswith('leiame')]
    suffix=lambda x:Path(x).stem.split('_')[-1].upper()
    if sum(suffix(x)=='BRASIL' for x in names)!=1:return []
    regional=[x for x in names if suffix(x)==uf]
    br=[x for x in names if suffix(x)=='BR']
    if len(regional)!=1 or len(br)>1:return []
    if year%4==2 and len(br)!=1:return []
    return regional+(br if year%4==2 else [])
def load(c,path,year,uf,table,mapping,optional=(),single=False,append=False,members=None):
    n=0
    aliases={'QT_TOTAL_VOTOS_NULOS':['QT_VOTOS_NULOS'],'QT_TOTAL_VOTOS_LEG_VALIDOS':['QT_VOTOS_LEGENDA_VALIDOS']}
    with zipfile.ZipFile(path) as z:
        names=[x for x in z.namelist() if x.lower().endswith('.csv')] if single else files(z,year)
        if not names or (single and len(names)!=1):raise ValueError('ZIP ambíguo')
        if not single and len(names)>1:names=[x for x in names if Path(x).stem.split('_')[-1].upper() in (uf,'BR')]
        if members is not None:
            if single or not members or not set(members).issubset(z.namelist()):raise ValueError('Membros alternativos inválidos')
            names=members
        cols=set(mapping)|{a for k,v in aliases.items() if k in mapping for a in v}
        for name in names:
            with z.open(name) as f:
                for d in pd.read_csv(f,sep=';',encoding='latin-1',dtype=str,keep_default_na=False,chunksize=200000,usecols=lambda x:x.strip().replace('ï»¿','') in cols):
                    d.columns=d.columns.str.strip().str.replace('ï»¿','',regex=False)
                    # Do not alias direct legend to total legend in the party file.
                    for k,vs in aliases.items():
                        if k in mapping and k not in d and table not in ('pz','ds'):
                            found=next((v for v in vs if v in d),None)
                            if found:d=d.rename(columns={found:k})
                    for k in optional:
                        if k not in d:d[k]='' if mapping[k] in TEXT else '-3'
                    if set(mapping)-set(d):raise ValueError(f'{name}: colunas ausentes {sorted(set(mapping)-set(d))}')
                    d=d[list(mapping)].rename(columns=mapping);d=d[d.uf==uf].copy()
                    if d.empty:continue
                    for k in d:
                        if k not in TEXT:d[k]=pd.to_numeric(d[k],errors='raise').astype('int64')
                    if not d.ano.eq(year).all() or not d.turno.isin([1,2]).all():raise ValueError('Ano/turno inválido')
                    c.register('batch',d)
                    c.execute(('INSERT INTO '+table if n or append else 'CREATE TABLE '+table+' AS')+' SELECT * FROM batch')
                    c.unregister('batch');n+=len(d)
    if not n and not append:raise ValueError(f'Sem registros {table}')
    return n
def agg(c,src,dst,keys,labels,measures):
    k=','.join(keys)
    expr=[f'MIN({x}) {x}' for x in labels]+[f'CASE WHEN COUNT({x})=COUNT(*) AND MIN({x})>=0 THEN SUM({x})::BIGINT END {x}' for x in measures]
    c.execute(f'CREATE TABLE {dst} AS SELECT {k},'+','.join(expr)+f' FROM {src} GROUP BY {k}')
def export(c,query,out,name):
    f=out/name
    c.execute('COPY ('+query+') TO ? (FORMAT PARQUET,COMPRESSION ZSTD)',[str(f)])
    if f.stat().st_size>=90*1024**2:
        f.unlink();raise ValueError('Partição excede limite GitHub')
# Cache only inside this invocation; every shared national source is acquired once per batch.
_SOURCE_CACHE={}
def cached_acquire(year,folder,name,sources):
    key=(year,folder,name)
    if key not in _SOURCE_CACHE:
        raw=acquire(year,folder,name,sources)
        _SOURCE_CACHE[key]=(raw,dict(sources[name]))
    raw,meta=_SOURCE_CACHE[key]
    sources[name]=dict(meta)
    return raw
def export_sections(c,query,out,limit=90*1024**2):
    """Avoid binding a WHERE parameter before the COPY destination (DuckDB binder bug).
    Materialize once, partition by zone in a single scan, verify exact row conservation."""
    f=out/'votos_secao_brutos.parquet'
    c.execute('COPY ('+query+') TO ? (FORMAT PARQUET,COMPRESSION ZSTD,ROW_GROUP_SIZE 50000)',[str(f)])
    if f.stat().st_size<limit:return
    f.unlink()
    folder=out/'votos_secao_brutos';folder.mkdir()
    tmp=out/'_section_partition_tmp'
    try:
        # PARTITION_BY creates directories zona=N; one scan instead of N full scans.
        c.execute('COPY ('+query+') TO ? (FORMAT PARQUET,COMPRESSION ZSTD,ROW_GROUP_SIZE 50000,PARTITION_BY (zona))',[str(tmp)])
        for d in sorted(tmp.glob('zona=*')):
            z=int(d.name.split('=',1)[1])
            files=list(d.glob('*.parquet'))
            if not files:raise ValueError(f'Partição vazia: {z}')
            path=folder/f'zona_{z}.parquet'
            # Read with hive partitioning to restore the zone field omitted by COPY.
            c.execute('COPY (SELECT * FROM read_parquet(?,hive_partitioning=true)) TO '+sql_literal(str(path))+' (FORMAT PARQUET,COMPRESSION ZSTD)',[[str(x) for x in files]])
            if path.stat().st_size>=90*1024**2:raise ValueError(f'Zona {z} excede limite de arquivo')
        paths=sorted(str(x) for x in folder.glob('zona_*.parquet'))
        if not paths:raise ValueError('Nenhuma partição de seção')
        expected=c.execute('SELECT COUNT(*),SUM(votos) FROM sv').fetchone()
        actual=c.execute('SELECT COUNT(*),SUM(votos) FROM read_parquet(?)',[paths]).fetchone()
        if actual!=expected:raise ValueError(f'Conservação de seções: {actual} != {expected}')
    except Exception:
        shutil.rmtree(folder,ignore_errors=True);raise
    finally:shutil.rmtree(tmp,ignore_errors=True)
def sql_literal(value):
    return "'"+str(value).replace("'","''")+"'"
def diagnostics(c,query,out,name):
    """Preserve exact source keys and compared measures; do not adjust the reference."""
    d=c.execute(query).df()
    if not d.empty:
        d.to_csv(out/('diagnostico_'+name+'.csv'),index=False)
        print('DIVERGENCIAS',name,d.head(20).to_json(orient='records'),flush=True)
    return len(d)
def key_evidence(c,source,reference,keys,measure,out,component):
    """Record alternative election identifiers and source coverage for a missing key.
    No key reassignment; distinct official election codes may be different elections."""
    k=",".join(keys)
    rest=[x for x in keys if x!="eleicao"]
    match=" AND ".join(f"a.{x}=b.{x}" for x in keys)
    alt=" AND ".join(f"r.{x}=s.{x}" for x in rest)
    query=f"""WITH a AS (SELECT {k},COUNT(*) linhas,SUM({measure}) valor FROM {source} GROUP BY {k}),
        b AS (SELECT {k},COUNT(*) linhas FROM {reference} GROUP BY {k}),
        missing AS (SELECT b.* FROM b LEFT JOIN a ON {match} WHERE a.linhas IS NULL)
        SELECT {','.join('r.'+x for x in keys)},s.eleicao eleicao_alternativa,s.linhas linhas_alternativa,s.valor valor_alternativa
        FROM missing r LEFT JOIN a s ON {alt} AND r.eleicao<>s.eleicao"""
    diagnostics(c,query,out,component+"_chaves_origem")

def classify_not_installed(c,keys):
    """Seções sem comparecimento nem abstenção, em arquivos por seção que não trazem
    QT_ELEITORES_SECOES_NAO_INSTALADAS, são classificadas como não instaladas somente
    quando a soma de seus aptos é exatamente igual ao total oficial de não instaladas
    da mesma chave na apuração por zona (tabela d). Sem igualdade exata, nada muda e o
    controle continua reprovando. Retorna o número de linhas classificadas."""
    cand="nao_instaladas IS NULL AND comparecimento=0 AND abstencoes=0 AND aptos>0"
    c.execute(f"""CREATE OR REPLACE TEMP TABLE _ni AS
        SELECT {keys} FROM (SELECT {keys},SUM(aptos) aptos_ni FROM sd WHERE {cand} GROUP BY ALL) s
        JOIN d USING({keys}) WHERE d.nao_instaladas IS NOT NULL AND d.nao_instaladas=s.aptos_ni""")
    match=' AND '.join(f'sd.{k}=_ni.{k}' for k in keys.split(','))
    n=c.execute(f"SELECT COUNT(*) FROM sd WHERE {cand} AND EXISTS (SELECT 1 FROM _ni WHERE {match})").fetchone()[0]
    if n:c.execute(f"UPDATE sd SET nao_instaladas=aptos WHERE {cand} AND EXISTS (SELECT 1 FROM _ni WHERE {match})")
    return int(n)
def agg_party(c,dedup_legend=False):
    """Agrega o arquivo de partidos por chave e partido. Com dedup_legend, um partido que
    aparece em várias linhas da mesma chave com o MESMO voto de legenda e voto nominal em no
    máximo uma delas (padrão "Partido isolado" + "Coligação" do TSE) tem a legenda contada uma vez."""
    if not dedup_legend:
        agg(c,'pz','party',K+['numero_partido'],['municipio','cargo','partido'],['nominais_validos','legenda_validos']);return
    k=','.join(K+['numero_partido'])
    c.execute(f"""CREATE TABLE party AS SELECT {k},MIN(municipio) municipio,MIN(cargo) cargo,MIN(partido) partido,
        CASE WHEN COUNT(nominais_validos)=COUNT(*) AND MIN(nominais_validos)>=0 THEN SUM(nominais_validos)::BIGINT END nominais_validos,
        CASE WHEN COUNT(legenda_validos)<>COUNT(*) OR MIN(legenda_validos)<0 THEN NULL
             WHEN COUNT(*)>1 AND COUNT(DISTINCT legenda_validos)=1 AND COUNT(*) FILTER(WHERE nominais_validos<>0)<=1 THEN MIN(legenda_validos)::BIGINT
             ELSE SUM(legenda_validos)::BIGINT END legenda_validos
        FROM pz GROUP BY {k}""")
def run(year,uf,out):
    out.mkdir(parents=True,exist_ok=True)
    m=dict(ano=year,uf=uf,fontes={},componentes={},observacao='Votos válidos por zona e votos brutos por seção são medidas diferentes.')
    common=COMMON|{'NR_ZONA':'zona'}
    def get(name,part=None):return cached_acquire(year,name,f'{name}_{year}'+('_'+part if part else ''),m['fontes'])
    def stage(name,fn):
        try:m['componentes'][name]=fn()
        except Exception as e:
            m['componentes'][name]=dict(status='ERRO_TECNICO',motivo=str(e));traceback.print_exc()
    work=ROOT/'data/results_work';work.mkdir(parents=True,exist_ok=True)
    db=work/f'explorer_{year}_{uf}.duckdb';db.unlink(missing_ok=True)
    with duckdb.connect(str(db)) as c:
        c.execute("SET memory_limit='3GB'");c.execute('SET threads=2')
        keys=','.join(K)
        def zone_detail():
            extra={'QT_ELEITORES_SECOES_NAO_INSTALADAS':'nao_instaladas','QT_VOTOS':'total'}
            n=load(c,get('detalhe_votacao_munzona'),year,uf,'dz',common|DETAIL|extra,optional=('QT_ELEITORES_SECOES_NAO_INSTALADAS',))
            agg(c,'dz','d',K,['municipio','cargo'],MEAS+list(extra.values()))
            bad=c.execute('SELECT COUNT(*) FROM d WHERE zona<=0 OR codigo_tse<=0 OR '+' OR '.join(f'{x} IS NULL' for x in MEAS)+' OR aptos-comparecimento-abstencoes<>COALESCE(nao_instaladas,0)').fetchone()[0]
            # Index is independently derived from positive source keys, regardless of measure status.
            export(c,'SELECT DISTINCT ano,eleicao,turno,uf,codigo_tse,municipio,zona FROM d WHERE zona>0 AND codigo_tse>0',out,'indice_zonas.parquet')
            if bad:return dict(status='DIVERGENTE',divergencias=bad)
            export(c,'SELECT * FROM d ORDER BY turno,eleicao,cargo_id,codigo_tse,zona',out,'apuracao_zona.parquet')
            return dict(status='OK_APURACAO',linhas=n)
        stage('apuracao_zona',zone_detail)
        def mirror_retry(raw,component,build):
            # Prefer the consolidated source, test the independently packaged UF/BR
            # only when available and never combine the two representations.
            n,bad=build(None)
            meta=dict(linhas=n,divergencias=bad,representacao='PADRAO')
            if bad:
                members=regional_members(raw,year,uf)
                if members:
                    diag=out/f'diagnostico_{component}.csv'
                    original=out/f'diagnostico_{component}_espelho.csv'
                    if diag.exists():shutil.copy2(diag,original)
                    try:
                        n2,bad2=build(members)
                        meta['alternativa']={'membros':members,'linhas':n2,'divergencias':bad2}
                        if not bad2:
                            diag.unlink(missing_ok=True)
                            return dict(linhas=n2,divergencias=0,representacao='UF_BR_ALTERNATIVA',divergencias_espelho=bad,membros=members)
                        # No partial merge or substitute with a failed alternate.
                        n,bad=build(None)
                    except Exception as e:
                        meta['erro_alternativa']=str(e)
                        n,bad=build(None)
            return meta
        def candidates():
            raw=get('votacao_candidato_munzona')
            def build(members):
                for t in ('vz','v'):c.execute('DROP TABLE IF EXISTS '+t)
                n=load(c,raw,year,uf,'vz',common|VOTES,members=members)
                agg(c,'vz','v',K+['candidato_id'],['municipio','cargo','candidato','partido'],['votos'])
                bad=diagnostics(c,f"""WITH a AS (SELECT {keys},SUM(votos) n,COUNT(*) FILTER(WHERE votos IS NULL OR candidato_id<=0) invalid FROM v GROUP BY ALL)
                  SELECT {keys},a.n votos_candidatos,d.nominais_validos nominal_oficial,
                  a.n-d.nominais_validos diferenca,a.invalid registros_invalidos,d.municipio,d.cargo
                  FROM a FULL JOIN d USING({keys}) WHERE d.nominais_validos IS NULL OR COALESCE(a.invalid,0)>0 OR COALESCE(a.n,0)<>d.nominais_validos""",out,'candidatos_zona')
                return n,bad
            meta=mirror_retry(raw,'candidatos_zona',build)
            if meta['divergencias']:
                key_evidence(c,'v','d',K,'votos',out,'candidatos_zona')
                return dict(status='DIVERGENTE',**meta)
            export(c,'SELECT * FROM v ORDER BY turno,eleicao,cargo_id,codigo_tse,zona',out,'candidatos_zona.parquet')
            return dict(status='OK_NOMINAIS_VALIDOS',**meta)
        stage('candidatos_zona',candidates)
        def parties():
            raw=get('votacao_partido_munzona')
            mapping=common|{'NR_PARTIDO':'numero_partido','SG_PARTIDO':'partido','QT_VOTOS_NOMINAIS_VALIDOS':'nominais_validos','QT_TOTAL_VOTOS_LEG_VALIDOS':'legenda_validos','QT_VOTOS_LEGENDA_VALIDOS':'legenda_direta','QT_VOTOS_NOM_CONVR_LEG_VALIDOS':'convertidos','QT_VOTOS_NOMINAIS_CONVR_LEG':'convertidos_brutos'}
            def build(members):
                for t in ('pz','party'):c.execute('DROP TABLE IF EXISTS '+t)
                n=load(c,raw,year,uf,'pz',mapping,optional=('QT_TOTAL_VOTOS_LEG_VALIDOS','QT_VOTOS_LEGENDA_VALIDOS','QT_VOTOS_NOM_CONVR_LEG_VALIDOS','QT_VOTOS_NOMINAIS_CONVR_LEG'),members=members)
                c.execute('UPDATE pz SET legenda_validos=legenda_direta+convertidos WHERE legenda_validos<0 AND legenda_direta>=0 AND convertidos>=0')
                agg_party(c,dedup_legend)
                bad=diagnostics(c,f"""WITH a AS (SELECT {keys},SUM(nominais_validos) n,SUM(legenda_validos) l,COUNT(*) FILTER(WHERE nominais_validos IS NULL OR legenda_validos IS NULL) invalid FROM party WHERE cargo_id IN (6,7,8,13) GROUP BY ALL),
                  b AS (SELECT * FROM d WHERE cargo_id IN (6,7,8,13))
                  SELECT {keys},a.n nominais_partidos,b.nominais_validos nominal_oficial,a.n-b.nominais_validos diferenca_nominal,
                  a.l legenda_partidos,b.legenda_validos legenda_oficial,a.l-b.legenda_validos diferenca_legenda,
                  a.invalid registros_invalidos,b.municipio,b.cargo
                  FROM a FULL JOIN b USING({keys}) WHERE b.ano IS NULL OR b.nominais_validos IS NULL OR b.legenda_validos IS NULL OR COALESCE(a.invalid,0)>0 OR COALESCE(a.n,0)<>b.nominais_validos OR COALESCE(a.l,0)<>b.legenda_validos""",out,'partidos_zona')
                return n,bad
            dedup_legend=False
            meta=mirror_retry(raw,'partidos_zona',build)
            if meta['divergencias']:
                # Mesmo partido listado como "isolado" e na coligação, repetindo o voto de legenda.
                # A legenda é contada uma vez só se isso fechar exatamente com a apuração oficial.
                dedup_legend=True
                n2,bad2=build(None)
                if not bad2:
                    repeated=c.execute(f'SELECT COUNT(*) FROM (SELECT {keys},numero_partido FROM pz GROUP BY ALL HAVING COUNT(*)>1)').fetchone()[0]
                    meta=dict(linhas=n2,divergencias=0,representacao='LEGENDA_REPETIDA_CONTADA_UMA_VEZ',divergencias_padrao=meta['divergencias'],chaves_partido_repetidas=int(repeated))
                else:
                    dedup_legend=False;build(None)
            if meta['divergencias']:
                key_evidence(c,'party','(SELECT * FROM d WHERE cargo_id IN (6,7,8,13))',K,'nominais_validos',out,'partidos_zona')
                diagnostics(c,f'''SELECT {keys},SUM(legenda_direta) legenda_direta,SUM(convertidos) convertidos,SUM(legenda_validos) legenda_total FROM pz WHERE cargo_id IN (6,7,8,13) GROUP BY ALL HAVING SUM(legenda_direta)>=0 AND SUM(convertidos)>=0 AND SUM(legenda_direta)+SUM(convertidos)<>SUM(legenda_validos)''',out,'partidos_zona_composicao')
                return dict(status='DIVERGENTE',**meta)
            export(c,'SELECT * FROM party WHERE cargo_id IN (6,7,8,13)',out,'partidos_zona.parquet')
            return dict(status='OK_PARTIDOS',**meta)
        stage('partidos_zona',parties)
        def section_detail():
            mapping=common|{'NR_SECAO':'secao','QT_APTOS':'aptos','QT_COMPARECIMENTO':'comparecimento','QT_ABSTENCOES':'abstencoes','QT_VOTOS_BRANCOS':'brancos','QT_VOTOS_NULOS':'nulos_brutos','QT_VOTOS_NOMINAIS':'nominais_brutos','QT_VOTOS_LEGENDA':'legenda_bruta','QT_VOTOS_NOMINAIS_VALIDOS':'nominais_validos','QT_TOTAL_VOTOS_LEG_VALIDOS':'legenda_validos','QT_TOTAL_VOTOS_NULOS':'nulos','QT_ELEITORES_SECOES_NAO_INSTALADAS':'nao_instaladas'}
            optional=tuple(k for k in mapping if k.startswith('QT_') and k not in ('QT_APTOS','QT_COMPARECIMENTO','QT_ABSTENCOES'))
            n=load(c,get('detalhe_votacao_secao'),year,uf,'ds',mapping,optional=optional)
            measures=[v for k,v in mapping.items() if k.startswith('QT_')]
            agg(c,'ds','sd',K+['secao'],['municipio','cargo'],measures)
            export(c,'SELECT DISTINCT ano,eleicao,turno,uf,codigo_tse,municipio,zona,secao FROM sd WHERE secao>0 AND zona>0',out,'indice_secoes_apuracao.parquet')
            conciliated=classify_not_installed(c,keys)
            bad=diagnostics(c,'SELECT *,aptos-comparecimento-abstencoes diferenca FROM sd WHERE secao<=0 OR zona<=0 OR aptos IS NULL OR comparecimento IS NULL OR abstencoes IS NULL OR aptos-comparecimento-abstencoes<>COALESCE(nao_instaladas,0)',out,'apuracao_secao')
            if bad:return dict(status='DIVERGENTE',divergencias=bad,secoes_nao_instaladas_conciliadas=conciliated)
            export(c,'SELECT * FROM sd ORDER BY turno,eleicao,cargo_id,codigo_tse,zona,secao',out,'apuracao_secao.parquet')
            return dict(status='OK_APURACAO_SECAO',linhas=n,secoes_nao_instaladas_conciliadas=conciliated)
        stage('apuracao_secao',section_detail)
        def section_votes():
            n=0
            for part in ([uf,'BR'] if year%4==2 else [uf]):
                n+=load(c,get('votacao_secao',part),year,uf,'sv',common|{'NR_SECAO':'secao','NR_VOTAVEL':'numero','SQ_CANDIDATO':'candidato_id','NM_VOTAVEL':'nome_votavel','QT_VOTOS':'votos'},optional=('SQ_CANDIDATO','NM_VOTAVEL'),single=True,append=bool(n))
            bad=c.execute('SELECT COUNT(*) FROM sv WHERE secao<=0 OR zona<=0 OR votos<0').fetchone()[0]
            dup=c.execute(f'SELECT COUNT(*) FROM (SELECT {keys},secao,numero,COUNT(*) n FROM sv GROUP BY ALL HAVING n>1)').fetchone()[0]
            if bad or dup:raise ValueError(f'Seções inválidas={bad}, duplicadas={dup}')
            export(c,'SELECT DISTINCT ano,eleicao,turno,uf,codigo_tse,municipio,zona,secao FROM sv',out,'indice_secoes.parquet')
            bad=diagnostics(c,f"""WITH a AS (SELECT {keys},SUM(votos) n FROM sv GROUP BY ALL)
              SELECT {keys},a.n votos_secao,d.total total_oficial,a.n-d.total diferenca,d.municipio,d.cargo
              FROM a FULL JOIN d USING({keys}) WHERE a.n IS NULL OR d.total IS NULL OR a.n<>d.total""",out,'votos_secao_brutos')
            if bad:return dict(status='DIVERGENTE',divergencias=bad)
            # Join on official candidate identity, only unambiguous party mappings.
            reg=ROOT/'public_data/tse/candidaturas';paths=[str(x) for x in reg.glob(f'cadastro_{year}_*.parquet') if x.stem.split('_')[-1] in (uf,'BR','ZZ')]
            if paths:
                c.execute('CREATE TABLE r AS SELECT TRY_CAST(eleicao AS BIGINT) eleicao,TRY_CAST(cargo_id AS BIGINT) cargo_id,TRY_CAST(candidato_id AS BIGINT) candidato_id,MIN(partido) partido FROM read_parquet(?) GROUP BY 1,2,3 HAVING COUNT(DISTINCT partido)=1',[paths])
                join='LEFT JOIN r USING(eleicao,cargo_id,candidato_id)';party="COALESCE(r.partido,'')"
            else:join='';party="''"
            export_sections(c,f'SELECT sv.*,{party} partido FROM sv {join} ORDER BY zona,secao,turno,eleicao,cargo_id,numero',out)
            return dict(status='OK_BRUTOS_ZONA',linhas=n)
        stage('votos_secao_brutos',section_votes)
    db.unlink(missing_ok=True)
    m['status']='OK_COMPONENTES' if all(x['status'].startswith('OK') for x in m['componentes'].values()) else 'PUBLICADO_PARCIAL'
    (out/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2));print(json.dumps(m,ensure_ascii=False),flush=True)
    return m
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);a.add_argument('--uf',required=True);a.add_argument('--out',type=Path,required=True);x=a.parse_args()
    if x.uf not in p.UF:raise ValueError('UF inválida')
    run(x.ano,x.uf,x.out)
