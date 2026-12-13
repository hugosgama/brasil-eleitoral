"""Auditoria de contratos publicados. Inventário não equivale a aprovação semântica."""
import argparse,csv,json,re,hashlib
from collections import Counter,defaultdict
from pathlib import Path
from datetime import datetime,timezone
import duckdb
import pyarrow.parquet as pq
from audit_project import run as release_audit
from party_identity import equivalent_sql
from schema_evidence import validate as validate_evidence,drift_compatible,VERSION as EVIDENCE_VERSION

ROOT=Path(__file__).resolve().parent
K="ano eleicao turno cargo_id uf".split()
Z=K+"codigo_tse zona".split()
S=Z+["secao"]
M="aptos comparecimento abstencoes brancos nulos nominais_validos legenda_validos".split()
REG="ano eleicao uf unidade_eleitoral cargo_id candidato_id".split()
NUM=set("ano eleicao turno cargo_id codigo_tse zona secao candidato_id numero numero_partido eleitores votos aptos comparecimento abstencoes brancos nulos nominais_validos legenda_validos total nao_instaladas eleitores_secoes_nao_instaladas nulos_brutos nominais_brutos legenda_bruta candidaturas domicilios local".split())
def spec(keys, measures=(), labels=(), optional=()):
    return dict(keys=list(keys),measures=list(measures),labels=list(labels),optional=list(optional))
def family(rel):
    s=str(rel).replace("\\","/")
    s=re.sub(r"/(?:19|20)\d{2}/","/ANO/",s)
    s=re.sub(r"/[A-Z]{2}/","/UF/",s)
    s=re.sub(r"(?<=_)(?:19|20)\d{2}(?=[_./])","ANO",s)
    s=re.sub(r"(?<=_)[A-Z]{2}(?=[_.])","UF",s)
    return re.sub(r"zona_\d+\.parquet$","zona_N.parquet",s)
def contract(rel):
    f=family(rel)
    if f.startswith("explorer_detail/"):
        name=Path(f).name
        specs={
          "apuracao_zona.parquet":spec(Z,M+["total"],["municipio","cargo"],["nao_instaladas"]),
          "candidatos_zona.parquet":spec(Z+["candidato_id"],["votos"],["municipio","cargo","candidato","partido"]),
          "partidos_zona.parquet":spec(Z+["numero_partido"],["nominais_validos","legenda_validos"],["municipio","cargo","partido"]),
          "apuracao_secao.parquet":spec(S,["aptos","comparecimento","abstencoes"],["municipio","cargo"],["brancos","nulos_brutos","nominais_brutos","legenda_bruta","nominais_validos","legenda_validos","nulos","nao_instaladas"]),
          "votos_secao_brutos.parquet":spec(S+["numero"],["votos"],["municipio","cargo","candidato_id","nome_votavel","partido"]),
          "zona_N.parquet":spec(S+["numero"],["votos"],["municipio","cargo","candidato_id","nome_votavel","partido"]),
          "indice_zonas.parquet":spec(["ano","eleicao","turno","uf","codigo_tse","zona"],labels=["municipio"]),
          "indice_secoes.parquet":spec(["ano","eleicao","turno","uf","codigo_tse","zona","secao"],labels=["municipio"]),
          "indice_secoes_apuracao.parquet":spec(["ano","eleicao","turno","uf","codigo_tse","zona","secao"],labels=["municipio"])}
        return specs.get(name)
    if f.startswith("national_detail/") and f.endswith(".parquet"):
        name=Path(f).name
        if name=="apuracao_uf.parquet":return spec(K,M+["total"],["cargo"],["nao_instaladas"])
        if name=="votos_uf.parquet":return spec(K+["candidato_id"],["votos"],["cargo","candidato","partido"])
        if name=="partidos_uf.parquet":return spec(K+["numero_partido"],["nominais_validos","legenda_validos"],["cargo","partido"])
    if f.startswith("tse/candidaturas/cadastro_"):return spec(REG,labels=["numero","numero_partido","cargo","candidato","partido","situacao"])
    if f.startswith("tse/candidaturas/resumo_"):return spec(["ano","uf","cargo_id","cargo","partido"],["candidaturas"])
    if f.startswith("tse/apuracao/apuracao_") and f.endswith((".parquet",".csv")):
        regional=f.endswith(".parquet")
        return spec(K+(["codigo_tse"] if regional else []),M,["cargo"]+(["municipio"] if regional else []),["eleitores_secoes_nao_instaladas"])
    if (f.startswith("results/") or f.startswith("tse/turnos/")) and f.endswith(".parquet"):
        name=Path(f).name
        municipal=not name.startswith(("votos_uf_","apuracao_uf_"))
        keys=K+(["codigo_tse"] if municipal else [])
        labels=["cargo"]+(["municipio"] if municipal else [])
        if name.startswith("votos_"):return spec(keys+["candidato_id"],["votos"],labels+["candidato","partido"])
        if name.startswith("apuracao_"):return spec(keys,M,labels,["eleitores_secoes_nao_instaladas"])
    exact={
      "nacional.csv":spec(["ano"],["eleitores"],["tipo","fonte_url"]),
      "perfil.csv":spec(["ano","uf","dimensao","categoria"],["eleitores"]),
      "eleitorado_municipal.csv":spec(["ano","uf","codigo_tse"],["eleitores"],["municipio"]),
      "municipios.csv":spec(["codigo_ibge"],labels=["municipio","fonte","sha256"]),
      "crosswalk.csv":spec(["uf","codigo_tse"],labels=["codigo_ibge","fonte","sha256"]),
      "populacao.csv":spec(["ano","territorio","indicador"],["valor"],["referencia"]),
      "context/ibge.csv":spec(["ano","nivel","codigo","indicador"],["valor"],["nome","unidade","fonte"]),
      "context/isp.csv":spec(["ano","codigo","indicador"],["valor"],["unidade","fonte"]),
      "rio/ap.csv":spec(["codigo"],["valor","domicilios"],["nome","ap","ra"]),
      "rio/ra.csv":spec(["codigo"],["valor","domicilios"],["nome","ap","ra"]),
      "rio/bairro.csv":spec(["codigo"],["valor","domicilios"],["nome","ap","ra"]),
      "zones/eleitorado_ANO.csv":spec(["ano","uf","codigo_tse","zona"],["eleitores"],["municipio"]),
      "zones/perfil_ANO_UF.csv":spec(["ano","uf","codigo_tse","zona","dimensao","categoria"],["eleitores"]),
      "sections/secoes_ANO_UF.csv":spec(["ano","uf","codigo_tse","zona","secao"],["eleitores"],["municipio","local","nome_local"]),
      "national_detail/cobertura.csv":spec(["ano","uf"],labels=["regiao","status","apuracao_zona","candidatos_zona","partidos_zona","apuracao_secao","votos_secao_brutos"]),
      "tse/catalogo_integral.csv":spec(["id_recurso"],labels=["ano","dataset","recurso","tipo","formato","url","status"]),
      "reconciliation_summary.csv":spec(["fonte","ano","nivel","teste"],labels=["OK","DIVERGENTE","AUSENTE","SEM_REFERENCIA","NAO_APLICAVEL","status"]),
    }
    return exact.get(f)
