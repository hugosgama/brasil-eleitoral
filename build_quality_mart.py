"""Materialize a quality mart from published snapshots, without modifying electoral facts."""
import argparse,csv,hashlib,json
from pathlib import Path
import duckdb
from national_coverage import GROUPS,YEARS,COMPONENTS,expected_ufs
from audit_section_grain import grouped,diff_sql,relation
from section_semantics import explain_zero_sections
ROOT=Path(__file__).resolve().parent
Z="ano eleicao turno cargo_id uf codigo_tse zona".split()
S=Z+["secao"]
P="cargo_id IN (6,7,8,13)"
RULES=[
 ("chave_apuracao_zona","apuracao_zona","zona","chave","P0","Unicidade e chave não nula"),
 ("chave_candidato_zona","candidatos_zona","zona/candidatura","chave","P0","Unicidade e chave não nula"),
 ("chave_partido_zona","partidos_zona","zona/partido","chave","P0","Unicidade e chave não nula"),
 ("chave_apuracao_secao","apuracao_secao","seção","chave","P0","Unicidade e chave não nula"),
 ("chave_votavel_secao","votos_secao_brutos","seção/número","chave","P0","Unicidade e chave não nula"),
 ("nominais_candidato_zona","candidatos_zona","zona","nominais_validos","P0","Soma de votos válidos de candidatos versus apuração"),
 ("nominais_partido_zona","partidos_zona","zona","nominais_validos","P0","Nominais partidários versus apuração proporcional"),
 ("legenda_partido_zona","partidos_zona","zona","legenda_validos","P0","Legenda válida versus apuração proporcional"),
 ("votos_brutos_zona","votos_secao_brutos","zona","total","P0","Votos brutos por seção versus total oficial da zona"),
 ("votos_brutos_secao","votos_secao_brutos","seção","categorias_brutas","P1","Diagnóstico: soma de categorias brutas, sem inferir validade"),
 ("secao_vs_zona_aptos","apuracao_secao","zona","aptos","P1","Aptos por seção versus zona"),
 ("secao_vs_zona_comparecimento","apuracao_secao","zona","comparecimento","P1","Comparecimento por seção versus zona"),
 ("secao_vs_zona_abstencoes","apuracao_secao","zona","abstencoes","P1","Abstenções por seção versus zona"),
 ("eleitores_locais_zona","apuracao_secao","zona cadastral","eleitores","P1","Eleitorado de locais versus perfil cadastral, primeiro turno"),
]
STATUS=[
 ("OK","Controle executado com igualdade e cobertura"),("DIVERGENTE","Valores ou chaves divergentes"),
 ("SEM_REFERENCIA","Componente ou fonte indisponível ou não aprovado"),("SEM_DADOS","Consulta sem chaves; não é aprovação"),
 ("ERRO_TECNICO","Falha de processamento"),("NAO_APLICAVEL","Fora do universo"),
 ("SEM_VOTACAO","Chave somente na referência"),("SEM_APURACAO","Chave somente no observado"),
 ("MEDIDA_AUSENTE","Medida nula/desconhecida"),("CHAVE_DUPLICADA","Mais de um registro na chave"),
 ("CHAVE_INVALIDA","Chave nula ou vazia"),("PENDENTE","Controle requer investigação"),
 ("SEM_VOTOS_DECLARADOS","Sem linha de votação e apuração com comparecimento e categorias brutas explicitamente zero"),("OK_COM_EXCECOES","Comparação aprovada com exceções de ausência documentadas")]
KEYS=dict(apuracao_zona=Z,candidatos_zona=Z+["candidato_id"],partidos_zona=Z+["numero_partido"],apuracao_secao=S,votos_secao_brutos=S+["numero"])
KEY_RULES=dict(zip(COMPONENTS,[x[0] for x in RULES[:5]]))
def lit(x):return "'"+str(x).replace("'","''")+"'"
def csvrel(p):return "read_csv("+lit(p)+",header=true,all_varchar=true)"
def paths(root,component):
    p=root/(component+".parquet")
    return [p] if p.is_file() else sorted((root/component).glob("zona_*.parquet"))
def read_json(p):return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
def key_query(rel,keys):
    k=",".join(keys)
    invalid=" OR ".join(f"{x} IS NULL OR trim(CAST({x} AS VARCHAR))=''" for x in keys)
    return f"""SELECT {k},COUNT(*)::HUGEINT observado,1::HUGEINT referencia,
    CASE WHEN {invalid} THEN 'CHAVE_INVALIDA' WHEN COUNT(*)>1 THEN 'CHAVE_DUPLICADA' ELSE 'OK' END status
    FROM {rel} GROUP BY {k}"""
