"""Agrega votos nominais válidos e concilia com a apuração oficial por município."""
from pathlib import Path
import argparse, csv, json, zipfile, io, shutil
import pandas as pd
import duckdb
import pipeline as p
ROOT=Path(__file__).resolve().parent
HISTORICAL_YEARS=tuple(range(1994,2027,2))
KEY=['ano','eleicao','turno','cargo_id','uf','codigo_tse']
MEAS=['aptos','comparecimento','abstencoes','brancos','nulos','nominais_validos','legenda_validos']
COMMON={'ANO_ELEICAO':'ano','CD_ELEICAO':'eleicao','NR_TURNO':'turno','CD_CARGO':'cargo_id','SG_UF':'uf','CD_MUNICIPIO':'codigo_tse','NM_MUNICIPIO':'municipio','DS_CARGO':'cargo'}
VOTES={'SQ_CANDIDATO':'candidato_id','NM_URNA_CANDIDATO':'candidato','SG_PARTIDO':'partido','QT_VOTOS_NOMINAIS_VALIDOS':'votos'}
DETAIL=dict(zip(['QT_APTOS','QT_COMPARECIMENTO','QT_ABSTENCOES','QT_VOTOS_BRANCOS','QT_TOTAL_VOTOS_NULOS','QT_VOTOS_NOMINAIS_VALIDOS','QT_TOTAL_VOTOS_LEG_VALIDOS'],MEAS))
def files(z,year=None):
    names=[n for n in z.namelist() if n.lower().endswith('.csv') and not Path(n).name.lower().startswith('leiame')]
    suf=lambda n: Path(n).stem.split('_')[-1].upper()
    national=[n for n in names if suf(n)=='BRASIL']
    presidential=[n for n in names if suf(n)=='BR']
    regional=[n for n in names if suf(n) in p.UF]
    expected=p.UF-{'ZZ'}-({'DF'} if year%4==0 else set())
    # BRASIL is the consolidated mirror; BR can be the presidential election.
    if len(national)==1: return national
    if len(national)>1: raise ValueError('Múltiplos arquivos nacionais')
    if len({suf(n) for n in regional})==len(regional) and expected.issubset({suf(n) for n in regional}):
        if len(presidential)>1: raise ValueError('Múltiplos arquivos presidenciais')
        return regional+presidential
    if len(names)==1: return names
    raise ValueError(f'ZIP ambíguo: {names}')
def territorial_codes(year):
    # VT is a distinct TSE territorial category (voto em trânsito), not a domestic UF.
    return p.UF|({'VT'} if year==2010 else set())