def q(s):return '"'+s.replace('"','""')+'"'
def lit(s):return "'"+str(s).replace("'","''")+"'"
def readrel(p):
    return ("read_parquet("+lit(p)+", hive_partitioning=false)" if p.suffix==".parquet" else
            "read_csv("+lit(p)+",header=true,all_varchar=true,auto_detect=true,sample_size=-1)")
def inspect(c,p,rel):
    r={"arquivo":str(rel),"familia":family(rel),"formato":p.suffix,"bytes":p.stat().st_size,"problemas":[]}
    errors=r["problemas"];obj=None
    if p.suffix==".parquet":
        pf=pq.ParquetFile(p)
        r["linhas"]=pf.metadata.num_rows
        r["schema"]={field.name:str(field.type) for field in pf.schema_arrow}
        if len(r["schema"])!=len(pf.schema_arrow):errors.append("COLUNAS_DUPLICADAS")
    elif p.suffix==".csv":
        with p.open(encoding="utf-8-sig",newline="") as stream:
            rows=csv.reader(stream,strict=True); header=next(rows,[])
            r["schema"]={x:"csv_text" for x in header}
            if not header or any(not x.strip() for x in header) or len(header)!=len(set(header)):errors.append("CABECALHO_INVALIDO")
            r["linhas"]=bad=0
            for row in rows:
                r["linhas"]+=1;bad+=len(row)!=len(header)
            if bad:errors.append(f"LINHAS_COM_LARGURA_INVALIDA:{bad}")
    elif p.suffix in (".json",".geojson"):
        obj=json.loads(p.read_text(encoding="utf-8-sig"))
        r["schema"]={k:type(v).__name__ for k,v in obj.items()} if isinstance(obj,dict) else {"$":type(obj).__name__}
        if p.suffix==".geojson":
            if not isinstance(obj,dict) or obj.get("type")!="FeatureCollection" or not isinstance(obj.get("features"),list):
                errors.append("GEOJSON_INVALIDO")
            else:
                r["linhas"]=len(obj["features"])
                for feat in obj["features"]:
                    if not isinstance(feat,dict) or feat.get("type")!="Feature" or not isinstance(feat.get("properties"),dict) or not isinstance(feat.get("geometry"),dict):
                        errors.append("FEATURE_INVALIDA");break
        if isinstance(obj,dict):r["status_origem"]=obj.get("status")
    else:
        r["schema"]={};errors.append("FORMATO_NAO_SUPORTADO")
    s=contract(rel)
    if s and p.suffix in (".csv",".parquet"):
        required=set(s["keys"]+s["measures"]+s["labels"])
        missing=sorted(required-set(r["schema"]))
        if missing:errors.append("COLUNAS_AUSENTES:"+",".join(missing))
        if not missing and not errors:
            relation=readrel(p)
            keys=s["keys"]
            nonempty=[f"({q(k)} IS NULL OR TRIM(CAST({q(k)} AS VARCHAR))='')" for k in keys]
            # CSV codes can contain leading zeros; check convertibility, never rewrite them.
            measures=s["measures"]+[m for m in s["optional"] if m in r["schema"]]
            invalid=[f"({q(m)} IS NOT NULL AND (TRY_CAST({q(m)} AS DOUBLE) IS NULL OR NOT isfinite(TRY_CAST({q(m)} AS DOUBLE)) OR TRY_CAST({q(m)} AS DOUBLE)<0))" for m in measures]
            numeric=[f"(TRY_CAST({q(k)} AS BIGINT) IS NULL OR NOT regexp_full_match(TRIM(CAST({q(k)} AS VARCHAR)), '-?[0-9]+'))" for k in keys if k in NUM]
            if "turno" in keys:numeric.append("TRY_CAST(turno AS BIGINT) NOT IN (1,2)")
            if "ano" in keys:numeric.append("TRY_CAST(ano AS BIGINT) NOT BETWEEN 1933 AND 2026")
            for k in ("zona","secao"):
                if k in keys:numeric.append(f"TRY_CAST({k} AS BIGINT)<=0")
            conditions={"chaves_vazias":nonempty,"codigos_invalidos":numeric,"medidas_invalidas":invalid,
                        "medidas_obrigatorias_ausentes":[f"{q(m)} IS NULL" for m in s["measures"]]}
            expr=[f"COUNT(*) FILTER(WHERE {' OR '.join(v)})" for v in conditions.values() if v]
            names=[k for k,v in conditions.items() if v]
            values=c.execute("SELECT "+",".join(expr)+" FROM "+relation).fetchone() if expr else []
            r["controles"]=dict(zip(names,values))
            dup=c.execute("SELECT COUNT(*) FROM (SELECT "+",".join(map(q,keys))+" FROM "+relation+" GROUP BY ALL HAVING COUNT(*)>1)").fetchone()[0]
            r["controles"]["chaves_duplicadas"]=dup
            for k,v in r["controles"].items():
                if v:errors.append(f"{k}:{v}")
            if p.suffix==".parquet":
                # Explicit logical typing: no implicit numeric strings in measures.
                for m in measures:
                    if not re.match(r"^(u?int|double|float|decimal)",r["schema"][m]):
                        errors.append("TIPO_MEDIDA:"+m+":"+r["schema"][m])
        r["contrato"]=s
    ev=validate_evidence(r["familia"],r["schema"],obj)
    if ev is not None:
        errors.extend(ev);r["contrato_evidencia"]=EVIDENCE_VERSION
    r["status"]="DIVERGENTE" if errors else "CONTRATO_OK" if s else "CONTRATO_EVIDENCIA_OK" if ev is not None else "INVENTARIADO_SEM_CONTRATO"
    r["fingerprint"]=hashlib.sha256(json.dumps(r["schema"],sort_keys=True).encode()).hexdigest()
    return r

