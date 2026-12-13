"""Register and materialize a medallion without duplicating or moving public snapshots."""
import argparse,csv,json,os,re
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RULES=json.loads((ROOT/"lakehouse/rules.json").read_text(encoding="utf-8"))
LAYERS=("bronze","silver","gold","governanca")
def classify(path):
    path=str(path).replace("\\","/")
    for rule in RULES:
        if re.search(rule["pattern"],path):
            return rule
    raise ValueError("Arquivo sem classificação: "+path)
def quote(value):return "'"+str(value).replace("'","''")+"'"
def ident(value):return '"'+value.replace('"','""')+'"'
def write_csv(path,rows,fields):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def relative_link(source,target):
    # Links do not grant ownership of a second copy; never overwrite a real file.
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.is_symlink():
        if target.resolve()==source.resolve():return
        target.unlink()
    elif target.exists():raise FileExistsError(target)
    target.symlink_to(os.path.relpath(source.resolve(),target.parent.resolve()))
def quality(path,rule,public):
    """Return provenance of quality evidence, not a new certification."""
    s=path.as_posix();year=re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)",s)
    y=year.group() if year else None
    f=None;component=None
    if s.startswith("explorer_detail/"):
        f=public/Path(*path.parts[:3])/"manifest.json"
        component="votos_secao_brutos" if "votos_secao_brutos" in s else path.stem
    elif s.startswith("national_detail/"):
        f=public/Path(*path.parts[:2])/"manifest.json";component=path.stem.replace("_uf","")
    elif s.startswith("results/") and y:f=public/"results"/f"manifest_{y}.json"
    elif s.startswith("tse/turnos/"):f=public/Path(*path.parts[:4])/"manifest.json"
    elif s.startswith("tse/candidaturas/") and y:f=public/"tse/candidaturas"/f"manifest_{y}.json"
    elif s.startswith("tse/apuracao/") and y:f=public/"tse/apuracao"/f"manifest_{y}.json"
    elif s.startswith(("zones/","sections/")) and y:f=public/path.parts[0]/f"manifest_{y}.json"
    elif s.startswith("rio/"):f=public/"rio/manifest.json"
    elif s.startswith("maps/"):f=public/"maps/manifest.json"
    elif s.startswith("context/"):f=public/"context"/f"{path.stem}_manifest.json"
    elif s in ("perfil.csv","eleitorado_municipal.csv","populacao.csv"):f=public/"reconciliation_summary.csv"
    if rule["layer"]=="governanca":return "EVIDENCIA", ""
    if not f or not f.is_file():return "SEM_MANIFESTO_ESPECIFICO",""
    ref=f.relative_to(public).as_posix()
    if f.suffix!=".json":return "CONSULTAR_RELATORIO",ref
    m=json.loads(f.read_text(encoding="utf-8"))
    if isinstance(m,list):
        matches=[x for x in m if isinstance(x,dict) and x.get("arquivo")==path.name]
        return ("INVENTARIADO_COM_HASH" if len(matches)==1 and matches[0].get("sha256") else "CONSULTAR_MANIFESTO_LISTA"),ref
    if not isinstance(m,dict):return "FORMATO_MANIFESTO_NAO_SUPORTADO",ref
    if s.startswith("national_detail/"):
        c=m.get("componentes",{}).get(component,{})
        return ("PARCIAL" if c.get("pendentes") else "COBERTURA_COMPONENTE_REGISTRADA" if c.get("ufs") else "SEM_STATUS"),ref
    if component and s.startswith("explorer_detail/"):
        return m.get("componentes",{}).get(component,{}).get("status","INDICE_SEM_CERTIFICACAO"),ref
    return m.get("status","SEM_STATUS"),ref
def build(public,out,bronze=None,materialize=False,db=None):
    public=public.resolve();out=out.resolve()
    if public==out or public in out.parents:raise ValueError("Saída não pode ficar em public_data")
    rows=[];groups=defaultdict(list)
    for p in sorted(public.rglob("*")):
        if not p.is_file():continue
        rel=p.relative_to(public);r=classify(rel)
        status,evidence=quality(rel,r,public)
        row=dict(camada=r["layer"],tabela=r["table"],arquivo=rel.as_posix(),bytes=p.stat().st_size,
                 tratamento=r["treatment"],status_origem=status,evidencia=evidence)
        rows.append(row);groups[(r["layer"],r["table"],p.suffix)].append(p)
        if materialize:relative_link(p,out/r["layer"]/r["table"]/rel)
    if bronze and bronze.is_dir():
        for p in sorted(bronze.rglob("*")):
            if not p.is_file():continue
            rel=p.relative_to(bronze)
            rows.append(dict(camada="bronze",tabela="arquivos_originais",arquivo=rel.as_posix(),bytes=p.stat().st_size,
                        tratamento="Original preservado ou metadado de ingestão",status_origem="BRONZE_LOCAL",evidencia=""))
            if materialize:relative_link(p,out/"bronze"/"arquivos_originais"/rel)
    fields="camada tabela arquivo bytes tratamento status_origem evidencia".split()
    for layer in LAYERS:write_csv(out/layer/"catalog.csv",[r for r in rows if r["camada"]==layer],fields)
    manifest=dict(arquivos_publicados=sum(r["camada"]!="bronze" for r in rows),
                  arquivos_por_camada=dict(Counter(r["camada"] for r in rows)),
                  classificacao="OK",observacao="Camada indica tratamento, não aprovação; Gold parcial não é total nacional. Bronze contém apenas originais locais existentes.")
    (out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    if db:
        import duckdb
        # Every view keeps the source family separate; never combine historical/turn/zone overlaps.
        # Build a fresh database to avoid stale views.
        db=Path(db);db.parent.mkdir(parents=True,exist_ok=True)
        if db.exists():raise FileExistsError("Use um novo arquivo DuckDB: "+str(db))
        with duckdb.connect(str(db)) as con:
            for layer in LAYERS:con.execute("CREATE SCHEMA "+ident(layer))
            manifest["views_criadas"]=[]
            for (layer,table,suffix),paths in sorted(groups.items()):
                if layer=="governanca" or suffix not in (".csv",".parquet"):continue
                names="["+",".join(quote(p) for p in paths)+"]"
                if suffix==".parquet":query=f"read_parquet({names},union_by_name=false,hive_partitioning=false)"
                else:query=f"read_csv({names},header=true,all_varchar=true,union_by_name=false)"
                view=ident(layer)+"."+ident(table)
                try:
                    con.execute(f"CREATE VIEW {view} AS SELECT * FROM {query}")
                    con.execute(f"DESCRIBE SELECT * FROM {view}")
                    manifest["views_criadas"].append(layer+"."+table)
                except duckdb.Error as e:
                    manifest.setdefault("views_pendentes",[]).append(dict(camada=layer,tabela=table,motivo=str(e)[:400]))
            for layer in LAYERS:
                con.execute(f"CREATE TABLE {ident(layer)}.catalogo AS SELECT * FROM read_csv({quote(out/layer/'catalog.csv')},header=true,all_varchar=true)")
        manifest["status_views"]="PENDENTE" if manifest.get("views_pendentes") else "OK"
        (out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(manifest,ensure_ascii=False),flush=True);return manifest
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--public",type=Path,default=ROOT/"public_data");a.add_argument("--out",type=Path,default=ROOT/"data/lakehouse")
    a.add_argument("--bronze",type=Path,default=ROOT/"data/bronze");a.add_argument("--materialize",action="store_true");a.add_argument("--db",type=Path);x=a.parse_args()
    build(x.public,x.out,x.bronze,x.materialize,x.db)
