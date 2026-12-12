"""Observatório público: somente snapshots Gold, sem ingestão durante a navegação."""
from pathlib import Path
import pandas as pd
import altair as alt
import streamlit as st
from dashboard_analytics import results, census_map
from integrated_explorer import integrated

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='Brasil Eleitoral',page_icon='📊',layout='wide')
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
COLORS=['#087F8C','#C68B32','#65758B','#3F8060','#806AA3']
st.markdown("""<style>
.block-container {max-width: 1250px; padding-top: 2.2rem; padding-bottom: 3rem}
[data-testid="stMetric"] {border:1px solid rgba(120,130,145,.25); border-radius:12px; padding:1rem}
[data-testid="stMetricValue"] {font-size:clamp(1.35rem, 2.7vw, 2rem)}
</style>""",unsafe_allow_html=True)
@st.cache_data(show_spinner=False)
def read_csv(path,mtime):
    return pd.read_csv(path,dtype={'territorio':str,'codigo_ibge':str,'codigo':str,'uf':str,'codigo_tse':str})
def load(name):
    path=ROOT/'public_data'/f'{name}.csv'
    if name=='nacional' and not path.exists(): path=ROOT/'data/seed/eleitorado_nacional.csv'
    return read_csv(str(path),path.stat().st_mtime_ns) if path.exists() else pd.DataFrame()
def fmt(n): return f'{int(n):,}'.replace(',','.')
def pct(n): return f'{n:.2f}%'.replace('.',',')
def csv_table(d,key):
    with st.expander('Ver tabela e exportar CSV'):
        st.dataframe(d,hide_index=True,use_container_width=True)
        st.download_button('Baixar CSV do recorte',d.to_csv(index=False).encode('utf-8-sig'),key+'.csv',key=key)
def bars(d,label,value,axis_title,limit=None,color=COLORS[0]):
    if d.empty: return
    if limit: d=d.head(limit)
    c=alt.Chart(d).mark_bar(color=color,cornerRadiusEnd=4).encode(
        y=alt.Y(label+':N',sort='-x',title=None,axis=alt.Axis(labelLimit=200)),
        x=alt.X(value+':Q',title=axis_title,axis=alt.Axis(format='~s')),
        tooltip=[alt.Tooltip(label+':N',title='Categoria'),alt.Tooltip(value+':Q',title=axis_title,format=',.0f')]
    ).properties(height=max(160,min(720,28*len(d)+30)))
    st.altair_chart(c,use_container_width=True)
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
series=load('nacional').sort_values('ano')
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
st.sidebar.header('Explorar')
page=st.sidebar.radio('Seção',['Visão geral','Exploração integrada','Resultados eleitorais','Acervo histórico','Perfil eleitoral','Censo e territórios','Rio de Janeiro','Fontes e qualidade'],label_visibility='collapsed',key='nav_page')
st.sidebar.markdown('---')
st.sidebar.caption('Dados históricos, não apuração em tempo real. Os recortes eleitorais e censitários têm universos distintos.')
st.sidebar.markdown('[Código e documentação](https://github.com/hugosgama/brasil-eleitoral) · [Qualidade e metodologia](https://github.com/hugosgama/brasil-eleitoral/blob/main/docs/reconciliacao.md)')
if not coverage.empty:
    dt=pd.to_datetime(coverage.carregado_em,errors='coerce',utc=True).max()
    if pd.notna(dt): st.sidebar.caption('Última carga do manifesto geral: '+dt.strftime('%d/%m/%Y')+' (UTC)')

