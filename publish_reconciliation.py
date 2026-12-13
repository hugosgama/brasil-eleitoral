"""Versiona relatórios de qualidade; mescla somente partições aprovadas."""
import csv,shutil,json
from pathlib import Path
from collections import Counter
SRC=Path('reconciliation'); OUT=Path('public_data')
REPORT=OUT/'reconciliation'; REPORT.mkdir(parents=True,exist_ok=True)
def rows(path):
    with path.open(encoding='utf-8',newline='') as f: return list(csv.DictReader(f))
def write(path,data,cols):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(data)
for f in sorted(SRC.glob('*.csv')):
    if f.name.startswith(('tse_','ibge_','diagnostico_perfil_')): shutil.copy2(f,REPORT/f.name)
for f in SRC.glob('manifesto_*.json'): shutil.copy2(f,REPORT/f.name)
summary=[]
for name,years in [('TSE',[2018,2020,2022,2024,2026]),('IBGE',[2022])]:
    for year in years:
        f=REPORT/f'{name.lower()}_{year}.csv'
        if not f.exists():
            summary.append(dict(fonte=name,ano=year,nivel='todos',teste='execucao',OK=0,DIVERGENTE=0,AUSENTE=0,SEM_REFERENCIA=0,NAO_APLICAVEL=0,status='SEM_RELATORIO'))
            continue
        groups={}
        for r in rows(f): groups.setdefault((r['nivel'],r['teste']),Counter())[r['status']]+=1
        for (level,test),c in sorted(groups.items()):
            summary.append(dict(fonte=name,ano=year,nivel=level,teste=test,OK=c['OK'],DIVERGENTE=c['DIVERGENTE'],AUSENTE=c['AUSENTE'],SEM_REFERENCIA=c['SEM_REFERENCIA'],NAO_APLICAVEL=c['NAO_APLICAVEL'],status='NAO_APLICAVEL' if set(c)=={'NAO_APLICAVEL'} else 'OK' if set(c)<= {'OK','NAO_APLICAVEL'} else 'PENDENTE'))
write(OUT/'reconciliation_summary.csv',summary,['fonte','ano','nivel','teste','OK','DIVERGENTE','AUSENTE','SEM_REFERENCIA','NAO_APLICAVEL','status'])
for prefix in ('perfil','eleitorado_municipal'):
    target=OUT/(prefix+'.csv')
    current=rows(target) if target.exists() else []
    for year in (2018,2020,2022,2024,2026):
        approved=SRC/f'{prefix}_{year}.csv'; report=SRC/f'tse_{year}.csv'
        if not approved.exists() or not report.exists() or any(r['status'] not in ('OK','NAO_APLICAVEL') for r in rows(report)): continue
        new=rows(approved)
        if new: current=[r for r in current if int(r['ano'])!=year]+new
    if current: write(target,sorted(current,key=lambda r:tuple(r.values())),list(current[0]))
print('Relatórios de reconciliação versionados; somente partições integralmente aprovadas incorporadas.')
