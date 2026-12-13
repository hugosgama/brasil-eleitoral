"""Exploração integrada: um contexto, fatos com grãos distintos e filtros em cascata."""
from pathlib import Path
import json,unicodedata
import pandas as pd
import altair as alt
import streamlit as st
from charts import show,table
from dashboard_analytics import read_parquet,map_chart,graph
from visual_explorer import distribution,age_chart,compare_marginal,historical_comparison
from filter_contract import code, trusted_crosswalk, municipal_scope, complete_sum, select_vote, vote_contract, filtered_votes, election_breakdown
from election_result_panel import part,section_options,section_scope,summary_metrics,party_table,raw_section_panel
from national_coverage import national_parts,render_coverage,coverage
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'public_data'
ALL='Todos'
def norm(x):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(x).casefold()) if not unicodedata.combining(c))
def search_options(options,labels,term):
    tokens=norm(term).split()
    return [k for k in options if all(t in norm(str(k)+' '+labels.get(k,'')) for t in tokens)]
def choose(label,options,key,labels=None,reset=(),disabled=False):
    """Invalidate only selections incompatible with the parent filter."""
    labels=labels or {}
    options=list(options)
    if not options: return None
    def clear_dependents():
        for child in reset: st.session_state.pop(child,None)
    if st.session_state.get(key) not in options:
        if key in st.session_state:clear_dependents()
        st.session_state[key]=options[0]
    return st.selectbox(label,options,key=key,format_func=lambda v:labels.get(v,str(v)),on_change=clear_dependents if reset else None,disabled=disabled)
def reset_exploration():
    for key in list(st.session_state):
        if key.startswith('ix_') and key!='ix_reset': st.session_state.pop(key,None)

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
def sum_or_none(d,col): return complete_sum(d,col)
def share(n,d): return 100*n/d if n is not None and d is not None and d>0 else None
def breakdown(d,level,metric,region_map,uf_names):
    if d.empty: return pd.DataFrame(columns=['chave','nome','valor','percentual'])
    d=d.copy()
    if level=='regiao': d['chave']=d.uf.map(region_map).fillna('Não classificado');d['nome']=d.chave
    elif level=='uf': d['chave']=d.uf;d['nome']=d.uf.map(uf_names).fillna(d.uf)
    elif 'codigo_tse' in d: d['chave']='T:'+d.codigo_tse.astype(str).map(code);d['nome']=d.municipio
    else: d['chave']='I:'+d.territorio.astype(str);d['nome']=d.municipio
    # Aggregate by stable identity; names are labels, not keys.
    q=d.groupby('chave',as_index=False,dropna=False).agg(nome=('nome','first'),valor=(metric,lambda x:x.sum(min_count=len(x))))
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
def rio_panel(fmt,bars,csv_table,year=None,turn='1'):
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
    ap=choose('Área de planejamento (AP)',[ALL]+a.codigo.tolist(),'ix_rio_ap',dict(zip(a.codigo,a.nome)),reset=('ix_rio_ra','ix_rio_bairro'))
    rr=r if ap==ALL else r[r.ap==ap]
    ra=choose('Região administrativa (RA)',[ALL]+rr.codigo.tolist(),'ix_rio_ra',dict(zip(rr.codigo,rr.nome)),reset=('ix_rio_bairro',))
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
    st.divider()
    import rio_bridge
    rio_bridge.render(year,turn,fmt,bars,csv_table,map_chart)
def context_panel(region,uf,mun,zone,uf_codes,fmt,bars,csv_table):
    folder=DATA/'context'
    if zone!=ALL:
        st.info('Socioeconomia e violência não possuem correspondência validada por zona eleitoral. Retorne ao município para consultá-las.')
        return
    reg_codes={'Norte':'1','Nordeste':'2','Sudeste':'3','Sul':'4','Centro-Oeste':'5'}
    if uf in ('ZZ','VT') or region in ('Exterior','Voto em trânsito') or (mun!=ALL and not mun.startswith('I:')):
        st.info('Sem território IBGE correspondente neste recorte.');return
    level,k=(6,mun[2:]) if mun!=ALL else (3,uf_codes[uf]) if uf!=ALL else (2,reg_codes[region]) if region!=ALL else (1,'1')
    st.markdown('**Contexto socioeconômico — IBGE**')
    df=zone_load(folder/'ibge.csv')
    if not df.empty and (folder/'ibge_manifest.json').exists() and json.loads((folder/'ibge_manifest.json').read_text()).get('status')=='OK':
        d=df[(df.nivel==level)&(df.codigo==k)]
        if d.empty:st.info('Indicador não disponível neste recorte.')
        else:
            cols=st.columns(2)
            for i,r in enumerate(d.itertuples()):
                val='R$ '+fmt(r.valor*1000) if r.unidade=='Mil Reais' else ('R$ '+fmt(r.valor) if r.unidade=='Reais' else f'{r.valor:.2f}%')
                cols[i%2].metric(r.indicador+' ('+str(r.ano)+')',val)
            csv_table(d,'ix_socio')
        st.caption('Ano de referência próprio. PIB não é renda domiciliar. Rendimento refere-se aos moradores de domicílios particulares permanentes ocupados, com exclusões definidas pelo IBGE. Taxas e médias oficiais por nível; nunca médias simples de municípios.')
        measure=choose('Indicador socioeconômico no mapa',sorted(df.indicador.unique()),'ix_context_map')
        if uf==ALL:
            state_codes=set(uf_codes.values()) if region==ALL else set(str(c) for u,c in uf_codes.items() if str(c).startswith(reg_codes[region]))
            m=df[(df.nivel==3)&df.codigo.isin(state_codes)&(df.indicador==measure)]
            shape=DATA/'maps'/'BR_UF_2022.geojson'
        else:
            m=df[(df.nivel==6)&df.codigo.str.startswith(uf_codes[uf])&(df.indicador==measure)]
            if mun!=ALL:m=m[m.codigo==k]
            shape=DATA/'maps'/f'{uf}_Municipios_2022.geojson'
        if not m.empty:map_chart(m,shape,title=measure+' ('+m.unidade.iloc[0]+')')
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
    q=q.assign(ano_txt=q.ano.astype(int).astype(str),destaque=q.ano.eq(y))
    base=alt.Chart(q).encode(x=alt.X('ano_txt:O',title=None,axis=alt.Axis(labelAngle=0)),y=alt.Y('valor:Q',title='Contagem registrada',axis=alt.Axis(format='~s'),scale=alt.Scale(zero=True)),tooltip=[alt.Tooltip('ano:O',title='Ano'),alt.Tooltip('valor:Q',title=indicator,format=',.0f')])
    show((base.mark_area(opacity=.12,line=False)+base.mark_line()+base.mark_point(filled=True,size=70).encode(size=alt.condition(alt.datum.destaque,alt.value(160),alt.value(60)))).properties(height=260))
    m=d[d.ano==y].copy();m['nome']=m.codigo
    map_chart(m,DATA/'maps'/'RJ_Municipios_2022.geojson',title=indicator)
    csv_table(d,'ix_violence')
    st.caption('Anos completos; contagens oficiais de registros ou vítimas conforme indicador. Não representam risco individual. Não inferir causalidade eleitoral.')
    st.markdown('[Metodologia ISP](https://www.ispdados.rj.gov.br/Notas.html)')

