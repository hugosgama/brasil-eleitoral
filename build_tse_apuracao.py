"""Official TSE apuração: publish a distinct source, never substitute for candidate voting."""
import argparse,json
from pathlib import Path
import duckdb
import pipeline as p
from build_results import aggregate,COMMON,DETAIL,MEAS
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'tse'/'apuracao'
def run(year,out):
    out.mkdir(parents=True,exist_ok=True)
    name='detalhe_votacao_munzona'
    url=p.URL+f'/{name}/{name}_{year}.zip'
    raw=p.fetch(ROOT,url,f'{name}_{year}.zip');raw,sha=p.save_bronze(ROOT,raw,name,year,url)
    audit={}
    with duckdb.connect() as con:
        con.execute("SET memory_limit='3GB'")
        extra={'QT_ELEITORES_SECOES_NAO_INSTALADAS':'eleitores_secoes_nao_instaladas'}
        n=aggregate(con,raw,'d',COMMON|DETAIL|extra,MEAS+list(extra.values()),year,audit,optional=tuple(extra))
        # Only the source measures are exposed. Validate their integrity, without
        # attributing the total nominal votes to any party or candidate.
        bad=con.execute("SELECT COUNT(*) FROM d_gold WHERE "+' OR '.join(f'{m} IS NULL' for m in MEAS)+" OR aptos-comparecimento-abstencoes<>COALESCE(eleitores_secoes_nao_instaladas,0)").fetchone()[0]
        expected=p.UF-{'ZZ'}-({'DF'} if year%4==0 else set())
        ufs={r[0] for r in con.execute("SELECT DISTINCT uf FROM d_gold").fetchall()}
        missing=sorted(expected-ufs)
        total=con.execute("SELECT COUNT(*) FROM d_gold").fetchone()[0]
        m=dict(ano=year,fonte=url,sha256=sha,linhas=n,chaves=total,divergencias_internas=bad,ufs_ausentes=missing,turnos=[r[0] for r in con.execute("SELECT DISTINCT turno FROM d_gold ORDER BY turno").fetchall()],status='VALIDACAO_INTERNA_OK' if not bad and not missing else 'DIVERGENTE',observacao='Apuração oficial por cargo/eleição/turno; validação interna, não aprovação da votação por candidato.')
        (out/f'manifest_{year}.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
        print(m,flush=True)
        if m['status']!='VALIDACAO_INTERNA_OK':
            for path in (out/f'apuracao_{year}.parquet',out/f'apuracao_uf_{year}.csv'):path.unlink(missing_ok=True)
            return
        con.execute("COPY (SELECT * FROM d_gold ORDER BY uf,eleicao,turno,cargo_id,codigo_tse) TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(out/f'apuracao_{year}.parquet')])
        con.execute("COPY (SELECT ano,eleicao,turno,cargo_id,cargo,uf,"+','.join(f'SUM({x})::BIGINT AS {x}' for x in MEAS)+" FROM d_gold GROUP BY ALL ORDER BY uf,eleicao,turno,cargo_id) TO ? (FORMAT CSV,HEADER)",[str(out/f'apuracao_uf_{year}.csv')])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);a.add_argument('--out',type=Path,default=OUT);x=a.parse_args();run(x.ano,x.out)