def aggregate(con,raw,table,mapping,measures,year,audit=None,optional=()):
    audit={} if audit is None else audit
    count=0
    keys=[v for v in mapping.values() if v not in measures]
    with zipfile.ZipFile(raw) as z:
        for name in files(z,year):
            with z.open(name) as f:
                for chunk in pd.read_csv(f,sep=';',encoding='latin-1',dtype=str,keep_default_na=False,chunksize=150000):
                    chunk.columns=chunk.columns.str.strip().str.replace('ï»¿','',regex=False)
                    # Historical aliases only when explicitly equivalent; never substitute raw nominal votes for valid votes.
                    aliases={'QT_TOTAL_VOTOS_LEG_VALIDOS':['QT_VOTOS_LEGENDA_VALIDOS'], 'QT_TOTAL_VOTOS_NULOS':['QT_VOTOS_NULOS']}
                    for canonical, alternatives in aliases.items():
                        if canonical in mapping and canonical not in chunk:
                            found=next((k for k in alternatives if k in chunk),None)
                            if found: chunk=chunk.rename(columns={found:canonical})
                    # Optional measures remain unknown if the historical schema does not supply them.
                    for col in optional:
                        if col not in chunk: chunk[col]=pd.NA
                    missing=set(mapping)-set(chunk)
                    if missing: raise ValueError(f'{name}: colunas ausentes: {sorted(missing)}; disponíveis: {list(chunk.columns)}')
                    d=chunk[list(mapping)].rename(columns=mapping)
                    if not (d.ano==str(year)).all(): raise ValueError('Ano divergente')
                    if not d.uf.isin(territorial_codes(year)).all():
                        raise ValueError(f'UF inválida em {name}: {d.loc[~d.uf.isin(territorial_codes(year)),"uf"].value_counts().to_dict()}')
                    for k in ('ano','eleicao','turno','cargo_id','codigo_tse'):
                        if not d[k].str.fullmatch(r'-?\d+').all(): raise ValueError(f'Código inválido: {k}')
                        d[k]=d[k].map(lambda x:str(int(x)))
                    if not d.turno.isin(['1','2']).all(): raise ValueError(f'Turno não reconhecido: {d.turno.unique().tolist()}')
                    for m in measures:
                        vals=pd.to_numeric(d[m],errors='raise').astype('Int64')
                        neg=vals.lt(0).fillna(False)
                        if neg.any():
                            # Preserve negative source codes in the audit; never turn unknown into zero.
                            for value,n in vals[neg].value_counts().items():
                                k=f'{table}.{m}.{value}';audit[k]=audit.get(k,0)+int(n)
                            vals=vals.mask(neg)
                        d[m]=vals
                    grouped=d.groupby(keys,as_index=False,dropna=False)
                    part=grouped[measures].sum(min_count=1)
                    counts=grouped[measures].count()
                    sizes=grouped.size()['size']
                    for m in measures:
                        part[m]=part[m].mask(counts[m].ne(sizes))
                    con.register('part',part)
                    if not count: con.execute(f'CREATE TABLE {table} AS SELECT * FROM part')
                    else: con.execute(f'INSERT INTO {table} SELECT * FROM part')
                    con.unregister('part')
                    count+=len(d)
            print(table,name,count,flush=True)
    if not count: raise ValueError('Arquivo vazio')
    cols=','.join(keys); sums=','.join(f'CASE WHEN COUNT({m})=COUNT(*) THEN SUM({m})::BIGINT END AS {m}' for m in measures)
    con.execute(f'CREATE TABLE {table}_gold AS SELECT {cols},{sums} FROM {table} GROUP BY {cols}')
    return count
def candidate_mode(raw,year):
    with zipfile.ZipFile(raw) as z:
        modes=set()
        for name in files(z,year):
            with z.open(name) as f:
                header=pd.read_csv(f,sep=';',encoding='latin-1',nrows=0).columns.str.strip().str.replace('ï»¿','',regex=False)
                modes.add('validos' if 'QT_VOTOS_NOMINAIS_VALIDOS' in header else 'brutos' if 'QT_VOTOS_NOMINAIS' in header else 'ausente')
        if len(modes)!=1 or 'ausente' in modes: raise ValueError(f'Leiautes de votação mistos ou ausentes: {modes}')
        return modes.pop()
