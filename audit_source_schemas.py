"""Inventário de cabeçalhos originais TSE, sem publicar linhas individuais."""
import argparse,csv,io,json,zipfile
from urllib.error import HTTPError,URLError
from pathlib import Path
import pipeline as p
ROOT=Path(__file__).resolve().parent
SOURCES={
 "perfil":("perfil_eleitorado","perfil_eleitorado"),
 "candidaturas":("consulta_cand","consulta_cand"),
 "votos":("votacao_candidato_munzona","votacao_candidato_munzona"),
 "apuracao":("detalhe_votacao_munzona","detalhe_votacao_munzona"),
 "partidos":("votacao_partido_munzona","votacao_partido_munzona"),
 "locais":("eleitorado_locais_votacao","eleitorado_local_votacao"),
 "apuracao_secao":("detalhe_votacao_secao","detalhe_votacao_secao")}
def run(year,out):
    out.mkdir(parents=True,exist_ok=True);results=[]
    for key,(folder,prefix) in SOURCES.items():
        name=f"{prefix}_{year}.zip";url=f"{p.URL}/{folder}/{name}"
        r=dict(ano=year,fonte=url,dataset=key,arquivos=[])
        try:
            raw=p.fetch(ROOT,url,name);raw,sha=p.save_bronze(ROOT,raw,"schema_"+key,year,url)
            r["sha256"]=sha
            with zipfile.ZipFile(raw) as z:
                for member in z.namelist():
                    if not member.lower().endswith(".csv") or Path(member).name.lower().startswith("leiame"):continue
                    with z.open(member) as stream:
                        text=io.TextIOWrapper(stream,encoding="latin-1",newline="")
                        fields=[x.strip().replace("ï»¿","") for x in next(csv.reader(text,delimiter=";"),[])]
                    r["arquivos"].append(dict(arquivo=member,colunas=fields,header_valido=bool(fields) and len(fields)==len(set(fields)) and all(fields)))
            r["status"]="INVENTARIADO" if r["arquivos"] and all(x["header_valido"] for x in r["arquivos"]) else "DIVERGENTE"
        except HTTPError as exc:r.update(status="FONTE_HTTP_INDISPONIVEL",tipo=type(exc).__name__,http_status=exc.code,motivo=str(exc)[:300])
        except URLError as exc:r.update(status="FONTE_REDE_INDISPONIVEL",tipo=type(exc).__name__,motivo=str(exc)[:300])
        except Exception as exc:r.update(status="ERRO_TECNICO",tipo=type(exc).__name__,motivo=str(exc)[:300])
        results.append(r);print(year,key,r["status"],flush=True)
        (out/f"fontes_{year}.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
        # Bronze is temporary in this runner; free large ZIPs after recording evidence.
        (ROOT/"data/downloads"/name).unlink(missing_ok=True)
        if r.get("sha256"):
            (ROOT/"data/bronze"/("schema_"+key)/str(year)/r["sha256"]/name).unlink(missing_ok=True)
    if any(r["status"]!="INVENTARIADO" for r in results):raise SystemExit(1)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--ano",type=int,required=True);a.add_argument("--out",type=Path,required=True);x=a.parse_args();run(x.ano,x.out)
