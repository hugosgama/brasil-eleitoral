"""Baixa arquivos históricos de resultados do catálogo oficial e audita integridade ZIP.
O formato TXT legado não é presumido igual ao CSV contemporâneo."""
from pathlib import Path
from urllib.parse import urlparse
import csv,zipfile
import pipeline as p
ROOT=Path(__file__).resolve().parent
def run():
    with (ROOT/'public_data/historico/recursos_tse.csv').open(encoding='utf-8') as f:
        resources=[r for r in csv.DictReader(f) if int(r['ano'])<1994 and r['grupo']=='resultados']
    if not resources: raise ValueError('Sem recursos históricos')
    report=[]
    for r in resources:
        url=r['url']; year=int(r['ano']); name=Path(urlparse(url).path).name
        result=dict(ano=year,recurso=r['recurso'],url=url,sha256='',bytes='',arquivos='',status='PENDENTE',erro='')
        try:
            if urlparse(url).hostname!='cdn.tse.jus.br' or not name.endswith('.zip'): raise ValueError('Origem não suportada')
            path=p.fetch(ROOT,url,name)
            raw,sha=p.save_bronze(ROOT,path,'resultados_historicos',year,url)
            with zipfile.ZipFile(raw) as z:
                if z.testzip() is not None: raise ValueError('CRC inválido')
                data=[n for n in z.namelist() if n.lower().endswith(('.txt','.csv')) and 'leiame' not in n.lower()]
                if not data: raise ValueError('ZIP sem dados tabulares')
            result.update(sha256=sha,bytes=raw.stat().st_size,arquivos=len(data),status='BRONZE_VALIDADA')
        except Exception as e:
            result.update(status='ERRO',erro=str(e)[:300])
        report.append(result)
        print(year,name,result['status'],flush=True)
    out=ROOT/'public_data/historico/aquisicao_1933_1990.csv'
    with out.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(report[0]));w.writeheader();w.writerows(report)
    print(f'Arquivos íntegros: {sum(r["status"]=="BRONZE_VALIDADA" for r in report)}/{len(report)}',flush=True)
if __name__=='__main__':run()
