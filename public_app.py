import json
"""Observatório público: somente snapshots Gold, sem ingestão durante a navegação."""
from pathlib import Path
import pandas as pd
import altair as alt
import streamlit as st
from charts import show,ranked_bars,status_bar,PRIMARY,ACCENT,PALETTE,table
from integrated_explorer import integrated

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='Brasil Eleitoral',page_icon='📊',layout='wide')
import datastore
if datastore.enabled():
    @st.cache_resource(show_spinner='Carregando snapshots do Unity Catalog…')
    def _bootstrap_data():return datastore.bootstrap()
    _bootstrap_data()
UF={
 '11':('RO','Rondônia','Norte'),'12':('AC','Acre','Norte'),'13':('AM','Amazonas','Norte'),
 '14':('RR','Roraima','Norte'),'15':('PA','Pará','Norte'),'16':('AP','Amapá','Norte'),'17':('TO','Tocantins','Norte'),
 '21':('MA','Maranhão','Nordeste'),'22':('PI','Piauí','Nordeste'),'23':('CE','Ceará','Nordeste'),
 '24':('RN','Rio Grande do Norte','Nordeste'),'25':('PB','Paraíba','Nordeste'),'26':('PE','Pernambuco','Nordeste'),
 '27':('AL','Alagoas','Nordeste'),'28':('SE','Sergipe','Nordeste'),'29':('BA','Bahia','Nordeste'),
 '31':('MG','Minas Gerais','Sudeste'),'32':('ES','Espírito Santo','Sudeste'),'33':('RJ','Rio de Janeiro','Sudeste'),
 '35':('SP','São Paulo','Sudeste'),'41':('PR','Paraná','Sul'),'42':('SC','Santa Catarina','Sul'),'43':('RS','Rio Grande do Sul','Sul'),
 '50':('MS','Mato Grosso do Sul','Centro-Oeste'),'51':('MT','Mato Grosso','Centro-Oeste'),
 '52':('GO','Goiás','Centro-Oeste'),'53':('DF','Distrito Federal','Centro-Oeste')}
UF_NAME={v[0]:v[1] for v in UF.values()}|{'ZZ':'Exterior'}
DIM={'Gênero':'genero','Faixa etária':'idade','Escolaridade':'escolaridade','Raça/cor':'raca'}
COLORS=PALETTE
st.markdown("""<style>
.block-container {max-width: 1440px; padding-top: 2.1rem; padding-bottom: 3rem}
[data-testid="stSidebar"] {border-right:1px solid rgba(120,130,145,.22)}
[data-testid="stSidebar"] [role="radiogroup"] {gap:.35rem}
[data-testid="stMetric"] {border:1px solid rgba(120,130,145,.26); border-top:3px solid #087F8C; border-radius:10px; padding:1rem 1.1rem; height:100%}
[data-testid="stMetricLabel"] {white-space:normal; overflow:visible}
[data-testid="stMetricValue"] {font-size:clamp(1.1rem, 2vw, 1.75rem); font-variant-numeric:tabular-nums; overflow-wrap:anywhere}
[data-testid="stMetricValue"] > div {white-space:normal; overflow-wrap:anywhere; text-overflow:clip}
[data-testid="stCaptionContainer"] {line-height:1.45}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] a {overflow-wrap:anywhere}
[data-testid="stTabs"] [role="tablist"] {gap:.55rem; overflow-x:auto}
[data-testid="stTabs"] [role="tab"] {padding:.55rem .6rem; white-space:nowrap}
[data-testid="stDataFrame"] {border-radius:8px; overflow:hidden}
[data-testid="stExpander"] {margin-top:.3rem}
@media(max-width:600px){.block-container{padding-top:1.3rem;padding-left:1rem;padding-right:1rem}[data-testid="stMetric"]{padding:.7rem}}
</style>""",unsafe_allow_html=True)
@st.cache_data(show_spinner=False)
def read_csv(path,mtime):
    return pd.read_csv(path,dtype={'territorio':str,'codigo_ibge':str,'codigo':str,'uf':str,'codigo_tse':str})
def load(name):
    path=ROOT/'public_data'/f'{name}.csv'
    if name=='nacional' and not path.exists(): path=ROOT/'data/seed/eleitorado_nacional.csv'
    return read_csv(str(path),path.stat().st_mtime_ns) if path.exists() else pd.DataFrame()
def fmt(n): return '—' if pd.isna(n) else f'{int(n):,}'.replace(',','.')
def pct(n): return '—' if pd.isna(n) else f'{n:.2f}%'.replace('.',',')
def csv_table(d,key):
    with st.expander('Ver tabela e exportar CSV'):
        table(d,hide_index=True,width='stretch')
        st.download_button('Baixar CSV do recorte',d.to_csv(index=False).encode('utf-8-sig'),key+'.csv',key=key)
