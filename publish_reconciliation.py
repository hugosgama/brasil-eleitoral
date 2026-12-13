"""Publish validated cadastral reports and facts without regressing a previous release."""
import argparse,csv,shutil
from pathlib import Path
from collections import Counter
YEARS=(2018,2020,2022,2024,2026)
ALLOWED={"OK","NAO_APLICAVEL"}
SUMMARY_FIELDS="fonte ano nivel teste OK DIVERGENTE AUSENTE SEM_REFERENCIA NAO_APLICAVEL status".split()
def rows(path):
    if not path.is_file():return []
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def write(path,data,cols):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(data)
def approved(report,source):
    if not report or any(r.get("status") not in ALLOWED for r in report):return False
    required=(("perfil_vs_total_oficial","brasil"),("perfil_vs_locais_votacao","brasil"),("perfil_vs_locais_votacao","uf"),("perfil_vs_locais_votacao","municipio")) if source=="TSE" else (("snapshot_vs_sidra_municipio","municipio"),("soma_municipios_vs_sidra_uf","uf"),("soma_municipios_vs_sidra_brasil","brasil"))
    return all(any(r["teste"]==test and r["nivel"]==level and r["status"]=="OK" for r in report) for test,level in required)
def validate_facts(report,municipal,profile,year):
    if not municipal or not profile:return False
    try:
        ref={(r["uf"],str(int(r["codigo"]))):int(r["observado"]) for r in report if r["teste"]=="perfil_vs_locais_votacao" and r["nivel"]=="municipio"}
        mk=[(r["uf"],str(int(r["codigo_tse"]))) for r in municipal]
        observed={k:int(r["eleitores"]) for k,r in zip(mk,municipal)}
        if len(mk)!=len(set(mk)) or observed!=ref or any(int(r["ano"])!=year or int(r["eleitores"])<0 for r in municipal):return False
        totals=Counter()
        for (u,_),v in observed.items():totals[u]+=v
        margin=Counter();keys=set()
        for r in profile:
            k=(r["uf"],r["dimensao"],r["categoria"])
            if k in keys or int(r["ano"])!=year or int(r["eleitores"])<0:return False
            keys.add(k);margin[k[:2]]+=int(r["eleitores"])
        return dict(margin)=={(u,d):n for u,n in totals.items() for d in ("genero","idade","escolaridade","raca")}
    except (KeyError,ValueError,TypeError):return False
def run(src,out):
    reportdir=out/"reconciliation";reportdir.mkdir(parents=True,exist_ok=True)
    accepted=set();attempted=[]
    for source,years in (("TSE",YEARS),("IBGE",(2022,))):
        for year in years:
            name=f"{source.lower()}_{year}.csv";new=rows(src/name);old=rows(reportdir/name)
            ok=approved(new,source)
            if source=="TSE" and ok:ok=validate_facts(new,rows(src/f"eleitorado_municipal_{year}.csv"),rows(src/f"perfil_{year}.csv"),year)
            attempted.append((source,year,ok))
            if not new:continue
            if not ok and approved(old,source):
                print("Preservando relatório aprovado:",source,year,flush=True);continue
            if not ok and approved(new,source):
                print("Relatório aprovado sem fatos consistentes: não publicar",source,year,flush=True);continue
            shutil.copy2(src/name,reportdir/name)
            if source=="TSE":
                for prefix,suffix in (("diagnostico_perfil",".csv"),("manifesto",".json")):
                    p=src/f"{prefix}_{year}{suffix}"
                    if p.is_file():shutil.copy2(p,reportdir/p.name)
            if ok and source=="TSE":accepted.add(year)
    for prefix in ("perfil","eleitorado_municipal"):
        target=out/(prefix+".csv");current=rows(target)
        for year in sorted(accepted):
            current=[r for r in current if int(r["ano"])!=year]+rows(src/f"{prefix}_{year}.csv")
        if current and accepted:write(target,sorted(current,key=lambda r:tuple(r.values())),list(current[0]))
    summary=[]
    for source,years in (("TSE",YEARS),("IBGE",(2022,))):
        for year in years:
            report=rows(reportdir/f"{source.lower()}_{year}.csv")
            groups={}
            if not report:
                summary.append(dict(fonte=source,ano=year,nivel="todos",teste="execucao",OK=0,DIVERGENTE=0,AUSENTE=0,SEM_REFERENCIA=0,NAO_APLICAVEL=0,status="SEM_RELATORIO"));continue
            for r in report:groups.setdefault((r["nivel"],r["teste"]),Counter())[r["status"]]+=1
            for (level,test),counts in sorted(groups.items()):
                summary.append(dict(fonte=source,ano=year,nivel=level,teste=test,**{k:counts[k] for k in SUMMARY_FIELDS[4:-1]},status="NAO_APLICAVEL" if set(counts)=={"NAO_APLICAVEL"} else "OK" if set(counts)<=ALLOWED else "PENDENTE"))
    write(out/"reconciliation_summary.csv",summary,SUMMARY_FIELDS)
    print("Anos publicados:",sorted(accepted),"tentativas:",attempted,flush=True)
    return attempted
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--src",type=Path,default=Path("reconciliation"));p.add_argument("--out",type=Path,default=Path("public_data"));p.add_argument("--strict",action="store_true");x=p.parse_args()
    attempted=run(x.src,x.out)
    if x.strict and not all(ok for _,_,ok in attempted):raise SystemExit(1)
