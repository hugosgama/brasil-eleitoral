"""Independent reconciliation mart. No changes to official source snapshots."""
import argparse,json
from collections import Counter
from pathlib import Path
import duckdb
from national_coverage import YEARS,expected_ufs,COMPONENTS,GROUPS
from audit_section_grain import columns,measure_available
from party_identity import equivalent_sql
from section_semantics import explain_zero_sections

ROOT=Path(__file__).resolve().parent
K="ano eleicao turno cargo_id uf".split()
Z=K+"codigo_tse zona".split()
S=Z+["secao"]
FILE={k:k+".parquet" for k in COMPONENTS}
PROPORTIONAL="cargo_id IN (6,7,8,13)"
def lit(s):return "'"+str(s).replace("'","''")+"'"
def read(paths):
    return "read_parquet(["+",".join(lit(p) for p in paths)+"],hive_partitioning=false,union_by_name=false)"
def read_json(path):
    if not path.exists():return {}
    return json.loads(path.read_text(encoding="utf-8"))
def group(rel,keys,measure,where="TRUE"):
    k=",".join(keys)
    return f"""SELECT {k},CASE WHEN COUNT({measure})=COUNT(*) AND MIN({measure})>=0 THEN SUM({measure})::BIGINT END valor,
        COUNT(*)::BIGINT linhas FROM {rel} WHERE {where} GROUP BY {k}"""
def compare(left,right,keys,test,unique_left=False,unique_right=False,zero_absent=False):
    fields=",".join(f"COALESCE(a.{k},b.{k}) AS {k}" for k in keys)
    join=" AND ".join(f"a.{k}=b.{k}" for k in keys)
    dup=(" OR a.linhas>1" if unique_left else "")+(" OR b.linhas>1" if unique_right else "")
    zero="a.linhas IS NULL AND b.valor=0 AND b.linhas=1" if zero_absent else "FALSE"
    return f"""SELECT {fields},{lit(test)} teste,CASE WHEN {zero} THEN 0 ELSE a.valor END observado,b.valor referencia,
        CASE WHEN {zero} THEN 0 ELSE a.valor-b.valor END diferenca,a.linhas linhas_observado,b.linhas linhas_referencia,
        CASE WHEN {zero} THEN 'OK' WHEN a.linhas IS NULL THEN 'SEM_OBSERVADO'
        WHEN b.linhas IS NULL THEN 'SEM_REFERENCIA'
        WHEN FALSE {dup} THEN 'CHAVE_DUPLICADA'
        WHEN a.valor IS NULL OR b.valor IS NULL THEN 'MEDIDA_AUSENTE_OU_INVALIDA'
        WHEN a.valor=b.valor THEN 'OK' ELSE 'DIVERGENTE' END status
        FROM ({left}) a FULL OUTER JOIN ({right}) b ON {join}"""
def source_paths(root,comp):
    p=root/FILE[comp]
    if comp!="votos_secao_brutos":return [p] if p.is_file() else []
    parts=sorted((root/comp).glob("zona_*.parquet"))
    if p.exists() and parts:raise ValueError("Representações sobrepostas: "+str(root))
    return [p] if p.is_file() else parts
def table(c,name,query):
    c.execute("CREATE OR REPLACE TABLE "+name+" AS "+query)
def export(c,name,out,layer):
    dest=out/layer/(name+".parquet");dest.parent.mkdir(parents=True,exist_ok=True)
    c.execute("COPY (SELECT * FROM "+name+") TO "+lit(dest)+" (FORMAT PARQUET,COMPRESSION ZSTD)")
