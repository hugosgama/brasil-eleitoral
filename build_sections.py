"""Seções e locais oficiais, agregados cadastrais por primeiro turno.
Compara cada município e registra divergências por zona contra o perfil cadastral. Não publica endereços individuais.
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
                # Names are labels, not identifiers; preserve source aliases.
                locations.setdefault(loc_key,set()).add(name)
    actual=Counter()
    for k,(_,v) in sections.items():actual[k[:3]]+=v
    diffs=[dict(uf=k[0],codigo_tse=k[1],zona=k[2],observado=actual.get(k),referencia=expected.get(k)) for k in sorted(actual.keys()|expected.keys()) if actual.get(k)!=expected.get(k)]
    em=Counter();am=Counter()
    for k,v in expected.items():em[k[:2]]+=v
    for k,v in actual.items():am[k[:2]]+=v
    md=[dict(uf=k[0],codigo_tse=k[1],observado=am.get(k),referencia=em.get(k)) for k in sorted(am.keys()|em.keys()) if am.get(k)!=em.get(k)]
    status='DIVERGENTE' if md else 'OK_MUNICIPAL' if diffs else 'OK'
    m=dict(ano=year,status=status,fonte=url,sha256=sha,ufs=len(ufs),secoes=len(sections),locais_chaves=len(locations),zonas_verificadas=len(expected),divergencias_zona=len(diffs),municipios_verificados=len(em),divergencias_municipio=len(md),locais_com_aliases=sum(len(v)>1 for v in locations.values()),observacao='Eleitorado no local de votação, não votos. OK_MUNICIPAL indica igualdade municipal e divergência cadastral por zona; não significa aprovação do cruzamento por zona. Chave de local por UF, município, zona e número.')
    (OUT/f'manifest_{year}.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
    for f in OUT.glob(f'secoes_{year}_*.csv'):f.unlink()
    write(OUT/f'quality_{year}.csv',diffs,['uf','codigo_tse','zona','observado','referencia'])
    write(OUT/f'quality_municipio_{year}.csv',md,['uf','codigo_tse','observado','referencia'])
    if not md:
        for uf in sorted(ufs):
            rows=[dict(ano=year,uf=u,codigo_tse=mun,municipio=names[(u,mun)],zona=zid,secao=sec,local=loc,nome_local=' / '.join(sorted(locations[(u,mun,zid,loc)])),eleitores=v) for (u,mun,zid,sec),(loc,v) in sorted(sections.items()) if u==uf]
            write(OUT/f'secoes_{year}_{uf}.csv',rows,['ano','uf','codigo_tse','municipio','zona','secao','local','nome_local','eleitores'])
    print(m,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);run(a.parse_args().ano)
