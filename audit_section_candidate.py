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
def load(con,path,year,uf,table,mapping,section=False,append=False,optional=(),text_fields=()):
    count=0
    with zipfile.ZipFile(path) as z:
        selected=([n for n in z.namelist() if Path(n).name.lower().startswith('votacao_secao') and n.lower().endswith('.csv')] if section else files(z,year))
        if not selected or (section and len(selected)!=1):raise ValueError(f'ZIP ambíguo: {path}')
        for n in selected:
            with z.open(n) as f:
                for d in pd.read_csv(f,sep=';',encoding='latin-1',dtype=str,keep_default_na=False,chunksize=200000,usecols=lambda c:c.strip().replace('ï»¿','') in mapping):
                    d.columns=d.columns.str.strip().str.replace('ï»¿','',regex=False)
                    for col in optional:
                        if col not in d: d[col]='' if mapping[col] in text_fields else '-3'
                    missing=set(mapping)-set(d)
                    if missing:raise ValueError(f'{n}: colunas ausentes {missing}')
                    d=d[list(mapping)].rename(columns=mapping)
                    d=d[d.uf.eq(uf)].copy()
                    if d.empty:continue
                    for k in d.columns:
                        if k=='uf' or k in text_fields:continue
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
    # Preserve source identity and label; negative SQ values are missing, not real candidates.
    con.execute(f"""CREATE TABLE sec AS SELECT {k},secao,numero,
        CASE WHEN sec_candidato_id>0 THEN sec_candidato_id END sec_candidato_id,
        UPPER(TRIM(nome_votavel)) nome_votavel,
        CASE WHEN MIN(votos)>=0 THEN SUM(votos)::BIGINT END votos,COUNT(*) linhas FROM sv GROUP BY ALL""")
    con.execute(f"""CREATE TABLE sec_zone AS SELECT {k},numero,sec_candidato_id,
        STRING_AGG(DISTINCT nome_votavel,' / ' ORDER BY nome_votavel) nome_votavel,
        CASE WHEN COUNT(votos)=COUNT(*) THEN SUM(votos)::BIGINT END observado FROM sec GROUP BY {k},numero,sec_candidato_id""")
    con.execute("""CREATE TABLE section_registry AS SELECT s.*,
        (SELECT COUNT(*) FROM registry c WHERE TRY_CAST(c.ano AS BIGINT)=s.ano
        AND TRY_CAST(c.eleicao AS BIGINT)=s.eleicao AND TRY_CAST(c.cargo_id AS BIGINT)=s.cargo
        AND TRY_CAST(c.numero AS BIGINT)=s.numero AND (s.sec_candidato_id IS NULL OR TRY_CAST(c.candidato_id AS BIGINT)=s.sec_candidato_id)
        AND (c.uf=s.uf OR (s.cargo=1 AND c.uf IN ('BR','ZZ')))
        AND (s.cargo NOT IN (11,12,13) OR TRY_CAST(c.unidade_eleitoral AS BIGINT)=s.municipio)) candidatos_cadastrados,
        (SELECT COUNT(DISTINCT c.numero_partido) FROM party_registry c WHERE TRY_CAST(c.ano AS BIGINT)=s.ano
        AND TRY_CAST(c.numero_partido AS BIGINT)=s.numero) partidos_cadastrados
        FROM sec_zone s""")
    con.execute(f"""CREATE TABLE checks AS
        SELECT {','.join('COALESCE(s.'+x+',r.'+x+') AS '+x for x in KEY)},COALESCE(s.numero,r.numero) numero,r.candidato_id,s.sec_candidato_id,s.nome_votavel,s.candidatos_cadastrados,s.partidos_cadastrados,s.observado,r.brutos referencia,r.validos,
        CASE WHEN r.candidato_id IS NULL THEN 'SEM_CANDIDATO_NA_ZONA'
             WHEN s.sec_candidato_id IS NULL AND m.n<>1 THEN 'NUMERO_AMBIGUO'
             WHEN r.brutos IS NULL OR r.candidato_id<=0 THEN 'MEDIDA_OU_ID_INVALIDO'
             WHEN r.cadastro_pares=0 THEN 'SEM_CORRESPONDENCIA_CADASTRAL'
             WHEN r.cadastro_pares>1 THEN 'CADASTRO_AMBIGUO'
             WHEN s.observado IS NULL AND r.brutos=0 THEN 'OK_ZERO'
             WHEN s.observado IS NULL THEN 'SEM_SECAO'
             WHEN s.observado=r.brutos THEN 'OK'
             ELSE 'DIVERGENTE' END status
        FROM section_registry s FULL JOIN registry_match r ON {' AND '.join('s.'+x+'=r.'+x for x in KEY+['numero'])} AND (s.sec_candidato_id IS NULL OR s.sec_candidato_id=r.candidato_id)
        LEFT JOIN mapping m ON {' AND '.join('m.'+x+'=r.'+x for x in KEY+['numero'])}""")
    # Unmatched two-digit legislative numbers are party votes; special numbers are not candidates.
    # Keep them in the audit, never count them as missing nominal votes.
    # Special votes require a matching source label when present and cannot have a candidate ID.
    con.execute("""UPDATE checks SET status='NAO_NOMINAL' WHERE status='SEM_CANDIDATO_NA_ZONA'
        AND sec_candidato_id IS NULL AND COALESCE(candidatos_cadastrados,0)=0
        AND ((numero=95 AND nome_votavel LIKE '%BRANC%')
          OR (numero=96 AND nome_votavel LIKE '%NUL%')
          OR (numero IN (97,98) AND nome_votavel LIKE '%ANUL%')
          OR (cargo IN (6,7,8,13) AND numero BETWEEN 10 AND 99 AND partidos_cadastrados=1))""")
    con.execute("""UPDATE checks SET status=CASE WHEN candidatos_cadastrados=1 THEN 'CADASTRADO_SEM_TOTALIZACAO'
        WHEN candidatos_cadastrados>1 THEN 'CADASTRO_AMBIGUO_SEM_TOTALIZACAO'
        WHEN sec_candidato_id IS NOT NULL THEN 'ID_SECAO_SEM_REFERENCIA'
        ELSE 'VOTAVEL_SEM_IDENTIFICACAO' END WHERE status='SEM_CANDIDATO_NA_ZONA'""")
    # Nulos técnicos: only resolve at aggregate zone level, after positive SQ,
    # unique registry match, and exact equality to the independent official measure.
    # A zero/unknown total or a residual from a different category is not evidence.
    con.execute(f"""CREATE TABLE technical_check AS
        WITH u AS (SELECT {k},SUM(observado)::BIGINT votos,COUNT(*) chaves,
        COUNT(*) FILTER(WHERE sec_candidato_id IS NOT NULL AND candidatos_cadastrados=1 AND observado>0) elegiveis
        FROM checks WHERE status='CADASTRADO_SEM_TOTALIZACAO' GROUP BY {k}),
        d AS (SELECT {k},CASE WHEN MIN(nulos_tecnicos)>=0 THEN SUM(nulos_tecnicos)::BIGINT END referencia FROM dz GROUP BY {k})
        SELECT {','.join('COALESCE(u.'+x+',d.'+x+') AS '+x for x in KEY)},COALESCE(u.votos,0) observado,d.referencia,
        COALESCE(u.chaves,0) chaves,COALESCE(u.elegiveis,0) elegiveis
        FROM u FULL JOIN d USING({k})""")
    con.execute(f"""UPDATE checks AS c SET status='NULOS_TECNICOS_CONCILIADOS_ZONA'
        FROM technical_check t WHERE {' AND '.join('c.'+x+'=t.'+x for x in KEY)}
        AND c.status='CADASTRADO_SEM_TOTALIZACAO' AND t.chaves=t.elegiveis
        AND t.observado=t.referencia AND t.referencia>0""")
    # Older releases can report only an aggregate null-vote balance. Never rename
    # that balance to technical nulls or infer individual judicial destinations.
    con.execute(f"""CREATE TABLE historical_null_check AS
        WITH n AS (SELECT {k},SUM(observado)::BIGINT direto FROM checks
          WHERE status='NAO_NOMINAL' AND numero=96 AND nome_votavel LIKE '%NUL%' GROUP BY {k}),
        d AS (SELECT {k},CASE WHEN COUNT(nulos_total)=COUNT(*) AND MIN(nulos_total)>=0 THEN SUM(nulos_total)::BIGINT END nulos_total
          FROM dz GROUP BY {k})
        SELECT {','.join('COALESCE(t.'+x+',d.'+x+') AS '+x for x in KEY)},
          COALESCE(n.direto,0) nulos_diretos,t.observado sem_totalizacao,t.referencia nulos_tecnicos,
          d.nulos_total,t.chaves,t.elegiveis,
          CASE WHEN d.nulos_total IS NOT NULL AND t.observado IS NOT NULL AND
             COALESCE(n.direto,0)+t.observado=d.nulos_total AND t.chaves=t.elegiveis
             AND (t.referencia IS NULL OR t.referencia BETWEEN 0 AND t.observado)
          THEN TRUE ELSE FALSE END agregado_igual
        FROM technical_check t FULL JOIN d USING({k})
        LEFT JOIN n ON {' AND '.join('n.'+x+'=COALESCE(t.'+x+',d.'+x+')' for x in KEY)}""")
    if year in (2018,2020,2022):
        con.execute(f"""UPDATE checks AS c SET status='NULOS_AGREGADOS_HISTORICOS'
            FROM historical_null_check h WHERE {' AND '.join('c.'+x+'=h.'+x for x in KEY)}
            AND c.status='CADASTRADO_SEM_TOTALIZACAO' AND h.agregado_igual AND h.sem_totalizacao>0""")
    con.execute(f'CREATE TABLE detail AS SELECT {k},CASE WHEN MIN(nominais)>=0 THEN SUM(nominais)::BIGINT END nominais FROM dz GROUP BY ALL')
    con.execute(f"""CREATE TABLE zone_check AS WITH v AS (SELECT {k},CASE WHEN COUNT(validos)=COUNT(*) THEN SUM(validos)::BIGINT END observado FROM ref GROUP BY {k})
        SELECT {','.join('COALESCE(v.'+x+',d.'+x+') AS '+x for x in KEY)},CASE WHEN v.ano IS NULL AND d.nominais=0 THEN 0 ELSE v.observado END observado,d.nominais referencia
        FROM v FULL JOIN detail d USING({k})""")
    # A separate total-vote control includes every source category, without assigning
    # residual votes to a candidate or equating them to valid nominal votes.
    con.execute(f"""CREATE TABLE total_check AS
        WITH s AS (SELECT {k},CASE WHEN COUNT(votos)=COUNT(*) THEN SUM(votos)::BIGINT END observado FROM sec GROUP BY {k}),
        d AS (SELECT {k},CASE WHEN MIN(total_votos)>=0 THEN SUM(total_votos)::BIGINT END referencia,
        CASE WHEN MIN(nulos_tecnicos)>=0 THEN SUM(nulos_tecnicos)::BIGINT END nulos_tecnicos,
        CASE WHEN MIN(anulados)>=0 THEN SUM(anulados)::BIGINT END anulados,
        CASE WHEN MIN(subjudice)>=0 THEN SUM(subjudice)::BIGINT END subjudice FROM dz GROUP BY {k}),
        p AS (SELECT {k},SUM(observado)::BIGINT votos_sem_par FROM checks WHERE status IN
        ('CADASTRADO_SEM_TOTALIZACAO','CADASTRO_AMBIGUO_SEM_TOTALIZACAO','ID_SECAO_SEM_REFERENCIA','VOTAVEL_SEM_IDENTIFICACAO') GROUP BY {k})
        SELECT {','.join('COALESCE(s.'+x+',d.'+x+') AS '+x for x in KEY)},s.observado,d.referencia,
        d.nulos_tecnicos,d.anulados,d.subjudice,COALESCE(p.votos_sem_par,0) votos_sem_par
        FROM s FULL JOIN d USING({k}) LEFT JOIN p ON {' AND '.join('p.'+x+'=COALESCE(s.'+x+',d.'+x+')' for x in KEY)}""")
    def write(query,name):
        con.execute('COPY ('+query+') TO ? (FORMAT CSV,HEADER)',[str(out/name)])
    write("SELECT * FROM checks WHERE status NOT IN ('OK','OK_ZERO','NAO_NOMINAL','NULOS_TECNICOS_CONCILIADOS_ZONA','NULOS_AGREGADOS_HISTORICOS') ORDER BY ano,eleicao,turno,cargo,municipio,zona,numero",'pendencias_candidato_zona.csv')
    write("SELECT * FROM zone_check WHERE observado IS NULL OR referencia IS NULL OR observado<>referencia ORDER BY ano,eleicao,turno,cargo,municipio,zona",'pendencias_nominais_validos_zona.csv')
    write("SELECT ano,eleicao,turno,cargo,uf,status,COUNT(*) chaves,SUM(observado) observado,SUM(referencia) referencia FROM checks GROUP BY ALL ORDER BY ALL",'resumo_candidato_zona.csv')
    write("SELECT ano,eleicao,turno,cargo,uf,COUNT(*) chaves,COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL OR observado<>referencia) divergencias FROM zone_check GROUP BY ALL ORDER BY ALL",'resumo_nominais_validos_zona.csv')
    write("SELECT *,observado-referencia diferenca FROM total_check ORDER BY ano,eleicao,turno,cargo,municipio,zona",'controle_total_votos_zona.csv')
    write("SELECT ano,eleicao,turno,cargo,uf,numero,sec_candidato_id,nome_votavel,status,COUNT(*) chaves,SUM(observado) votos FROM checks WHERE status NOT IN ('OK','OK_ZERO','NAO_NOMINAL','NULOS_TECNICOS_CONCILIADOS_ZONA','NULOS_AGREGADOS_HISTORICOS') GROUP BY ALL ORDER BY chaves DESC",'diagnostico_votaveis.csv')
    write("SELECT *,observado-referencia diferenca FROM technical_check ORDER BY ano,eleicao,turno,cargo,municipio,zona",'controle_nulos_tecnicos_zona.csv')
    write("SELECT * FROM checks WHERE status='NULOS_TECNICOS_CONCILIADOS_ZONA' ORDER BY ano,eleicao,turno,cargo,municipio,zona,numero",'nulos_tecnicos_conciliados_zona.csv')
    write("SELECT * FROM historical_null_check ORDER BY ano,eleicao,turno,cargo,municipio,zona",'controle_nulos_agregados_historicos.csv')
    technicalbad=con.execute('SELECT COUNT(*) FROM technical_check WHERE referencia IS NULL OR observado<>referencia OR chaves<>elegiveis').fetchone()[0]
    unexplained=technicalbad
    if year in (2018,2020,2022):
        unexplained=con.execute("SELECT COUNT(*) FROM historical_null_check WHERE (nulos_tecnicos IS NULL OR sem_totalizacao<>nulos_tecnicos OR chaves<>elegiveis) AND NOT agregado_igual").fetchone()[0]
    # Compare installed main section counts, not the total including aggregated
    # or non-installed sections. Missing schema remains non-comparable.
    con.execute(f"""CREATE TABLE coverage_check AS
        WITH s AS (SELECT {k},COUNT(DISTINCT secao) observado FROM sec GROUP BY {k}),
        d AS (SELECT {k},CASE WHEN COUNT(secoes_principais)=COUNT(*) AND MIN(secoes_principais)>=0
              THEN SUM(secoes_principais)::BIGINT END referencia FROM dz GROUP BY {k})
        SELECT {','.join('COALESCE(s.'+x+',d.'+x+') AS '+x for x in KEY)},COALESCE(s.observado,0) observado,d.referencia
        FROM s FULL JOIN d USING({k})""")
    write("SELECT *,observado-referencia diferenca FROM coverage_check ORDER BY ano,eleicao,turno,cargo,municipio,zona",'controle_quantidade_secoes.csv')
    coverage_bad=con.execute('SELECT COUNT(*) FROM coverage_check WHERE referencia IS NOT NULL AND observado<>referencia').fetchone()[0]
    coverage_unknown=con.execute('SELECT COUNT(*) FROM coverage_check WHERE referencia IS NULL').fetchone()[0]
    totalbad=con.execute('SELECT COUNT(*) FROM total_check WHERE observado IS NULL OR referencia IS NULL OR observado<>referencia').fetchone()[0]
    invalid=con.execute('SELECT COUNT(*) FROM sv WHERE zona<=0 OR secao<=0 OR votos<0').fetchone()[0]
    dup=con.execute(f'SELECT COUNT(*) FROM (SELECT {k},secao,numero,SUM(linhas) n FROM sec GROUP BY ALL HAVING n>1)').fetchone()[0]
    bad=con.execute("SELECT COUNT(*) FROM checks WHERE status NOT IN ('OK','OK_ZERO','NAO_NOMINAL','NULOS_TECNICOS_CONCILIADOS_ZONA','NULOS_AGREGADOS_HISTORICOS')").fetchone()[0]
    zonebad=con.execute('SELECT COUNT(*) FROM zone_check WHERE zona<=0 OR observado IS NULL OR referencia IS NULL OR observado<>referencia').fetchone()[0]
    sections=con.execute('SELECT COUNT(*) FROM (SELECT DISTINCT ano,eleicao,turno,uf,municipio,zona,secao FROM sec)').fetchone()[0]
    status_counts={k:int(n) for k,n in con.execute('SELECT status,COUNT(*) FROM checks GROUP BY status ORDER BY status').fetchall()}
    approved=not any([invalid,dup,bad,zonebad,totalbad,unexplained]) and sections
    status=('OK_AGREGADO_HISTORICO' if technicalbad else 'OK_COMPARACOES') if approved else 'DIVERGENTE'
    return dict(chaves_por_status=status_counts,status=status,pendencias_nulos_nao_explicados=unexplained,chaves_nulos_agregados_historicos=status_counts.get('NULOS_AGREGADOS_HISTORICOS',0),divergencias_quantidade_secoes=coverage_bad,chaves_secoes_sem_referencia=coverage_unknown,secoes_por_turno_eleicao=sections,linhas_secao_invalidas=invalid,chaves_secao_repetidas=dup,pendencias_candidato_zona=bad,pendencias_nominais_validos_zona=zonebad,pendencias_total_votos_zona=totalbad,pendencias_nulos_tecnicos_zona=technicalbad,chaves_nulos_tecnicos_conciliados=status_counts.get('NULOS_TECNICOS_CONCILIADOS_ZONA',0))