def candidate_check(v,registry):
    # A candidate sequence identifies a candidacy in the election, not a person across years.
    # Registry scope is municipality for municipal offices and UF for other offices, BR/ZZ for president.
    # Collapse matching registry rows before returning one row per observed key.
    k=Z+["candidato_id"]
    fields=",".join("v."+x for x in k)
    join="""TRY_CAST(r.ano AS BIGINT)=v.ano AND TRY_CAST(r.eleicao AS BIGINT)=v.eleicao
        AND TRY_CAST(r.cargo_id AS BIGINT)=v.cargo_id AND TRY_CAST(r.candidato_id AS BIGINT)=v.candidato_id
        AND (r.uf=v.uf OR (v.cargo_id=1 AND r.uf IN ('BR','ZZ')))
        AND (v.cargo_id NOT IN (11,12,13) OR TRY_CAST(r.unidade_eleitoral AS BIGINT)=v.codigo_tse)"""
    equivalent=equivalent_sql("v.ano","v.partido","MIN(r.partido)","MIN(r.numero_partido)")
    return f"""WITH v AS (SELECT {','.join(k)},COUNT(*) linhas,MIN(candidato) candidato,
        MIN(partido) partido,COUNT(DISTINCT candidato) nomes,COUNT(DISTINCT partido) partidos FROM {v} GROUP BY {','.join(k)})
        SELECT {fields},v.linhas,v.candidato nome_voto,v.partido partido_voto,
        COUNT(r.candidato_id) pares_cadastro,MIN(r.candidato) nome_cadastro,MIN(r.partido) partido_cadastro,
        CASE WHEN v.linhas<>1 OR v.nomes<>1 OR v.partidos<>1 THEN 'CHAVE_OU_ATRIBUTO_AMBIGUO'
        WHEN COUNT(r.candidato_id)=0 THEN 'SEM_CADASTRO'
        WHEN COUNT(r.candidato_id)>1 THEN 'CADASTRO_AMBIGUO'
        WHEN v.candidato IS NULL OR v.partido IS NULL OR MIN(r.candidato) IS NULL OR MIN(r.partido) IS NULL THEN 'ATRIBUTO_AUSENTE'
        WHEN UPPER(TRIM(v.candidato))<>UPPER(TRIM(MIN(r.candidato))) THEN 'ATRIBUTO_DIVERGENTE'
        WHEN UPPER(TRIM(v.partido))<>UPPER(TRIM(MIN(r.partido))) AND {equivalent} THEN 'SIGLA_HISTORICA_EQUIVALENTE'
        WHEN UPPER(TRIM(v.partido))<>UPPER(TRIM(MIN(r.partido))) THEN 'ATRIBUTO_DIVERGENTE'
        ELSE 'OK' END status FROM v LEFT JOIN {registry} r ON {join}
        GROUP BY {fields},v.linhas,v.candidato,v.partido,v.nomes,v.partidos"""
