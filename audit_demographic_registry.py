"""Auditoria independente: atributos declarados, sem inferir raça/gênero ou identidade."""
import argparse
from collections import Counter
import json
from pathlib import Path
import zipfile
import pandas as pd
import pipeline as p

ROOT = Path(__file__).resolve().parent
YEARS = (2018, 2020, 2022, 2024, 2026)
EMPTY = {"", "#NE", "#NE#", "#NULO", "#NULO#", "-1", "-3", "NÃO INFORMADO", "NAO INFORMADO", "NÃO DIVULGÁVEL", "NAO DIVULGAVEL"}
PROFILE = {"raca": ("DS_COR_RACA", "DS_RACA_COR"), "genero": ("DS_GENERO",),
           "identidade_genero": ("DS_IDENTIDADE_GENERO", "DS_IDENTIDADE_DE_GENERO")}
FIELDS = {"nome_urna":"NM_URNA_CANDIDATO", "nome_registro":"NM_CANDIDATO",
          "partido":"SG_PARTIDO", "numero_partido":"NR_PARTIDO", "nome_partido":"NM_PARTIDO",
          "numero":"NR_CANDIDATO", "cargo":"DS_CARGO", "situacao":"DS_SITUACAO_CANDIDATURA",
          "raca":"DS_COR_RACA", "genero":"DS_GENERO", "identidade_genero":"DS_IDENTIDADE_GENERO",
          "escolaridade":"DS_GRAU_INSTRUCAO", "ocupacao":"DS_OCUPACAO",
          "estado_civil":"DS_ESTADO_CIVIL", "nacionalidade":"DS_NACIONALIDADE",
          "reeleicao":"ST_REELEICAO", "federacao":"NM_FEDERACAO", "coligacao":"NM_COLIGACAO",
          "situacao_turno":"DS_SIT_TOT_TURNO", "situacao_julgamento":"DS_SITUACAO_JULGAMENTO"}
KEYS = ["ANO_ELEICAO","CD_ELEICAO","SG_UF","SG_UE","CD_CARGO","SQ_CANDIDATO"]

def category(value):
    if value is None: return "CAMPO_AUSENTE"
    v = str(value).strip().upper()
    return "NÃO INFORMADO" if v in EMPTY else v

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")

def profile(year, out):
    raw, url = p.download(ROOT, "perfil", year)
    raw, sha = p.save_bronze(ROOT, raw, "auditoria_perfil", year, url)
    counts, totals, presence = Counter(), Counter(), Counter()
    rows = 0
    for _, _, r in p.read_rows(raw, "perfil"):
        uf = p.req(r, "SG_UF").upper()
        if uf not in p.UF: raise ValueError("UF inválida")
        y = next((k for k in ("ANO_ELEICAO","AA_ELEICAO","ANO") if k in r), None)
        if y is None or int(r[y]) != year: raise ValueError("Ano divergente")
        measure = p.integer(r, "QT_ELEITORES" if "QT_ELEITORES" in r else "QT_ELEITORES_PERFIL")
        totals[uf] += measure
        rows += 1
        for dim, aliases in PROFILE.items():
            col = next((c for c in aliases if c in r), None)
            if col: presence[dim] += 1
            counts[(uf, dim, category(r[col] if col else None))] += measure
    df = pd.DataFrame([(year,u,d,c,v) for (u,d,c),v in counts.items()],
                      columns=["ano","uf","dimensao","categoria","eleitores"])
    df.sort_values(["uf","dimensao","categoria"]).to_csv(out/f"perfil_{year}.csv", index=False)
    checks = []
    for dim in PROFILE:
        part = df[df.dimensao == dim]
        for uf, total in totals.items():
            got = int(part.loc[part.uf == uf, "eleitores"].sum())
            if got != total: checks.append([uf,dim,got,total])
    ref = pd.read_csv(ROOT/"data/seed/eleitorado_nacional.csv")
    expected = int(ref.loc[ref.ano == year,"eleitores"].iloc[0])
    snap = pd.read_csv(ROOT/"public_data/perfil.csv")
    snap = snap[(snap.ano == year) & snap.dimensao.isin(["raca","genero"])].copy()
    snap["categoria"] = snap.categoria.map(category)
    observed = {(u,d,c):int(v) for (u,d,c),v in snap.groupby(["uf","dimensao","categoria"]).eleitores.sum().items()}
    expected_snapshot = {k:v for k,v in counts.items() if k[1] in ("raca","genero")}
    # Campo ausente não equivale a valor ausente: registrar a diferença.
    diff = [{"uf":k[0],"dimensao":k[1],"categoria":k[2],"publicado":observed.get(k,0),"origem":expected_snapshot.get(k,0)}
            for k in sorted(set(observed)|set(expected_snapshot)) if observed.get(k,0)!=expected_snapshot.get(k,0)] if observed else []
    pd.DataFrame(diff,columns=["uf","dimensao","categoria","publicado","origem"]).to_csv(out/f"perfil_diferencas_{year}.csv",index=False)
    coverage = {}
    for dim in PROFILE:
        absent = sum(v for (u,d,c),v in counts.items() if d==dim and c=="CAMPO_AUSENTE")
        unknown = sum(v for (u,d,c),v in counts.items() if d==dim and c=="NÃO INFORMADO")
        coverage[dim] = {"linhas_com_coluna":presence[dim],"campo_ausente":absent,"nao_informado":unknown,
                         "informado":sum(totals.values())-absent-unknown}
    result = dict(ano=year,fonte=url,sha256=sha,linhas=rows,total=sum(totals.values()),referencia=expected,
                  divergencias_margens=checks,cobertura=coverage,snapshot_presente=bool(observed),
                  categorias_snapshot_divergentes=len(diff),
                  status="DIVERGENTE" if checks or sum(totals.values())!=expected or diff else
                         ("OK" if observed else "SEM_SNAPSHOT_PUBLICADO"))
    write_json(out/f"perfil_manifest_{year}.json",result)

