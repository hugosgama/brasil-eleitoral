"""Independent release evidence: verify published facts, never promote a failing source."""
import argparse,csv,hashlib,json,time,resource
from datetime import datetime,timezone
from pathlib import Path
import duckdb,pandas as pd
from national_coverage import expected_ufs,YEARS,COMPONENTS
from build_results import MEAS

ROOT=Path(__file__).resolve().parent
K=['ano','eleicao','turno','cargo_id','uf']
SPECS={
    'apuracao':('apuracao_zona',K,MEAS+['total','nao_instaladas']),
    'votos':('candidatos_zona',K+['candidato_id'],['votos']),
    'partidos':('partidos_zona',K+['numero_partido'],['nominais_validos','legenda_validos']),
}
FILE={'apuracao_zona':'apuracao_zona.parquet','candidatos_zona':'candidatos_zona.parquet','partidos_zona':'partidos_zona.parquet','apuracao_secao':'apuracao_secao.parquet','votos_secao_brutos':'votos_secao_brutos.parquet'}
def literal(s):return "'"+str(s).replace("'","''")+"'"
def relation(paths):
    return 'read_parquet(['+','.join(literal(p) for p in paths)+'],union_by_name=true)'
def grouped(paths,keys,measures):
    k=','.join(keys)
    cols=','.join(f'CASE WHEN COUNT({m})=COUNT(*) THEN SUM({m})::BIGINT END AS {m}' for m in measures)
    return f'SELECT {k},{cols} FROM {relation(paths)} GROUP BY {k}'
def differences(c,left,right):
    return int(c.execute(f'SELECT COUNT(*) FROM (({left} EXCEPT ALL {right}) UNION ALL ({right} EXCEPT ALL {left}))').fetchone()[0])
def read_json(path):return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
def section_files(root):
    p=root/FILE['votos_secao_brutos']
    return [p] if p.exists() else sorted((root/'votos_secao_brutos').glob('zona_*.parquet'))
