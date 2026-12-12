"""National electoral-zone snapshots; reconcile every municipality against approved Gold."""
import csv,json,zipfile,argparse
from pathlib import Path
from collections import Counter
import pipeline as p
from reconcile import members,suffix,read,number,required,write,DIM
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'zones'
def run(year):
    OUT.mkdir(parents=True,exist_ok=True)
    with (ROOT/'public_data/eleitorado_municipal.csv').open(encoding='utf-8') as f:
        expected={(r['uf'],str(int(r['codigo_tse']))):int(r['eleitores']) for r in csv.DictReader(f) if int(r['ano'])==year}
    if not expected: raise ValueError('Ano municipal não aprovado')
    ufs={k[0] for k in expected}
    raw,url=p.download(ROOT,'perfil',year)
    raw,sha=p.save_bronze(ROOT,raw,'perfil_zonas',year,url)
    totals=Counter(); margins=Counter(); names={}
    with zipfile.ZipFile(raw) as z:
        files=members(z); national=[n for n in files if suffix(n) in ('BRASIL','BR')]
        regional=[n for n in files if suffix(n) in ufs]
        if len(national)==1: chosen=national
        elif not national and len(regional)==len(ufs) and {suffix(n) for n in regional}==ufs: chosen=regional
        elif len(files)==1: chosen=files
        else: raise ValueError(f'Arquivos ambíguos: {files}')
        for n in chosen:
            for row in read(z,n):
                if number(row,'AA_ELEICAO','ANO_ELEICAO','ANO')!=year: raise ValueError('Ano divergente')
                uf=required(row,'SG_UF')
                if uf not in ufs: continue
                mun=str(int(required(row,'CD_MUNICIPIO')))
                zone=number(row,'NR_ZONA')
                if zone<=0: raise ValueError('Zona inválida')
                key=(uf,mun,zone);names[(uf,mun)]=required(row,'NM_MUNICIPIO')
                val=number(row,'QT_ELEITORES','QT_ELEITORES_PERFIL');totals[key]+=val
                for dim,col in DIM.items():
                    if dim=='raca' and col not in row: col='DS_COR_RACA'
                    margins[key+(dim,p.label(row,col))]+=val
    actual=Counter(); checks=Counter()
    for (u,m,z),v in totals.items(): actual[(u,m)]+=v
    for (u,m,z,dim,cat),v in margins.items(): checks[(u,m,z,dim)]+=v
    diffs=[{'uf':k[0],'codigo_tse':k[1],'observado':actual.get(k),'referencia':expected.get(k)} for k in sorted(actual.keys()|expected.keys()) if actual.get(k)!=expected.get(k)]
    bad=sum(checks[k+(dim,)]!=v for k,v in totals.items() for dim in DIM)
    manifest=dict(ano=year,fonte=url,sha256=sha,municipios=len(expected),chaves_municipio_zona=len(totals),zonas_distintas=len({(k[0],k[2]) for k in totals}),divergencias=len(diffs),divergencias_marginais=bad,status='OK' if not diffs and not bad else 'DIVERGENTE')
    (OUT/f'manifest_{year}.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print(manifest,flush=True)
    target=OUT/f'eleitorado_{year}.csv'
    if diffs or bad:
        target.unlink(missing_ok=True)
        for f in OUT.glob(f'perfil_{year}_*.csv'): f.unlink()
        write(OUT/f'quality_{year}.csv',diffs,['uf','codigo_tse','observado','referencia'])
        return
    (OUT/f'quality_{year}.csv').unlink(missing_ok=True)
    write(target,[dict(ano=year,uf=u,codigo_tse=m,municipio=names[(u,m)],zona=z,eleitores=v) for (u,m,z),v in sorted(totals.items())],['ano','uf','codigo_tse','municipio','zona','eleitores'])
    for uf in sorted(ufs):
        write(OUT/f'perfil_{year}_{uf}.csv',[dict(ano=year,uf=u,codigo_tse=m,zona=z,dimensao=dim,categoria=cat,eleitores=v) for (u,m,z,dim,cat),v in sorted(margins.items()) if u==uf],['ano','uf','codigo_tse','zona','dimensao','categoria','eleitores'])
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);run(a.parse_args().ano)