def reconcile(c,data):
    checks=[]
    def check(name,sql,**meta):
        try:
            count=c.execute(sql).fetchone()[0]
            checks.append(dict(teste=name,status="OK" if count==0 else "DIVERGENTE",diferencas=count,**meta))
        except Exception as exc:
            checks.append(dict(teste=name,status="ERRO_TECNICO",tipo=type(exc).__name__,**meta))
    def csvrel(name):return readrel(data/name)
    def diff(left,right):return f"SELECT COUNT(*) FROM (({left} EXCEPT ALL {right}) UNION ALL ({right} EXCEPT ALL {left}))"
    n=csvrel("nacional.csv"); m=csvrel("eleitorado_municipal.csv"); p=csvrel("perfil.csv")
    check("perfil_margens_vs_municipal",diff(f"SELECT ano,uf,dimensao,SUM(CAST(eleitores AS BIGINT)) FROM {p} GROUP BY ALL",
        f"SELECT m.ano,m.uf,d.dimensao,SUM(CAST(m.eleitores AS BIGINT)) FROM {m} m JOIN (SELECT DISTINCT ano,dimensao FROM {p}) d USING(ano) GROUP BY ALL"))
    check("municipal_vs_nacional",diff(f"SELECT ano,SUM(CAST(eleitores AS BIGINT)) FROM {m} GROUP BY ano",
        f"SELECT ano,CAST(eleitores AS HUGEINT) FROM {n} WHERE ano IN (SELECT DISTINCT ano FROM {m})"))
    # municipios.csv is the 2022 census universe, not the current IBGE directory.
    # Boa Esperança do Norte was installed 2025-01-01 (IBGE). Do not invent a 2022 census record.
    temporal="w.uf='MT' AND w.codigo_tse='73709' AND w.codigo_ibge='5101837'"
    check("crosswalk_municipios_ibge",f"SELECT COUNT(*) FROM {csvrel('crosswalk.csv')} w LEFT JOIN {csvrel('municipios.csv')} i USING(codigo_ibge) WHERE i.codigo_ibge IS NULL AND NOT ({temporal})")
    count=c.execute(f"SELECT COUNT(*) FROM {csvrel('crosswalk.csv')} w LEFT JOIN {csvrel('municipios.csv')} i USING(codigo_ibge) WHERE i.codigo_ibge IS NULL AND ({temporal})").fetchone()[0]
    checks.append(dict(teste="crosswalk_municipio_pos_censo",status="OK",diferencas=0,excecoes_temporais=count,codigo_ibge="5101837",vigencia="2025-01-01",fonte="https://www.ibge.gov.br/cidades-e-estados/mt/boa-esperanca-do-norte.html"))
    check("populacao_municipios_ibge",f"SELECT COUNT(*) FROM {csvrel('populacao.csv')} p LEFT JOIN {csvrel('municipios.csv')} i ON p.territorio=i.codigo_ibge WHERE i.codigo_ibge IS NULL")
    for parent,child,k in [("ap","ra","ap"),("ra","bairro","ra")]:
        check("hierarquia_rio",diff(f"SELECT codigo,CAST(valor AS HUGEINT),CAST(domicilios AS HUGEINT) FROM {csvrel('rio/'+parent+'.csv')}",
            f"SELECT {k},SUM(CAST(valor AS HUGEINT)),SUM(CAST(domicilios AS HUGEINT)) FROM {csvrel('rio/'+child+'.csv')} GROUP BY {k}"),nivel=parent)
    for year in (2018,2020,2022,2024,2026):
        root=data/"explorer_detail"/str(year)
        for v in sorted(root.glob("*/candidatos_zona.parquet")):
            uf=v.parent.name
            regs=[p for p in (data/"tse/candidaturas").glob(f"cadastro_{year}_*.parquet") if p.stem.split("_")[-1] in (uf,"BR","ZZ")]
            if not regs:
                checks.append(dict(teste="voto_cadastro",status="SEM_REFERENCIA",ano=year,uf=uf));continue
            reg="read_parquet(["+",".join(lit(p) for p in regs)+"],hive_partitioning=false)"
            # Identify by official candidacy key in the same election, not by name.
            join="""TRY_CAST(r.ano AS BIGINT)=v.ano AND TRY_CAST(r.eleicao AS BIGINT)=v.eleicao
            AND TRY_CAST(r.cargo_id AS BIGINT)=v.cargo_id AND TRY_CAST(r.candidato_id AS BIGINT)=v.candidato_id
            AND (r.uf=v.uf OR (v.cargo_id=1 AND r.uf IN ('BR','ZZ')))
            AND (v.cargo_id NOT IN (11,12,13) OR TRY_CAST(r.unidade_eleitoral AS BIGINT)=v.codigo_tse)"""
            equivalent=equivalent_sql("v.ano","v.partido","r.partido","r.numero_partido")
            base=f"""WITH v AS (SELECT DISTINCT ano,eleicao,cargo_id,candidato_id,uf,codigo_tse,candidato,partido FROM {readrel(v)}),
            pairs AS (SELECT v.*,COUNT(r.candidato_id) n,
            COUNT(*) FILTER(WHERE r.candidato_id IS NOT NULL AND (r.partido IS NULL OR v.partido IS NULL OR (UPPER(TRIM(r.partido))<>UPPER(TRIM(v.partido)) AND NOT COALESCE({equivalent},FALSE)))) partido_diff,
            COUNT(*) FILTER(WHERE r.candidato_id IS NOT NULL AND UPPER(TRIM(r.partido))<>UPPER(TRIM(v.partido)) AND {equivalent}) sigla_historica,
            COUNT(*) FILTER(WHERE r.candidato_id IS NOT NULL AND UPPER(TRIM(r.candidato))<>UPPER(TRIM(v.candidato))) nome_diff
            FROM v LEFT JOIN {reg} r ON {join} GROUP BY ALL) """
            aliases=c.execute(base+"SELECT COUNT(*) FROM pairs WHERE n=1 AND sigla_historica>0").fetchone()[0]
            if aliases:checks.append(dict(teste="voto_cadastro_sigla_historica",status="OK",diferencas=0,equivalencias=aliases,ano=year,uf=uf))
            for label,condition in [("voto_cadastro_chave","n<>1"),("voto_cadastro_partido","n=1 AND partido_diff>0"),("voto_cadastro_nome_urna","n=1 AND nome_diff>0")]:
                check(label,base+"SELECT COUNT(*) FROM pairs WHERE "+condition,ano=year,uf=uf)
        reg_files=sorted((data/"tse/candidaturas").glob(f"cadastro_{year}_*.parquet"))
        summary=data/"tse/candidaturas"/f"resumo_{year}.csv"
        if reg_files and summary.exists():
            reg="read_parquet(["+",".join(lit(p) for p in reg_files)+"],hive_partitioning=false)"
            check("cadastro_vs_resumo",diff(f"SELECT CAST(ano AS VARCHAR),uf,CAST(cargo_id AS VARCHAR),cargo,partido,COUNT(*) FROM {reg} GROUP BY ALL",
               f"SELECT ano,uf,cargo_id,cargo,partido,CAST(candidaturas AS BIGINT) FROM {readrel(summary)}"),ano=year)
        else:checks.append(dict(teste="cadastro_vs_resumo",status="SEM_REFERENCIA",ano=year))
    return checks