def compare_query(a,b,keys,left,right,zero_absent=False):
    # Zero is accepted only when the reference is explicitly zero and
    # the source is a sparse valid candidate/party aggregate.
    q=diff_sql(grouped(a,keys,left),grouped(b,keys,right),keys)
    if zero_absent:
        return f"""SELECT {','.join(keys)},CASE WHEN status='SEM_VOTACAO' AND referencia=0 THEN 0 ELSE observado END observado,
        referencia,CASE WHEN status='SEM_VOTACAO' AND referencia=0 THEN 'OK' ELSE status END status FROM ({q})"""
    return q
def control(c,year,uf,rule,query=None,keys=(),evidence="",reason=""):
    if query is None:
        c.execute("INSERT INTO governanca.fato_execucao_regra VALUES (?,?,?,'SEM_REFERENCIA',NULL,NULL,NULL,NULL,?)",[year,uf,rule,reason]);return
    try:
        c.execute("CREATE OR REPLACE TEMP TABLE dq_check AS "+query)
        counts=dict(c.execute("SELECT status,COUNT(*) FROM dq_check GROUP BY status").fetchall())
        total=sum(counts.values());explained=counts.get("SEM_VOTOS_DECLARADOS",0);matched=counts.get("OK",0);ok=matched+explained;missing=sum(counts.get(k,0) for k in ("SEM_VOTACAO","SEM_APURACAO","MEDIDA_AUSENTE"))
        bad=total-ok-missing
        status="SEM_DADOS" if not total or not matched and total==explained else "OK_COM_EXCECOES" if total==ok and explained else "OK" if total==ok else "DIVERGENTE"
        key_json="CAST(to_json(struct_pack("+",".join(f"{k}:={k}" for k in keys)+")) AS VARCHAR)"
        c.execute(f"""INSERT INTO governanca.fato_ocorrencia
            SELECT ?,?,?,{key_json},status,CAST(observado AS HUGEINT),CAST(referencia AS HUGEINT),
                   CAST(observado AS HUGEINT)-CAST(referencia AS HUGEINT),?
            FROM dq_check WHERE status<>'OK'""",[year,uf,rule,evidence])
        c.execute("INSERT INTO governanca.fato_execucao_regra VALUES (?,?,?,?,?,?,?,?,?)",[year,uf,rule,status,total,ok,bad,missing,f"{explained} chaves sem votos declarados; observado permanece nulo" if explained else None])
    except Exception as e:
        c.execute("INSERT INTO governanca.fato_execucao_regra VALUES (?,?,?,'ERRO_TECNICO',NULL,NULL,NULL,NULL,?)",[year,uf,rule,str(e)[:500]])
    finally:c.execute("DROP TABLE IF EXISTS dq_check")
def add_reference_reports(c,data):
    p=data/"reconciliation_summary.csv"
    if p.is_file():
        c.execute(f"""INSERT INTO governanca.fato_conciliacao_perfil SELECT fonte,ano,nivel,teste,OK,DIVERGENTE,AUSENTE,SEM_REFERENCIA,NAO_APLICAVEL,status FROM {csvrel(p)}""")
    p=data/"results/summary.csv"
    if p.is_file():
        c.execute(f"""INSERT INTO governanca.fato_qualidade_historica SELECT ano,status,chaves_total,chaves_conciliadas,divergencias_nominais,divergencias_comparecimento,chaves_brutas_total,chaves_brutas_iguais,chaves_brutas_sem_referencia,medida_candidato,motivo FROM {csvrel(p)}""")
def registry(c,data,year,uf):
    pp=paths(data/"tse/candidaturas",f"cadastro_{year}_{uf}")
    if not pp:return
    # A party code/sigla is observed in candidatures, not certified historical continuity.
    c.execute(f"""INSERT INTO silver.dim_partido_pleito
        SELECT TRY_CAST(ano AS INTEGER),uf,TRY_CAST(eleicao AS BIGINT),CAST(numero_partido AS VARCHAR),
        CASE WHEN COUNT(DISTINCT partido)=1 THEN MIN(partido) END,COUNT(DISTINCT partido),COUNT(*)
        FROM {relation(pp)} WHERE numero_partido IS NOT NULL AND TRIM(CAST(numero_partido AS VARCHAR))<>'' GROUP BY 1,2,3,4""")