def sections_panel(year,uf,mun,zone,walk,fmt,bars,csv_table,section=ALL):
    folder=DATA/'sections'
    if uf==ALL:
        st.info('Selecione uma UF e, preferencialmente, um município ou uma zona para detalhar locais e seções.');return
    m=folder/f'manifest_{year}.json'
    info=json.loads(m.read_text()) if m.exists() else {}
    if info.get('status') not in ('OK','OK_MUNICIPAL'):
        st.info('Eleitorado por local e seção ainda não aprovado para o ano selecionado.')
        if info:
            with st.expander('Manifesto técnico (JSON)'):st.json(info)
        return
    if info.get('status')=='OK_MUNICIPAL':
        st.warning('Totais municipais conciliados; distribuição de locais por zona difere do perfil cadastral em '+str(info.get('divergencias_zona','—'))+' chaves nacionais. Os números abaixo são do local de votação, não do perfil por zona.')
    h=zone_load(folder/f'secoes_{year}_{uf}.csv')
    h=section_scope(zone_scope(municipal_scope(h,mun,walk),zone),section)
    if h.empty:st.info('Sem registros de seção neste recorte.');return
    h=h.copy()
    h['local_id']=h.codigo_tse.astype(str)+' / '+h.zona.astype(str)+' / '+h.local.astype(str)
    h['secao_id']=h.codigo_tse.astype(str)+' / '+h.zona.astype(str)+' / '+h.secao.astype(str)
    h['rotulo_local']=h.nome_local+' · '+h.municipio+' · Z'+h.zona.astype(str)+' · '+h.local.astype(str)
    a,b,c=st.columns(3)
    a.metric('Eleitores no território',fmt(h.eleitores.sum()));b.metric('Seções no território',fmt(h.secao_id.nunique()));c.metric('Locais no território (chaves)',fmt(h.local_id.nunique()))
    st.caption('Primeiro turno. Identidade de local: UF, município, zona e número. Uma instalação pode aparecer em mais de uma zona. Não são votos nem perfis de eleitores por seção.')
    q=h.groupby(['local_id','rotulo_local'],as_index=False).agg(eleitores=('eleitores','sum'),secoes=('secao_id','nunique')).sort_values('eleitores',ascending=False)
    term=st.text_input('Buscar local de votação',key='ix_local_search',placeholder='Nome ou código')
    labels=dict(zip(q.local_id,q.rotulo_local))
    local=choose('Local de votação',[ALL]+search_options(list(labels),labels,term),'ix_local',labels|{ALL:'Todos os locais'},reset=())
    if local!=ALL:h=h[h.local_id==local];q=q[q.local_id==local]
    if local==ALL:
        st.markdown('**Distribuição do eleitorado por local**')
        distribution(q,'rotulo_local','eleitores','Eleitores','ix_local_chart',limit=10)
        csv_table(q,'ix_locais_export')
    else:
        a,b=st.columns(2);a.metric('Eleitores no detalhamento',fmt(h.eleitores.sum()));b.metric('Seções no detalhamento',fmt(h.secao_id.nunique()))
        bars(h,'secao','eleitores','Eleitores por seção',limit=20)
    csv_table(h[['municipio','zona','local','nome_local','secao','eleitores']],'ix_sections_export')
    st.caption('O filtro de seção é compartilhado; o local é específico do painel cadastral.')

def official_apuracao(year,region,uf,mun,zone,turn,region_map,walk,fmt,pct,bars,csv_table,detail=None,party_detail=None):
    root=DATA/'tse'/'apuracao'
    mf=root/f'manifest_{year}.json';fp=root/f'apuracao_{year}.parquet'
    if detail is not None and not detail.empty:a=detail.copy()
    else:
        if zone!=ALL:
            st.info('Apuração por zona ainda não publicada; não será substituída pelo total municipal.');return
        if not mf.exists() or json.loads(mf.read_text()).get('status')!='VALIDACAO_INTERNA_OK' or not fp.exists():
            st.info('Apuração oficial não publicada ou não aprovada.');return
        a=municipal_scope(scope(read_parquet(fp),region,uf,region_map),mun,walk)
    a=select_vote(a,turn)
    if a.empty:
        st.info(f'Sem registros de apuração no {turn}º turno deste recorte. Isso não significa votação zero.')
        return
    st.markdown('**Apuração oficial do TSE — fonte direta**')
    st.caption('Validação interna de cobertura e comparecimento; a conciliação por candidato é separada. Não somar cargos, eleições ou turnos.')
    e=choose('Código da eleição (apuração)',sorted(a.eleicao.unique()),'ix_election',reset=('ix_cargo','ix_party','ix_party_search','ix_candidate','ix_candidate_search'))
    a=a[a.eleicao==e]
    labels=dict(zip(a.cargo_id,a.cargo))
    c=choose('Cargo (apuração)',sorted(labels,key=lambda k:norm(labels[k])),'ix_cargo',labels,reset=('ix_party','ix_party_search','ix_candidate','ix_candidate_search'))
    a=a[a.cargo_id==c]
    n=summary_metrics(a,fmt,pct)
    q=pd.DataFrame({'categoria':['Nominais válidos','Legenda válida','Brancos','Nulos'],'valor':[n[k] for k in ('nominais_validos','legenda_validos','brancos','nulos')]})
    st.caption('A composição soma apenas as categorias apresentadas; não equivale necessariamente ao comparecimento, por exemplo em eleições com múltiplos votos por cargo ou anulações.')
    csv_table(a,'ix_apuracao_detalhe')
    if party_detail is not None and not party_detail.empty:
        party_table(select_vote(party_detail,turn,e,c),a,csv_table)