def run(data,out):
    start=time.perf_counter();out.mkdir(parents=True,exist_ok=True)
    rows=[];checks=[]
    def check(name,ok,**extra):checks.append(dict(teste=name,status='OK' if ok else 'PENDENTE',**extra))
    with duckdb.connect() as c:
        c.execute("SET memory_limit='2GB'");c.execute('SET threads=2')
        for year in YEARS:
            ufs=expected_ufs(year)
            paths={k:[] for k in COMPONENTS}
            published={k:[] for k in COMPONENTS}
            for uf in sorted(ufs):
                root=data/'explorer_detail'/str(year)/uf
                m=read_json(root/'manifest.json')
                flags={}
                for comp in COMPONENTS:
                    fs=section_files(root) if comp=='votos_secao_brutos' else [root/FILE[comp]]
                    approved=m.get('componentes',{}).get(comp,{}).get('status','').startswith('OK')
                    valid=approved and bool(fs) and all(p.is_file() and 0<p.stat().st_size<90*1024**2 for p in fs)
                    flags[comp]='OK' if valid else 'PENDENTE'
                    if valid:
                        paths[comp].extend(fs);published[comp].append(uf)
                    elif approved:check('arquivo_aprovado_ausente_ou_invalido',False,ano=year,uf=uf,componente=comp)
                rows.append(dict(ano=year,uf=uf,status='OK' if all(v=='OK' for v in flags.values()) else 'PENDENTE',**flags))
            base=data/'national_detail'/str(year)
            manifest=read_json(base/'manifest.json')
            for name,(comp,keys,meas) in SPECS.items():
                file=base/f'{name}_uf.parquet'
                stated=set(manifest.get('componentes',{}).get(name,{}).get('ufs',[]))
                check('cobertura_manifesto_agregado',stated==set(published[comp]),ano=year,componente=name,ufs_manifesto=sorted(stated),ufs_particoes=published[comp])
                if not paths[comp] or not file.exists():
                    check('conservacao_agregado',False,ano=year,componente=name,motivo='Sem snapshot ou fonte aprovada');continue
                try:
                    left=grouped(paths[comp],keys,meas);right=grouped([file],keys,meas)
                    n=differences(c,left,right)
                    check('conservacao_agregado',n==0,ano=year,componente=name,diferencas=n)
                except Exception as e:check('conservacao_agregado',False,ano=year,componente=name,motivo=str(e)[:500])
            # Independent cross-component nominal comparison on common approved UFs.
            # Coverage gaps are reported separately, not silently considered zero.
            for name,comp in [('votos','candidatos_zona'),('partidos','partidos_zona')]:
                common=set(published[comp])&set(published['apuracao_zona'])
                if not common:continue
                roots=[data/'explorer_detail'/str(year)/u for u in sorted(common)]
                keys=K+['codigo_tse','zona']
                measures=['votos'] if name=='votos' else ['nominais_validos','legenda_validos']
                ref=['nominais_validos'] if name=='votos' else measures
                l=grouped([p/FILE[comp] for p in roots],keys,measures)
                r=grouped([p/FILE['apuracao_zona'] for p in roots],keys,ref)
                # Party source covers proportional offices only.
                if name=='partidos':r=f'SELECT * FROM ({r}) WHERE cargo_id IN (6,7,8,13)'
                join=' AND '.join(f'a.{k}=b.{k}' for k in keys)
                condition=' OR '.join(f'b.{v} IS NULL OR (a.ano IS NOT NULL AND a.{u} IS NULL) OR COALESCE(a.{u},0)<>b.{v}' for u,v in zip(measures,ref))
                try:
                    n=c.execute(f'SELECT COUNT(*) FROM ({l}) a FULL JOIN ({r}) b ON {join} WHERE {condition}').fetchone()[0]
                    check('conciliacao_independente_zona',n==0,ano=year,componente=name,ufs=len(common),diferencas=n)
                except Exception as e:check('conciliacao_independente_zona',False,ano=year,componente=name,motivo=str(e)[:500])
    frame=pd.DataFrame(rows);frame.to_csv(out/'cobertura_verificada.csv',index=False)
    # Crosswalk is a current reference: prove cardinality, not historical temporal validity.
    p=data/'crosswalk.csv'
    if p.exists():
        w=pd.read_csv(p,dtype=str)
        bad=w.groupby(['uf','codigo_tse']).codigo_ibge.nunique().gt(1).sum()
        check('crosswalk_cardinalidade_atual',bad==0 and w.codigo_ibge.str.fullmatch(r'\d{7}').all(),chaves_ambiguas=int(bad),linhas=len(w))
    else:check('crosswalk_cardinalidade_atual',False)
    # Catalog hashes verify bytes, not resource content.
    g=read_json(data/'govbr/manifest.json')
    for filename,key in [('catalogo_api.csv','sha256'),('recursos_api.csv','recursos_sha256'),('recursos_quarentena.csv','quarentena_sha256')]:
        p=data/'govbr'/filename
        check('hash_govbr',p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==g.get(key),arquivo=filename)
    report=dict(verificado_em=datetime.now(timezone.utc).isoformat(),recortes=len(frame),recortes_ok=int(frame.status.eq('OK').sum()),controles_ok=int((frame[list(COMPONENTS)]=='OK').sum().sum()),controles_esperados=len(frame)*len(COMPONENTS),testes=checks,segundos=round(time.perf_counter()-start,3),rss_max_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,bytes_public_data=sum(p.stat().st_size for p in data.rglob('*') if p.is_file()))
    report['status']='OK_CONTROLES_VERIFICADOS' if report['recortes_ok']==len(frame) and all(x['status']=='OK' for x in checks) else 'PENDENTE'
    (out/'manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False),flush=True);return report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,default=ROOT/'public_data');p.add_argument('--out',type=Path,default=ROOT/'data/audit_release');p.add_argument('--strict',action='store_true')
    a=p.parse_args();m=run(a.data,a.out)
    if a.strict and m['status']!='OK_CONTROLES_VERIFICADOS':raise SystemExit(1)