def run(data,out,year,ufs=None):
    out.mkdir(parents=True,exist_ok=True);data=data.resolve()
    reports=[];expected=sorted(expected_ufs(year));selected=sorted(set(expected)&set(ufs)) if ufs else expected
    with duckdb.connect() as c:
        c.execute("SET memory_limit='2GB'");c.execute("SET threads=2")
        regions=[(uf,reg) for reg,us in GROUPS.items() for uf in us]
        c.execute("CREATE TABLE dim_uf (uf VARCHAR,regiao VARCHAR)")
        c.executemany("INSERT INTO dim_uf VALUES (?,?)",regions);export(c,"dim_uf",out,"silver")
        c.execute("CREATE TABLE dim_ano_eleitoral (ano INTEGER,tipo VARCHAR)")
        c.execute("INSERT INTO dim_ano_eleitoral VALUES (?,?)",[year,"Municipal" if year%4==0 else "Geral"])
        export(c,"dim_ano_eleitoral",out,"silver")
        coverage=[];all_zone=[];all_sec=[];all_registry=[];all_election=[];all_municipality=[];all_zone_dim=[];all_sec_dim=[]
        for uf in selected:
            root=data/"explorer_detail"/str(year)/uf;dest=out/"particoes"/uf
            m=read_json(root/"manifest.json");components=m.get("componentes",{})
            available={};errors=[];tests=[]
            for comp in COMPONENTS:
                status=components.get(comp,{}).get("status","SEM_MANIFESTO")
                try:
                    paths=source_paths(root,comp)
                    ok=status.startswith("OK") and bool(paths)
                    if ok:available[comp]=read(paths)
                    coverage.append((year,uf,comp,status,len(paths),"DISPONIVEL" if ok else "PENDENTE"))
                except Exception as e:
                    coverage.append((year,uf,comp,status,0,"ERRO_TECNICO"))
                    errors.append(str(e)[:350])
            def export_query(name,query,layer,collector=None):
                try:
                    table(c,name,query);export(c,name,dest,layer)
                    if collector is not None:collector.append(dest/layer/(name+".parquet"))
                    return True
                except Exception as e:errors.append(name+": "+str(e)[:350]);return False
            def control(test,left,right,keys,ul=False,ur=False):
                # A blocked comparison still enters the execution fact; no rows manufactured.
                if left is None or right is None:
                    tests.append((year,uf,test,"SEM_COMPONENTE_APROVADO",None));return None
                name="tmp_control"
                try:
                    query=compare(left,right,keys,test,ul,ur,test in ("nominais_candidato_zona","nominais_partido_zona","legenda_partido_zona"))
                    if test in ("brutos_vs_categorias_secao","identidade_secao_cargo") and sec:
                        query=explain_zero_sections(query,sec,keys,"SEM_OBSERVADO")
                    table(c,name,query)
                    n=c.execute("SELECT COUNT(*) FROM tmp_control").fetchone()[0]
                    bad,explained,matched=c.execute("SELECT COUNT(*) FILTER(WHERE status NOT IN ('OK','SEM_VOTOS_DECLARADOS')),COUNT(*) FILTER(WHERE status='SEM_VOTOS_DECLARADOS'),COUNT(*) FILTER(WHERE status='OK') FROM tmp_control").fetchone()
                    tests.append((year,uf,test,"SEM_CHAVES" if not n or not matched and not bad else "DIVERGENTE" if bad else "OK_COM_EXCECOES" if explained else "OK",n))
                    return "SELECT * FROM tmp_control"
                except Exception as e:
                    tests.append((year,uf,test,"ERRO_TECNICO",None));errors.append(test+": "+str(e)[:350]);return None
            zone=available.get("apuracao_zona");sec=available.get("apuracao_secao");votes=available.get("votos_secao_brutos")
            cand=available.get("candidatos_zona");party=available.get("partidos_zona")
            if zone:
                export_query("dim_eleicao_cargo_turno",f"SELECT DISTINCT {','.join(K)},cargo FROM {zone}","silver",all_election)
                export_query("dim_municipio_pleito",f"SELECT DISTINCT ano,uf,codigo_tse,municipio FROM {zone}","silver",all_municipality)
                export_query("dim_zona_pleito",f"SELECT DISTINCT ano,eleicao,turno,uf,codigo_tse,zona FROM {zone}","silver",all_zone_dim)
            if sec:
                export_query("dim_secao_pleito",f"SELECT DISTINCT ano,eleicao,turno,uf,codigo_tse,zona,secao FROM {sec}","silver",all_sec_dim)
            def g(rel,keys,measure,where="TRUE"):return group(rel,keys,measure,where) if rel else None
            for level,collector in [("zona",all_zone),("secao",all_sec)]:
                names=[]
                if level=="zona":
                    specs=[("nominais_candidato_zona",g(cand,Z,"votos"),g(zone,Z,"nominais_validos"),Z,False,True),
                           ("nominais_partido_zona",g(party,Z,"nominais_validos",PROPORTIONAL),g(zone,Z,"nominais_validos",PROPORTIONAL),Z,False,True),
                           ("legenda_partido_zona",g(party,Z,"legenda_validos",PROPORTIONAL),g(zone,Z,"legenda_validos",PROPORTIONAL),Z,False,True),
                           ("brutos_secao_total_zona",g(votes,Z,"votos"),g(zone,Z,"total"),Z,False,True)]
                    for measure in ("aptos","comparecimento","abstencoes","brancos","nulos","nominais_validos","legenda_validos","nao_instaladas"):
                        if measure in ("nao_instaladas","nulos","nominais_validos","legenda_validos") and sec and zone and (not measure_available(c,sec,measure) or not measure_available(c,zone,measure)):
                            tests.append((year,uf,"apuracao_secao_zona_"+measure,"MEDIDA_NAO_DISPONIVEL",None))
                            continue
                        specs.append(("apuracao_secao_zona_"+measure,g(sec,Z,measure),g(zone,Z,measure),Z,False,True))
                else:
                    specs=[("brutos_vs_categorias_secao",g(votes,S,"votos"),g(sec,S,"brancos+nulos_brutos+nominais_brutos+legenda_bruta"),S,False,True),
                           ("identidade_secao_cargo",g(votes,S,"1"),g(sec,S,"1"),S,False,True)]
                    # Identity compares presence, not number of candidate rows.
                    if votes and sec:
                        specs[-1]=("identidade_secao_cargo",f"SELECT DISTINCT {','.join(S)},1 valor,1 linhas FROM {votes}",
                                   f"SELECT {','.join(S)},1 valor,COUNT(*) linhas FROM {sec} GROUP BY {','.join(S)}",S,False,True)
                for i,(test,left,right,keys,ul,ur) in enumerate(specs):
                    q=control(test,left,right,keys,ul,ur)
                    if q:
                        name=f"control_{level}_{i}";table(c,name,q);names.append(name)
                if names:export_query("fato_conciliacao_"+level," UNION ALL ".join("SELECT * FROM "+n for n in names),"governanca",collector)
                for name in names:c.execute("DROP TABLE "+name)
            regroot=data/"tse/candidaturas"
            regmanifest=read_json(regroot/f"manifest_{year}.json")
            regpaths=[p for p in (regroot/f"cadastro_{year}_{u}.parquet" for u in (uf,"BR","ZZ")) if p.exists()]
            if cand and regpaths and regmanifest.get("status")=="VALIDACAO_CADASTRAL_OK":
                ok=export_query("fato_integridade_candidatura_zona",candidate_check(cand,read(regpaths)),"governanca",all_registry)
                if ok:
                    n,bad=c.execute("SELECT COUNT(*),COUNT(*) FILTER(WHERE status NOT IN ('OK','SIGLA_HISTORICA_EQUIVALENTE')) FROM fato_integridade_candidatura_zona").fetchone()
                    tests.append((year,uf,"integridade_candidatura_zona","DIVERGENTE" if bad else "OK" if n else "SEM_CHAVES",n))
                else:tests.append((year,uf,"integridade_candidatura_zona","ERRO_TECNICO",None))
            else:tests.append((year,uf,"integridade_candidatura_zona","SEM_COMPONENTE_APROVADO",None))
            reports.append(dict(ano=year,uf=uf,erros=errors,testes=tests));print(year,uf,len(errors),flush=True)
            for error in errors:print("ERRO_TECNICO",year,uf,error,flush=True)
        c.execute("CREATE TABLE fato_cobertura_componente (ano INTEGER,uf VARCHAR,componente VARCHAR,status_origem VARCHAR,arquivos INTEGER,status VARCHAR)")
        if coverage:c.executemany("INSERT INTO fato_cobertura_componente VALUES (?,?,?,?,?,?)",coverage)
        export(c,"fato_cobertura_componente",out,"governanca")
        c.execute("CREATE TABLE fato_execucao_controle (ano INTEGER,uf VARCHAR,teste VARCHAR,status VARCHAR,chaves BIGINT)")
        executions=[t for r in reports for t in r["testes"]]
        if executions:c.executemany("INSERT INTO fato_execucao_controle VALUES (?,?,?,?,?)",executions)
        export(c,"fato_execucao_controle",out,"governanca")
        for name,paths in (("dim_eleicao_cargo_turno",all_election),("dim_municipio_pleito",all_municipality),("dim_zona_pleito",all_zone_dim),("dim_secao_pleito",all_sec_dim)):
            if paths:table(c,name,f"SELECT DISTINCT * FROM {read(paths)}");export(c,name,out,"silver")
        regpaths=sorted((data/"tse/candidaturas").glob(f"cadastro_{year}_*.parquet"))
        if regpaths:
            try:
                reg=read(regpaths)
                table(c,"dim_partido_pleito",f"""SELECT ano,eleicao,numero_partido,CASE WHEN COUNT(DISTINCT partido)=1 THEN MIN(partido) END partido,
                    COUNT(DISTINCT partido) variantes_sigla,COUNT(*) candidaturas
                    FROM {reg} GROUP BY ano,eleicao,numero_partido""")
                export(c,"dim_partido_pleito",out,"silver")
                table(c,"ponte_candidatura_partido_pleito",f"""SELECT DISTINCT ano,eleicao,uf,unidade_eleitoral,cargo_id,candidato_id,numero,numero_partido,partido,candidato
                    FROM {reg}""")
                export(c,"ponte_candidatura_partido_pleito",out,"silver")
            except Exception as e:reports.append(dict(ano=year,uf="BR",erros=[str(e)[:350]],testes=[]))
        # Aggregate audit keys, not votes across tests, offices, or rounds.
        for level,paths in (("zona",all_zone),("secao",all_sec),("candidatura",all_registry)):
            if not paths:continue
            src=read(paths);test="teste" if level!="candidatura" else "'integridade_candidatura_zona' AS teste"
            for grain,keys in (("municipio",K+["codigo_tse"]),("uf",K)):
                name=f"agg_qualidade_{level}_{grain}"
                table(c,name,f"""SELECT {','.join(keys)},{test},status,COUNT(*)::BIGINT chaves
                    FROM {src} GROUP BY ALL""")
                export(c,name,out,"gold")
        table(c,"agg_cobertura_uf","SELECT ano,uf,COUNT(*) componentes_esperados,COUNT(*) FILTER(WHERE status='DISPONIVEL') componentes_disponiveis FROM fato_cobertura_componente GROUP BY ano,uf")
        export(c,"agg_cobertura_uf",out,"gold")
        table(c,"agg_execucao_controle_uf","SELECT ano,uf,status,COUNT(*) testes FROM fato_execucao_controle GROUP BY ano,uf,status")
        export(c,"agg_execucao_controle_uf",out,"gold")
    counts=Counter(t[3] for r in reports for t in r["testes"])
    errors=sum(len(r["erros"]) for r in reports)
    manifest=dict(ano=year,ufs=selected,ufs_esperadas=expected,recorte_completo=set(selected)==set(expected),testes_por_status=dict(counts),
                  erros_tecnicos=errors,status="ERRO_TECNICO" if errors else "PENDENTE" if not counts or not set(counts)<={"OK","OK_COM_EXCECOES"} or any(x[-1]!="DISPONIVEL" for x in coverage) else "OK_CONTROLES_EXECUTADOS",
                  observacao="Não certifica votos individuais, histórico pessoal ou comparações não disponíveis. Contagens de chaves não são contagens de eleitores.",relatorios=reports)
    (out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in manifest.items() if k!="relatorios"},ensure_ascii=False),flush=True)
    return manifest
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--data",type=Path,default=ROOT/"public_data");a.add_argument("--out",type=Path,required=True)
    a.add_argument("--ano",type=int,choices=YEARS,required=True);a.add_argument("--uf",nargs="+");a.add_argument("--strict",action="store_true")
    x=a.parse_args();m=run(x.data,x.out,x.ano,x.uf)
    if m["erros_tecnicos"] or (x.strict and m["status"]!="OK_CONTROLES_EXECUTADOS"):raise SystemExit(1)
