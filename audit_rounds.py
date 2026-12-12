"""Round-specific audit of the official reports already acquired, without pooling measures."""
import csv,json
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'public_data'/'results'
OUT=ROOT/'public_data'/'tse'
def rows(path):
    if path.exists():
        with path.open(encoding='utf-8-sig',newline='') as f:yield from csv.DictReader(f)
def key(r):return (str(int(r['ano'])),str(int(r['eleicao'])),str(int(r['turno'])),r['uf'],str(int(r['cargo_id'])))
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    details=[];coverage=[]
    for y in range(1994,2027,2):
        mf=SRC/f'manifest_{y}.json'
        m=json.loads(mf.read_text()) if mf.exists() else {}
        measure=m.get('medida_candidato','nominais_validos')
        raw=measure=='nominais_brutos'
        p=SRC/(f'quality_brutos_{y}.csv' if raw else f'quality_{y}.csv')
        groups=defaultdict(lambda:dict(chaves=0,iguais=0,divergentes=0,sem_par=0,comparecimento_pendencias=0))
        for r in rows(p):
            k=key(r)
            if k[2] not in ('1','2'):raise ValueError(f'Turno inválido {k}')
            d=groups[k];d['chaves']+=1
            a,b=r.get('observado'),r.get('referencia')
            if a in ('',None) or b in ('',None):d['sem_par']+=1
            elif int(a)==int(b):d['iguais']+=1
            else:d['divergentes']+=1
        if not raw:
            for r in rows(SRC/f'quality_comparecimento_{y}.csv'):
                k=key(r)
                groups[k]['comparecimento_pendencias']+=1
        for k,d in sorted(groups.items()):
            details.append(dict(zip(['ano','eleicao','turno','uf','cargo_id'],k),medida=measure,**d,percentual=round(100*d['iguais']/d['chaves'],4) if d['chaves'] else '',status_ano=m.get('status','SEM_RELATORIO')))
        for t in ('1','2'):
            g=[d for k,d in groups.items() if k[2]==t]
            total=sum(d['chaves'] for d in g)
            good=sum(d['iguais'] for d in g)
            coverage.append(dict(ano=y,turno=t,medida=measure,chaves=total if g else '',iguais=good if g else '',divergentes=sum(d['divergentes'] for d in g) if g else '',sem_par=sum(d['sem_par'] for d in g) if g else '',comparecimento_pendencias=sum(d['comparecimento_pendencias'] for d in g) if g and not raw else '',percentual=round(100*good/total,4) if total else '',status_ano=m.get('status','SEM_RELATORIO'),situacao='RELATORIO_DISPONIVEL' if g else 'SEM_REGISTRO_NO_RELATORIO'))
    for name,table in [('qualidade_turnos',details),('resumo_turnos',coverage)]:
        if not table:raise ValueError('Nenhum relatório')
        with (OUT/f'{name}.csv').open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
    print('Grupos de auditoria por turno:',len(details),'anos com relatório:',len({r['ano'] for r in details}),flush=True)
if __name__=='__main__':run()
