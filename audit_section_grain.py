"""Independent section-level checks of published snapshots; never infer valid votes."""
import argparse,json
from collections import Counter
from pathlib import Path
import duckdb
from national_coverage import expected_ufs,YEARS
from section_semantics import explain_zero_sections

ROOT=Path(__file__).resolve().parent
Z="ano eleicao turno cargo_id uf codigo_tse zona".split()
S=Z+["secao"]
COMMON="aptos comparecimento abstencoes brancos nulos nominais_validos legenda_validos nao_instaladas".split()
def lit(p):return "'"+str(p).replace("'","''")+"'"
def relation(files):return "read_parquet(["+",".join(lit(p) for p in files)+"],hive_partitioning=false)"
def diff_sql(left,right,keys):
    join=" AND ".join(f"a.{k}=b.{k}" for k in keys)
    return ("SELECT "+",".join(f"COALESCE(a.{k},b.{k}) AS {k}" for k in keys)+
            ",a.n observado,b.n referencia,CASE WHEN a.present IS NULL THEN 'SEM_VOTACAO' "
            "WHEN b.present IS NULL THEN 'SEM_APURACAO' WHEN a.n IS NULL OR b.n IS NULL THEN 'MEDIDA_AUSENTE' "
            "WHEN a.n<>b.n THEN 'DIVERGENTE' ELSE 'OK' END status "
            f"FROM ({left}) a FULL JOIN ({right}) b ON {join}")
def columns(c,rel):
    return {row[0] for row in c.execute("DESCRIBE SELECT * FROM "+rel).fetchall()}
def measure_available(c,rel,measure):
    """A present but entirely null optional measure is not comparable."""
    if measure not in columns(c,rel):return False
    return bool(c.execute(f"SELECT EXISTS(SELECT 1 FROM {rel} WHERE {measure} IS NOT NULL)").fetchone()[0])
def grouped(rel,keys,measure):
    k=",".join(keys)
    return f"SELECT {k},CASE WHEN COUNT({measure})=COUNT(*) THEN SUM({measure}) END n,1 present FROM {rel} GROUP BY {k}"