def bars(d,label,value,axis_title,limit=None,color=PRIMARY):
    ranked_bars(d,label,value,axis_title,limit=limit,color=color,value_format=',.2f' if 'percent' in value or 'pct' in value else ',.0f')
def state_population(pop):
    if pop.empty: return pop
    d=pop.copy()
    d['uf']=d.territorio.str[:2].map({k:v[0] for k,v in UF.items()})
    d['estado']=d.territorio.str[:2].map({k:v[1] for k,v in UF.items()})
    d['regiao']=d.territorio.str[:2].map({k:v[2] for k,v in UF.items()})
    # Historical municipality membership is derived from the Censo codes, not a current municipality list.
    names=load('municipios')
    if not names.empty and {'codigo_ibge','municipio'}.issubset(names.columns):
        d=d.merge(names[['codigo_ibge','municipio']].drop_duplicates('codigo_ibge'),left_on='territorio',right_on='codigo_ibge',how='left',validate='many_to_one')
        d['municipio']=d.municipio.fillna(d.territorio)
    else:
        d['municipio']=d.territorio.map({'3304557':'Rio de Janeiro'}).fillna(d.territorio)
    d['local']=d.municipio+' · '+d.territorio
    return d
series=load('nacional')
if not series.empty: series=series.sort_values('ano')
profile=load('perfil')
municipal=load('eleitorado_municipal')
population=state_population(load('populacao'))
coverage=load('cobertura')
historical=load('historico/cobertura_tse')
resources=load('historico/recursos_tse')
archive=load('historico/aquisicao_1933_1990')
result_quality=load('results/summary')
def historical_status():
    if historical.empty: return pd.DataFrame()
    d=historical[['ano','resultados','eleitorado','candidatos']].copy()
    d=d.rename(columns={'resultados':'recursos_resultados','eleitorado':'recursos_eleitorado','candidatos':'recursos_candidatos'})
    if not archive.empty:
        a=archive.assign(integro=archive.status.eq('BRONZE_VALIDADA')).groupby('ano').agg(arquivos_bronze=('status','size'),arquivos_integros=('integro','sum')).reset_index()
        d=d.merge(a,on='ano',how='left')
    if not result_quality.empty:
        cols=['ano','status','chaves_total','chaves_conciliadas','divergencias_nominais','divergencias_comparecimento','percentual_conciliado']
        d=d.merge(result_quality[[c for c in cols if c in result_quality]],on='ano',how='left')
    if 'status' not in d: d['status']='SEM_RELATORIO'
    d['status']=d.status.fillna('SEM_RELATORIO')
    # A successful manifest alone is insufficient: both statewide aggregates must exist.
    folder=ROOT/'public_data/results'
    d['resultados_publicados']=d.apply(lambda r: r.status=='OK' and all((folder/f'{p}_uf_{int(r.ano)}.parquet').exists() for p in ('votos','apuracao')),axis=1)
    profile_years=set(profile.ano) if not profile.empty else set()
    d['perfil_publicado']=d.ano.isin(profile_years)
    return d.sort_values('ano')
history=historical_status()

st.caption('OBSERVATÓRIO DE DADOS PÚBLICOS  /  BRASIL • RIO DE JANEIRO')
st.title('Brasil Eleitoral')
st.write('Explore a história eleitoral brasileira, resultados validados e contexto demográfico com dados oficiais, mapas e metodologia transparente.')
st.sidebar.caption('Versão da interface: apuração nacional v3')
# Explicit shareable entry point. Apply only once per URL selection, not on widget reruns.
route=tuple(st.query_params.get(k,'') for k in ('pagina','ano','uf','turno'))
if route[0]=='resultados' and st.session_state.get('_applied_route')!=route:
    st.session_state['_applied_route']=route
    st.session_state.nav_page='Resultados eleitorais'
    try:
        y=int(route[1])
        if 1933<=y<=2026:st.session_state.ix_year=y
    except ValueError:pass
    if route[2] in {v[0] for v in UF.values()}:
        st.session_state.ix_uf=route[2]
        st.session_state.ix_region=next(v[2] for v in UF.values() if v[0]==route[2])
    if route[3] in ('1','2'):st.session_state.ix_round=route[3]
    for k in list(st.session_state):
        if k.startswith('ix_') and k not in ('ix_year','ix_uf','ix_region','ix_round'):st.session_state.pop(k,None)
