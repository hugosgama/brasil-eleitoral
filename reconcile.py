"""Reconciliação territorial por fonte, ano e chave geográfica. Preserva multiplicidade."""
import argparse,csv,hashlib,json,io,zipfile
from pathlib import Path
from collections import Counter
import pipeline as p

ROOT=Path(__file__).resolve().parent
DIM={'genero':'DS_GENERO','idade':'DS_FAIXA_ETARIA','escolaridade':'DS_GRAU_ESCOLARIDADE','raca':'DS_RACA_COR'}
DOMESTIC=p.UF-{'ZZ'}
FIELDS=['fonte','ano','nivel','uf','codigo','nome','teste','observado','referencia','diferenca','status','origem']
def record(source,year,level,uf,code,name,test,a,b,url):
    return dict(zip(FIELDS,[source,year,level,uf,code,name,test,a,b,a-b if a is not None and b is not None else None,
        'OK' if a is not None and b is not None and a==b else 'DIVERGENTE' if a is not None and b is not None else 'SEM_REFERENCIA' if b is None and a is not None else 'AUSENTE',url]))
def write(path,rows,fields):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def members(z):
    return [n for n in z.namelist() if n.lower().endswith('.csv') and not Path(n).name.lower().startswith('leiame')]
def suffix(n): return Path(n).stem.split('_')[-1].upper()
def read(z,n):
    with z.open(n) as binary,io.TextIOWrapper(binary,encoding='latin-1',newline='') as f:
        r=csv.DictReader(f,delimiter=';')
        r.fieldnames=[k.strip().replace('ï»¿','') for k in r.fieldnames]
        if len(set(r.fieldnames))!=len(r.fieldnames): raise ValueError('Cabeçalhos duplicados')
        for row in r:
            if None in row or any(v is None for v in row.values()): raise ValueError(f'Linha inválida em {n}')
            yield row
def required(row,*names):
    for n in names:
        if n in row and row[n].strip(): return row[n].strip()
    raise ValueError(f'Campos ausentes {names}; disponíveis {sorted(row)}')
def number(row,*names):
    x=int(required(row,*names))
    if x<0: raise ValueError('Medida negativa')
    return x
def registered_electors(row):
    """Total da seção, não aptos de um cargo; falta é erro, não fallback."""
    return number(row,'QT_ELEITOR_SECAO')
def profile(z,files,year,expected):
    totals=Counter(); marginal=Counter(); names={}; count=0
    for n in files:
        for r in read(z,n):
            if number(r,'AA_ELEICAO','ANO_ELEICAO','ANO')!=year: raise ValueError('Ano divergente')
            uf=required(r,'SG_UF')
            if uf not in p.UF: raise ValueError('UF inválida')
            if suffix(n) in p.UF and uf!=suffix(n): raise ValueError('Arquivo estadual contém outra UF')
            if uf not in expected: continue
            code=str(int(required(r,'CD_MUNICIPIO'))); k=(uf,code)
            name=required(r,'NM_MUNICIPIO')
            if k in names and names[k]!=name: raise ValueError(f'Nome municipal conflitante: {k}')
            names[k]=name
            v=number(r,'QT_ELEITORES','QT_ELEITORES_PERFIL')
            totals[k]+=v;count+=1
            for dim,col in DIM.items():
                if dim=='raca' and col not in r: col='DS_COR_RACA'
                marginal[(uf,code,dim,p.label(r,col))]+=v
        print(f'{year} {n}: {count} linhas acumuladas',flush=True)
    return totals,marginal,names,count