def run(year,out):
    out.mkdir(parents=True,exist_ok=True)
    inputs={}
    for name in ('votacao_candidato_munzona','detalhe_votacao_munzona'):
        url=p.URL+f'/{name}/{name}_{year}.zip'
        raw=p.fetch(ROOT,url,f'{name}_{year}.zip')
        raw,sha=p.save_bronze(ROOT,raw,name,year,url)
        inputs[name]=(raw,url,sha)
    work=ROOT/'data'/'results_work';work.mkdir(parents=True,exist_ok=True)
    db=work/f'{year}.duckdb';db.unlink(missing_ok=True)
    with duckdb.connect(str(db)) as con:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        audit={}
        mode=candidate_mode(inputs['votacao_candidato_munzona'][0],year)
        vm=VOTES if mode=='validos' else {k:v for k,v in VOTES.items() if k!='QT_VOTOS_NOMINAIS_VALIDOS'}|{'QT_VOTOS_NOMINAIS':'votos'}
        extra={'QT_VOTOS_NOMINAIS_ANULADOS':'nominais_anulados','QT_VOTOS_NOMINAIS_ANUL_SUBJUD':'nominais_subjudice','QT_VOTOS_NOM_CONVR_LEG_VALIDOS':'nominais_convertidos','QT_ELEITORES_SECOES_NAO_INSTALADAS':'eleitores_secoes_nao_instaladas'}
        a=aggregate(con,inputs['votacao_candidato_munzona'][0],'v',COMMON|vm,['votos'],year,audit)
        b=aggregate(con,inputs['detalhe_votacao_munzona'][0],'d',COMMON|DETAIL|extra,MEAS+list(extra.values()),year,audit,optional=tuple(extra))
        if mode=='brutos':
            # A raw nominal count is NOT a valid nominal count. Reconcile only against a documented
            # component breakdown, and keep the result exploratory until the historical leiaute is validated.
            key=','.join(KEY);join=' AND '.join(f'v.{k}=d.{k}' for k in KEY)
            con.execute(f"""CREATE TABLE raw_check AS
                WITH v AS (SELECT {key},CASE WHEN COUNT(votos)=COUNT(*) THEN SUM(votos) END observado FROM v_gold GROUP BY {key}),
                     d AS (SELECT {key},CASE WHEN COUNT(nominais_validos+nominais_anulados+nominais_subjudice+nominais_convertidos)=COUNT(*) THEN SUM(nominais_validos+nominais_anulados+nominais_subjudice+nominais_convertidos) END referencia FROM d_gold GROUP BY {key})
                SELECT {','.join(f'COALESCE(v.{k},d.{k}) AS {k}' for k in KEY)},observado,referencia,observado-referencia diferenca FROM v FULL JOIN d ON {join}""")
            con.execute("COPY raw_check TO ? (FORMAT CSV,HEADER)",[str(out/f'quality_brutos_{year}.csv')])
            total,good,missing=con.execute("SELECT COUNT(*),COUNT(*) FILTER(WHERE observado IS NOT NULL AND referencia IS NOT NULL AND diferenca=0),COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL) FROM raw_check").fetchone()
            manifest={'ano':year,'status':'MEDIDA_NAO_COMPARAVEL','medida_candidato':'nominais_brutos','linhas_votos':a,'linhas_apuracao':b,'chaves_brutas_total':total,'chaves_brutas_iguais':good,'chaves_brutas_sem_referencia':missing,'sentinelas':audit,'motivo':'Fonte não oferece votos nominais válidos por candidato. Comparação bruta exploratória; sem publicação de votos válidos.','fontes':{k:{'url':v[1],'sha256':v[2]} for k,v in inputs.items()}}
            (out/f'manifest_{year}.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
            print(manifest,flush=True)
            return
        key=','.join(KEY); join=' AND '.join(f'v.{k}=d.{k}' for k in KEY)
        con.execute(f"""CREATE TABLE check_votes AS
            WITH v AS (SELECT {key},CASE WHEN COUNT(votos)=COUNT(*) THEN SUM(votos) END observado,COUNT(*) linhas_candidato FROM v_gold GROUP BY {key}),
                 d AS (SELECT {key},CASE WHEN COUNT(nominais_validos)=COUNT(*) THEN SUM(nominais_validos) END referencia FROM d_gold GROUP BY {key})
            SELECT {','.join(f'COALESCE(v.{k},d.{k}) AS {k}' for k in KEY)},observado,referencia,
            observado-referencia AS diferenca, v.linhas_candidato FROM v FULL JOIN d ON {join}""")
        # Absence of candidate rows for an official zero is a valid zero, not a missing positive total.
        con.execute("UPDATE check_votes SET observado=0,diferenca=0 WHERE observado IS NULL AND referencia=0 AND linhas_candidato IS NULL")
        bad=con.execute("SELECT COUNT(*) FROM check_votes WHERE observado IS NULL OR referencia IS NULL OR diferenca<>0").fetchone()[0]
        print('Divergências por UF/cargo:',con.execute("SELECT uf,cargo_id,COUNT(*) FROM check_votes WHERE observado IS NULL OR referencia IS NULL OR diferenca<>0 GROUP BY ALL ORDER BY 3 DESC").fetchall(),flush=True)
        turnout_bad=con.execute("SELECT COUNT(*) FROM d_gold WHERE aptos IS NULL OR comparecimento IS NULL OR abstencoes IS NULL OR (aptos-comparecimento-abstencoes <> COALESCE(eleitores_secoes_nao_instaladas,0))").fetchone()[0]
        con.execute("COPY (SELECT ano,eleicao,turno,cargo_id,uf,codigo_tse,aptos,comparecimento,abstencoes,eleitores_secoes_nao_instaladas,aptos-comparecimento-abstencoes AS diferenca FROM d_gold WHERE aptos IS NULL OR comparecimento IS NULL OR abstencoes IS NULL OR (aptos-comparecimento-abstencoes <> COALESCE(eleitores_secoes_nao_instaladas,0))) TO ? (FORMAT CSV,HEADER)",[str(out/f'quality_comparecimento_{year}.csv')])
        explained=con.execute("SELECT COUNT(*) FROM d_gold WHERE eleitores_secoes_nao_instaladas>0 AND aptos-comparecimento-abstencoes=eleitores_secoes_nao_instaladas").fetchone()[0]
        con.execute("COPY (SELECT ano,eleicao,turno,cargo_id,uf,codigo_tse,aptos,comparecimento,abstencoes,eleitores_secoes_nao_instaladas FROM d_gold WHERE eleitores_secoes_nao_instaladas>0 AND aptos-comparecimento-abstencoes=eleitores_secoes_nao_instaladas) TO ? (FORMAT CSV,HEADER)",[str(out/f'quality_secoes_nao_instaladas_{year}.csv')])
        con.execute("COPY check_votes TO ? (FORMAT CSV,HEADER)",[str(out/f'quality_{year}.csv')])
        con.execute("""COPY (SELECT ano,uf,COUNT(*) chaves_total,COUNT(*) FILTER(WHERE observado IS NOT NULL AND referencia IS NOT NULL AND diferenca=0) chaves_conciliadas,COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL OR diferenca<>0) chaves_pendentes,COUNT(*) FILTER(WHERE observado IS NULL) sem_votacao_nominal,COALESCE(SUM(referencia) FILTER(WHERE observado IS NULL),0) votos_referencia_sem_distribuicao,ROUND(100.0*COUNT(*) FILTER(WHERE observado IS NOT NULL AND referencia IS NOT NULL AND diferenca=0)/COUNT(*),4) percentual_conciliado,CASE WHEN COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL OR diferenca<>0)=0 THEN 'OK' ELSE 'PENDENTE' END status FROM check_votes GROUP BY ano,uf ORDER BY uf) TO ? (FORMAT CSV,HEADER)""",[str(out/f'quality_uf_{year}.csv')])
        con.execute("""COPY (SELECT ano,eleicao,turno,uf,cargo_id,COUNT(*) chaves_total,
          COUNT(*) FILTER(WHERE observado IS NOT NULL AND referencia IS NOT NULL AND diferenca=0) chaves_conciliadas,
          COUNT(*) FILTER(WHERE observado IS NULL OR referencia IS NULL OR diferenca<>0) divergencias_nominais,
          SUM(observado) FILTER(WHERE observado IS NOT NULL) votos_candidato_observados,
          SUM(referencia) FILTER(WHERE referencia IS NOT NULL) votos_referencia_observados
          FROM check_votes GROUP BY ALL ORDER BY ano,eleicao,turno,uf,cargo_id) TO ? (FORMAT CSV,HEADER)""",[str(out/f'quality_turno_{year}.csv')])
        total=con.execute('SELECT COUNT(*) FROM check_votes').fetchone()[0]
        manifest={'ano':year,'linhas_votos':a,'linhas_apuracao':b,'chaves_total':total,'chaves_conciliadas':total-bad,'divergencias_nominais':bad,'divergencias_comparecimento':turnout_bad,'chaves_explicadas_secoes_nao_instaladas':explained,'sentinelas':audit,'fontes':{k:{'url':v[1],'sha256':v[2]} for k,v in inputs.items()}}
        # Require national coverage of every domestic UF in scope.
        ufs={r[0] for r in con.execute('SELECT DISTINCT uf FROM d_gold').fetchall()}
        expected=p.UF-{'ZZ'}-({'DF'} if year%4==0 else set())
        manifest['ufs_ausentes']=sorted(expected-ufs)
        manifest['ufs_publicadas']=sorted(ufs)
        cargos={str(r[0]) for r in con.execute('SELECT DISTINCT cargo_id FROM d_gold').fetchall()}
        expected_cargos={'11','13'} if year%4==0 else {'1','3','5','6','7'}
        manifest['cargos_ausentes']=sorted(expected_cargos-cargos)
        missing_required=con.execute('SELECT COUNT(*) FROM d_gold WHERE '+ ' OR '.join(f'{m} IS NULL' for m in MEAS)).fetchone()[0]
        missing_candidates=con.execute('SELECT COUNT(*) FROM v_gold WHERE votos IS NULL').fetchone()[0]
        manifest['medidas_obrigatorias_ausentes']=missing_required
        manifest['candidaturas_medida_ausente']=missing_candidates
        manifest['status']='OK' if not bad and not turnout_bad and not manifest['ufs_ausentes'] and not manifest['cargos_ausentes'] and not missing_required and not missing_candidates else 'DIVERGENTE'
        if manifest['status']=='OK':
            try:
                manifest['particoes']=export_approved(con,out,year,ufs)
                manifest['status_publicacao']='EXPORTADO_VERIFICADO'
            except Exception as exc:
                manifest['status']='ERRO_TECNICO'
                manifest['motivo']='Falha de exportação: '+str(exc)
                for path in out.glob('*.parquet'):path.unlink()
                (out/f'manifest_{year}.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
                raise
        (out/f'manifest_{year}.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
        print(manifest,flush=True)
def export_approved(con,out,year,ufs):
    """Write explicit paths using relation API; independently read every output back."""
    import hashlib
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    files=[]
    def export(sql,path):
        relation=con.sql(sql)
        expected=relation.count('*').fetchone()[0]
        relation.write_parquet(str(path.resolve()),compression='zstd')
        if not path.is_file():raise ValueError(f'Arquivo não criado: {path}')
        actual=con.read_parquet(str(path.resolve())).count('*').fetchone()[0]
        if actual!=expected:raise ValueError(f'Linhas divergentes: {path.name}, {expected}, {actual}')
        size=path.stat().st_size
        if size>95*1024**2:raise ValueError(f'Partição excede 95 MiB: {path.name}: {size}')
        digest=hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
        files.append(dict(arquivo=path.name,linhas=actual,bytes=size,sha256=digest.hexdigest()))
        print('PARTICAO_VERIFICADA',path.name,actual,size,flush=True)
    for uf in sorted(ufs):
        if uf not in territorial_codes(year):raise ValueError('UF inválida na exportação')
        for table,prefix in [('v_gold','votos'),('d_gold','apuracao')]:
            export(f"SELECT * FROM {table} WHERE uf='{uf}'",out/f'{prefix}_{year}_{uf}.parquet')
    export("SELECT ano,eleicao,turno,cargo_id,cargo,uf,partido,candidato_id,candidato,SUM(votos)::BIGINT votos FROM v_gold GROUP BY ALL",out/f'votos_uf_{year}.parquet')
    export("SELECT ano,eleicao,turno,cargo_id,cargo,uf,"+','.join(f'SUM({m})::BIGINT AS {m}' for m in MEAS)+" FROM d_gold GROUP BY ALL",out/f'apuracao_uf_{year}.parquet')
    return files
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True,choices=HISTORICAL_YEARS);a.add_argument('--out',type=Path,default=ROOT/'public_data'/'results');x=a.parse_args();run(x.ano,x.out)