st.sidebar.header('Explorar')
# Reattach filter values so visiting a non-analytic page does not discard the shared context.
for key in ('ix_year','ix_round','ix_apuracao_election','ix_apuracao_cargo','ix_apuracao_chart','ix_region','ix_state_search','ix_uf','ix_mun_search','ix_mun','ix_zone_search','ix_zone','ix_geo_measure','ix_geo_level','ix_drill','ix_election','ix_turn','ix_cargo','ix_party_search','ix_party','ix_candidate_search','ix_candidate','ix_vote_map','ix_demographic','ix_rio_ap','ix_rio_ra','ix_rio_bairro','ix_violence_indicator','ix_violence_year','ix_context_map','ix_demographic_metric','ix_geo_chart','ix_party_chart','ix_candidate_chart','ix_demo_chart','ix_local_chart','ix_local_search','ix_local','ix_section','ix_section_search','ix_quality_measure'):
    if key in st.session_state: st.session_state[key]=st.session_state[key]
page=st.sidebar.radio('Seção',['Visão geral','Exploração integrada','Resultados eleitorais','Acervo histórico','Perfil eleitoral','Censo e territórios','Rio de Janeiro','Socioeconomia e violência','Locais e seções','Fontes e qualidade'],label_visibility='collapsed',key='nav_page')
st.sidebar.markdown('---')
st.sidebar.caption('Dados históricos, não apuração em tempo real. Os recortes eleitorais e censitários têm universos distintos.')
st.sidebar.markdown('[Código e documentação](https://github.com/hugosgama/brasil-eleitoral) · [Qualidade e metodologia](https://github.com/hugosgama/brasil-eleitoral/blob/main/docs/reconciliacao.md)')
if not coverage.empty:
    dt=pd.to_datetime(coverage.carregado_em,errors='coerce',utc=True).max()
    if pd.notna(dt): st.sidebar.caption('Última carga do manifesto geral: '+dt.strftime('%d/%m/%Y')+' (UTC)')