def run(data,out,years=YEARS,ufs=None):
    out.mkdir(parents=True,exist_ok=True);reports=[]
    with duckdb.connect() as c:
        c.execute("SET memory_limit='2GB'");c.execute("SET threads=2")
        for year in years:
            for uf in sorted(set(expected_ufs(year)) & set(ufs) if ufs else expected_ufs(year)):
                root=data/"explorer_detail"/str(year)/uf
                mpath=root/"manifest.json"
                m=json.loads(mpath.read_text()) if mpath.exists() else {}
                dest=out/str(year)/uf;dest.mkdir(parents=True,exist_ok=True)
                checks=[]
                def compare(name,query):
                    try:
                        counts=dict(c.execute(f"SELECT status,COUNT(*) FROM ({query}) GROUP BY status").fetchall())
                        c.execute(f"COPY (SELECT * FROM ({query}) WHERE status<>'OK') TO ? (FORMAT CSV,HEADER)",[str(dest/f"{name}.csv")])
                        status="OK_COM_EXCECOES" if counts.get("OK") and set(counts)<={"OK","SEM_VOTOS_DECLARADOS"} and counts.get("SEM_VOTOS_DECLARADOS") else "OK" if counts and set(counts)=={"OK"} else "PENDENTE"
                        checks.append(dict(teste=name,status=status,contagens=counts))
                    except Exception as e:
                        checks.append(dict(teste=name,status="ERRO_TECNICO",motivo=str(e)[:400]))
                        print("ERRO_TECNICO",year,uf,name,str(e)[:400],flush=True)
                def unavailable(name,reason):checks.append(dict(teste=name,status="SEM_REFERENCIA",motivo=reason))
                components=m.get("componentes",{})
                def approved(name):return components.get(name,{}).get("status","").startswith("OK")
                sec=root/"apuracao_secao.parquet";zone=root/"apuracao_zona.parquet";raw=root/"votos_secao_brutos.parquet"
                raw_files=[raw] if raw.exists() else sorted((root/"votos_secao_brutos").glob("zona_*.parquet"))
                sec_ok=sec.exists() and approved("apuracao_secao");zone_ok=zone.exists() and approved("apuracao_zona")
                raw_ok=bool(raw_files) and approved("votos_secao_brutos")
                # Full section identity, including election, office and turn; not a section-number-only join.
                if sec_ok and raw_ok:
                    a,b=relation(raw_files),relation([sec])
                    keys=",".join(S)
                    left=grouped(a,S,"votos")
                    # These are raw source categories, NOT valid nominal/party votes.
                    raw_cols=["brancos","nulos_brutos","nominais_brutos","legenda_bruta"]
                    measure="+".join(raw_cols)
                    right=grouped(b,S,measure)
                    compare("votos_brutos_vs_soma_categorias_secao",explain_zero_sections(diff_sql(left,right,S),b,S,"SEM_VOTACAO"))
                    # Match section identities independently of totals and without forcing zero for absent files.
                    compare("identidade_secao",explain_zero_sections(diff_sql(f"SELECT DISTINCT {keys},1 n,1 present FROM {a}",
                        f"SELECT DISTINCT {keys},1 n,1 present FROM {b}",S),b,S,"SEM_VOTACAO"))
                else:unavailable("votos_brutos_vs_soma_categorias_secao","Apuração ou votação por seção não publicada/aprovada")
                if sec_ok and zone_ok:
                    a,b=relation([sec]),relation([zone])
                    for measure in COMMON:
                        if measure in ("nao_instaladas","nulos","nominais_validos","legenda_validos") and (not measure_available(c,a,measure) or not measure_available(c,b,measure)):
                            unavailable("secao_zona_"+measure,"Campo ausente ou inteiramente nulo em um dos snapshots; não inferir zero nem equiparar votos brutos a válidos")
                            continue
                        compare("secao_zona_"+measure,diff_sql(grouped(a,Z,measure),grouped(b,Z,measure),Z))
                else:unavailable("secao_zona","Apuração por seção ou zona não publicada/aprovada")
                # Cadastro de eleitores é independente do resultado eleitoral.
                # Compare only published first-turn cadastral sources of the same year.
                local=data/"sections"/f"secoes_{year}_{uf}.csv";profile=data/"zones"/f"eleitorado_{year}.csv"
                if local.exists() and profile.exists():
                    k=["uf","codigo_tse","zona"]
                    a=f"read_csv({lit(local)},header=true,all_varchar=true)"
                    b=f"(SELECT * FROM read_csv({lit(profile)},header=true,all_varchar=true) WHERE uf={lit(uf)})"
                    compare("eleitores_local_vs_perfil_zona",diff_sql(grouped(a,k,"CAST(eleitores AS BIGINT)"),grouped(b,k,"CAST(eleitores AS BIGINT)"),k))
                else:unavailable("eleitores_local_vs_perfil_zona","Cadastro local/perfil por zona não publicado")
                status="OK_CONTROLES" if checks and all(x["status"] in ("OK","OK_COM_EXCECOES") for x in checks) else "PENDENTE"
                report=dict(ano=year,uf=uf,status=status,componentes_origem=components,controles=checks,
                    observacao="Igualdade dos votos brutos por seção não certifica destinação judicial, votos válidos individuais ou identidade histórica. Categoria ausente permanece desconhecida. Diferenças de cobertura exigem verificar seções agregadas/não instaladas e leiaute da fonte.")
                (dest/"manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
                reports.append(report);print(year,uf,status,flush=True)
    summary=dict(recortes=len(reports),status="OK_CONTROLES" if reports and all(r["status"]=="OK_CONTROLES" for r in reports) else "PENDENTE",
        por_status=dict(Counter(r["status"] for r in reports)),controles=dict(Counter(c["status"] for r in reports for c in r["controles"])),recortes_detalhados=reports)
    (out/"manifest.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in summary.items() if k!="recortes_detalhados"},ensure_ascii=False),flush=True)
    return summary
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--data",type=Path,default=ROOT/"public_data");a.add_argument("--out",type=Path,required=True)
    a.add_argument("--ano",type=int,choices=YEARS,nargs="+",default=list(YEARS));a.add_argument("--uf",nargs="+");a.add_argument("--strict",action="store_true")
    args=a.parse_args();r=run(args.data,args.out,args.ano,args.uf)
    if args.strict and r["status"]!="OK_CONTROLES":raise SystemExit(1)
