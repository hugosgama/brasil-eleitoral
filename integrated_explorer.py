"""Exploração integrada: um contexto, fatos com grãos distintos e filtros em cascata."""
from pathlib import Path
import json,unicodedata
import pandas as pd
import altair as alt
import streamlit as st
from dashboard_analytics import read_parquet,map_chart,graph
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'public_data'
ALL='Todos'
def norm(x):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(x).casefold()) if not unicodedata.combining(c))
def code(x): return str(x).lstrip('0') or '0'
def search_options(options,labels,term):
    tokens=norm(term).split()
    return [k for k in options if all(t in norm(str(k)+' '+labels.get(k,'')) for t in tokens)]
def choose(label,options,key,labels=None):
    """Invalidate only selections incompatible with the parent filter."""
    labels=labels or {}
    options=list(options)
    if not options: return None
    if st.session_state.get(key) not in options:
        st.session_state[key]=options[0]
    return st.selectbox(label,options,key=key,format_func=lambda v:labels.get(v,str(v)))
def approved_years(folder):
    result=[]
    for f in folder.glob('manifest_*.json'):
        m=json.loads(f.read_text(encoding='utf-8'))
        y=int(m['ano'])
        if m.get('status')=='OK' and all((folder/f'{p}_uf_{y}.parquet').exists() for p in ('votos','apuracao')):
            result.append(y)
    return sorted(set(result),reverse=True)
def scope(frame,region,uf,region_map):
    if frame.empty: return frame
    d=frame
    if region!=ALL: d=d[d.uf.map(region_map)==region]
    if uf!=ALL: d=d[d.uf==uf]
    return d
def muni_options(pop,elec,walk,uf):
    """Keep TSE identities explicit; map only by official correspondence, never by name."""
    opts={}
    if uf==ALL: return opts
    for r in pop[pop.uf==uf].itertuples() if not pop.empty else []:
        opts['I:'+str(r.territorio)]=str(r.municipio)+' · IBGE '+str(r.territorio)
    mapping=dict(zip(walk.codigo_tse,walk.codigo_ibge)) if not walk.empty else {}
    for r in elec[elec.uf==uf].itertuples() if not elec.empty else []:
        t=code(r.codigo_tse);i=mapping.get(t)
        key='I:'+i if i is not None else 'T:'+t
        if key not in opts: opts[key]=str(r.municipio)+' · '+('IBGE '+i if i is not None else 'TSE '+t)
        if i is not None and ('TSE '+t) not in opts[key]: opts[key]+=' · TSE '+t
    return dict(sorted(opts.items(),key=lambda kv:norm(kv[1])))
def municipal_scope(d,mun,walk):
    if mun==ALL or d.empty: return d
    if 'codigo_tse' not in d.columns: return d.iloc[:0]
    if mun.startswith('T:'): codes={mun[2:]}
    else: codes=set(walk.loc[walk.codigo_ibge==mun[2:],'codigo_tse']) if not walk.empty else set()
    return d[d.codigo_tse.astype(str).map(code).isin(codes)]
def sum_or_none(d,col):
    if d.empty or col not in d or d[col].isna().any(): return None
    return int(d[col].sum())
def share(n,d): return 100*n/d if n is not None and d is not None and d>0 else None
def breakdown(d,level,metric,region_map,uf_names):
    if d.empty: return pd.DataFrame(columns=['chave','nome','valor','percentual'])
    d=d.copy()
    if level=='regiao': d['chave']=d.uf.map(region_map);d['nome']=d.chave
    elif level=='uf': d['chave']=d.uf;d['nome']=d.uf.map(uf_names)
    elif 'codigo_tse' in d: d['chave']='T:'+d.codigo_tse.astype(str).map(code);d['nome']=d.municipio
    else: d['chave']='I:'+d.territorio.astype(str);d['nome']=d.municipio
    # Aggregate by stable identity; names are labels, not keys.
    q=d.groupby('chave',as_index=False).agg(nome=('nome','first'),valor=(metric,lambda x:x.sum(min_count=len(x))))
    total=q.valor.sum(min_count=len(q))
    q['percentual']=100*q.valor/total if pd.notna(total) and total>0 else None
    return q.sort_values('valor',ascending=False)
@st.cache_data(show_spinner=False)
def zone_csv(path,mtime):
    return pd.read_csv(path,dtype={'uf':str,'codigo_tse':str,'zona':str,'codigo':str,'ap':str,'ra':str})
def zone_load(path):
    return zone_csv(str(path),path.stat().st_mtime_ns) if path.exists() else pd.DataFrame()
def zone_approved(folder,year,prefix='manifest'):
    f=folder/f'{prefix}_{year}.json'
    return f.exists() and json.loads(f.read_text()).get('status')=='OK'
def zone_scope(d,z):
    if d.empty or z==ALL:return d
    if 'zona' not in d:return d.iloc[:0]
    return d[d.zona.astype(str).map(code)==z]
def rio_panel(fmt,bars,csv_table):
    folder=DATA/'rio';mf=folder/'manifest.json'
    if not mf.exists():
        st.info('AP, RA e bairros: carga oficial IPP em validação.')
        return
    m=json.loads(mf.read_text())
    st.caption('Fonte: Instituto Pereira Passos, divisões administrativas do Censo 2022. AP e RA não equivalem a zonas eleitorais.')
    if m.get('status')!='OK':
        st.warning('A conciliação das divisões administrativas com o Censo municipal ainda não foi aprovada.')
        q=zone_load(folder/'quality.csv')
        if not q.empty:csv_table(q,'rio_qualidade')
        return
    b=zone_load(folder/'bairro.csv');r=zone_load(folder/'ra.csv');a=zone_load(folder/'ap.csv')
    ap=choose('Área de planejamento (AP)',[ALL]+a.codigo.tolist(),'ix_rio_ap',dict(zip(a.codigo,a.nome)))
    rr=r if ap==ALL else r[r.ap==ap]
    ra=choose('Região administrativa (RA)',[ALL]+rr.codigo.tolist(),'ix_rio_ra',dict(zip(rr.codigo,rr.nome)))
    bb=b if ap==ALL else b[b.ap==ap]
    if ra!=ALL:bb=bb[bb.ra==ra]
    bairro=choose('Bairro',[ALL]+bb.codigo.tolist(),'ix_rio_bairro',dict(zip(bb.codigo,bb.nome)))
    if bairro!=ALL:bb=bb[bb.codigo==bairro]
    c,d=st.columns(2);c.metric('População residente (2022)',fmt(bb.valor.sum()));d.metric('Domicílios (2022)',fmt(bb.domicilios.sum()))
    if bairro!=ALL or ra!=ALL: g=bb;layer='bairro'
    elif ap!=ALL: g=rr;layer='ra'
    else:g=a;layer='ap'
    bars(g.sort_values('valor',ascending=False),'nome','valor','População residente',limit=20)
    map_chart(g,folder/f'{layer}.geojson',title='População residente')
    csv_table(bb,'rio_bairros')
    st.caption('Não há cruzamento eleitoral AP/RA/bairro sem correspondência espacial de locais de votação validada.')
