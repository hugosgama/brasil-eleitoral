"""Publica relatórios de todos os anos e apenas dados de votação aprovados."""
import json,csv,shutil,hashlib
from pathlib import Path
SRC=Path('reconciliation_results')
OUT=Path('public_data/results')
OUT.mkdir(parents=True,exist_ok=True)
for f in SRC.glob('manifest_*.json'):
    m=json.loads(f.read_text());y=int(m['ano'])
    for p in SRC.glob(f'quality*_{y}.csv'): shutil.copy2(p,OUT/p.name)
    # Remove snapshots stale for a year which fails its latest reconciliation.
    for p in OUT.glob('*.parquet'):
        if f'_{y}_' in p.name or p.name.endswith(f'_{y}.parquet'): p.unlink()
    if m['status']=='OK':
        paths=[p for p in SRC.glob('*.parquet') if f'_{y}_' in p.name or p.name.endswith(f'_{y}.parquet')]
        expected_ufs=m.get('ufs_publicadas',[])
        required=[SRC/f'{prefix}_{y}_{uf}.parquet' for prefix in ('votos','apuracao') for uf in expected_ufs]
        inventory={p['arquivo']:p for p in m.get('particoes',[])}
        def verify(path):
            meta=inventory.get(path.name)
            if not meta or not path.exists() or path.stat().st_size!=meta['bytes']:return False
            h=hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
            return h.hexdigest()==meta['sha256']
        if not paths or not all((SRC/f'{prefix}_uf_{y}.parquet').exists() for prefix in ('votos','apuracao')) or not expected_ufs or not all(p.exists() for p in required):
            m['status']='ERRO_TECNICO';m['motivo']='Agregados aprovados ausentes'
        elif set(inventory)!={p.name for p in paths} or not all(verify(p) for p in paths):
            m['status']='ERRO_TECNICO';m['motivo']='Inventário ou hash das partições diverge do exportador'
        elif any(p.stat().st_size>95*1024**2 for p in paths):
            m['status']='ERRO_TECNICO';m['motivo']='Partição excede limite de tamanho do repositório'
        else:
            for p in paths: shutil.copy2(p,OUT/p.name)
            m['status_publicacao']='PUBLICADO_VERIFICADO'
    (OUT/f.name).write_text(json.dumps(m,ensure_ascii=False,indent=2),encoding='utf-8')
summary=[]
for y in range(1994,2027,2):
    f=OUT/f'manifest_{y}.json'
    m=json.loads(f.read_text()) if f.exists() else {}
    total=m.get('chaves_total')
    good=m.get('chaves_conciliadas')
    summary.append(dict(ano=y,status=m.get('status','SEM_RELATORIO'),chaves_total=total,chaves_conciliadas=good,divergencias_nominais=m.get('divergencias_nominais'),divergencias_comparecimento=m.get('divergencias_comparecimento'),percentual_conciliado=round(100*good/total,4) if total and good is not None else None,chaves_brutas_total=m.get('chaves_brutas_total'),chaves_brutas_iguais=m.get('chaves_brutas_iguais'),chaves_brutas_sem_referencia=m.get('chaves_brutas_sem_referencia'),medida_candidato=m.get('medida_candidato','nominais_validos' if total else ''),motivo=m.get('motivo','')))
with (OUT/'summary.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0]));w.writeheader();w.writerows(summary)
print(summary,flush=True)