def compare(a,b,names,year,test,url):
    rows=[]
    for k in sorted(a.keys()|b.keys()):
        rows.append(record('TSE',year,'municipio',k[0],k[1],names.get(k,''),test,a.get(k),b.get(k),url))
    for uf in sorted({k[0] for k in a.keys()|b.keys()}):
        aa=sum(v for k,v in a.items() if k[0]==uf) if any(k[0]==uf for k in a) else None
        bb=sum(v for k,v in b.items() if k[0]==uf) if any(k[0]==uf for k in b) else None
        rows.append(record('TSE',year,'uf',uf,uf,uf,test,aa,bb,url))
    rows.append(record('TSE',year,'brasil','','BR','Brasil',test,sum(a.values()) if a else None,sum(b.values()) if b else None,url))
    return rows
def tse(year,out):
    root=ROOT
    with (root/'data/seed/eleitorado_nacional.csv').open(encoding='utf-8') as f:
        ref=next(r for r in csv.DictReader(f) if int(r['ano'])==year)
    expected=DOMESTIC-{'DF'} if ref['tipo']=='Municipal' else DOMESTIC|{'ZZ'}
    raw,url=p.download(root,'perfil',year)
    raw,sha=p.save_bronze(root,raw,'perfil_reconciliacao',year,url)
    with zipfile.ZipFile(raw) as z:
        files=members(z); national=[n for n in files if suffix(n) in ('BR','BRASIL')]
        states=[n for n in files if suffix(n) in expected]
        # Some historical archives provide one unqualified national CSV only.
        if not national and not states and len(files)==1: national=files
        if len(national)>1 or len({suffix(n) for n in states})!=len(states) or not (national or states):
            raise ValueError(f'Arquivos ambíguos: {files}')
        if national:
            a,ma,names,na=profile(z,national,year,expected)
        else:
            a,ma,names,na=profile(z,states,year,expected)
        both=bool(national and states)
        if both:
            b,mb,names_b,nb=profile(z,states,year,expected)
        else:
            b,mb,names_b,nb=Counter(),Counter(),{},0
    names={**names_b,**names}
    rows=compare(a,b,names,year,'perfil_brasil_vs_arquivos_uf',url) if both else []
    if not both:
        r=record('TSE',year,'brasil','','BR','Brasil','perfil_brasil_vs_arquivos_uf',None,None,url)
        r['status']='NAO_APLICAVEL'; rows.append(r)
    rows.append(record('TSE',year,'brasil','','BR','Brasil','perfil_vs_total_oficial',sum(a.values()),int(ref['eleitores']),ref['fonte_url']))
    for uf in sorted(expected):
        rows.append(record('TSE',year,'uf',uf,uf,uf,'cobertura_arquivo_uf',int(any(k[0]==uf for k in a)),1,url))
    # Compare every municipality's marginal categories, not only its total.
    bad=Counter()
    if both:
        for key in ma.keys()|mb.keys():
            if ma.get(key)!=mb.get(key): bad[key[:2]]+=1
        for key in sorted(a.keys()|b.keys()):
            rows.append(record('TSE',year,'municipio',key[0],key[1],names.get(key,''),'categorias_divergentes_perfil',bad[key],0,url))
    else:
        r=record('TSE',year,'brasil','','BR','Brasil','categorias_divergentes_perfil',None,None,url)
        r['status']='NAO_APLICAVEL'; rows.append(r)
    # Independent TSE dataset: registered voters by voting location, not demographics.
    local_url=p.URL+f'/eleitorado_locais_votacao/eleitorado_local_votacao_{year}.zip'
    local=Counter(); local_names={}; sections={}; section_totals=Counter(); state_totals=Counter(); local_dates=set(); optional_sections={}; optional_errors=Counter(); local_complete=False; local_sha=''; eligible_totals=Counter()
    try:
        path=p.fetch(root,local_url,f'eleitorado_local_votacao_{year}.zip')
        path,local_sha=p.save_bronze(root,path,'locais_reconciliacao',year,local_url)
        with zipfile.ZipFile(path) as z:
            files=members(z); national=[n for n in files if suffix(n) in ('BR','BRASIL')]
            states=[n for n in files if suffix(n) in expected]
            chosen=national if len(national)==1 else states if len({suffix(n) for n in states})==len(states) and states else files if len(files)==1 else []
            if not chosen: raise ValueError(f'Arquivos de locais ambíguos: {files}')
            for n in chosen:
                for r in read(z,n):
                    uf=required(r,'SG_UF')
                    if uf not in expected: continue
                    # First round only; section is the declared grain, not the polling-place ID.
                    if number(r,'NR_TURNO')!=1: continue
                    if number(r,'AA_ELEICAO','ANO_ELEICAO','ANO')!=year: raise ValueError('Ano divergente nos locais')
                    k=(uf,str(int(required(r,'CD_MUNICIPIO'))))
                    local_names[k]=required(r,'NM_MUNICIPIO')
                    section=k+(str(int(required(r,'NR_ZONA'))),str(int(required(r,'NR_SECAO'))))
                    # Registered population and eligibility for a contest are distinct universes.
                    v=registered_electors(r)
                    measure='QT_ELEITOR_ELEICAO_MUNICIPAL' if ref['tipo']=='Municipal' else 'QT_ELEITOR_ELEICAO_FEDERAL'
                    # Separate the official section total and the state-eligible count.
                    # Do not choose whichever measure happens to match the profile.
                    def optional_measure(col):
                        try: return number(r,col)
                        except (ValueError,TypeError):
                            optional_errors[col]+=1
                            return None
                    sec=v
                    eligible=optional_measure(measure)
                    est=optional_measure('QT_ELEITOR_ELEICAO_ESTADUAL') if ref['tipo']!='Municipal' else None
                    if section in sections:
                        if sections[section]!=v: raise ValueError(f'Seção com contagem obrigatória conflitante: {section}')
                        if optional_sections[section]!=(sec,est,eligible): optional_errors['conflito_medida_opcional']+=1
                        continue
                    sections[section]=v
                    optional_sections[section]=(sec,est,eligible)
                    local[k]+=v
                    if sec is not None: section_totals[k]+=sec
                    if est is not None: state_totals[k]+=est
                    if eligible is not None: eligible_totals[k]+=eligible
                    if r.get('DT_GERACAO'): local_dates.add(r['DT_GERACAO'])
        print(f'Locais {year}: {len(sections)} seções de primeiro turno; eleitores={sum(local.values())}',flush=True)
        rows+=compare(a,local,{**local_names,**names},year,'perfil_vs_locais_votacao',local_url)
        local_complete=True
    except Exception as e:
        print(f'Referência locais indisponível: {type(e).__name__}: {e}',flush=True)
        rows+=compare(a,{},names,year,'perfil_vs_locais_votacao',local_url)
    out.mkdir(parents=True,exist_ok=True)
    # Alternative measures are diagnostic only; not a replacement for the required reconciliation.
    if local_complete:
        diagnostics=[]
        if not optional_errors['QT_ELEITOR_SECAO'] and not optional_errors['conflito_medida_opcional']:
            diagnostics+=compare(a,section_totals,{**local_names,**names},year,'diagnostico_perfil_vs_total_secao',local_url)
        eligible_col='QT_ELEITOR_ELEICAO_MUNICIPAL' if ref['tipo']=='Municipal' else 'QT_ELEITOR_ELEICAO_FEDERAL'
        if not optional_errors[eligible_col] and not optional_errors['conflito_medida_opcional']:
            label='diagnostico_perfil_vs_aptos_municipais' if ref['tipo']=='Municipal' else 'diagnostico_perfil_vs_aptos_federais'
            diagnostics+=compare(a,eligible_totals,{**local_names,**names},year,label,local_url)
        if ref['tipo']!='Municipal' and not optional_errors['QT_ELEITOR_ELEICAO_ESTADUAL'] and not optional_errors['conflito_medida_opcional']:
            diagnostics+=compare(a,state_totals,{**local_names,**names},year,'diagnostico_perfil_vs_aptos_estaduais',local_url)
        if diagnostics: write(out/f'diagnostico_perfil_{year}.csv',diagnostics,FIELDS)
        print(f'Medidas locais {year}: principal={sum(local.values())}, secao={sum(section_totals.values())}, estadual={sum(state_totals.values())}, geracao={sorted(local_dates)}, erros_opcionais={dict(optional_errors)}',flush=True)
    write(out/f'tse_{year}.csv',rows,FIELDS)
    summary=Counter(r['status'] for r in rows)
    print(f'{year}: nacional={na} linhas; estaduais={nb}; resultados={dict(summary)}',flush=True)
    (out/f'manifesto_{year}.json').write_text(json.dumps({'ano':year,'sha_perfil':sha,'linhas_nacional':na,'linhas_estaduais':nb,'status':dict(summary),'medida_locais':'QT_ELEITOR_SECAO','sha_locais':local_sha if local_complete else ''},ensure_ascii=False))
    # Publish marginal profile only if every test including independent local reference passes.
    if all(r['status'] in ('OK','NAO_APLICAVEL') for r in rows):
        state=Counter()
        for (uf,code,dim,cat),v in ma.items(): state[(uf,dim,cat)]+=v
        write(out/f'perfil_{year}.csv',[dict(ano=year,uf=uf,dimensao=dim,categoria=cat,eleitores=v) for (uf,dim,cat),v in sorted(state.items())],['ano','uf','dimensao','categoria','eleitores'])
        write(out/f'eleitorado_municipal_{year}.csv',[dict(ano=year,uf=uf,codigo_tse=code,municipio=names[(uf,code)],eleitores=v) for (uf,code),v in sorted(a.items())],['ano','uf','codigo_tse','municipio','eleitores'])