def context_panel(region,uf,mun,zone,uf_codes,fmt,bars,csv_table):
    folder=DATA/'context'
    if zone!=ALL:
        st.info('Indicadores socioeconômicos e de segurança não possuem correspondência validada por zona eleitoral. Retorne ao município para consultá-los.')
        return
    reg_codes={'Norte':'1','Nordeste':'2','Sudeste':'3','Sul':'4','Centro-Oeste':'5'}
    if uf=='ZZ' or region=='Exterior' or (mun!=ALL and not mun.startswith('I:')):
        st.info('Sem território IBGE correspondente neste recorte.');return
    level,k=(6,mun[2:]) if mun!=ALL else (3,uf_codes[uf]) if uf!=ALL else (2,reg_codes[region]) if region!=ALL else (1,'1')
    st.markdown('**Contexto socioeconômico — IBGE**')
    df=zone_load(folder/'ibge.csv')
    if not df.empty and (folder/'ibge_manifest.json').exists() and json.loads((folder/'ibge_manifest.json').read_text()).get('status')=='OK':
        d=df[(df.nivel==level)&(df.codigo==k)]
        if d.empty:st.info('Indicador não disponível neste recorte.')
        else:
            for r in d.itertuples():
                st.metric(r.indicador+' ('+str(r.ano)+')',fmt(r.valor*1000)+' R
    folder=DATA/'results'
    region_map={v[0]:v[2] for v in UF.values()}|{'ZZ':'Exterior'}
    names={v[0]:v[1] for v in UF.values()}|{'ZZ':'Exterior'}
    uf_codes={v[0]:k for k,v in UF.items()}
    good=approved_years(folder)
    py=set(municipal.ano.astype(int)) if not municipal.empty else set()
    years=sorted(set(good)|py|({int(y) for y in history.ano} if not history.empty else set()),reverse=True)
    if not years: years=[2022]
    # Prefer newest approved territorial profile initially; selecting a year never silently substitutes it.
    if 'ix_year' not in st.session_state: st.session_state.ix_year=max(py or set(good) or set(years))
    st.subheader('Exploração integrada')
    st.caption('Um recorte compartilhado por todos os painéis abaixo. Digite nos seletores ou use a busca por texto, sem acentos.')
    a,b,c=st.columns(3)
    with a: year=choose('Ano eleitoral',years,'ix_year')
    with b: region=choose('Região',[ALL]+sorted(set(region_map.values())),'ix_region')
    with c: state_term=st.text_input('Buscar estado / UF',key='ix_state_search',placeholder='Ex.: Rio de Janeiro ou RJ')
    eligible=[u for u in sorted(names,key=lambda u:norm(names[u])) if region==ALL or region_map[u]==region]
    eligible=search_options(eligible,names,state_term)
    uf=choose('Estado',[ALL]+eligible,'ix_uf',names|{ALL:'Todos os estados'})
    if state_term and not eligible: st.warning('Nenhum estado corresponde à busca. Limpe o texto para restaurar as opções.')
    if state_term and uf==ALL: st.caption('A busca restringe as opções; selecione um estado para aplicar o recorte.')
    full_e=municipal[municipal.ano==year].copy() if not municipal.empty else pd.DataFrame()
    v=d=pd.DataFrame()
    if year in good:
        v=read_parquet(folder/f'votos_uf_{year}.parquet')
        d=read_parquet(folder/f'apuracao_uf_{year}.parquet')
        if uf!=ALL:
            vp=folder/f'votos_{year}_{uf}.parquet';dp=folder/f'apuracao_{year}_{uf}.parquet'
            if vp.exists() and dp.exists(): v=read_parquet(vp);d=read_parquet(dp)
            else: v=scope(v,region,uf,region_map);d=scope(d,region,uf,region_map)
        else: v=scope(v,region,uf,region_map);d=scope(d,region,uf,region_map)
    walk=pd.DataFrame()
    if uf!=ALL and (DATA/'crosswalk.csv').exists():
        walk=pd.read_csv(DATA/'crosswalk.csv',dtype=str)
        walk=walk[walk.uf==uf].copy()
        walk['codigo_tse']=walk.codigo_tse.map(code)
    elect_names=full_e[['uf','codigo_tse','municipio']] if not full_e.empty else pd.DataFrame(columns=['uf','codigo_tse','municipio'])
    if not d.empty and 'codigo_tse' in d: elect_names=pd.concat([elect_names,d[['uf','codigo_tse','municipio']]]).drop_duplicates()
    opts=muni_options(pop,elect_names,walk,uf)
    a,b=st.columns(2)
    with a: term=st.text_input('Buscar município',key='ix_mun_search',disabled=uf==ALL,placeholder='Nome ou código')
    with b: mun=choose('Município',[ALL]+search_options(list(opts),opts,term),'ix_mun',opts|{ALL:'Todos os municípios'})
    if term and uf!=ALL and not search_options(list(opts),opts,term): st.warning('Município não encontrado no estado selecionado.')
    if term and mun==ALL and uf!=ALL: st.caption('Selecione um município encontrado para aplicar o recorte.')
    zfolder=DATA/'zones'
    z=zone_load(zfolder/f'eleitorado_{year}.csv') if zone_approved(zfolder,year) else pd.DataFrame()
    z=municipal_scope(scope(z,region,uf,region_map),mun,walk)
    zv=zd=pd.DataFrame()
    if uf!=ALL and year in good and zone_approved(zfolder,year,'results_manifest'):
        vp=zfolder/f'votos_zona_{year}_{uf}.parquet';dp=zfolder/f'apuracao_zona_{year}_{uf}.parquet'
        if vp.exists() and dp.exists():
            zv=municipal_scope(read_parquet(vp),mun,walk)
            zd=municipal_scope(read_parquet(dp),mun,walk)
    available=set()
    for frame in (z,zd):
        if not frame.empty:available.update(frame.zona.astype(str).map(code))
    zl={k:'Zona '+k for k in sorted(available,key=int)}
    za,zb=st.columns(2)
    with za:zt=st.text_input('Buscar zona eleitoral',key='ix_zone_search',disabled=uf==ALL,placeholder='Número da zona')
    with zb:zone=choose('Zona eleitoral',[ALL]+search_options(list(zl),zl,zt) if uf!=ALL else [ALL],'ix_zone',zl|{ALL:'Todas as zonas'})
    if uf==ALL:st.caption('Selecione uma UF para identificar zonas eleitorais; o número da zona não é único nacionalmente.')
    elif not available:st.caption('Zonas eleitorais: sem partição conciliada para o ano/território.')
    elif zt and not search_options(list(zl),zl,zt):st.warning('Nenhuma zona encontrada.')
    level='zona eleitoral' if zone!=ALL else 'município' if mun!=ALL else 'UF' if uf!=ALL else 'região' if region!=ALL else 'Brasil'
    st.markdown('**Recorte ativo:** '+' › '.join([str(year), 'Brasil', *([region] if region!=ALL else []), *([names[uf]] if uf!=ALL else []), *([opts[mun]] if mun!=ALL else []), *(['Zona '+zone] if zone!=ALL else [])]))
    st.caption('Nível: '+level+'. Censo fixo em 2022; eleitorado e votação usam o ano escolhido. Correspondência municipal atual não comprova limites históricos.')
    if st.button('Limpar filtros de exploração',key='ix_reset'):
        for k in list(st.session_state):
            if k.startswith('ix_') and k!='ix_reset': del st.session_state[k]
        st.rerun()
    p=scope(pop,region,uf,region_map)
    e=scope(full_e,region,uf,region_map)
    if mun!=ALL:
        p=p[p.territorio==mun[2:]] if not p.empty and mun.startswith('I:') else p.iloc[:0]
        e=municipal_scope(e,mun,walk)
        d=municipal_scope(d,mun,walk);v=municipal_scope(v,mun,walk)
    if zone==ALL and not zd.empty and not zv.empty:
        d=zd;v=zv
    if zone!=ALL:
        # No cadastral/census geography is assigned to a zone without a validated bridge.
        p=p.iloc[:0]
        e=zone_scope(z,zone)
        v=zone_scope(zv,zone);d=zone_scope(zd,zone)
        st.caption('O recorte por zona utiliza apenas partições de zona aprovadas. População censitária por zona não disponível.')
    fmtv=lambda n:fmt(n) if n is not None else '—'
    pctv=lambda n:pct(n) if n is not None else '—'
    a,b,c=st.columns(3)
    a.metric('População residente (2022)',fmtv(sum_or_none(p,'valor')))
    b.metric('Eleitorado apto (perfil)',fmtv(sum_or_none(e,'eleitores')))
    c.metric('Nível territorial',level)
    st.caption('— = sem dado publicado para o recorte, não zero. População e eleitorado não são o mesmo universo.')
    labels=['Território e mapas','Votação e candidaturas','Perfil demográfico','AP, RA e bairros','Socioeconomia e violência','Cobertura e qualidade']
    first={'Resultados eleitorais':'Votação e candidaturas','Perfil eleitoral':'Perfil demográfico','Rio de Janeiro':'AP, RA e bairros'}.get(focus,labels[0])
    labels=[first]+[x for x in labels if x!=first]
    tabs=dict(zip(labels,st.tabs(labels)))
    tab_geo,tab_vote,tab_demo,tab_rio,tab_context,tab_quality=[tabs[x] for x in ['Território e mapas','Votação e candidaturas','Perfil demográfico','AP, RA e bairros','Cobertura e qualidade']]
    with tab_geo:
        st.markdown('**Distribuição territorial e detalhamento**')
        if not z.empty and uf!=ALL:
            zz=zone_scope(z,zone).groupby('zona',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
            zz['percentual']=100*zz.eleitores/zz.eleitores.sum() if zz.eleitores.sum() else None
            st.markdown('**Eleitorado por zona eleitoral**')
            bars(zz,'zona','eleitores','Eleitores',limit=20);csv_table(zz,'ix_zonas')
            st.caption('Zona identificada por UF + número; pode abranger mais de um município.')
        source=choose('Medida territorial',['Eleitorado apto'] if zone!=ALL else ['População 2022','Eleitorado apto'],'ix_geo_measure')
        f,metric=(p,'valor') if source=='População 2022' else (e,'eleitores')
        if f.empty: st.info('Sem dados conciliados dessa medida neste recorte.')
        else:
            levels=['regiao','uf'] if uf==ALL else ['municipio']
            nextlevel=choose('Agrupar por',levels,'ix_geo_level',{'regiao':'Região','uf':'Estado','municipio':'Município'})
            q=breakdown(f,nextlevel,metric,region_map,names)
            bars(q,'nome','valor',source,limit=20);csv_table(q,'ix_geografia')
            if mun==ALL and zone==ALL and not q.empty:
                choices={r.chave:r.nome for r in q.itertuples()}
                selected=choose('Aprofundar território',[ALL]+list(choices),'ix_drill',choices|{ALL:'Selecione um território'})
                def drill():
                    if selected==ALL:return
                    st.session_state.ix_state_search=''
                    st.session_state.ix_mun_search=''
                    st.session_state.ix_drill=ALL
                    if nextlevel=='regiao':
                        st.session_state.ix_region=selected;st.session_state.ix_uf=ALL;st.session_state.ix_mun=ALL
                    elif nextlevel=='uf':
                        st.session_state.ix_uf=selected;st.session_state.ix_region=region_map[selected];st.session_state.ix_mun=ALL
                    else:
                        target=selected
                        if target.startswith('T:') and not walk.empty:
                            match=walk[walk.codigo_tse==target[2:]]
                            if not match.empty: target='I:'+match.iloc[0].codigo_ibge
                        st.session_state.ix_mun=target
                st.button('Abrir nível selecionado',key='ix_drill_btn',on_click=drill,disabled=selected==ALL)
            if uf==ALL:
                m=breakdown(f,'uf',metric,region_map,names);m['codigo']=m.chave.map(uf_codes)
                shape=DATA/'maps'/'BR_UF_2022.geojson'
            else:
                m=breakdown(f,'municipio',metric,region_map,names)
                mapping=dict(zip(walk.codigo_tse,walk.codigo_ibge)) if not walk.empty else {}
                m['codigo']=m.chave.map(lambda k:k[2:] if k.startswith('I:') else mapping.get(k[2:]))
                shape=DATA/'maps'/f'{uf}_Municipios_2022.geojson'
            m=m.dropna(subset=['codigo'])
            if not m.empty:
                st.caption(f'{len(m)} territórios com código cartográfico no recorte. '+('Mapa mostra os municípios associados à zona, não seu polígono.' if zone!=ALL else ''))
                map_chart(m,shape,title=source)
    with tab_vote:
        if year not in good:
            st.info('Votação por candidato e partido indisponível para este ano: a publicação depende de conciliação integral.')
            if good:
                st.caption('Anos com votação aprovada: '+', '.join(map(str,good)))
                def go_approved(): st.session_state.ix_year=good[0]
                st.button('Abrir ano mais recente com votação aprovada',key='ix_approved',on_click=go_approved)
        elif d.empty or v.empty: st.info('Sem votação/apuração publicada para este território ou zona.')
        else:
            # Apply election/round/cargo before party/candidate. Keep denominator independent.
            a,b,c=st.columns(3)
            with a: election=choose('Código da eleição',sorted(d.eleicao.unique()),'ix_election')
            d=d[d.eleicao==election];v=v[v.eleicao==election]
            with b: turn=choose('Turno',sorted(d.turno.unique()),'ix_turn')
            d=d[d.turno==turn];v=v[v.turno==turn]
            cargo_names=dict(zip(d.cargo_id,d.cargo))
            with c: cargo=choose('Cargo',sorted(cargo_names,key=lambda k:norm(cargo_names[k])),'ix_cargo',cargo_names)
            d=d[d.cargo_id==cargo];v=v[v.cargo_id==cargo]
            a,b=st.columns(2)
            party_labels={k:str(k) for k in v.partido.unique()}
            with a: pt=st.text_input('Buscar partido',key='ix_party_search',placeholder='Sigla do partido')
            with b: party=choose('Partido político',[ALL]+search_options(sorted(party_labels),party_labels,pt),'ix_party')
            if pt and not search_options(list(party_labels),party_labels,pt): st.warning('Nenhum partido encontrado neste recorte.')
            elif pt and party==ALL: st.caption('Selecione a sigla encontrada para aplicar o filtro partidário.')
            q=v if party==ALL else v[v.partido==party]
            candidate_rows=q[['candidato_id','candidato','partido']].drop_duplicates()
            labels={str(r.candidato_id):f'{r.candidato} · {r.partido} · {r.candidato_id}' for r in candidate_rows.itertuples()}
            a,b=st.columns(2)
            with a: ct=st.text_input('Buscar candidato',key='ix_candidate_search',placeholder='Nome de urna ou ID')
            with b: cid=choose('Candidatura',[ALL]+search_options(sorted(labels,key=lambda k:norm(labels[k])),labels,ct),'ix_candidate',labels|{ALL:'Todas as candidaturas'})
            if ct and not search_options(list(labels),labels,ct): st.warning('Nenhuma candidatura encontrada neste recorte.')
            elif ct and cid==ALL: st.caption('Selecione uma candidatura encontrada para aplicar o filtro.')
            if cid!=ALL: q=q[q.candidato_id.astype(str)==cid]
            nominal=sum_or_none(d,'nominais_validos');legend=sum_or_none(d,'legenda_validos')
            valid=nominal+legend if nominal is not None and legend is not None else None
            apt=sum_or_none(d,'aptos');turnout=sum_or_none(d,'comparecimento')
            selected_votes=sum_or_none(q,'votos')
            a,b,c=st.columns(3);a.metric('Aptos na apuração',fmtv(apt));b.metric('Comparecimento (%)',pctv(share(turnout,apt)));c.metric('Abstenção (%)',pctv(share(sum_or_none(d,'abstencoes'),apt)))
            a,b,c=st.columns(3);a.metric('Votos selecionados',fmtv(selected_votes));b.metric('% dos nominais válidos',pctv(share(selected_votes,nominal)));c.metric('% dos válidos totais',pctv(share(selected_votes,valid)))
            a,b,c=st.columns(3);a.metric('Votos válidos',fmtv(valid));b.metric('Brancos',fmtv(sum_or_none(d,'brancos')));c.metric('Nulos',fmtv(sum_or_none(d,'nulos')))
            st.caption('Aptos e comparecimento: universo do território, eleição, cargo e turno. Partido/candidato altera somente numeradores de votação. Ranking partidário exclui legenda.')
            if not q.empty:
                parties=q.groupby('partido',as_index=False).votos.sum().sort_values('votos',ascending=False)
                candidates=q.groupby(['candidato_id','candidato','partido'],as_index=False).votos.sum().sort_values('votos',ascending=False)
                candidates['rotulo']=candidates.candidato+' · '+candidates.partido+' · '+candidates.candidato_id.astype(str)
                for frame in (parties,candidates): frame['pct_nominais']=100*frame.votos/nominal if nominal else None
                bars(parties,'partido','votos','Votos nominais válidos',limit=20)
                bars(candidates,'rotulo','votos','Votos nominais válidos',limit=20)
                csv_table(candidates,'ix_candidatos');graph(q)
                if 'zona' in q.columns:
                    zt=q.groupby('zona',as_index=False).votos.sum().sort_values('votos',ascending=False)
                    st.markdown('**Votação por zona eleitoral**');bars(zt,'zona','votos','Votos nominais válidos',limit=20);csv_table(zt,'ix_votos_zona')
                geography='uf' if uf==ALL else 'municipio'
                if geography=='uf' or 'codigo_tse' in d:
                    base=breakdown(d,geography,'nominais_validos',region_map,names).rename(columns={'valor':'total_nominal'})
                    counts=breakdown(q,geography,'votos',region_map,names)[['chave','valor']]
                    m=base.merge(counts,on='chave',how='left').fillna({'valor':0})
                    measure=choose('Medida do mapa eleitoral',['Votos','% dos nominais válidos'],'ix_vote_map')
                    if measure!='Votos': m['valor']=100*m.valor/m.total_nominal.where(m.total_nominal>0)
                    mapping=dict(zip(walk.codigo_tse,walk.codigo_ibge)) if not walk.empty else {}
                    m['codigo']=m.chave.map(uf_codes) if uf==ALL else m.chave.map(lambda k:mapping.get(k[2:]))
                    shape=DATA/'maps'/('BR_UF_2022.geojson' if uf==ALL else f'{uf}_Municipios_2022.geojson')
                    m=m.dropna(subset=['codigo'])
                    if not m.empty: map_chart(m,shape,title=measure)
    with tab_demo:
        h=pd.DataFrame()
        if (mun!=ALL or zone!=ALL) and uf!=ALL:
            if zone_approved(zfolder,year):
                h=zone_load(zfolder/f'perfil_{year}_{uf}.csv')
                h=zone_scope(municipal_scope(h,mun,walk),zone)
        elif not profile.empty:
            h=scope(profile[profile.ano==year],region,uf,region_map)
        if h.empty: st.info('Perfil não publicado nesta granularidade. Não atribuímos as distribuições estaduais a municípios ou zonas.')
        else:
            if h.empty: st.info('Perfil não publicado para este ano e território.')
            else:
                dims={'genero':'Gênero','idade':'Faixa etária','escolaridade':'Escolaridade','raca':'Raça/cor'}
                dim=choose('Dimensão demográfica',sorted(h.dimensao.unique()),'ix_demographic',dims)
                q=h[h.dimensao==dim].groupby('categoria',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
                q['percentual']=100*q.eleitores/q.eleitores.sum() if q.eleitores.sum() else None
                bars(q,'categoria','eleitores','Eleitores');csv_table(q,'ix_demografia')
                st.caption('Distribuição marginal do eleitorado; não identifica como grupos demográficos votaram.')
    with tab_rio:
        if uf=='RJ' and mun=='I:3304557' and zone==ALL:
            rio_panel(fmt,bars,csv_table)
        else:
            st.info('AP, RA e bairros são divisões da capital. Selecione RJ → município Rio de Janeiro, sem filtro de zona.')
            def capital():
                st.session_state.ix_region='Sudeste';st.session_state.ix_uf='RJ';st.session_state.ix_state_search=''
                st.session_state.ix_mun='I:3304557';st.session_state.ix_mun_search=''
                st.session_state.ix_zone=ALL;st.session_state.ix_zone_search=''
            st.button('Abrir município do Rio de Janeiro',key='ix_rio_capital',on_click=capital)
    with tab_context:
        context_panel(region,uf,mun,zone,uf_codes,fmt,bars,csv_table)
    with tab_quality:
        st.markdown('**Disponibilidade por granularidade**')
        st.dataframe(pd.DataFrame([
            ['Censo 2022','Brasil → região → UF → município','Disponível no recorte' if not p.empty else 'Sem dado'],
            ['Eleitorado apto','Brasil → região → UF → município','Disponível no recorte' if not e.empty else 'Sem dado'],
            ['Perfil marginal','Brasil → região → UF','Disponível conforme ano' if not profile.empty and year in set(profile.ano) else 'Sem dado'],
            ['Votação e apuração','Brasil → região → UF → município; eleição → turno → cargo → partido → candidato','Ano aprovado' if year in good else 'Aguardando aprovação'],
            ['Zona eleitoral','UF + município + número de zona','Eleitorado aprovado' if zone_approved(zfolder,year) else 'Aguardando conciliação'],
            ['Votação por zona','Ano, eleição, turno, cargo, UF, município, zona e candidato','Aprovado' if zone_approved(zfolder,year,'results_manifest') and year in good else 'Aguardando conciliação'],
            ['Seção e local de votação','Granularidade inferior à zona','Pendente de snapshots conciliados'],
            ['AP, RA, bairro (Rio)','Censo 2022 da capital','IPP conciliado; vínculo eleitoral pendente' if (DATA/'rio'/'manifest.json').exists() and json.loads((DATA/'rio'/'manifest.json').read_text()).get('status')=='OK' else 'Pendente'],
            ['Socioeconomia e violência','IBGE por nível; ISP por município RJ','Consulte manifestos e ano de referência']
        ],columns=['Base','Grão','Situação']),hide_index=True,use_container_width=True)
        if not history.empty: csv_table(history[history.ano==year],'ix_qualidade')
        for prefix in ('manifest','results_manifest'):
            mf=zfolder/f'{prefix}_{year}.json'
            if mf.exists(): st.json(json.loads(mf.read_text()),expanded=False)
 if r.unidade=='Mil Reais' else f'{r.valor:.2f}%')
            csv_table(d,'ix_socio')
        st.caption('Ano de referência próprio da fonte. PIB não é renda domiciliar. Rendimento refere-se aos moradores em domicílios particulares permanentes ocupados, com exclusões definidas pelo IBGE. Taxas oficiais por nível, nunca médias simples de municípios.')
    else:st.info('PIB, rendimento e alfabetização: integração em validação.')
    st.markdown('**Segurança pública — ISP/RJ**')
    if uf!='RJ':
        st.info('A base ISP cobre somente o estado do Rio de Janeiro. Cobertura nacional de violência ainda não integrada.')
        return
    d=zone_load(folder/'isp.csv')
    if d.empty or not (folder/'isp_manifest.json').exists() or json.loads((folder/'isp_manifest.json').read_text()).get('status')!='OK':
        st.info('Série municipal de violência em validação.');return
    if mun!=ALL:d=d[d.codigo==mun[2:]]
    if d.empty:st.info('Sem registros publicados no recorte.');return
    indicator=choose('Indicador de segurança',sorted(d.indicador.unique()),'ix_violence_indicator')
    d=d[d.indicador==indicator]
    q=d.groupby('ano',as_index=False).valor.sum()
    y=choose('Ano de referência da segurança',sorted(q.ano.unique(),reverse=True),'ix_violence_year')
    st.metric(indicator+' ('+str(y)+')',fmt(q[q.ano==y].valor.iloc[0]))
    st.altair_chart(alt.Chart(q).mark_line(point=True).encode(x=alt.X('ano:O',title='Ano'),y=alt.Y('valor:Q',title='Contagem registrada'),tooltip=['ano:O','valor:Q']),use_container_width=True)
    csv_table(d,'ix_violence')
    st.caption('Anos completos; contagens oficiais de registros ou vítimas conforme indicador. Não representam risco individual. Não inferir causalidade eleitoral.')
    st.markdown('[Metodologia ISP](https://www.ispdados.rj.gov.br/Notas.html)')

def integrated(UF,pop,profile,municipal,history,fmt,pct,bars,csv_table,focus='Exploração integrada'):
    folder=DATA/'results'
    region_map={v[0]:v[2] for v in UF.values()}|{'ZZ':'Exterior'}
    names={v[0]:v[1] for v in UF.values()}|{'ZZ':'Exterior'}
    uf_codes={v[0]:k for k,v in UF.items()}
    good=approved_years(folder)
    py=set(municipal.ano.astype(int)) if not municipal.empty else set()
    years=sorted(set(good)|py|({int(y) for y in history.ano} if not history.empty else set()),reverse=True)
    if not years: years=[2022]
    # Prefer newest approved territorial profile initially; selecting a year never silently substitutes it.
    if 'ix_year' not in st.session_state: st.session_state.ix_year=max(py or set(good) or set(years))
    st.subheader('Exploração integrada')
    st.caption('Um recorte compartilhado por todos os painéis abaixo. Digite nos seletores ou use a busca por texto, sem acentos.')
    a,b,c=st.columns(3)
    with a: year=choose('Ano eleitoral',years,'ix_year')
    with b: region=choose('Região',[ALL]+sorted(set(region_map.values())),'ix_region')
    with c: state_term=st.text_input('Buscar estado / UF',key='ix_state_search',placeholder='Ex.: Rio de Janeiro ou RJ')
    eligible=[u for u in sorted(names,key=lambda u:norm(names[u])) if region==ALL or region_map[u]==region]
    eligible=search_options(eligible,names,state_term)
    uf=choose('Estado',[ALL]+eligible,'ix_uf',names|{ALL:'Todos os estados'})
    if state_term and not eligible: st.warning('Nenhum estado corresponde à busca. Limpe o texto para restaurar as opções.')
    if state_term and uf==ALL: st.caption('A busca restringe as opções; selecione um estado para aplicar o recorte.')
    full_e=municipal[municipal.ano==year].copy() if not municipal.empty else pd.DataFrame()
    v=d=pd.DataFrame()
    if year in good:
        v=read_parquet(folder/f'votos_uf_{year}.parquet')
        d=read_parquet(folder/f'apuracao_uf_{year}.parquet')
        if uf!=ALL:
            vp=folder/f'votos_{year}_{uf}.parquet';dp=folder/f'apuracao_{year}_{uf}.parquet'
            if vp.exists() and dp.exists(): v=read_parquet(vp);d=read_parquet(dp)
            else: v=scope(v,region,uf,region_map);d=scope(d,region,uf,region_map)
        else: v=scope(v,region,uf,region_map);d=scope(d,region,uf,region_map)
    walk=pd.DataFrame()
    if uf!=ALL and (DATA/'crosswalk.csv').exists():
        walk=pd.read_csv(DATA/'crosswalk.csv',dtype=str)
        walk=walk[walk.uf==uf].copy()
        walk['codigo_tse']=walk.codigo_tse.map(code)
    elect_names=full_e[['uf','codigo_tse','municipio']] if not full_e.empty else pd.DataFrame(columns=['uf','codigo_tse','municipio'])
    if not d.empty and 'codigo_tse' in d: elect_names=pd.concat([elect_names,d[['uf','codigo_tse','municipio']]]).drop_duplicates()
    opts=muni_options(pop,elect_names,walk,uf)
    a,b=st.columns(2)
    with a: term=st.text_input('Buscar município',key='ix_mun_search',disabled=uf==ALL,placeholder='Nome ou código')
    with b: mun=choose('Município',[ALL]+search_options(list(opts),opts,term),'ix_mun',opts|{ALL:'Todos os municípios'})
    if term and uf!=ALL and not search_options(list(opts),opts,term): st.warning('Município não encontrado no estado selecionado.')
    if term and mun==ALL and uf!=ALL: st.caption('Selecione um município encontrado para aplicar o recorte.')
    zfolder=DATA/'zones'
    z=zone_load(zfolder/f'eleitorado_{year}.csv') if zone_approved(zfolder,year) else pd.DataFrame()
    z=municipal_scope(scope(z,region,uf,region_map),mun,walk)
    zv=zd=pd.DataFrame()
    if uf!=ALL and year in good and zone_approved(zfolder,year,'results_manifest'):
        vp=zfolder/f'votos_zona_{year}_{uf}.parquet';dp=zfolder/f'apuracao_zona_{year}_{uf}.parquet'
        if vp.exists() and dp.exists():
            zv=municipal_scope(read_parquet(vp),mun,walk)
            zd=municipal_scope(read_parquet(dp),mun,walk)
    available=set()
    for frame in (z,zd):
        if not frame.empty:available.update(frame.zona.astype(str).map(code))
    zl={k:'Zona '+k for k in sorted(available,key=int)}
    za,zb=st.columns(2)
    with za:zt=st.text_input('Buscar zona eleitoral',key='ix_zone_search',disabled=uf==ALL,placeholder='Número da zona')
    with zb:zone=choose('Zona eleitoral',[ALL]+search_options(list(zl),zl,zt) if uf!=ALL else [ALL],'ix_zone',zl|{ALL:'Todas as zonas'})
    if uf==ALL:st.caption('Selecione uma UF para identificar zonas eleitorais; o número da zona não é único nacionalmente.')
    elif not available:st.caption('Zonas eleitorais: sem partição conciliada para o ano/território.')
    elif zt and not search_options(list(zl),zl,zt):st.warning('Nenhuma zona encontrada.')
    level='zona eleitoral' if zone!=ALL else 'município' if mun!=ALL else 'UF' if uf!=ALL else 'região' if region!=ALL else 'Brasil'
    st.markdown('**Recorte ativo:** '+' › '.join([str(year), 'Brasil', *([region] if region!=ALL else []), *([names[uf]] if uf!=ALL else []), *([opts[mun]] if mun!=ALL else []), *(['Zona '+zone] if zone!=ALL else [])]))
    st.caption('Nível: '+level+'. Censo fixo em 2022; eleitorado e votação usam o ano escolhido. Correspondência municipal atual não comprova limites históricos.')
    if st.button('Limpar filtros de exploração',key='ix_reset'):
        for k in list(st.session_state):
            if k.startswith('ix_') and k!='ix_reset': del st.session_state[k]
        st.rerun()
    p=scope(pop,region,uf,region_map)
    e=scope(full_e,region,uf,region_map)
    if mun!=ALL:
        p=p[p.territorio==mun[2:]] if not p.empty and mun.startswith('I:') else p.iloc[:0]
        e=municipal_scope(e,mun,walk)
        d=municipal_scope(d,mun,walk);v=municipal_scope(v,mun,walk)
    if zone!=ALL:
        # No cadastral/census geography is assigned to a zone without a validated bridge.
        p=p.iloc[:0]
        e=zone_scope(z,zone)
        v=zone_scope(zv,zone);d=zone_scope(zd,zone)
        st.caption('O recorte por zona utiliza apenas partições de zona aprovadas. População censitária por zona não disponível.')
    fmtv=lambda n:fmt(n) if n is not None else '—'
    pctv=lambda n:pct(n) if n is not None else '—'
    a,b,c=st.columns(3)
    a.metric('População residente (2022)',fmtv(sum_or_none(p,'valor')))
    b.metric('Eleitorado apto (perfil)',fmtv(sum_or_none(e,'eleitores')))
    c.metric('Nível territorial',level)
    st.caption('— = sem dado publicado para o recorte, não zero. População e eleitorado não são o mesmo universo.')
    labels=['Território e mapas','Votação e candidaturas','Perfil demográfico','AP, RA e bairros','Cobertura e qualidade']
    first={'Resultados eleitorais':'Votação e candidaturas','Perfil eleitoral':'Perfil demográfico','Rio de Janeiro':'AP, RA e bairros'}.get(focus,labels[0])
    labels=[first]+[x for x in labels if x!=first]
    tabs=dict(zip(labels,st.tabs(labels)))
    tab_geo,tab_vote,tab_demo,tab_rio,tab_quality=[tabs[x] for x in ['Território e mapas','Votação e candidaturas','Perfil demográfico','AP, RA e bairros','Cobertura e qualidade']]
    with tab_geo:
        st.markdown('**Distribuição territorial e detalhamento**')
        if not z.empty and uf!=ALL:
            zz=zone_scope(z,zone).groupby('zona',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
            zz['percentual']=100*zz.eleitores/zz.eleitores.sum() if zz.eleitores.sum() else None
            st.markdown('**Eleitorado por zona eleitoral**')
            bars(zz,'zona','eleitores','Eleitores',limit=20);csv_table(zz,'ix_zonas')
            st.caption('Zona identificada por UF + número; pode abranger mais de um município.')
        source=choose('Medida territorial',['Eleitorado apto'] if zone!=ALL else ['População 2022','Eleitorado apto'],'ix_geo_measure')
        f,metric=(p,'valor') if source=='População 2022' else (e,'eleitores')
        if f.empty: st.info('Sem dados conciliados dessa medida neste recorte.')
        else:
            levels=['regiao','uf'] if uf==ALL else ['municipio']
            nextlevel=choose('Agrupar por',levels,'ix_geo_level',{'regiao':'Região','uf':'Estado','municipio':'Município'})
            q=breakdown(f,nextlevel,metric,region_map,names)
            bars(q,'nome','valor',source,limit=20);csv_table(q,'ix_geografia')
            if mun==ALL and zone==ALL and not q.empty:
                choices={r.chave:r.nome for r in q.itertuples()}
                selected=choose('Aprofundar território',[ALL]+list(choices),'ix_drill',choices|{ALL:'Selecione um território'})
                def drill():
                    if selected==ALL:return
                    st.session_state.ix_state_search=''
                    st.session_state.ix_mun_search=''
                    st.session_state.ix_drill=ALL
                    if nextlevel=='regiao':
                        st.session_state.ix_region=selected;st.session_state.ix_uf=ALL;st.session_state.ix_mun=ALL
                    elif nextlevel=='uf':
                        st.session_state.ix_uf=selected;st.session_state.ix_region=region_map[selected];st.session_state.ix_mun=ALL
                    else:
                        target=selected
                        if target.startswith('T:') and not walk.empty:
                            match=walk[walk.codigo_tse==target[2:]]
                            if not match.empty: target='I:'+match.iloc[0].codigo_ibge
                        st.session_state.ix_mun=target
                st.button('Abrir nível selecionado',key='ix_drill_btn',on_click=drill,disabled=selected==ALL)
            if uf==ALL:
                m=breakdown(f,'uf',metric,region_map,names);m['codigo']=m.chave.map(uf_codes)
                shape=DATA/'maps'/'BR_UF_2022.geojson'
            else:
                m=breakdown(f,'municipio',metric,region_map,names)
                mapping=dict(zip(walk.codigo_tse,walk.codigo_ibge)) if not walk.empty else {}
                m['codigo']=m.chave.map(lambda k:k[2:] if k.startswith('I:') else mapping.get(k[2:]))
                shape=DATA/'maps'/f'{uf}_Municipios_2022.geojson'
            m=m.dropna(subset=['codigo'])
            if not m.empty:
                st.caption(f'{len(m)} territórios com código cartográfico no recorte. '+('Mapa mostra os municípios associados à zona, não seu polígono.' if zone!=ALL else ''))
                map_chart(m,shape,title=source)
    with tab_vote:
        if year not in good:
            st.info('Votação por candidato e partido indisponível para este ano: a publicação depende de conciliação integral.')
            if good:
                st.caption('Anos com votação aprovada: '+', '.join(map(str,good)))
                def go_approved(): st.session_state.ix_year=good[0]
                st.button('Abrir ano mais recente com votação aprovada',key='ix_approved',on_click=go_approved)
        elif d.empty or v.empty: st.info('Sem votação/apuração publicada para este território ou zona.')
        else:
            # Apply election/round/cargo before party/candidate. Keep denominator independent.
            a,b,c=st.columns(3)
            with a: election=choose('Código da eleição',sorted(d.eleicao.unique()),'ix_election')
            d=d[d.eleicao==election];v=v[v.eleicao==election]
            with b: turn=choose('Turno',sorted(d.turno.unique()),'ix_turn')
            d=d[d.turno==turn];v=v[v.turno==turn]
            cargo_names=dict(zip(d.cargo_id,d.cargo))
            with c: cargo=choose('Cargo',sorted(cargo_names,key=lambda k:norm(cargo_names[k])),'ix_cargo',cargo_names)
            d=d[d.cargo_id==cargo];v=v[v.cargo_id==cargo]
            a,b=st.columns(2)
            party_labels={k:str(k) for k in v.partido.unique()}
            with a: pt=st.text_input('Buscar partido',key='ix_party_search',placeholder='Sigla do partido')
            with b: party=choose('Partido político',[ALL]+search_options(sorted(party_labels),party_labels,pt),'ix_party')
            if pt and not search_options(list(party_labels),party_labels,pt): st.warning('Nenhum partido encontrado neste recorte.')
            elif pt and party==ALL: st.caption('Selecione a sigla encontrada para aplicar o filtro partidário.')
            q=v if party==ALL else v[v.partido==party]
            candidate_rows=q[['candidato_id','candidato','partido']].drop_duplicates()
            labels={str(r.candidato_id):f'{r.candidato} · {r.partido} · {r.candidato_id}' for r in candidate_rows.itertuples()}
            a,b=st.columns(2)
            with a: ct=st.text_input('Buscar candidato',key='ix_candidate_search',placeholder='Nome de urna ou ID')
            with b: cid=choose('Candidatura',[ALL]+search_options(sorted(labels,key=lambda k:norm(labels[k])),labels,ct),'ix_candidate',labels|{ALL:'Todas as candidaturas'})
            if ct and not search_options(list(labels),labels,ct): st.warning('Nenhuma candidatura encontrada neste recorte.')
            elif ct and cid==ALL: st.caption('Selecione uma candidatura encontrada para aplicar o filtro.')
            if cid!=ALL: q=q[q.candidato_id.astype(str)==cid]
            nominal=sum_or_none(d,'nominais_validos');legend=sum_or_none(d,'legenda_validos')
            valid=nominal+legend if nominal is not None and legend is not None else None
            apt=sum_or_none(d,'aptos');turnout=sum_or_none(d,'comparecimento')
            selected_votes=sum_or_none(q,'votos')
            a,b,c=st.columns(3);a.metric('Aptos na apuração',fmtv(apt));b.metric('Comparecimento (%)',pctv(share(turnout,apt)));c.metric('Abstenção (%)',pctv(share(sum_or_none(d,'abstencoes'),apt)))
            a,b,c=st.columns(3);a.metric('Votos selecionados',fmtv(selected_votes));b.metric('% dos nominais válidos',pctv(share(selected_votes,nominal)));c.metric('% dos válidos totais',pctv(share(selected_votes,valid)))
            a,b,c=st.columns(3);a.metric('Votos válidos',fmtv(valid));b.metric('Brancos',fmtv(sum_or_none(d,'brancos')));c.metric('Nulos',fmtv(sum_or_none(d,'nulos')))
            st.caption('Aptos e comparecimento: universo do território, eleição, cargo e turno. Partido/candidato altera somente numeradores de votação. Ranking partidário exclui legenda.')
            if not q.empty:
                parties=q.groupby('partido',as_index=False).votos.sum().sort_values('votos',ascending=False)
                candidates=q.groupby(['candidato_id','candidato','partido'],as_index=False).votos.sum().sort_values('votos',ascending=False)
                candidates['rotulo']=candidates.candidato+' · '+candidates.partido+' · '+candidates.candidato_id.astype(str)
                for frame in (parties,candidates): frame['pct_nominais']=100*frame.votos/nominal if nominal else None
                bars(parties,'partido','votos','Votos nominais válidos',limit=20)
                bars(candidates,'rotulo','votos','Votos nominais válidos',limit=20)
                csv_table(candidates,'ix_candidatos');graph(q)
                if 'zona' in q.columns:
                    zt=q.groupby('zona',as_index=False).votos.sum().sort_values('votos',ascending=False)
                    st.markdown('**Votação por zona eleitoral**');bars(zt,'zona','votos','Votos nominais válidos',limit=20);csv_table(zt,'ix_votos_zona')
                geography='uf' if uf==ALL else 'municipio'
                if geography=='uf' or 'codigo_tse' in d:
                    base=breakdown(d,geography,'nominais_validos',region_map,names).rename(columns={'valor':'total_nominal'})
                    counts=breakdown(q,geography,'votos',region_map,names)[['chave','valor']]
                    m=base.merge(counts,on='chave',how='left').fillna({'valor':0})
                    measure=choose('Medida do mapa eleitoral',['Votos','% dos nominais válidos'],'ix_vote_map')
                    if measure!='Votos': m['valor']=100*m.valor/m.total_nominal.where(m.total_nominal>0)
                    mapping=dict(zip(walk.codigo_tse,walk.codigo_ibge)) if not walk.empty else {}
                    m['codigo']=m.chave.map(uf_codes) if uf==ALL else m.chave.map(lambda k:mapping.get(k[2:]))
                    shape=DATA/'maps'/('BR_UF_2022.geojson' if uf==ALL else f'{uf}_Municipios_2022.geojson')
                    m=m.dropna(subset=['codigo'])
                    if not m.empty: map_chart(m,shape,title=measure)
    with tab_demo:
        h=pd.DataFrame()
        if (mun!=ALL or zone!=ALL) and uf!=ALL:
            if zone_approved(zfolder,year):
                h=zone_load(zfolder/f'perfil_{year}_{uf}.csv')
                h=zone_scope(municipal_scope(h,mun,walk),zone)
        elif not profile.empty:
            h=scope(profile[profile.ano==year],region,uf,region_map)
        if h.empty: st.info('Perfil não publicado nesta granularidade. Não atribuímos as distribuições estaduais a municípios ou zonas.')
        else:
            if h.empty: st.info('Perfil não publicado para este ano e território.')
            else:
                dims={'genero':'Gênero','idade':'Faixa etária','escolaridade':'Escolaridade','raca':'Raça/cor'}
                dim=choose('Dimensão demográfica',sorted(h.dimensao.unique()),'ix_demographic',dims)
                q=h[h.dimensao==dim].groupby('categoria',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
                q['percentual']=100*q.eleitores/q.eleitores.sum() if q.eleitores.sum() else None
                bars(q,'categoria','eleitores','Eleitores');csv_table(q,'ix_demografia')
                st.caption('Distribuição marginal do eleitorado; não identifica como grupos demográficos votaram.')
    with tab_rio:
        if uf=='RJ' and mun=='I:3304557' and zone==ALL:
            rio_panel(fmt,bars,csv_table)
        else:
            st.info('AP, RA e bairros são divisões da capital. Selecione RJ → município Rio de Janeiro, sem filtro de zona.')
            def capital():
                st.session_state.ix_region='Sudeste';st.session_state.ix_uf='RJ';st.session_state.ix_state_search=''
                st.session_state.ix_mun='I:3304557';st.session_state.ix_mun_search=''
                st.session_state.ix_zone=ALL;st.session_state.ix_zone_search=''
            st.button('Abrir município do Rio de Janeiro',key='ix_rio_capital',on_click=capital)
    with tab_quality:
        st.markdown('**Disponibilidade por granularidade**')
        st.dataframe(pd.DataFrame([
            ['Censo 2022','Brasil → região → UF → município','Disponível no recorte' if not p.empty else 'Sem dado'],
            ['Eleitorado apto','Brasil → região → UF → município','Disponível no recorte' if not e.empty else 'Sem dado'],
            ['Perfil marginal','Brasil → região → UF','Disponível conforme ano' if not profile.empty and year in set(profile.ano) else 'Sem dado'],
            ['Votação e apuração','Brasil → região → UF → município; eleição → turno → cargo → partido → candidato','Ano aprovado' if year in good else 'Aguardando aprovação'],
            ['Zona eleitoral','UF + município + número de zona','Eleitorado aprovado' if zone_approved(zfolder,year) else 'Aguardando conciliação'],
            ['Votação por zona','Ano, eleição, turno, cargo, UF, município, zona e candidato','Aprovado' if zone_approved(zfolder,year,'results_manifest') and year in good else 'Aguardando conciliação'],
            ['Seção e local de votação','Granularidade inferior à zona','Pendente de snapshots conciliados'],
            ['AP, RA, bairro (Rio)','Divisões territoriais distintas das zonas eleitorais','Pendente de correspondência espacial']
        ],columns=['Base','Grão','Situação']),hide_index=True,use_container_width=True)
        if not history.empty: csv_table(history[history.ano==year],'ix_qualidade')
        for prefix in ('manifest','results_manifest'):
            mf=zfolder/f'{prefix}_{year}.json'
            if mf.exists(): st.json(json.loads(mf.read_text()),expanded=False)
