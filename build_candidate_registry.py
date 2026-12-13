"""Cadastro público de candidaturas: dimensão mínima, sem CPF, endereço ou contatos."""
import argparse,json,zipfile
from pathlib import Path
import pandas as pd
import duckdb
import pipeline as p
ROOT=Path(__file__).resolve().parent
def run(year,out):
    out.mkdir(parents=True,exist_ok=True)
    name='consulta_cand';url=p.URL+f'/{name}/{name}_{year}.zip'
    raw=p.fetch(ROOT,url,f'{name}_{year}.zip');raw,sha=p.save_bronze(ROOT,raw,name,year,url)
    mapping={'ANO_ELEICAO':'ano','CD_ELEICAO':'eleicao','SG_UF':'uf','SG_UE':'unidade_eleitoral','CD_CARGO':'cargo_id','DS_CARGO':'cargo','SQ_CANDIDATO':'candidato_id','NR_CANDIDATO':'numero','NM_URNA_CANDIDATO':'candidato','NR_PARTIDO':'numero_partido','SG_PARTIDO':'partido','DS_SITUACAO_CANDIDATURA':'situacao'}
    keys=['ano','eleicao','uf','unidade_eleitoral','cargo_id','candidato_id']
    with duckdb.connect() as con,zipfile.ZipFile(raw) as z:
        con.execute("SET memory_limit='3GB'")
        files=[n for n in z.namelist() if Path(n).name.lower().startswith('consulta_cand_') and n.lower().endswith('.csv')]
        br=[n for n in files if Path(n).stem.upper().endswith('_BRASIL')]
        if len(br)>1:raise ValueError('Múltiplos espelhos nacionais')
        chosen=br or files
        if not chosen:raise ValueError('Sem CSV de candidatura')
        count=0
        for n in chosen:
            with z.open(n) as f:
                for d in pd.read_csv(f,sep=';',encoding='latin-1',dtype=str,keep_default_na=False,chunksize=100000,usecols=lambda x:x.strip().replace('ï»¿','') in mapping):
                    d.columns=d.columns.str.strip().str.replace('ï»¿','',regex=False)
                    if not set(mapping).issubset(d):raise ValueError(f'Colunas ausentes: {set(mapping)-set(d)}')
                    d=d.rename(columns=mapping)
                    for k in ('ano','eleicao','cargo_id','candidato_id'):
                        if not d[k].str.fullmatch(r'\d+').all():raise ValueError(f'Chave inválida: {k}')
                        d[k]=d[k].map(lambda x:str(int(x)))
                    if not d.ano.eq(str(year)).all():raise ValueError('Ano divergente')
                    if d[keys].eq('').any().any():raise ValueError('Chave vazia')
                    con.register('part',d)
                    con.execute(('INSERT INTO cadastro SELECT * FROM part' if count else 'CREATE TABLE cadastro AS SELECT * FROM part'))
                    con.unregister('part');count+=len(d)
        if not count:raise ValueError('Cadastro vazio')
        con.execute('CREATE TABLE dim AS SELECT DISTINCT * FROM cadastro')
        k=','.join(keys)
        conflicts=con.execute(f'SELECT COUNT(*) FROM (SELECT {k},COUNT(*) n FROM dim GROUP BY {k} HAVING COUNT(*)>1)').fetchone()[0]
        count_distinct=con.execute('SELECT COUNT(*) FROM dim').fetchone()[0]
        ufs=[r[0] for r in con.execute('SELECT DISTINCT uf FROM dim ORDER BY uf').fetchall()]
        expected=p.UF-{'ZZ'}-({'DF'} if year%4==0 else set())
        missing=sorted(expected-set(ufs))
        # Presidential candidature records can use BR in SG_UF. Keep as a separate electoral unit.
        invalid=sorted(set(ufs)-(p.UF|{'BR','VT'}))
        m=dict(ano=year,status='VALIDACAO_CADASTRAL_OK' if not conflicts and not missing and not invalid else 'DIVERGENTE',fonte=url,sha256=sha,linhas_origem=count,candidaturas=count_distinct,chaves_conflitantes=conflicts,ufs_ausentes=missing,ufs_invalidas=invalid,observacao='Cadastro de candidaturas, não votação. Não possui turno de votação nem prova que o candidato disputou ambos os turnos.')
        if m['status']=='VALIDACAO_CADASTRAL_OK':
            for uf in ufs:
                if uf not in p.UF|{'BR','VT'}:raise ValueError('UF inválida')
                path=out/f'cadastro_{year}_{uf}.parquet'
                con.sql(f"SELECT * FROM dim WHERE uf='{uf}'").write_parquet(str(path.resolve()),compression='zstd')
                if not path.exists() or path.stat().st_size>=95*1024**2:raise ValueError('Partição inválida')
            con.sql('SELECT ano,uf,cargo_id,cargo,partido,COUNT(*) candidaturas FROM dim GROUP BY ALL').write_csv(str((out/f'resumo_{year}.csv').resolve()))
        (out/f'manifest_{year}.json').write_text(json.dumps(m,ensure_ascii=False,indent=2));print(m,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);a.add_argument('--out',type=Path,required=True);x=a.parse_args();run(x.ano,x.out)