def sidra(root,level):
    url=f'https://apisidra.ibge.gov.br/values/t/4714/n{level}/all/v/93/p/2022'
    raw=p.fetch(root,url,f'sidra_4714_n{level}.json')
    raw,_=p.save_bronze(root,raw,'IBGE_RECON',2022,url)
    data=json.loads(raw.read_text(encoding='utf-8-sig'))[1:]
    result={}
    for r in data:
        code=r['D1C']
        if code in result: raise ValueError('Código IBGE duplicado')
        result[code]=int(r['V'])
    return result,url
def ibge(out):
    with (ROOT/'public_data/populacao.csv').open(encoding='utf-8') as f:
        rows=list(csv.DictReader(f))
    a={}
    for r in rows:
        if r['territorio'] in a or int(r['ano'])!=2022: raise ValueError('Partição inválida')
        a[r['territorio']]=int(float(r['valor']))
    b,url=sidra(ROOT,6); uf,ufurl=sidra(ROOT,3); br,brurl=sidra(ROOT,1)
    report=[record('IBGE',2022,'municipio',k[:2],k,'','snapshot_vs_sidra_municipio',a.get(k),b.get(k),url) for k in sorted(a.keys()|b.keys())]
    for k in sorted(uf.keys()|{x[:2] for x in a}):
        report.append(record('IBGE',2022,'uf',k,k,'','soma_municipios_vs_sidra_uf',sum(v for m,v in a.items() if m[:2]==k),uf.get(k),ufurl))
    report.append(record('IBGE',2022,'brasil','','BR','Brasil','soma_municipios_vs_sidra_brasil',sum(a.values()),br.get('1'),brurl))
    write(out/'ibge_2022.csv',report,FIELDS)
    print(f'IBGE: {len(a)} municípios; {len(uf)} UFs; resultados {dict(Counter(r["status"] for r in report))}',flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--ano',type=int,choices=p.YEARS);ap.add_argument('--ibge',action='store_true');ap.add_argument('--out',type=Path,default=Path('reconciliation'));args=ap.parse_args()
    if args.ibge: ibge(args.out)
    elif args.ano: tse(args.ano,args.out)
    else: ap.error('Informe --ano ou --ibge')