def run(data,out):
    out.mkdir(parents=True,exist_ok=True);rows=[];drift=defaultdict(Counter);schemas=defaultdict(dict)
    with duckdb.connect() as c:
        c.execute("SET memory_limit='2GB'");c.execute("SET threads=2")
        for p in sorted(data.rglob("*")):
            if not p.is_file():continue
            rel=p.relative_to(data)
            try:r=inspect(c,p,rel)
            except Exception as exc:r=dict(arquivo=str(rel),familia=family(rel),status="ERRO_TECNICO",problemas=[type(exc).__name__])
            rows.append(r)
            if "fingerprint" in r:
                drift[r["familia"]][r["fingerprint"]]+=1
                schemas[r["familia"]][r["fingerprint"]]=r["schema"]
        checks=reconcile(c,data)
    groups=[dict(familia=f,variantes=dict(v),status="VARIANTES_VERSIONADAS" if drift_compatible(f,list(schemas[f].values())) else "DRIFT_NAO_VERSIONADO") for f,v in sorted(drift.items()) if len(v)>1]
    incompatible=sum(x["status"]=="DRIFT_NAO_VERSIONADO" for x in groups)
    # Variants are reported, not declared equivalent; absent contracts are not approved.
    (out/"inventario.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"variantes_schema.json").write_text(json.dumps(groups,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"conciliacao.json").write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding="utf-8")
    statuses=Counter(r["status"] for r in rows); cs=Counter(r["status"] for r in checks)
    report=dict(verificado_em=datetime.now(timezone.utc).isoformat(),arquivos=len(rows),status_arquivos=dict(statuses),
       familias=len(drift),familias_com_variantes=len(groups),variantes_incompativeis=incompatible,conciliacao=dict(cs),
       status="OK" if rows and not incompatible and set(statuses)<={"CONTRATO_OK","CONTRATO_EVIDENCIA_OK"} and set(cs)=={"OK"} else "PENDENTE",
       observacao="Inventário de snapshots, não de todos os recursos remotos catalogados; contratos de evidência validam estrutura, não aprovam dados de origem. Contratos não definidos e drift não versionado permanecem pendentes. Não altera nem publica fatos eleitorais.")
    (out/"manifest.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(report,flush=True)
    return report
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--data",type=Path,default=ROOT/"public_data");a.add_argument("--out",type=Path,required=True);a.add_argument("--strict",action="store_true");x=a.parse_args()
    report=run(x.data,x.out)
    if x.strict and report["status"]!="OK":raise SystemExit(1)
