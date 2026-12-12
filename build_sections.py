"""Seções e locais oficiais, agregados cadastrais por primeiro turno.
Compara cada município/zona com o eleitorado já publicado. Não publica endereços individuais.
"""
import csv,json,zipfile,argparse
from collections import Counter
from pathlib import Path
import pipeline as p
from reconcile import members,suffix,read,number,required,write
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'sections'
ZONE=ROOT/'public_data'/'zones'
def run(year):
    OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((ZONE/f'manifest_{year}.json').read_text())
    if manifest['status']!='OK': raise ValueError('Perfil por zona não aprovado')
    if year%4!=0: raise ValueError('Somente eleições municipais com comparação territorial aprovada')
    with (ZONE/f'eleitorado_{year}.csv').open(encoding='utf-8') as f:
        expected={(r['uf'],str(int(r['codigo_tse'])),str(int(r['zona']))):int(r['eleitores']) for r in csv.DictReader(f)}
    ufs={k[0] for k in expected}
    url=p.URL+f'/eleitorado_locais_votacao/eleitorado_local_votacao_{year}.zip'
    path=p.fetch(ROOT,url,f'eleitorado_local_votacao_{year}.zip')
    path,sha=p.save_bronze(ROOT,path,'locais_secoes',year,url)
    sections={};names={};locations={}
    with zipfile.ZipFile(path) as z:
        files=members(z);national=[n for n in files if suffix(n) in ('BRASIL','BR')]
        regional=[n for n in files if suffix(n) in ufs]
        chosen=national if len(national)==1 else regional if len(regional)==len(ufs) and {suffix(n) for n in regional}==ufs else files if len(files)==1 else []
        if not chosen:raise ValueError(f'Arquivos ambíguos: {files}')
        for n in chosen:
            for r in read(z,n):
                uf=required(r,'SG_UF')
                if uf not in ufs:continue
                if number(r,'NR_TURNO')!=1:continue
                if number(r,'AA_ELEICAO','ANO_ELEICAO','ANO')!=year:raise ValueError('Ano divergente')
                m=str(int(required(r,'CD_MUNICIPIO')));zid=str(int(required(r,'NR_ZONA')));sec=str(int(required(r,'NR_SECAO')))
                if int(zid)<=0 or int(sec)<=0:raise ValueError('Zona/seção inválida')
                k=(uf,m,zid,sec)
                local=str(int(required(r,'NR_LOCAL_VOTACAO')))
                if int(local)<=0:raise ValueError('Local inválido')
                val=number(r,'QT_ELEITOR_ELEICAO_MUNICIPAL')
                if k in sections and sections[k]!=(local,val):raise ValueError(f'Seção conflitante {k}')
                sections[k]=(local,val)
                names[(uf,m)]=required(r,'NM_MUNICIPIO')
                name=r.get('NM_LOCAL_VOTACAO','').strip() or 'Local '+local
                loc_key=(uf,m,zid,local)
                if loc_key in locations and locations[loc_key]!=name:raise ValueError(f'Nome de local conflitante {loc_key}')
                locations[loc_key]=name
    actual=Counter()
    for k,(_,v) in sections.items():actual[k[:3]]+=v
    diffs=[dict(uf=k[0],codigo_tse=k[1],zona=k[2],observado=actual.get(k),referencia=expected.get(k)) for k in sorted(actual.keys()|expected.keys()) if actual.get(k)!=expected.get(k)]
    m=dict(ano=year,status='OK' if not diffs else 'DIVERGENTE',fonte=url,sha256=sha,ufs=len(ufs),secoes=len(sections),locais_chaves=len(locations),zonas_verificadas=len(expected),divergencias=len(diffs),observacao='Chaves de local por UF, município, zona e número; uma instalação pode conter mais de uma zona. Eleitorado cadastral, não votação.')
    (OUT/f'manifest_{year}.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
    for f in OUT.glob(f'secoes_{year}_*.csv'):f.unlink()
    write(OUT/f'quality_{year}.csv',diffs,['uf','codigo_tse','zona','observado','referencia'])
    if not diffs:
        for uf in sorted(ufs):
            rows=[dict(ano=year,uf=u,codigo_tse=mun,municipio=names[(u,mun)],zona=zid,secao=sec,local=loc,nome_local=locations[(u,mun,zid,loc)],eleitores=v) for (u,mun,zid,sec),(loc,v) in sorted(sections.items()) if u==uf]
            write(OUT/f'secoes_{year}_{uf}.csv',rows,['ano','uf','codigo_tse','municipio','zona','secao','local','nome_local','eleitores'])
    print(m,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);run(a.parse_args().ano)