def run(data,out,years=YEARS,ufs=None,strict=False):
    data=data.resolve();out=out.resolve();out.mkdir(parents=True,exist_ok=True)
    db=out/"qualidade.duckdb"
    if db.exists():raise FileExistsError("Use diretório de saída novo")
    with duckdb.connect(str(db)) as c:
        c.execute("SET memory_limit='2GB'");c.execute("SET threads=2")
        c.execute((ROOT/"sql/quality_mart.sql").read_text())
        c.executemany("INSERT INTO silver.dim_ano VALUES (?,?)",[(y,"Municipal" if y%4==0 else "Geral") for y in years])
        c.executemany("INSERT INTO silver.dim_uf VALUES (?,?)",[(u,g) for g,us in GROUPS.items() for u in us])
        c.executemany("INSERT INTO silver.dim_componente VALUES (?,?)",[(x,"seção" if "secao" in x else "zona") for x in COMPONENTS])
        c.executemany("INSERT INTO governanca.dim_status VALUES (?,?)",STATUS)
        c.executemany("INSERT INTO governanca.dim_regra VALUES (?,?,?,?,?,?)",RULES)
        add_reference_reports(c,data)
        for y in years:
            for u in sorted(set(ufs) if ufs else {u for us in GROUPS.values() for u in us}):
                root=data/"explorer_detail"/str(y)/u;mf=root/"manifest.json"
                m=read_json(mf);rels={};applicable=u in expected_ufs(y)
                for comp in COMPONENTS:
                    p=paths(root,comp);status=m.get("componentes",{}).get(comp,{}).get("status","PENDENTE") if applicable else "NAO_APLICAVEL"
                    c.execute("INSERT INTO governanca.fato_cobertura VALUES (?,?,?,?,?,?,?)",[y,u,comp,applicable,status,len(p),str(mf.relative_to(data)) if mf.exists() else None])
                    if applicable and p and status.startswith("OK"):rels[comp]=relation(p)
                if not applicable:continue
                for recurso,src in m.get("fontes",{}).items():
                    if not isinstance(src,dict) or not src.get("url"):continue
                    url=src["url"];sha=src.get("sha256")
                    fid=hashlib.sha256((url+"\n"+(sha or "")).encode()).hexdigest()
                    c.execute("INSERT OR IGNORE INTO governanca.dim_fonte VALUES (?,?,?)",[fid,url,sha])
                    c.execute("INSERT OR IGNORE INTO governanca.ponte_fonte_recorte VALUES (?,?,?,?)",[y,u,recurso,fid])
                for p in sorted(root.glob("diagnostico_*.csv")):
                    with p.open(encoding="utf-8-sig",newline="") as f:
                        rows=[(str(p.relative_to(data)),i,y,u,json.dumps(r,ensure_ascii=False)) for i,r in enumerate(csv.DictReader(f),2)]
                    if rows:c.executemany("INSERT INTO governanca.fato_diagnostico_origem VALUES (?,?,?,?,?)",rows)
                registry(c,data,y,u)
                z=rels.get("apuracao_zona")
                if z:
                    c.execute(f"""INSERT INTO silver.dim_pleito_cargo
                    SELECT ano,uf,eleicao,turno,cargo_id,CASE WHEN COUNT(DISTINCT cargo)=1 THEN MIN(cargo) END,
                    COUNT(DISTINCT cargo) FROM {z} GROUP BY 1,2,3,4,5""")
                for comp,rule in KEY_RULES.items():
                    rel=rels.get(comp);k=KEYS[comp]
                    control(c,y,u,rule,key_query(rel,k) if rel else None,k,str(mf.relative_to(data)),"Componente não publicado/aprovado")
                def cmp(rule,left,right,k,lm,rm,zero=False,where=None):
                    if left and right and where:left=f"(SELECT * FROM {left} WHERE {where})";right=f"(SELECT * FROM {right} WHERE {where})"
                    query=compare_query(left,right,k,lm,rm,zero) if left and right else None
                    if query and rule=="votos_brutos_secao":query=explain_zero_sections(query,right,k,"SEM_VOTACAO")
                    control(c,y,u,rule,query,k,str(mf.relative_to(data)),"Componente não publicado/aprovado")
                cand=rels.get("candidatos_zona");party=rels.get("partidos_zona");raw=rels.get("votos_secao_brutos");sec=rels.get("apuracao_secao")
                cmp("nominais_candidato_zona",cand,z,Z,"votos","nominais_validos",True)
                cmp("nominais_partido_zona",party,z,Z,"nominais_validos","nominais_validos",True,P)
                cmp("legenda_partido_zona",party,z,Z,"legenda_validos","legenda_validos",True,P)
                cmp("votos_brutos_zona",raw,z,Z,"votos","total")
                cmp("votos_brutos_secao",raw,sec,S,"votos","brancos+nulos_brutos+nominais_brutos+legenda_bruta")
                for measure in ("aptos","comparecimento","abstencoes"):cmp("secao_vs_zona_"+measure,sec,z,Z,measure,measure)
                local=data/"sections"/f"secoes_{y}_{u}.csv";profile=data/"zones"/f"eleitorado_{y}.csv"
                k=["uf","codigo_tse","zona"]
                if local.is_file() and profile.is_file():
                    a=csvrel(local);b=f"(SELECT * FROM {csvrel(profile)} WHERE uf={lit(u)})"
                    cmp("eleitores_locais_zona",a,b,k,"CAST(eleitores AS BIGINT)","CAST(eleitores AS BIGINT)")
                else:control(c,y,u,"eleitores_locais_zona",reason="Cadastro local/perfil por zona não publicado")
                print(y,u,flush=True)
        # Aggregates use rule counts, not a weighted mix of electoral measures.
        c.execute("""CREATE TABLE gold.agg_qualidade_ano_uf AS SELECT ano,uf,COUNT(*) regras,
        COUNT(*) FILTER(WHERE status IN ('OK','OK_COM_EXCECOES')) aprovadas,COUNT(*) FILTER(WHERE status='OK_COM_EXCECOES') aprovadas_com_excecoes,COUNT(*) FILTER(WHERE status='DIVERGENTE') divergentes,
        COUNT(*) FILTER(WHERE status='SEM_REFERENCIA') sem_referencia,COUNT(*) FILTER(WHERE status='ERRO_TECNICO') erros_tecnicos,
        COUNT(*) FILTER(WHERE status='SEM_DADOS') sem_dados FROM governanca.fato_execucao_regra GROUP BY ano,uf""")
        c.execute("""CREATE TABLE gold.agg_cobertura_ano AS SELECT ano,componente,COUNT(*) FILTER(WHERE aplicavel) esperados,
        COUNT(*) FILTER(WHERE aplicavel AND starts_with(status_origem,'OK') AND arquivos>0) aprovados,
        COUNT(*) FILTER(WHERE aplicavel AND (NOT starts_with(status_origem,'OK') OR arquivos=0)) pendentes,
        COUNT(*) FILTER(WHERE NOT aplicavel) nao_aplicaveis FROM governanca.fato_cobertura GROUP BY ano,componente""")
        c.execute("""CREATE TABLE gold.fila_saneamento AS SELECT f.*,r.prioridade,r.componente,r.grao,r.medida,r.descricao,
        CASE WHEN f.status='ERRO_TECNICO' THEN 'Corrigir execução'
        WHEN f.status='SEM_REFERENCIA' THEN 'Obter fonte e validar cobertura'
        WHEN f.status='SEM_DADOS' THEN 'Verificar universo e chaves'
        ELSE 'Investigar chave e fonte; sem imputação' END acao
        FROM governanca.fato_execucao_regra f JOIN governanca.dim_regra r USING(regra) WHERE f.status NOT IN ('OK','OK_COM_EXCECOES')""")
        tables=c.execute("SELECT table_schema,table_name FROM information_schema.tables WHERE table_schema IN ('silver','gold','governanca') ORDER BY 1,2").fetchall()
        counts={}
        for layer,table in tables:
            name=f"{layer}.{table}";dest=out/layer;dest.mkdir(exist_ok=True)
            counts[name]=c.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            c.execute(f"COPY (SELECT * FROM {name}) TO ? (FORMAT PARQUET,COMPRESSION ZSTD)",[str(dest/(table+".parquet"))])
            if layer=="gold":c.execute(f"COPY (SELECT * FROM {name}) TO ? (FORMAT CSV,HEADER)",[str(dest/(table+".csv"))])
        stats=dict(c.execute("SELECT status,COUNT(*) FROM governanca.fato_execucao_regra GROUP BY status").fetchall())
    result=dict(status="OK_CONTROLES" if stats and set(stats)<={"OK","OK_COM_EXCECOES"} else "PENDENTE",regras_por_status=stats,tabelas=counts,
        observacao="Escopo doméstico 2018–2026; demais relatórios históricos e perfil são referências completas, não filtrados por --ano. Sem modificação dos fatos oficiais. Diagnóstico bruto não certifica votos válidos por seção.")
    (out/"manifest.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False),flush=True)
    if strict and result["status"]!="OK_CONTROLES":raise SystemExit(1)
    return result
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--data",type=Path,default=ROOT/"public_data");a.add_argument("--out",type=Path,required=True)
    a.add_argument("--ano",nargs="+",type=int,choices=YEARS,default=list(YEARS));a.add_argument("--uf",nargs="+",choices=sorted({u for us in GROUPS.values() for u in us}));a.add_argument("--strict",action="store_true")
    x=a.parse_args();run(x.data,x.out,x.ano,x.uf,x.strict)