if page=='Visão geral':
    def open_explorer(): st.session_state.nav_page='Exploração integrada'
    st.button('Explorar dados por território',on_click=open_explorer,key='open_explorer',type='primary',width='stretch')
    def open_results():st.session_state.nav_page='Resultados eleitorais'
    st.button('Ver apuração, candidatos e partidos',on_click=open_results,key='open_results',width='stretch')
    st.caption('A visão geral é nacional. Para KPIs filtrados por município ou zona, use a exploração integrada; o recorte é preservado ao retornar.')
    st.subheader('Evolução do eleitorado')
    if series.empty: st.warning('Série nacional indisponível.')
    else:
        left,right=st.columns(2)
        with left: tipo=st.selectbox('Tipo de eleição',['Todas','Geral','Municipal'])
        filtered=series if tipo=='Todas' else series[series.tipo==tipo]
        years=filtered.ano.astype(int).tolist()
        with right: ano=st.selectbox('Ano de referência',years,index=len(years)-1)
        row=filtered[filtered.ano==ano].iloc[0]
        prev=series[(series.ano==ano-4)&(series.tipo==row.tipo)]
        cols=st.columns(3)
        cols[0].metric('Eleitores aptos',fmt(row.eleitores))
        cols[1].metric('Variação em quatro anos',pct((row.eleitores/prev.iloc[0].eleitores-1)*100) if not prev.empty and prev.iloc[0].eleitores>0 else '—')
        cols[2].metric('Eleições na série',f'{len(filtered)} ({int(filtered.ano.min())}–{int(filtered.ano.max())})')
        st.caption('Variação calculada somente entre eleições do mesmo tipo, com quatro anos de intervalo.')
        f=filtered.copy();f['ano_txt']=f.ano.astype(int).astype(str);f['rotulo']=(f.eleitores/1e6).map(lambda x:f'{x:.1f} mi'.replace('.',','))
        base=alt.Chart(f).encode(
            x=alt.X('ano_txt:O',title=None,axis=alt.Axis(labelAngle=0)),
            y=alt.Y('eleitores:Q',title='Eleitores aptos (milhões)',axis=alt.Axis(tickCount=5,labelExpr="format(datum.value/1e6,',.0f')"),scale=alt.Scale(zero=True)),
            tooltip=[alt.Tooltip('ano:O',title='Ano'),alt.Tooltip('tipo:N',title='Eleição'),alt.Tooltip('eleitores:Q',title='Aptos',format=',.0f')])
        c=base.mark_bar(cornerRadiusTopLeft=4,cornerRadiusTopRight=4,width={'band':.62}).encode(
            color=alt.Color('tipo:N',title=None,scale=alt.Scale(domain=['Geral','Municipal'],range=[PRIMARY,ACCENT]),legend=alt.Legend(orient='top',direction='horizontal',title=None)),
            opacity=alt.condition(alt.datum.ano==ano,alt.value(1),alt.value(.55)))
        t=base.mark_text(dy=-8,fontWeight=600,color='#334155').encode(text='rotulo:N')
        show((c+t).properties(height=320))
        st.caption('Série nacional de referência do TSE; não representa aprovação dos microdados de votação. Eleições gerais e municipais têm universos distintos.')
        st.markdown(f'[Publicação de referência de {ano}]({row.fonte_url})')
        csv_table(filtered,'eleitorado_nacional')
    st.divider()
    st.subheader('Dados disponíveis no observatório')
    c1,c2,c3=st.columns(3)
    c1.metric('Registros municipais do Censo',fmt(population.territorio.nunique()) if not population.empty else '—')
    c2.metric('Anos de perfil eleitoral',str(profile.ano.nunique()) if not profile.empty else '0')
    c3.metric('Anos com votação integral publicada',fmt(history.resultados_publicados.sum()) if not history.empty else '—')
    if profile.empty: st.info('Perfil por UF: publicação condicionada à reconciliação com os totais oficiais. Ausência de dados não significa zero.')
    if not history.empty:
        st.divider()
        st.subheader('Cobertura histórica e estágio dos dados')
        a,b,c,d=st.columns(4)
        a.metric('Anos catalogados',fmt((history.recursos_resultados>0).sum()))
        b.metric('Recursos oficiais',fmt(len(resources)))
        c.metric('ZIPs históricos íntegros',fmt(archive.status.eq('BRONZE_VALIDADA').sum()) if not archive.empty else '—')
        d.metric('Anos com perfil publicado',fmt(history.perfil_publicado.sum()))
        st.caption('Catálogo, integridade Bronze e conciliação Gold são etapas distintas. Os totais abaixo se referem somente a relatórios existentes no repositório.')
        if not result_quality.empty:
            count=result_quality.groupby('status',as_index=False).size().rename(columns={'size':'anos'})
            names={'OK':'Aprovado','DIVERGENTE':'Divergências','ERRO_TECNICO':'Erro técnico','MEDIDA_NAO_COMPARAVEL':'Medida não comparável','SEM_RELATORIO':'Sem relatório'}
            count['situação']=count.status.map(names).fillna(count.status)
            st.markdown('**Situação dos anos na matriz de votação**')
            status_bar(count,label='situação',value='anos',title='Anos')
        q=history[history.ano>=1994]
        if 'percentual_conciliado' in q:
            plot=q.dropna(subset=['percentual_conciliado'])
            if not plot.empty:
                plot=plot.assign(ano_txt=plot.ano.astype(int).astype(str),situacao=plot.status.map({'OK':'Aprovado','DIVERGENTE':'Divergências','ERRO_TECNICO':'Erro técnico','MEDIDA_NAO_COMPARAVEL':'Medida não comparável'}).fillna(plot.status))
                st.markdown('**Conciliação nominal por ano** — % de chaves município/eleição/cargo/turno')
                base=alt.Chart(plot).encode(x=alt.X('ano_txt:O',title=None,axis=alt.Axis(labelAngle=0)),
                    y=alt.Y('percentual_conciliado:Q',title='Chaves conciliadas (%)',scale=alt.Scale(domain=[0,100])),
                    tooltip=[alt.Tooltip('ano:O',title='Ano'),alt.Tooltip('status:N',title='Status'),alt.Tooltip('percentual_conciliado:Q',title='Conciliado (%)',format='.4f'),alt.Tooltip('divergencias_nominais:Q',title='Divergências nominais',format=',.0f'),alt.Tooltip('divergencias_comparecimento:Q',title='Divergências de comparecimento',format=',.0f')])
                cols_=base.mark_bar(cornerRadiusTopLeft=3,cornerRadiusTopRight=3,width={'band':.6}).encode(color=alt.Color('situacao:N',title=None,scale=alt.Scale(domain=['Aprovado','Divergências','Erro técnico','Medida não comparável'],range=['#087F8C','#C68B32','#B85C55','#8796AE']),legend=alt.Legend(orient='top',direction='horizontal',title=None)))
                rule=alt.Chart(pd.DataFrame({'y':[100]})).mark_rule(strokeDash=[4,4],color='#94A3B8').encode(y='y:Q')
                show((cols_+rule).properties(height=240))
        csv_table(history,'cobertura_historica_completa')


elif page in ('Exploração integrada','Resultados eleitorais','Perfil eleitoral','Censo e territórios','Rio de Janeiro','Socioeconomia e violência','Locais e seções'):
    integrated(UF,population,profile,municipal,history,fmt,pct,bars,csv_table,focus=page)