def candidate(year,out,cache):
    url=p.URL+f"/consulta_cand/consulta_cand_{year}.zip"
    raw=p.fetch(ROOT,url,f"consulta_cand_{year}.zip")
    raw,sha=p.save_bronze(ROOT,raw,"auditoria_candidaturas",year,url)
    parts=[]; schemas=[]
    with zipfile.ZipFile(raw) as z:
        files=[n for n in z.namelist() if Path(n).name.lower().startswith("consulta_cand_") and n.lower().endswith(".csv")]
        national=[n for n in files if Path(n).stem.upper().endswith("_BRASIL")]
        if len(national)>1 or not files: raise ValueError("Arquivos de candidatura ambíguos")
        for n in national or files:
            with z.open(n) as f:
                df=pd.read_csv(f,sep=";",encoding="latin-1",dtype=str,keep_default_na=False,
                               usecols=lambda c:c.strip().replace("ï»¿","") in set(KEYS)|set(FIELDS.values())|{"CD_COR_RACA","CD_GENERO"})
            df.columns=df.columns.str.strip().str.replace("ï»¿","",regex=False)
            if not set(KEYS)<=set(df): raise ValueError("Chaves cadastrais ausentes")
            schemas.append(set(df.columns))
            for c in ("ANO_ELEICAO","CD_ELEICAO","CD_CARGO","SQ_CANDIDATO"):
                if not df[c].str.fullmatch(r"\d+").all(): raise ValueError("Chave inválida: "+c)
                df[c]=df[c].map(lambda v:str(int(v)))
            if not df.ANO_ELEICAO.eq(str(year)).all() or df[KEYS].eq("").any().any():
                raise ValueError("Ano ou chave inválidos")
            parts.append(df)
    data=pd.concat(parts,ignore_index=True)
    rows=len(data)
    data=data.drop_duplicates()
    conflicts=int(data.duplicated(KEYS,keep=False).sum())
    coverage={}
    for label,col in FIELDS.items():
        present=int(data[col].notna().sum()) if col in data else 0
        val=data[col].map(lambda x:category(x) if pd.notna(x) else "CAMPO_AUSENTE") if col in data else pd.Series("CAMPO_AUSENTE",index=data.index)
        coverage[label]={"informados":int((~val.isin(["NÃO INFORMADO","CAMPO_AUSENTE"])).sum()),
                         "nao_informados":int((val=="NÃO INFORMADO").sum()),
                         "campo_ausente":int(len(data)-present)}
        if label in ("raca","genero","identidade_genero"):
            coverage[label]["categorias"]={str(k):int(v) for k,v in val.value_counts().items()}
    pairs={}
    for code,desc in (("CD_COR_RACA","DS_COR_RACA"),("CD_GENERO","DS_GENERO")):
        if {code,desc}<=set(data):
            sub=data[[code,desc]].dropna().drop_duplicates()
            sub=sub[~sub[code].map(category).eq("NÃO INFORMADO")]
            pairs[desc]=int((sub.groupby(code)[desc].nunique()>1).sum())
        else: pairs[desc]=None
    manifest=ROOT/f"public_data/tse/candidaturas/manifest_{year}.json"
    prior=json.loads(manifest.read_text()) if manifest.exists() else {}
    expected=prior.get("candidaturas")
    # Só comparar a contagem como referência equivalente quando o hash for igual.
    equivalent=prior.get("sha256")==sha
    discrepancy=equivalent and expected!=len(data)
    required_missing=[k for k in ("nome_urna","partido","numero_partido","raca","genero") if coverage[k]["campo_ausente"]]
    status="DIVERGENTE" if conflicts or discrepancy or any(v for v in pairs.values() if v is not None) else (
        "CAMPOS_AUSENTES" if required_missing else "CONTROLES_INTERNOS_OK")
    write_json(out/f"candidaturas_manifest_{year}.json",dict(ano=year,fonte=url,sha256=sha,linhas=rows,
        candidaturas=len(data),conflitos_chave=conflicts,campos=coverage,conflitos_codigo_descricao=pairs,
        campos_ausentes=required_missing,referencia_anterior=expected,mesmo_hash_referencia=equivalent,
        status=status,observacao="Controles estruturais, não confirmação independente da autodeclaração."))
    # Apenas campos eleitorais públicos necessários ao confronto histórico, em cache temporário.
    if not conflicts:
        cols=KEYS+[FIELDS[k] for k in ("nome_urna","partido","numero_partido","numero","cargo","raca","genero") if FIELDS[k] in data]
        data[cols].to_parquet(cache/f"{year}.parquet",index=False)