if page=='Visão geral':
    def open_explorer(): st.session_state.nav_page='Exploração integrada'
    st.button('Abrir exploração integrada',on_click=open_explorer,key='open_explorer')
    st.subheader('01  |  Evolução do eleitorado')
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
        cols[1].metric('Variação em quatro anos',pct((row.eleitores/prev.iloc[0].eleitores-1)*100) if not prev.empty else '—')
        cols[2].metric('Eleições na série',str(len(filtered)))
        st.caption('Variação calculada somente entre eleições do mesmo tipo, com quatro anos de intervalo.')
        c=alt.Chart(filtered).mark_bar(cornerRadiusEnd=5).encode(
            x=alt.X('ano:O',title='Ano eleitoral'),y=alt.Y('eleitores:Q',title='Eleitores aptos',axis=alt.Axis(format='~s')),
            color=alt.Color('tipo:N',title='Tipo',scale=alt.Scale(domain=['Geral','Municipal'],range=COLORS[:2])),
            opacity=alt.condition(alt.datum.ano==ano,alt.value(1),alt.value(.64)),
            tooltip=[alt.Tooltip('ano:O',title='Ano'),alt.Tooltip('tipo:N',title='Eleição'),alt.Tooltip('eleitores:Q',title='Aptos',format=',.0f')]
        ).properties(height=320)
        st.altair_chart(c,use_container_width=True)
        st.caption('Fonte: TSE. Eleições gerais e municipais não abrangem exatamente o mesmo universo.')
        st.markdown(f'[Publicação de referência de {ano}]({row.fonte_url})')
        csv_table(filtered,'eleitorado_nacional')
    st.divider()
    st.subheader('Dados disponíveis no observatório')
    c1,c2,c3=st.columns(3)
    c1.metric('Registros municipais do Censo',fmt(population.territorio.nunique()) if not population.empty else '—')
    c2.metric('Anos de perfil eleitoral',str(profile.ano.nunique()) if not profile.empty else '0')
    c3.metric('Fontes com dados publicados',str(1+int(not population.empty)))
    if profile.empty: st.info('Perfil por UF: publicação condicionada à reconciliação com os totais oficiais. Ausência de dados não significa zero.')
    if not history.empty:
        st.divider()
        st.subheader('Cobertura histórica e estágio dos dados')
        a,b,c,d=st.columns(4)
        a.metric('Anos catalogados',fmt((history.recursos_resultados>0).sum()))
        b.metric('Recursos oficiais',fmt(len(resources)))
        c.metric('ZIPs históricos íntegros',fmt(archive.status.eq('BRONZE_VALIDADA').sum()) if not archive.empty else '—')
        d.metric('Anos com resultados publicados',fmt(history.resultados_publicados.sum()))
        st.caption('Catálogo, integridade Bronze e conciliação Gold são etapas distintas. Os totais abaixo se referem somente a relatórios existentes no repositório.')
        q=history[history.ano>=1994]
        if 'percentual_conciliado' in q:
            plot=q.dropna(subset=['percentual_conciliado'])
            if not plot.empty:
                st.altair_chart(alt.Chart(plot).mark_bar(cornerRadiusEnd=3).encode(
                    x=alt.X('ano:O',title='Ano'),y=alt.Y('percentual_conciliado:Q',title='Chaves nominais conciliadas (%)',scale=alt.Scale(domain=[0,100])),
                    color=alt.Color('status:N',title='Status integral',scale=alt.Scale(domain=['OK','DIVERGENTE','ERRO_TECNICO'],range=['#087F8C','#C68B32','#65758B'])),
                    tooltip=['ano:O','status:N',alt.Tooltip('percentual_conciliado:Q',format='.4f'),'divergencias_nominais:Q','divergencias_comparecimento:Q']
                ).properties(height=220),use_container_width=True)
        csv_table(history,'cobertura_historica_completa')


elif page=='Exploração integrada':
    integrated(UF,population,profile,municipal,history,fmt,pct,bars,csv_table)

elif page=='Resultados eleitorais':
    results(UF,fmt,pct,bars,csv_table)