elif page=='Acervo histórico':
    st.subheader('Acervo histórico de eleições brasileiras')
    catalogo=load('tse/catalogo_integral')
    if not catalogo.empty:
        with st.expander('Catálogo integral do TSE — recursos oficiais',expanded=False):
            a,b=st.columns(2);a.metric('Recursos oficiais',fmt(len(catalogo)));b.metric('Conjuntos de dados',fmt(catalogo.dataset.nunique()))
            tipo=st.selectbox('Tipo de recurso',['Todos']+sorted(catalogo.tipo.unique()),key='tse_tipo')
            turn=st.selectbox('Indicação de turno no catálogo',['Todos','1','2','1 e 2','LER_ARQUIVO'],key='tse_catalog_turn')
            q=catalogo if tipo=='Todos' else catalogo[catalogo.tipo==tipo]
            if turn!='Todos':q=q[q.turno_catalogo.astype(str)==turn]
            term=st.text_input('Buscar recurso TSE',key='tse_resource_search')
            if term:q=q[q.recurso.str.contains(term,case=False,regex=False,na=False)|q.dataset.str.contains(term,case=False,regex=False,na=False)]
            st.caption('Indicação textual do catálogo; o campo NR_TURNO no arquivo determina o turno real. Recursos catalogados não são necessariamente ingeridos.')
            csv_table(q,'tse_integral')
    st.write('Consulte os anos e recursos identificados nas fontes públicas. Catalogado não significa conciliado ou carregado na Gold.')
    hist=ROOT/'public_data'/'historico'
    st.markdown('**Fontes históricas complementares**')
    st.markdown('[FGV CPDOC — acervos 1889–1930, 1945–1962 e 1982–2026](https://cpdoc.fgv.br/banco-de-dados-eleitorais) · [Base dos Dados — eleições desde 1945](https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6) · [TSE — catálogo de resultados](https://dadosabertos.tse.jus.br/group/resultados)')
    cov=hist/'cobertura_tse.csv'
    res=hist/'recursos_tse.csv'
    if cov.exists() and res.exists():
        h=read_csv(str(cov),cov.stat().st_mtime_ns)
        resources=read_csv(str(res),res.stat().st_mtime_ns)
        a,b,c=st.columns(3)
        a.metric('Anos com resultados no TSE',fmt((h.resultados>0).sum()))
        b.metric('Primeiro ano catalogado',str(h.ano.min()))
        c.metric('Recursos catalogados',fmt(len(resources)))
        st.caption('O inventário principal contém resultados, eleitorado e candidaturas. Ausência de ano não significa ausência de eleição.')
        hh=h.assign(ano_txt=h.ano.astype(int).astype(str))
        show(alt.Chart(hh).mark_bar(color=PRIMARY,cornerRadiusTopLeft=2,cornerRadiusTopRight=2).encode(x=alt.X('ano_txt:O',title=None,axis=alt.Axis(labelAngle=-45)),y=alt.Y('resultados:Q',title='Recursos de resultados',axis=alt.Axis(tickMinStep=1)),tooltip=[alt.Tooltip('ano:O',title='Ano'),alt.Tooltip('resultados:Q',title='Recursos')]).properties(height=260))
        if not archive.empty:
            c,d=st.columns(2)
            c.metric('ZIPs históricos íntegros',fmt(archive.status.eq('BRONZE_VALIDADA').sum()))
            d.metric('Anos com aquisição histórica',fmt(archive.ano.nunique()))
        st.markdown('**Estado de processamento por ano**')
        csv_table(history,'historico_status')
        year=st.selectbox('Ano do acervo',sorted(h.ano.unique(),reverse=True),key='history_year')
        q=resources[resources.ano==year]
        selected=history[history.ano==year]
        if not selected.empty:
            r=selected.iloc[0]
            st.caption(f"Conciliação da votação: {r.status} | Resultado publicado: {'sim' if r.resultados_publicados else 'não'} | Perfil publicado: {'sim' if r.perfil_publicado else 'não'}")
        group=st.selectbox('Tipo de base',['Todos']+sorted(q.grupo.unique()),key='history_group')
        if group!='Todos': q=q[q.grupo==group]
        table(q[['recurso','formato','url','pagina','atualizado']],hide_index=True,width='stretch',column_config={'url':st.column_config.LinkColumn('Arquivo original'),'pagina':st.column_config.LinkColumn('Página oficial')})
        csv_table(q,'catalogo_historico')
        if year<1994: st.caption('Arquivos históricos por UF; leiaute legado e divisões territoriais próprias da época.')
        if year in (1994,1996,1998): st.warning('TSE informa lacunas nos resultados deste período. A fonte não deve ser tratada como integral.')
        acq=hist/'aquisicao_1933_1990.csv'
        if acq.exists():
            d=read_csv(str(acq),acq.stat().st_mtime_ns)
            st.markdown('**Integridade da aquisição histórica**')
            csv_table(d[d.ano==year],'bronze_historica') if year<1994 else st.caption('Relatório de aquisição Bronze dedicado aos anos anteriores a 1994.')
    else: st.info('Inventário de recursos em processamento.')
    st.caption('1992 e demais anos ausentes do catálogo principal precisam de fontes complementares; não preencher lacunas com dados de outra eleição.')