def history(out,cache):
    url=p.URL+"/historico_candidatura/historico_candidatura_2026.zip"
    raw=p.fetch(ROOT,url,"historico_candidatura_2026.zip")
    raw,sha=p.save_bronze(ROOT,raw,"historico_candidatura",2026,url)
    inventory=[]; rows=0
    with zipfile.ZipFile(raw) as z:
        for n in z.namelist():
            if not n.lower().endswith(".csv") or Path(n).name.lower().startswith("leiame"): continue
            with z.open(n) as f:
                columns=list(pd.read_csv(f,sep=";",encoding="latin-1",nrows=0).columns)
            inventory.append({"arquivo":Path(n).name,"colunas":columns})
    # Não presumir a semântica de chaves de um layout ainda não inspecionado.
    # Nenhum vínculo nominal, CPF, título de eleitor ou inferência demográfica.
    write_json(out/"historico_manifest.json",dict(fonte=url,sha256=sha,arquivos=inventory,
       status="PENDENTE_MAPEAMENTO_LAYOUT" if inventory else "SEM_CSV",
       observacao="Recurso oficial localizado. Confirmar pares de chaves no leia-me antes de comparar declarações e partidos; não inferir vínculos."))

def main():
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True)
    a.add_argument("--ano",type=int,choices=YEARS);a.add_argument("--historico",action="store_true")
    args=a.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    cache=ROOT/"data"/"auditoria_cache";cache.mkdir(parents=True,exist_ok=True)
    operations=[("historico",lambda:history(out,cache))] if args.historico else [
        (f"perfil_{args.ano}",lambda:profile(args.ano,out)),
        (f"candidaturas_{args.ano}",lambda:candidate(args.ano,out,cache))]
    failed=False
    for name,operation in operations:
        try: operation()
        except Exception as exc:
            failed=True
            write_json(out/f"erro_{name}.json",{"status":"ERRO_TECNICO","tipo":type(exc).__name__})
            print(f"{name}: {type(exc).__name__}",flush=True)
    if failed: raise SystemExit(1)

if __name__=="__main__": main()