elif page=='Acervo histórico':
    st.subheader('Acervo histórico de eleições brasileiras')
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
        st.altair_chart(alt.Chart(h).mark_bar(color='#087F8C').encode(x=alt.X('ano:O',title='Ano'),y=alt.Y('resultados:Q',title='Recursos de resultados'),tooltip=['ano:O','resultados:Q']),use_container_width=True)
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
        st.dataframe(q[['recurso','formato','url','pagina','atualizado']],hide_index=True,use_container_width=True,column_config={'url':st.column_config.LinkColumn('Arquivo original'),'pagina':st.column_config.LinkColumn('Página oficial')})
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

elif page=='Perfil eleitoral':
    st.subheader('02  |  Perfil do eleitorado')
    if profile.empty: st.info('Ainda não há perfil eleitoral reconciliado para publicação. Consulte a seção Fontes e qualidade.')
    else:
        cols=st.columns(3)
        with cols[0]: year=st.selectbox('Ano',sorted(profile.ano.unique()),key='perfil_year')
        p=profile[profile.ano==year]
        with cols[1]: uf=st.selectbox('UF',['Brasil']+sorted(p.uf.unique()),format_func=lambda x: UF_NAME.get(x,x))
        with cols[2]: dim=st.selectbox('Dimensão',list(DIM))
        q=p[p.dimensao==DIM[dim]]
        if uf!='Brasil': q=q[q.uf==uf]
        q=q.groupby('categoria',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
        total=q.eleitores.sum()
        if q.empty or total<=0: st.info('Sem dados no recorte.')
        else:
            q['participacao_pct']=100*q.eleitores/total
            a,b=st.columns(2);a.metric('Eleitores no recorte',fmt(total));b.metric('Categorias',len(q))
            bars(q,'categoria','eleitores','Eleitores')
            csv_table(q,'perfil_'+DIM[dim])
            st.caption('Fonte: TSE. Distribuições marginais; não somar dimensões. Não é possível inferir voto individual.')

elif page=='Censo e territórios':
    st.subheader('03  |  População residente — Censo 2022')
    if population.empty: st.info('Aguardando dados SIDRA validados.')
    else:
        a,b=st.columns(2)
        with a: regiao=st.selectbox('Região',['Brasil']+sorted(population.regiao.dropna().unique()))
        p=population if regiao=='Brasil' else population[population.regiao==regiao]
        with b: estado=st.selectbox('Estado',['Todos']+sorted(p.estado.dropna().unique()))
        q=p if estado=='Todos' else p[p.estado==estado]
        total=q.valor.sum()
        x,y,z=st.columns(3);x.metric('População residente',fmt(total));y.metric('Municípios',fmt(q.territorio.nunique()))
        z.metric('Participação no Brasil',pct(total/population.valor.sum()*100))
        if estado=='Todos':
            d=q.groupby('estado',as_index=False).valor.sum().sort_values('valor',ascending=False)
            st.markdown('**População por estado**')
            bars(d,'estado','valor','Habitantes')
        else:
            st.markdown('**Municípios mais populosos no recorte**')
            bars(q.sort_values('valor',ascending=False),'local','valor','Habitantes',limit=15)
        term=st.text_input('Pesquisar município pelo nome ou código IBGE',key='search')
        matches=q[q.local.str.contains(term,case=False,regex=False)] if term else q
        csv_table(matches[['territorio','municipio','estado','regiao','valor','referencia']],'censo_municipios')
        st.caption('Fonte: SIDRA/IBGE, tabela 4714. População residente não corresponde ao eleitorado.')
        census_map(q,UF)

elif page=='Rio de Janeiro':
    st.subheader('04  |  Rio de Janeiro em foco')
    if population.empty: st.info('Aguardando dados censitários.')
    else:
        rj=population[population.uf=='RJ'].sort_values('valor',ascending=False)
        capital=rj[rj.territorio=='3304557']
        total=rj.valor.sum()
        a,b,c=st.columns(3);a.metric('População do estado (2022)',fmt(total));b.metric('Municípios',fmt(rj.territorio.nunique()))
        c.metric('População da capital (2022)',fmt(capital.valor.iloc[0]) if not capital.empty else '—')
        st.markdown('**Municípios mais populosos**')
        bars(rj,'local','valor','Habitantes',limit=15)
        chosen=st.selectbox('Detalhar município',rj.local.tolist(),key='rj_mun')
        d=rj[rj.local==chosen]
        if not d.empty: st.metric('População residente no município',fmt(d.valor.iloc[0]))
        csv_table(rj[['territorio','municipio','valor','referencia']],'censo_rj')
    st.divider()
    st.markdown('**Eleitorado e território**')
    if profile.empty or not (profile.uf=='RJ').any():
        st.info('Perfil do eleitorado do RJ ainda não reconciliado. Locais de votação, bairros, AP e RA aguardam integração.')
    else:
        p=profile[profile.uf=='RJ']
        year=st.selectbox('Ano eleitoral',sorted(p.ano.unique()),key='rj_year')
        q=p[(p.ano==year)&(p.dimensao=='genero')]
        if not q.empty: st.metric('Eleitores aptos no RJ',fmt(q.eleitores.sum()))
        bars(q,'categoria','eleitores','Eleitores')
        st.caption('Locais de votação, bairros, AP e RA aguardam integração.')

else:
    st.subheader('05  |  Transparência e qualidade')
    st.write('Os painéis utilizam exclusivamente dados agregados publicados. Arquivos brutos permanecem fora da interface pública.')
    status=pd.DataFrame([
        ['TSE · Série nacional','Disponível' if not series.empty else 'Pendente','Totais por eleição'],
        ['TSE · Perfil por UF','Disponível' if not profile.empty else 'Pendente','Reconciliação obrigatória'],
        ['TSE · Resultados eleitorais','Disponível' if any((ROOT/'public_data'/'results').glob('votos_uf_*.parquet')) else 'Pendente','Votação e apuração por cargo/turno'],
        ['IBGE · Malhas 2022','Disponível' if (ROOT/'public_data'/'maps'/'manifest.json').exists() else 'Pendente','Polígonos simplificados'],
        ['IBGE · Censo 2022','Disponível' if not population.empty else 'Pendente','População residente'],
        ['FGV CPDOC','Pendente','Importação histórica'],
        ['Base dos Dados','Pendente','Importação e validação'],
        ['IPP / Data Rio','Pendente','AP, RA, bairros e locais de votação'],
    ],columns=['Fonte','Situação','Cobertura'])
    st.dataframe(status,hide_index=True,use_container_width=True)
    if not coverage.empty: csv_table(coverage,'manifesto_cargas')
    st.markdown('**Reconciliação territorial — Brasil, UF e município**')
    summary=load('reconciliation_summary')
    if summary.empty:
        st.info('Reconciliação em execução; os resultados ainda não foram publicados.')
    else:
        fonte=st.selectbox('Base reconciliada',sorted(summary.fonte.unique()),key='rec_fonte')
        sub=summary[summary.fonte==fonte]
        ano=st.selectbox('Ano da reconciliação',sorted(sub.ano.unique(),reverse=True),key='rec_ano')
        sub=sub[sub.ano==ano]
        st.dataframe(sub,hide_index=True,use_container_width=True)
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

    st.markdown('**Metodologia e fontes**')
    st.markdown('[TSE – Dados Abertos](https://dadosabertos.tse.jus.br/) · [FGV CPDOC](https://cpdoc.fgv.br/banco-de-dados-eleitorais) · [Base dos Dados](https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6) · [SIDRA/IBGE](https://sidra.ibge.gov.br/tabela/4714)')
    st.markdown('[Dicionário de dados](https://github.com/hugosgama/brasil-eleitoral/blob/main/docs/dicionario.md) · [Pipelines e logs](https://github.com/hugosgama/brasil-eleitoral/actions)')
    st.caption('Sem apuração em tempo real. Sem inferência de preferências individuais. Fontes sobrepostas não são somadas.')
st.divider()
st.caption('BRASIL ELEITORAL  •  Dados públicos, transparência e engenharia de dados.')