else:
    st.subheader('Transparência e qualidade')
    t_res,t_cov,t_terr,t_bd,t_gov,t_rj=st.tabs(['Resumo das fontes','Cobertura eleitoral','Conciliação territorial','Base dos Dados','Catálogo dados.gov.br','Dados abertos RJ'])
    with t_res:
        st.write('Os painéis utilizam exclusivamente dados agregados publicados. Arquivos brutos permanecem fora da interface pública.')
        status=pd.DataFrame([
            ['TSE · Série nacional','Disponível' if not series.empty else 'Pendente','Totais por eleição'],
            ['TSE · Perfil por UF','Disponível' if not profile.empty else 'Pendente','Reconciliação obrigatória'],
            ['TSE · Resultados eleitorais','Disponível' if any((ROOT/'public_data'/'results').glob('votos_uf_*.parquet')) else 'Pendente','Votação e apuração por cargo/turno'],
            ['IBGE · Malhas 2022','Disponível' if (ROOT/'public_data'/'maps'/'manifest.json').exists() else 'Pendente','Polígonos simplificados'],
            ['IBGE · Censo 2022','Disponível' if not population.empty else 'Pendente','População residente'],
            ['FGV CPDOC','Pendente','Importação histórica'],
            ['Base dos Dados','Comparação publicada' if (ROOT/'public_data/basedosdados/summary.csv').exists() else 'Aguardando exportação BigQuery','Validação cruzada por município, eleição, turno e cargo'],
            ['IPP / Data Rio','Disponível (Censo 2022 por AP/RA/bairro); locais de votação pendentes' if (ROOT/'public_data/rio/manifest.json').exists() and json.loads((ROOT/'public_data/rio/manifest.json').read_text()).get('status')=='OK' else 'Pendente','AP, RA, bairros e locais de votação'],
            ['dados.gov.br','Catálogo de referências disponível','Metadados; recursos não equivalem a fatos conciliados'],
        ],columns=['Fonte','Situação','Cobertura'])
        table(status,hide_index=True,width='stretch')
        if not coverage.empty: csv_table(coverage,'manifesto_cargas')
        st.markdown('**Metodologia e fontes**')
        st.markdown('[TSE – Dados Abertos](https://dadosabertos.tse.jus.br/) · [FGV CPDOC](https://cpdoc.fgv.br/banco-de-dados-eleitorais) · [Base dos Dados](https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6) · [SIDRA/IBGE](https://sidra.ibge.gov.br/tabela/4714)')
        st.markdown('[Dicionário de dados](https://github.com/hugosgama/brasil-eleitoral/blob/main/docs/dicionario.md) · [Pipelines e logs](https://github.com/hugosgama/brasil-eleitoral/actions)')
        st.caption('Sem apuração em tempo real. Sem inferência de preferências individuais. Fontes sobrepostas não são somadas.')
    with t_cov:
        from national_coverage import render_coverage
        render_coverage(ROOT/'public_data',csv_table,key='global_national')
        st.markdown('**Conciliação seção, zona e candidatura**')
        from section_quality_panel import render_section_quality
        render_section_quality(ROOT/'public_data',csv_table,key='global')
        st.markdown('**Reconciliação dos resultados por turno**')
        rounds=load('tse/resumo_turnos')
        if not rounds.empty:
            typ=st.selectbox('Medida de votação',sorted(rounds.medida.unique()),key='round_measure')
            q=rounds[rounds.medida==typ]
            csv_table(q,'turnos_summary')
            st.caption('Brutos e válidos não são intercambiáveis. Uma chave coincidente não implica publicação do ano nem do turno.')
    with t_terr:
        st.markdown('**Reconciliação territorial — Brasil, UF e município**')
        summary=load('reconciliation_summary')
        if summary.empty:
            st.info('Reconciliação em execução; os resultados ainda não foram publicados.')
        else:
            fonte=st.selectbox('Base reconciliada',sorted(summary.fonte.unique()),key='rec_fonte')
            sub=summary[summary.fonte==fonte]
            ano=st.selectbox('Ano da reconciliação',sorted(sub.ano.unique(),reverse=True),key='rec_ano')
            sub=sub[sub.ano==ano]
            table(sub,hide_index=True,width='stretch')
            report=ROOT/'public_data'/'reconciliation'/f'{fonte.lower()}_{ano}.csv'
            if report.exists():
                detail=read_csv(str(report),report.stat().st_mtime_ns)
                # Territorial codes must retain leading zeros when exported.
                detail['codigo']=detail.codigo.astype(str)
                level=st.selectbox('Nível',['brasil','uf','municipio'],index=2,key='rec_level')
                detail=detail[detail.nivel==level]
                available=sorted(detail.uf.dropna().astype(str).unique())
                uf=st.selectbox('UF (código da fonte)',['Todas']+available,key='rec_uf')
                if uf!='Todas': detail=detail[detail.uf.astype(str)==uf]
                test=st.selectbox('Teste',['Todos']+sorted(detail.teste.unique()),key='rec_test')
                if test!='Todos': detail=detail[detail.teste==test]
                status=st.selectbox('Resultado',['Todos','OK','DIVERGENTE','AUSENTE','SEM_REFERENCIA','NAO_APLICAVEL'],key='rec_status')
                if status!='Todos': detail=detail[detail.status==status]
                csv_table(detail,'reconciliacao_territorial')
            st.caption('OK = igualdade exata no teste específico. Ausência e falta de referência não equivalem a zero. Não aplicável indica que a edição não oferece duas versões do mesmo arquivo. Não somar testes: cada território pode ter várias verificações.')

    with t_bd:
        st.markdown('**Validação cruzada — Base dos Dados**')
        catalog=load('basedosdados/catalogo')
        directory=load('basedosdados/diretorio_comparacao')
        if not catalog.empty:
            a,b=st.columns(2);a.metric('Tabelas BD catalogadas',fmt(len(catalog)));b.metric('Downloads BD validados',fmt(catalog.status.eq('DOWNLOAD_VALIDADO').sum()))
            with st.expander('Catálogo e situação de acesso'): csv_table(catalog,'bd_catalog')
        if not directory.empty:
            a,b,c=st.columns(3);a.metric('Códigos coincidentes',fmt(directory.status.eq('IGUAL').sum()));b.metric('Códigos conflitantes',fmt(directory.status.eq('DIVERGENTE').sum()));c.metric('Sem par',fmt(directory.status.eq('SEM_PAR').sum()))
            st.caption('Comparação da correspondência atual TSE–IBGE. Não reatribui municípios históricos. A ausência de par não implica código TSE incorreto.')
            csv_table(directory[directory.status!='IGUAL'],'bd_directory_pending')
        manifests=sorted((ROOT/'public_data/basedosdados').glob('partido_manifest_*.json'))
        if manifests:
            rows=[]
            for p in manifests:
                m=json.loads(p.read_text());rows.append({'ano':m['ano'],'status':m['status'],'pendencias_originais':m.get('pendencias_originais'),**m.get('pendencias_por_status',{})})
            st.markdown('**Triangulação de votação partidária — arquivos originais TSE**')
            csv_table(pd.DataFrame(rows),'bd_party_audit')
        bd=load('basedosdados/summary')
        if bd.empty: st.info('Contrato e comparador implementados. Consulta autenticada ao BigQuery ainda não executada; nenhum resultado substituído pela Base dos Dados.')
        else: csv_table(bd,'bd_quality')
        st.markdown('[Metodologia e consulta SQL](https://github.com/hugosgama/brasil-eleitoral/blob/main/docs/basedosdados.md)')
    with t_gov:
        st.markdown('**Portal Brasileiro de Dados Abertos — dados.gov.br**')
        st.markdown('[Portal oficial](https://dados.gov.br/home) · [API oficial](https://dados.gov.br/v3/api-docs)')
        st.caption('Catálogo complementar de descoberta e rastreabilidade. Não somar recursos espelhados do TSE ou IBGE; catalogado não equivale a adquirido ou validado.')
        gov=load('govbr/referencias')
        if not gov.empty:
            table(gov,hide_index=True,width='stretch',column_config={'pagina':st.column_config.LinkColumn('Fonte oficial')})
            csv_table(gov,'govbr_referencias')
        gm=ROOT/'public_data/govbr/manifest.json'
        if gm.exists():
            m=json.loads(gm.read_text())
            st.caption('Última tentativa da API: '+str(m.get('consultado_em','—'))+' | '+str(m.get('status','—')))
            if m.get('motivo'):st.warning(m['motivo'])
            if m.get('status')=='AUTENTICACAO_OU_ACESSO_RESTRITO':st.info('A API exige chave de acesso. O catálogo original do TSE permanece disponível em Acervo histórico; nenhuma fonte foi substituída.')
        else:st.info('Primeira sincronização automática do catálogo ainda não publicada.')
        gq=load('govbr/recursos_quarentena')
        if not gq.empty:
            with st.expander('Recursos com metadados inválidos na origem'):
                st.caption('Registros excluídos dos links navegáveis; não contam como recursos válidos ou ingeridos.')
                csv_table(gq,'govbr_quarentena')
        gc=load('govbr/catalogo_api')
        gov_catalog_available=not gc.empty
        if gov_catalog_available:
            st.caption('Último catálogo API preservado, mesmo se a tentativa mais recente falhou.')
            themes=sorted({t for x in gc.temas_busca.dropna() for t in str(x).split(' | ')}) if 'temas_busca' in gc else sorted(gc.tema_busca.dropna().unique())
            theme=st.selectbox('Tema pesquisado',['Todos']+themes,key='govbr_theme')
            term=st.text_input('Buscar conjunto de dados',key='govbr_search')
            if theme!='Todos':gc=gc[gc.temas_busca.str.split(' | ',regex=False).map(lambda xs:theme in xs)] if 'temas_busca' in gc else gc[gc.tema_busca==theme]
            if term:gc=gc[gc.titulo.str.contains(term,case=False,regex=False,na=False)]
            agencies=sorted(gc.orgao.dropna().astype(str).unique())
            agency=st.selectbox('Órgão responsável',['Todos']+agencies,key='govbr_orgao')
            if agency!='Todos':gc=gc[gc.orgao.astype(str)==agency]
            dataset_labels=dict(zip(gc.id.astype(str),gc.titulo.astype(str)))
            dataset=st.selectbox('Conjunto de dados',['Todos']+list(dataset_labels),format_func=lambda x:dataset_labels.get(x,x),key='govbr_dataset')
            if dataset!='Todos':gc=gc[gc.id.astype(str)==dataset]
            st.caption(f'{len(gc)} conjuntos no recorte do catálogo.')
            table(gc,hide_index=True,width='stretch',column_config={'pagina':st.column_config.LinkColumn('Fonte oficial')})
            csv_table(gc,'govbr_api')
        gr=load('govbr/recursos_api')
        if not gr.empty:
            if gov_catalog_available:gr=gr[gr.dataset_id.astype(str).isin(gc.id.astype(str))]
            st.markdown('**Recursos eleitorais descobertos via API**')
            formats=sorted(gr.formato.dropna().astype(str).unique())
            form=st.selectbox('Formato do recurso',['Todos']+formats,key='govbr_format')
            if form!='Todos':gr=gr[gr.formato.astype(str)==form]
            st.caption(f'{len(gr)} recursos vinculados aos conjuntos filtrados, antes da busca textual.')
            st.caption('Links de recursos catalogados; sem afirmar download, validação de conteúdo ou integração das medidas.')
            text_query=st.text_input('Buscar recurso eleitoral',key='govbr_resource_search')
            if text_query:gr=gr[gr.recurso.str.contains(text_query,case=False,regex=False,na=False)|gr.dataset.str.contains(text_query,case=False,regex=False,na=False)]
            table(gr,hide_index=True,width='stretch',column_config={'url':st.column_config.LinkColumn('Recurso oficial')})
            csv_table(gr,'govbr_recursos')
    with t_rj:
        st.markdown('**Dados Abertos do Estado do RJ e cartografia municipal**')
        rjref=load('rj_open_data/referencias')
        if not rjref.empty:
            table(rjref,hide_index=True,width='stretch',column_config={'pagina':st.column_config.LinkColumn('Fonte oficial')})
        rjm=ROOT/'public_data/rj_open_data/manifest.json'
        if rjm.exists():
            rjmeta=json.loads(rjm.read_text())
            st.caption('Última consulta: '+str(rjmeta.get('consultado_em','—')))
            table(pd.DataFrame([(k,v.get('status')) for k,v in rjmeta.get('componentes',{}).items()],columns=['Componente','Situação']),hide_index=True,width='stretch')
        else:st.info('Primeira execução do catálogo estadual e da comparação IPP ainda não publicada.')
        rjcat=load('rj_open_data/catalogo')
        if not rjcat.empty:
            term=st.text_input('Buscar fonte estadual RJ',key='rj_open_search')
            if term:rjcat=rjcat[rjcat.titulo.str.contains(term,case=False,regex=False,na=False)|rjcat.orgao.str.contains(term,case=False,regex=False,na=False)]
            st.caption('Metadados do portal estadual; não equivalem à ingestão das bases.')
            table(rjcat,hide_index=True,width='stretch',column_config={'pagina':st.column_config.LinkColumn('Dataset')})
            csv_table(rjcat,'rj_open_catalogo')
        rjquality=load('rj_open_data/validacao_ipp')
        if not rjquality.empty:
            st.caption('AP/RA/bairro: códigos e hierarquia atuais comparados ao Censo 2022. Diferenças de versão não alteram automaticamente a malha histórica.')
            table(rjquality,hide_index=True,width='stretch')
            csv_table(rjquality,'rj_open_ipp')
st.divider()
st.caption('BRASIL ELEITORAL  •  Dados públicos, transparência e engenharia de dados.')