def run(year,uf,out):
    out.mkdir(parents=True,exist_ok=True)
    sources={}
    manifest=dict(ano=year,uf=uf,fontes=sources,status='ERRO_TECNICO',observacao='Comparação de votos brutos seção/zona e válidos zona/apuração. Nulos técnicos conciliados somente no agregado zona/cargo/turno, não por destinação individual. OK_AGREGADO_HISTORICO comprova apenas saldo agregado de nulos quando a decomposição técnica não fecha. Quantidade de seções principais é controle diagnóstico separado, não cobertura de identidades. Não certifica votos válidos por seção nem legenda por partido.')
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
            national_paths=sorted(str(x) for x in registry.glob(f'cadastro_{year}_*.parquet'))
            con.execute('CREATE TABLE party_registry AS SELECT DISTINCT ano,numero_partido FROM read_parquet(?)',[national_paths])
            nv=load(con,raw,year,uf,'vz',COMMON|{'NR_CANDIDATO':'numero','SQ_CANDIDATO':'candidato_id','QT_VOTOS_NOMINAIS':'brutos','QT_VOTOS_NOMINAIS_VALIDOS':'validos'})
            nd=load(con,detail,year,uf,'dz',COMMON|{'QT_VOTOS_NOMINAIS_VALIDOS':'nominais','QT_VOTOS':'total_votos','QT_VOTOS_NULOS_TECNICOS':'nulos_tecnicos','QT_VOTOS_NOMINAIS_ANULADOS':'anulados','QT_VOTOS_NOMINAIS_ANUL_SUBJUD':'subjudice','QT_TOTAL_VOTOS_NULOS':'nulos_total','QT_SECOES_PRINCIPAIS':'secoes_principais'},optional=('QT_VOTOS_NULOS_TECNICOS','QT_VOTOS_NOMINAIS_ANULADOS','QT_VOTOS_NOMINAIS_ANUL_SUBJUD','QT_TOTAL_VOTOS_NULOS','QT_SECOES_PRINCIPAIS'))
            if not nv or not nd:raise ValueError('Referência por zona vazia')
            ns=0
            for part in ([uf,'BR'] if year%4==2 else [uf]):
                sec=acquire(year,'votacao_secao',f'votacao_secao_{year}_{part}',sources)
                ns+=load(con,sec,year,uf,'sv',COMMON|{'NR_SECAO':'secao','NR_VOTAVEL':'numero','QT_VOTOS':'votos','SQ_CANDIDATO':'sec_candidato_id','NM_VOTAVEL':'nome_votavel'},section=True,append=bool(ns),optional=('SQ_CANDIDATO','NM_VOTAVEL'),text_fields=('nome_votavel',))
            if not ns:raise ValueError('Votação por seção vazia')
            manifest.update(audit(con,year,uf,out))
            manifest.update(linhas_votacao_zona=nv,linhas_apuracao_zona=nd,linhas_votacao_secao=ns)
    except Exception as e:
        from urllib.error import HTTPError,URLError
        if isinstance(e,(HTTPError,URLError)):
            manifest['status']='FONTE_INDISPONIVEL'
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