def round_quality(year,region,uf,turn,region_map,fmt,pct,csv_table,election=None,cargo=None):
    f=DATA/'tse'/'qualidade_turnos.csv'
    if not f.exists():return
    q=zone_load(f)
    q=scope(q[q.ano==year],region,uf,region_map)
    q=select_vote(q,turn,election,cargo)
    if q.empty:st.info('Sem relatório para este turno, eleição e cargo no recorte.');return
    measure=choose('Medida auditada',sorted(q.medida.dropna().unique()),'ix_quality_measure')
    q=q[q.medida==measure]
    st.markdown(f'**Qualidade — {turn}º turno**')
    st.caption('Auditoria no grão UF/eleição/cargo; não filtrada por município ou zona. Não equivale à aprovação integral do ano. Votos brutos e válidos são medidas distintas.')
    a,b,c=st.columns(3);a.metric('Chaves verificadas',fmt(q.chaves.sum()));b.metric('Chaves coincidentes',fmt(q.iguais.sum()));c.metric('Chaves sem par ou divergentes',fmt(q.sem_par.sum()+q.divergentes.sum()))
    csv_table(q,'ix_round_quality')

def integrated(UF,pop,profile,municipal,history,fmt,pct,bars,csv_table,focus='Exploração integrada'):
    folder=DATA/'results'
    region_map={v[0]:v[2] for v in UF.values()}|{'ZZ':'Exterior','VT':'Voto em trânsito'}
    names={v[0]:v[1] for v in UF.values()}|{'ZZ':'Exterior','VT':'Voto em trânsito'}
    uf_codes={v[0]:k for k,v in UF.items()}
    good=approved_years(folder)
    py=set(municipal.ano.astype(int)) if not municipal.empty else set()
    detail_years={int(f.parent.parent.name) for f in (DATA/'explorer_detail').glob('*/*/manifest.json') if f.parent.parent.name.isdigit()}
    years=sorted(set(good)|py|detail_years|({int(y) for y in history.ano} if not history.empty else set()),reverse=True)
    if not years: years=[2022]
    # Prefer newest approved territorial profile initially; selecting a year never silently substitutes it.
    if 'ix_year' not in st.session_state: st.session_state.ix_year=max(py or set(good) or set(years))
    st.subheader(focus)
    st.markdown('**Filtros do recorte**')
    st.caption('Um recorte compartilhado por todos os painéis abaixo. Digite nos seletores ou use a busca por texto, sem acentos.')
    a,b,c=st.columns(3)
    electoral_children=('ix_election','ix_cargo','ix_party','ix_party_search','ix_candidate','ix_candidate_search','ix_apuracao_election','ix_apuracao_cargo')
    local_children=('ix_zone','ix_zone_search','ix_local','ix_local_search','ix_section','ix_section_search')
    territory_children=('ix_mun','ix_mun_search')+local_children+electoral_children
    with a: year=choose('Ano eleitoral',years,'ix_year',reset=local_children+electoral_children)
    with b: region=choose('Região',[ALL]+sorted(set(region_map.values())),'ix_region',reset=('ix_uf','ix_state_search')+territory_children)
    with c: state_term=st.text_input('Buscar estado / UF',key='ix_state_search',placeholder='Ex.: Rio de Janeiro ou RJ')
    eligible=[u for u in sorted(names,key=lambda u:norm(names[u])) if region==ALL or region_map[u]==region]
    eligible=search_options(eligible,names,state_term)
    uf=choose('Estado',[ALL]+eligible,'ix_uf',names|{ALL:'Todos os estados'},reset=territory_children)
    if state_term and not eligible: st.warning('Nenhum estado corresponde à busca. Limpe o texto para restaurar as opções.')
    if state_term and uf==ALL: st.caption('A busca restringe as opções; selecione um estado para aplicar o recorte.')
    turn=choose('Turno da votação e apuração',['1','2'],'ix_round',{'1':'1º turno','2':'2º turno'},reset=local_children+electoral_children)
    st.caption('Turno aplica-se à votação, apuração e auditoria. Censo e perfil cadastral não são duplicados por turno; locais e seções ainda têm referência do primeiro turno.')
    full_e=municipal[municipal.ano==year].copy() if not municipal.empty else pd.DataFrame()
    v=d=pd.DataFrame()
    round_folder=DATA/'tse'/'turnos'/str(year)/str(turn)
    round_manifest=round_folder/'manifest.json'
    partial=False
    if year not in good and round_manifest.exists():
        m=json.loads(round_manifest.read_text())
        annual=folder/f'manifest_{year}.json'
        latest=json.loads(annual.read_text()) if annual.exists() else {}
        partial=m.get('status')=='OK_TURNO' and m.get('fontes')==latest.get('fontes') and all((round_folder/f'{p}_uf_{year}.parquet').exists() for p in ('votos','apuracao'))
    vote_folder=round_folder if partial else folder
    if year in good or partial:
        vp=vote_folder/f'votos_{year}_{uf}.parquet';dp=vote_folder/f'apuracao_{year}_{uf}.parquet'
        if uf!=ALL and vp.exists() and dp.exists():
            v=scope(read_parquet(vp),region,uf,region_map);d=scope(read_parquet(dp),region,uf,region_map)
        else:
            v=scope(read_parquet(vote_folder/f'votos_uf_{year}.parquet'),region,uf,region_map)
            d=scope(read_parquet(vote_folder/f'apuracao_uf_{year}.parquet'),region,uf,region_map)
            if uf!=ALL:st.caption('Votação: agregado por UF disponível; municípios dependem de partições municipais aprovadas.')
    walk=pd.DataFrame()
    if uf!=ALL and (DATA/'crosswalk.csv').exists():
        walk=pd.read_csv(DATA/'crosswalk.csv',dtype=str)
        walk=trusted_crosswalk(walk,uf)
    elect_names=full_e[['uf','codigo_tse','municipio']] if not full_e.empty else pd.DataFrame(columns=['uf','codigo_tse','municipio'])
    if not d.empty and 'codigo_tse' in d: elect_names=pd.concat([elect_names,d[['uf','codigo_tse','municipio']]]).drop_duplicates()
    opts=muni_options(pop,elect_names,walk,uf)
    a,b=st.columns(2)
    with a: term=st.text_input('Buscar município',key='ix_mun_search',disabled=uf==ALL,placeholder='Nome ou código')
    with b: mun=choose('Município',[ALL]+search_options(list(opts),opts,term),'ix_mun',opts|{ALL:'Todos os municípios'},reset=local_children+electoral_children)
    if term and uf!=ALL and not search_options(list(opts),opts,term): st.warning('Município não encontrado no estado selecionado.')
    if term and mun==ALL and uf!=ALL: st.caption('Selecione um município encontrado para aplicar o recorte.')
    detail_dir=DATA/'explorer_detail'/str(year)/uf
    import datastore;datastore.ensure_detail(year,uf)
    detail_index=part(detail_dir,'indice_zonas.parquet') if uf!=ALL else pd.DataFrame()
    section_index=pd.DataFrame()
    if uf!=ALL:
        frames=[part(detail_dir,name) for name in ('indice_secoes.parquet','indice_secoes_apuracao.parquet')]
        section_index=pd.concat([f for f in frames if not f.empty],ignore_index=True) if any(not f.empty for f in frames) else pd.DataFrame()
        if section_index.empty and turn=='1':
            sm=DATA/'sections'/f'manifest_{year}.json'
            if sm.exists() and json.loads(sm.read_text()).get('status') in ('OK','OK_MUNICIPAL'):
                section_index=zone_load(DATA/'sections'/f'secoes_{year}_{uf}.csv')
        if not section_index.empty and 'turno' in section_index:section_index=section_index[section_index.turno.map(code).eq(turn)]
        section_index=municipal_scope(section_index,mun,walk)
    detail_index=municipal_scope(detail_index,mun,walk)
    if not detail_index.empty:detail_index=detail_index[detail_index.turno.map(code).eq(turn)]
    zfolder=DATA/'zones'
    z=zone_load(zfolder/f'eleitorado_{year}.csv') if zone_approved(zfolder,year) else pd.DataFrame()
    z=municipal_scope(scope(z,region,uf,region_map),mun,walk)
    zv=zd=pd.DataFrame()
    if uf!=ALL and year in good and zone_approved(zfolder,year,'results_manifest'):
        vp=zfolder/f'votos_zona_{year}_{uf}.parquet';dp=zfolder/f'apuracao_zona_{year}_{uf}.parquet'
        if vp.exists() and dp.exists():
            zv=municipal_scope(read_parquet(vp),mun,walk)
            zd=municipal_scope(read_parquet(dp),mun,walk)
    new_d=municipal_scope(part(detail_dir,'apuracao_zona.parquet','apuracao_zona'),mun,walk) if uf!=ALL else pd.DataFrame()
    new_v=municipal_scope(part(detail_dir,'candidatos_zona.parquet','candidatos_zona'),mun,walk) if uf!=ALL else pd.DataFrame()
    new_p=municipal_scope(part(detail_dir,'partidos_zona.parquet','partidos_zona'),mun,walk) if uf!=ALL else pd.DataFrame()
    if not new_d.empty and not new_v.empty:zd=new_d;zv=new_v
    elif not new_d.empty and zd.empty:zd=new_d
    available=set()
    for frame in (z,select_vote(zd,turn),detail_index,section_index):
        if not frame.empty:available.update(frame.zona.astype(str).map(code))
    zl={k:'Zona '+k for k in sorted(available,key=int)}
    za,zb=st.columns(2)
    with za:zt=st.text_input('Buscar zona eleitoral',key='ix_zone_search',disabled=uf==ALL,placeholder='Número da zona')
    with zb:zone=choose('Zona eleitoral',[ALL]+search_options(list(zl),zl,zt) if uf!=ALL else [ALL],'ix_zone',zl|{ALL:'Todas as zonas'},reset=('ix_local','ix_local_search','ix_section','ix_section_search')+electoral_children,disabled=uf==ALL or not available)
    if uf==ALL:
        st.caption('Selecione uma UF para identificar zonas eleitorais; o número da zona não é único nacionalmente.')
        def open_rj():
            for k in territory_children:st.session_state.pop(k,None)
            st.session_state.ix_region='Sudeste';st.session_state.ix_uf='RJ';st.session_state.ix_state_search=''
        st.button('Selecionar Rio de Janeiro (RJ)',key='ix_open_rj',on_click=open_rj)
    elif not available:st.warning('Nenhuma zona publicada para este ano/UF. As bases de zona e seção têm cobertura própria.')
    elif zt and not search_options(list(zl),zl,zt):st.warning('Nenhuma zona encontrada.')
    sl=section_options(zone_scope(section_index,zone)) if zone!=ALL else {}
    sa,sb=st.columns(2)
    with sa:secterm=st.text_input('Buscar seção eleitoral',key='ix_section_search',disabled=zone==ALL,placeholder='Número da seção')
    with sb:section=choose('Seção eleitoral',[ALL]+search_options(list(sl),sl,secterm),'ix_section',sl|{ALL:'Todas as seções'},reset=electoral_children,disabled=not sl)
    if zone==ALL:st.caption('Selecione uma zona para listar as seções daquele território.')
    elif not sl:st.caption('Não há índice de seções publicado para este ano/turno/zona.')
    level='seção eleitoral' if section!=ALL else 'zona eleitoral' if zone!=ALL else 'município' if mun!=ALL else 'UF' if uf!=ALL else 'região' if region!=ALL else 'Brasil'
    st.markdown('**Recorte ativo:** '+' › '.join([str(year), 'Brasil', *([region] if region!=ALL else []), *([names[uf]] if uf!=ALL else []), *([opts[mun]] if mun!=ALL else []), *(['Zona '+zone] if zone!=ALL else []), *([sl[section]] if section!=ALL else [])]))
    st.caption(f'{turn}º turno • eleição, cargo, partido e candidatura aplicam-se à votação; perfil e Censo mantêm seus universos próprios.')
    st.caption('Nível: '+level+'. Censo fixo em 2022; eleitorado e votação usam o ano escolhido. Correspondência municipal atual não comprova limites históricos.')
    st.button('Limpar filtros de exploração',key='ix_reset',on_click=reset_exploration)
    p=scope(pop,region,uf,region_map)
    e=scope(full_e,region,uf,region_map)
    if mun!=ALL:
        p=p[p.territorio==mun[2:]] if not p.empty and mun.startswith('I:') else p.iloc[:0]
        e=municipal_scope(e,mun,walk)
        d=municipal_scope(d,mun,walk);v=municipal_scope(v,mun,walk)
    if mun!=ALL and not v.empty and 'codigo_tse' not in v:
        v=v.iloc[:0];d=d.iloc[:0]
    if zone==ALL and (select_vote(d,turn).empty or select_vote(v,turn).empty) and not select_vote(new_d,turn).empty:
        d=new_d;v=new_v
        st.caption('Fonte eleitoral: partições independentes por zona, agregadas ao território selecionado.')
    if zone!=ALL:
        # No cadastral/census geography is assigned to a zone without a validated bridge.
        p=p.iloc[:0]
        e=zone_scope(z,zone)
        v=zone_scope(zv,zone);d=zone_scope(zd,zone)
        st.caption('O recorte por zona utiliza apenas partições de zona aprovadas. População censitária por zona não disponível.')
    if section!=ALL:p=p.iloc[:0];e=e.iloc[:0];d=d.iloc[:0];v=v.iloc[:0]
    new_p=zone_scope(new_p,zone)
    if uf==ALL:
        nd,nv,np=national_parts(DATA,year,region)
        if not select_vote(nd,turn).empty:
            if not select_vote(nv,turn).empty or select_vote(d,turn).empty or select_vote(v,turn).empty:
                d=nd;v=nv;new_p=np
                st.caption('Fonte: apuração das UFs domésticas do recorte. Exterior não incluído; votação nominal e legenda têm validações independentes.')
    fmtv=lambda n:fmt(n) if n is not None else '—'
    pctv=lambda n:pct(n) if n is not None else '—'
    a,b,c=st.columns(3)
    a.metric('População residente (2022)',fmtv(sum_or_none(p,'valor')))
    b.metric('Eleitorado apto (perfil)',fmtv(sum_or_none(e,'eleitores')))
    c.metric('Nível territorial',level)
    st.caption('— = sem dado publicado para o recorte, não zero. População e eleitorado não são o mesmo universo.')
    with st.expander('Disponibilidade dos dados neste recorte'):
        table(pd.DataFrame([
            ('Censo 2022','População residente','Disponível' if not p.empty else 'Sem dados compatíveis'),
            ('Perfil eleitoral',str(year),'Disponível' if not e.empty else 'Sem dados compatíveis'),
            ('Votação nominal',str(year)+' / '+turn+'º turno','Disponível para seleção' if not select_vote(v,turn).empty and not select_vote(d,turn).empty else 'Sem partição conciliada'),
            ('Votação por zona',str(year),'Disponível para seleção' if not select_vote(zv,turn).empty and not select_vote(zd,turn).empty else 'Sem partição conciliada'),
        ],columns=['Base','Referência','Cobertura']),hide_index=True,width='stretch')
    st.divider()
    labels=['Território e mapas','Votação e candidaturas','Perfil demográfico','AP, RA e bairros','Socioeconomia e violência','Locais e seções','Cobertura e qualidade']
    first={'Exploração integrada':'Votação e candidaturas','Resultados eleitorais':'Votação e candidaturas','Perfil eleitoral':'Perfil demográfico','Rio de Janeiro':'AP, RA e bairros','Socioeconomia e violência':'Socioeconomia e violência','Locais e seções':'Locais e seções'}.get(focus,labels[0])
    labels=[first]+[x for x in labels if x!=first]
    tabs=dict(zip(labels,st.tabs(labels)))
    tab_geo,tab_vote,tab_demo,tab_rio,tab_context,tab_sections,tab_quality=[tabs[x] for x in ['Território e mapas','Votação e candidaturas','Perfil demográfico','AP, RA e bairros','Socioeconomia e violência','Locais e seções','Cobertura e qualidade']]
    with tab_geo:
        st.markdown('**Distribuição territorial e detalhamento**')
        if not z.empty and uf!=ALL and section==ALL:
            zz=zone_scope(z,zone).groupby('zona',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
            zz['percentual']=100*zz.eleitores/zz.eleitores.sum() if zz.eleitores.sum() else None
            st.markdown('**Eleitorado por zona eleitoral**')
            with st.expander('Ranking de zonas e participação percentual',expanded=zone!=ALL):
                bars(zz.assign(zona_rotulo='Zona '+zz.zona.astype(str).map(code)),'zona_rotulo','eleitores','Eleitores',limit=20);csv_table(zz,'ix_zonas')
            st.caption('Zona identificada por UF + número; pode abranger mais de um município.')
        source=choose('Medida territorial',['Eleitorado apto'] if zone!=ALL else ['População 2022','Eleitorado apto'],'ix_geo_measure')
        f,metric=(p,'valor') if source=='População 2022' else (e,'eleitores')
        if f.empty: st.info('Sem dados conciliados dessa medida neste recorte.')
        else:
            levels=['regiao','uf'] if uf==ALL and region==ALL else ['uf'] if uf==ALL else ['municipio']
            nextlevel=choose('Agrupar por',levels,'ix_geo_level',{'regiao':'Região','uf':'Estado','municipio':'Município'})
            q=breakdown(f,nextlevel,metric,region_map,names)
            chart_col,map_col=st.columns([1,1.25])
            with chart_col:
                st.markdown('**Distribuição por território**')
                distribution(q,'nome','valor',source,'ix_geo_chart',limit=12)
                csv_table(q,'ix_geografia')
            if mun==ALL and zone==ALL and not q.empty:
                choices={r.chave:r.nome for r in q.itertuples()}
                selected=choose('Aprofundar território',[ALL]+list(choices),'ix_drill',choices|{ALL:'Selecione um território'})
                def drill():
                    if selected==ALL:return
                    st.session_state.ix_state_search=''
                    st.session_state.ix_mun_search=''
                    st.session_state.ix_drill=ALL
                    for key in local_children+electoral_children: st.session_state.pop(key,None)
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
                with map_col:
                    st.markdown('**Mapa do recorte**')
                    map_chart(m,shape,title=source)
            if zone==ALL:
                historical_comparison(municipal,lambda df:municipal_scope(scope(df[df.ano%4==year%4],region,uf,region_map),mun,walk),fmt)
    with tab_vote:
        d=select_vote(d,turn)
        v=select_vote(v,turn)
        if partial:
            st.caption(f'{turn}º turno conciliado independentemente. O ano completo ainda possui pendências. Os resultados abaixo não representam outros turnos.')
        if section!=ALL:
            raw_section_panel(detail_dir,section,turn,choose,fmt,pct,bars,csv_table)
        elif d.empty or v.empty:
            st.info('Votação nominal não publicada para este território/turno. A totalização oficial é independente da aprovação nacional.')
            if uf==ALL and detail_years:
                cq=coverage(DATA,year,region)
                available_ufs=cq.loc[cq.status.eq('OK_COMPONENTES'),'uf'].tolist() if not cq.empty else []
                st.caption('Detalhamento integral publicado neste ano/região: '+(', '.join(available_ufs) if available_ufs else 'nenhuma UF')+'. Selecione a UF para consultar; não tratamos somas parciais como Brasil.')
                def open_available_rj():
                    for k in territory_children:st.session_state.pop(k,None)
                    st.session_state.ix_region='Sudeste';st.session_state.ix_uf='RJ';st.session_state.ix_state_search=''
                    if year not in detail_years:st.session_state.ix_year=max(detail_years)
                st.button('Abrir votação detalhada do RJ',key='ix_available_rj',on_click=open_available_rj)
            if good and year not in good and uf==ALL:
                def open_national():
                    for k in territory_children:st.session_state.pop(k,None)
                    st.session_state.ix_year=good[0];st.session_state.ix_round='1'
                st.button('Abrir ano com votação nacional aprovada ('+str(good[0])+')',key='ix_available_national',on_click=open_national)
            official_apuracao(year,region,uf,mun,zone,turn,region_map,walk,fmt,pct,bars,csv_table,detail=d,party_detail=new_p)
        else:
            # Apply election/round/cargo before party/candidate. Keep denominator independent.
            a,b=st.columns(2)
            with a: election=choose('Código da eleição',sorted(d.eleicao.unique()),'ix_election',reset=('ix_cargo','ix_party','ix_party_search','ix_candidate','ix_candidate_search'))
            d=select_vote(d,turn,election);v=select_vote(v,turn,election)
            cargo_names=dict(zip(d.cargo_id,d.cargo))
            with b: cargo=choose('Cargo',sorted(cargo_names,key=lambda k:norm(cargo_names[k])),'ix_cargo',cargo_names,reset=('ix_party','ix_party_search','ix_candidate','ix_candidate_search'))
            d=select_vote(d,turn,election,cargo);v=select_vote(v,turn,election,cargo)
            summary_metrics(d,fmt,pct)
            check=vote_contract(v,d)
            st.caption('Conferência do recorte antes de aplicar partido/candidatura: '+check['status']+' · '+str(check['chaves'])+' chaves de apuração.')
            if check['status']!='OK':
                st.error('Votação e apuração não conciliadas neste recorte. Rankings e percentuais foram bloqueados; consulte a qualidade.')
                v=v.iloc[:0]
            else:
                st.caption('Soma de votos nominais dos candidatos = '+fmt(check['nominais'])+' na apuração oficial do mesmo recorte.')
            a,b=st.columns(2)
            party_labels={k:str(k) for k in v.partido.unique()}
            with a: pt=st.text_input('Buscar partido',key='ix_party_search',placeholder='Sigla do partido')
            with b: party=choose('Partido político',[ALL]+search_options(sorted(party_labels),party_labels,pt),'ix_party',reset=('ix_candidate','ix_candidate_search'))
            if pt and not search_options(list(party_labels),party_labels,pt): st.warning('Nenhum partido encontrado neste recorte.')
            elif pt and party==ALL: st.caption('Selecione a sigla encontrada para aplicar o filtro partidário.')
            q=filtered_votes(v,party)
            candidate_rows=q[['candidato_id','candidato','partido']].drop_duplicates()
            labels={code(r.candidato_id):f'{r.candidato} · {r.partido} · {r.candidato_id}' for r in candidate_rows.itertuples()}
            a,b=st.columns(2)
            with a: ct=st.text_input('Buscar candidato',key='ix_candidate_search',placeholder='Nome de urna ou ID')
            with b: cid=choose('Candidatura',[ALL]+search_options(sorted(labels,key=lambda k:norm(labels[k])),labels,ct),'ix_candidate',labels|{ALL:'Todas as candidaturas'})
            if ct and not search_options(list(labels),labels,ct): st.warning('Nenhuma candidatura encontrada neste recorte.')
            elif ct and cid==ALL: st.caption('Selecione uma candidatura encontrada para aplicar o filtro.')
            q=filtered_votes(q,candidate=cid)
            st.caption('Recorte de votação: '+str(election)+' · '+str(cargo_names[cargo])+' · '+('Todos os partidos' if party==ALL else str(party))+' · '+('Todas as candidaturas' if cid==ALL else labels[cid]))
            nominal=sum_or_none(d,'nominais_validos');legend=sum_or_none(d,'legenda_validos')
            valid=nominal+legend if nominal is not None and legend is not None else None
            apt=sum_or_none(d,'aptos');turnout=sum_or_none(d,'comparecimento')
            selected_votes=sum_or_none(q,'votos')
            a,b,c=st.columns(3);a.metric('Votos selecionados',fmtv(selected_votes));b.metric('% dos nominais válidos',pctv(share(selected_votes,nominal)));c.metric('% dos válidos totais',pctv(share(selected_votes,valid)))
            party_table(select_vote(new_p,turn,election,cargo),d,csv_table,party)
            st.caption('Aptos e comparecimento: universo do território, eleição, cargo e turno. Partido/candidato altera somente numeradores de votação. Ranking partidário exclui legenda.')
            if not q.empty and q.votos.isna().any():
                st.warning('Há valores nominais desconhecidos neste recorte; rankings e mapas não são calculados com dados incompletos.')
            elif not q.empty:
                parties,candidates=election_breakdown(q)
                if complete_sum(parties,'votos')!=selected_votes or complete_sum(candidates,'votos')!=selected_votes:
                    st.error('Falha de conservação dos votos nos rankings.');st.stop()
                candidates['rotulo']=candidates.candidato+' · '+candidates.partido
                dup=candidates.rotulo.duplicated(keep=False)
                candidates.loc[dup,'rotulo']=candidates.loc[dup,'rotulo']+' · '+candidates.loc[dup,'candidato_id'].astype(str)
                for frame in (parties,candidates): frame['pct_nominais']=100*frame.votos/nominal if nominal else None
                st.markdown('**Votos nominais válidos por partido**')
                distribution(parties,'partido','votos','Votos nominais válidos','ix_party_chart',limit=12)
                table(parties,hide_index=True,width='stretch')
                csv_table(parties,'ix_partidos')
                st.markdown('**Votos nominais válidos por candidato**')
                distribution(candidates,'rotulo','votos','Votos nominais válidos','ix_candidate_chart',limit=15)
                table(candidates[['candidato','partido','votos','pct_nominais']],hide_index=True,width='stretch',column_config={'pct_nominais':st.column_config.NumberColumn('% dos nominais válidos',format='%.2f%%')})
                csv_table(candidates,'ix_candidatos')
                with st.expander('Grafo de vínculos partidários'): graph(q)
                if 'zona' in q.columns:
                    zt=q.groupby('zona',as_index=False).votos.sum().sort_values('votos',ascending=False);zt['zona_rotulo']='Zona '+zt.zona.astype(str).map(code)
                    st.markdown('**Votação por zona eleitoral**');bars(zt,'zona_rotulo','votos','Votos nominais válidos',limit=20);csv_table(zt,'ix_votos_zona')
                geography='uf' if uf==ALL else 'municipio'
                if geography=='uf' or 'codigo_tse' in d:
                    base=breakdown(d,geography,'nominais_validos',region_map,names).rename(columns={'valor':'total_nominal'})
                    counts=breakdown(q,geography,'votos',region_map,names)[['chave','valor']]
                    m=base.merge(counts,on='chave',how='left',validate='one_to_one')
                    # A missing numerator is zero only when the approved denominator exists.
                    m.loc[m.valor.isna() & m.total_nominal.notna(),'valor']=0
                    measure=choose('Medida do mapa eleitoral',['Votos','% dos nominais válidos'],'ix_vote_map')
                    if measure!='Votos': m['valor']=100*m.valor/m.total_nominal.where(m.total_nominal>0)
                    mapping=dict(zip(walk.codigo_tse,walk.codigo_ibge)) if not walk.empty else {}
                    m['codigo']=m.chave.map(uf_codes) if uf==ALL else m.chave.map(lambda k:mapping.get(k[2:]))
                    shape=DATA/'maps'/('BR_UF_2022.geojson' if uf==ALL else f'{uf}_Municipios_2022.geojson')
                    m=m.dropna(subset=['codigo'])
                    if not m.empty: map_chart(m,shape,title=measure)
    with tab_demo:
        h=pd.DataFrame()
        if section!=ALL:
            st.caption('Perfil por seção não publicado; não atribuiremos perfil de zona à seção.')
        elif uf!=ALL and zone_approved(zfolder,year):
            h=zone_load(zfolder/f'perfil_{year}_{uf}.csv')
            h=zone_scope(municipal_scope(h,mun,walk),zone)
        elif mun==ALL and zone==ALL and not profile.empty:
            h=scope(profile[profile.ano==year],region,uf,region_map)
        if h.empty: st.info('Perfil não publicado nesta granularidade. Não atribuímos as distribuições estaduais a municípios ou zonas.')
        else:
            dims={'genero':'Gênero','idade':'Faixa etária','escolaridade':'Escolaridade','raca':'Raça/cor'}
            dim=choose('Dimensão demográfica',sorted(h.dimensao.unique()),'ix_demographic',dims)
            q=h[h.dimensao==dim].groupby('categoria',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
            q['percentual']=100*q.eleitores/q.eleitores.sum() if q.eleitores.sum() else None
            a,b=st.columns(2);a.metric('Eleitores nesta dimensão',fmt(q.eleitores.sum()));b.metric('Categorias',str(len(q)))
            if dim=='idade': age_chart(q)
            else: distribution(q,'categoria','eleitores','Eleitores','ix_demo_chart',limit=15)
            csv_table(q,'ix_demografia')
            if dim=='raca' and len(q)==1: st.info('Consulte a categoria informada pela fonte: uma distribuição sem detalhamento não indica homogeneidade racial.')
            if uf==ALL: group='uf'; group_labels=names
            elif mun==ALL and zone==ALL and 'codigo_tse' in h:
                group='codigo_tse';group_labels={code(r.codigo_tse):r.municipio for r in full_e[full_e.uf==uf].itertuples()}
            elif zone==ALL and 'zona' in h: group='zona';group_labels={str(k):'Zona '+str(k) for k in h.zona.unique()}
            else:group=None;group_labels={}
            if group and group in h and h[group].nunique()>1:
                st.markdown('**Comparação da composição entre territórios**')
                compare_marginal(h[h.dimensao==dim],group,group_labels)
            st.caption('Distribuição marginal do eleitorado; não identifica como grupos demográficos votaram.')
    with tab_rio:
        if uf=='RJ' and mun=='I:3304557' and zone==ALL:
            rio_panel(fmt,bars,csv_table,year,turn)
        else:
            st.info('AP, RA e bairros são divisões da capital. Selecione RJ → município Rio de Janeiro, sem filtro de zona.')
            def capital():
                st.session_state.ix_region='Sudeste';st.session_state.ix_uf='RJ';st.session_state.ix_state_search=''
                st.session_state.ix_mun='I:3304557';st.session_state.ix_mun_search=''
                st.session_state.ix_zone=ALL;st.session_state.ix_zone_search='';st.session_state.ix_section=ALL;st.session_state.ix_section_search=''
            st.button('Abrir município do Rio de Janeiro',key='ix_rio_capital',on_click=capital)
    with tab_context:
        context_panel(region,uf,mun,zone,uf_codes,fmt,bars,csv_table)
    with tab_sections:
        if turn=='1': sections_panel(year,uf,mun,zone,walk,fmt,bars,csv_table,section)
        else: st.info('Locais e seções por segundo turno ainda não publicados; selecione o primeiro turno para consultar a referência disponível.')
    with tab_quality:
        round_quality(year,region,uf,turn,region_map,fmt,pct,csv_table,st.session_state.get('ix_election') if not d.empty else None,st.session_state.get('ix_cargo') if not d.empty else None)
        st.caption('A conciliação entre votação por seção, zona e candidatura é um controle separado. A execução não implica aprovação.')
        from section_quality_panel import render_section_quality
        render_section_quality(DATA,csv_table,year=year,uf=uf if uf!=ALL else None,allowed_ufs={u for u in names if region==ALL or region_map[u]==region},key='ix')
        render_coverage(DATA,csv_table,year,region,uf,key='ix_national')
        st.markdown('**Disponibilidade por granularidade**')
        table(pd.DataFrame([
            ['Censo 2022','Brasil → região → UF → município','Disponível no recorte' if not p.empty else 'Sem dado'],
            ['Eleitorado apto','Brasil → região → UF → município','Disponível no recorte' if not e.empty else 'Sem dado'],
            ['Perfil marginal','Brasil → região → UF','Disponível conforme ano' if not profile.empty and year in set(profile.ano) else 'Sem dado'],
            ['Votação e apuração','Brasil → região → UF → município; eleição → turno → cargo → partido → candidato','Ano aprovado' if year in good else 'Turno aprovado independentemente' if partial else 'Aguardando aprovação'],
            ['Zona eleitoral','UF + município + número de zona','Eleitorado aprovado' if zone_approved(zfolder,year) else 'Aguardando conciliação'],
            ['Votação por zona','Ano, eleição, turno, cargo, UF, município, zona e candidato','Aprovado' if zone_approved(zfolder,year,'results_manifest') and year in good else 'Aguardando conciliação'],
            ['Seção e local de votação','Eleitorado por local no primeiro turno','Consulte manifesto: aprovação municipal não implica igualdade por zona'],
            ['AP, RA, bairro (Rio)','Censo 2022 da capital','IPP conciliado; vínculo eleitoral pendente' if (DATA/'rio'/'manifest.json').exists() and json.loads((DATA/'rio'/'manifest.json').read_text()).get('status')=='OK' else 'Pendente'],
            ['Socioeconomia e violência','IBGE por nível; ISP por município RJ','Consulte manifestos e ano de referência']
        ],columns=['Base','Grão','Situação']),hide_index=True,width='stretch')
        if not history.empty:
            selected=history[history.ano==year]
            if not selected.empty:
                item=selected.iloc[0]
                st.markdown('**Conciliação do ano selecionado**')
                a,b,c=st.columns(3)
                value=item.get('percentual_conciliado')
                a.metric('Chaves nominais conciliadas',pct(value) if pd.notna(value) else '—')
                for col,label,k in [(b,'Divergências nominais','divergencias_nominais'),(c,'Divergências de comparecimento','divergencias_comparecimento')]:
                    n=item.get(k);col.metric(label,fmt(n) if pd.notna(n) else '—')
                st.caption('Status integral: '+str(item.status)+'. Percentual nominal não equivale a aprovação integral.')
                csv_table(selected,'ix_qualidade')
        for prefix in ('manifest','results_manifest'):
            mf=zfolder/f'{prefix}_{year}.json'
            if mf.exists():
                with st.expander('Manifesto técnico — '+('eleitorado por zona' if prefix=='manifest' else 'votação por zona')+f' {year} (JSON)'):st.json(json.loads(mf.read_text()),expanded=True)
