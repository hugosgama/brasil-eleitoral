"""Process a year/region batch; retain validated components and retry only missing ones."""
import argparse,json,shutil,traceback
from pathlib import Path
from build_explorer_detail import run,_SOURCE_CACHE,ROOT
GROUPS={
 'Norte':'AC AM AP PA RO RR TO'.split(),
 'Nordeste':'AL BA CE MA PB PE PI RN SE'.split(),
 'Centro-Oeste':'DF GO MS MT'.split(),
 'Sudeste':'ES MG RJ SP'.split(),
 'Sul':'PR RS SC'.split(),
}
def expected(year,group):
    if group not in GROUPS:raise ValueError('Região inválida')
    return [u for u in GROUPS[group] if not (u=='DF' and year%4==0)]
def batch(year,group,out,force=False):
    out.mkdir(parents=True,exist_ok=True)
    for uf in expected(year,group):
        current=ROOT/'public_data/explorer_detail'/str(year)/uf
        mf=current/'manifest.json'
        if not force and mf.exists() and json.loads(mf.read_text()).get('status')=='OK_COMPONENTES':
            print('Já aprovado',year,uf,flush=True);continue
        target=out/str(year)/uf
        target.mkdir(parents=True,exist_ok=True)
        try:run(year,uf,target)
        except Exception as e:
            traceback.print_exc()
            (target/'manifest.json').write_text(json.dumps(dict(ano=year,uf=uf,status='ERRO_TECNICO',componentes={},motivo=str(e)),ensure_ascii=False))
        # Preserve common national downloads within the batch; release UF-specific ZIPs.
        for key,(path,meta) in list(_SOURCE_CACHE.items()):
            if key[2].endswith('_'+uf):
                path.unlink(missing_ok=True)
                (ROOT/'data/downloads'/path.name).unlink(missing_ok=True)
                del _SOURCE_CACHE[key]
    # Reprocess pending recortes with current source representation checks; no imputation.
    (out/'batch.json').write_text(json.dumps(dict(ano=year,regiao=group,ufs=expected(year,group))))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--ano',type=int,required=True);p.add_argument('--regiao',choices=GROUPS,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--force',action='store_true')
    x=p.parse_args();batch(x.ano,x.regiao,x.out,x.force)
