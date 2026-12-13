"""Componentes analíticos do dashboard público."""
from pathlib import Path
import json
import pandas as pd
import altair as alt
import streamlit as st
from charts import show,PALETTE,PRIMARY,ACCENT,table
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'public_data'
@st.cache_data(show_spinner=False)
def parquet(path,mtime): return pd.read_parquet(path)
def read_parquet(path): return parquet(str(path),path.stat().st_mtime_ns)
@st.cache_data(show_spinner=False)
def geometry(path,mtime): return json.loads(Path(path).read_text(encoding='utf-8'))
def map_chart(values,shape,name='nome',value='valor',title='Valor'):
    if not shape.exists():
        st.info('Malha cartográfica em integração. Consulte Fontes e qualidade.')
        return
    features=geometry(str(shape),shape.stat().st_mtime_ns)['features']
    values=values.dropna(subset=['codigo']).copy()
    values['codigo']=values.codigo.astype(str)
    if values.codigo.duplicated().any():
        st.warning('Mapa indisponível: códigos territoriais duplicados no recorte. Consulte a tabela para auditoria.')
        return
    lookup=values.set_index('codigo')[[name,value]].to_dict('index')
    if not any(str(f['properties']['codigo']) in lookup for f in features):
        st.info('Nenhum código do recorte corresponde à malha disponível. Consulte a tabela.')
        return
    joined=[]
    # Focus on the selected geography rather than leaving a tiny municipality in a state-wide canvas.
    matched=[f for f in features if str(f['properties']['codigo']) in lookup]
    shown_features=matched if len(matched)<len(features) and len(matched)>0 else features
    for f in shown_features:
        code=str(f['properties']['codigo'])
        row=lookup.get(code,{name:f['properties'].get('nome',code),value:None})
        joined.append({**f,'properties':{'codigo':code,'nome':str(row[name]),'valor':None if pd.isna(row[value]) else float(row[value])}})
    vals=[f['properties']['valor'] for f in joined if f['properties']['valor'] is not None]
    percent='%' in title
    tip_fmt=',.2f' if percent else ',.0f'
    if not percent and len(set(vals))>=10:
        # Distribuições territoriais são muito assimétricas (capital x interior). Classes por quintil
        # evitam que um único território concentre toda a escala; os limites aparecem na legenda.
        s=pd.Series(vals)
        edges=sorted(set(s.quantile([0,.2,.4,.6,.8,1]).round().tolist()))
        fmtn=lambda x:f'{x:,.0f}'.replace(',','.')
        labels=[f'{fmtn(edges[i])} – {fmtn(edges[i+1])}' for i in range(len(edges)-1)]
        for f in joined:
            v=f['properties']['valor']
            if v is None:f['properties']['classe']=None;continue
            idx=max(0,min(len(labels)-1,next((i for i in range(len(labels)) if v<=edges[i+1]),len(labels)-1)))
            f['properties']['classe']=labels[idx]
        rng=['#D5EEEE','#9BD3D3','#4FA9B0','#17808C','#0B4F5C'][-len(labels):] if len(labels)<5 else ['#D5EEEE','#9BD3D3','#4FA9B0','#17808C','#0B4F5C']
        color=alt.condition('isValid(datum.properties.classe)',alt.Color('properties.classe:N',scale=alt.Scale(domain=labels,range=rng),legend=alt.Legend(orient='bottom',title=title+' — quintis',direction='horizontal',symbolType='square',labelLimit=200,columns=5)),alt.value('#E2E8F0'))
    else:
        scale=alt.Scale(scheme='tealblues',domain=[0,max(vals)] if vals else [0,1],nice=True,zero=True)
        color=alt.condition('isValid(datum.properties.valor)',alt.Color('properties.valor:Q',scale=scale,legend=alt.Legend(orient='bottom',title=title,format='.1f' if percent else ',.0f',gradientLength=280,labelLimit=120)),alt.value('#E2E8F0'))
    c=alt.Chart(alt.Data(values=joined)).mark_geoshape(stroke='white',strokeWidth=.5).encode(
        color=color,
        tooltip=[alt.Tooltip('properties.nome:N',title='Território'),alt.Tooltip('properties.codigo:N',title='Código'),alt.Tooltip('properties.valor:Q',title=title,format=tip_fmt)]
    ).project(type='mercator').properties(height=460)
    show(c)
    source='IPP — limites do Censo 2022' if shape.parent.name=='rio' else 'IBGE — malha 2022 simplificada'
    shown=sum(str(f['properties']['codigo']) in lookup for f in features)
    st.caption(f'{source}. {shown} de {len(values)} códigos encontrados na malha. Cinza claro = sem medida; áreas fora do recorte não são desenhadas. Não significa zero.')
def census_map(pop,uf):
    if pop.empty: return
    st.markdown('**Mapa coroplético — população residente**')
    options=['Brasil']+sorted(pop.uf.dropna().unique())
    choice=st.selectbox('Território do mapa',options,key='map_censo')
    metric=st.radio('Medida do mapa',['Habitantes','Participação no recorte (%)'],horizontal=True,key='map_measure')
    if choice=='Brasil':
        d=pop.assign(codigo=pop.territorio.str[:2]).groupby(['codigo','estado'],as_index=False).valor.sum().rename(columns={'estado':'nome'})
        shape=DATA/'maps'/'BR_UF_2022.geojson'
    else:
        d=pop[pop.uf==choice][['territorio','municipio','valor']].rename(columns={'territorio':'codigo','municipio':'nome'}).copy()
        shape=DATA/'maps'/f'{choice}_Municipios_2022.geojson'
    if metric!='Habitantes' and d.valor.sum(): d['valor']=100*d.valor/d.valor.sum()
    map_chart(d,shape,title=metric)
def graph(d):
    # Arestas representam vínculo partidário observado no pleito, não afinidade ou influência.
    q=d.groupby(['partido','candidato_id','candidato'],as_index=False).votos.sum().sort_values(['votos','candidato_id'],ascending=[False,True]).head(15)
    if q.empty: return
    parties=sorted(q.partido.unique())
    q=q.reset_index(drop=True)
    nodes=[];edges=[]
    py={p:(i+1)/(len(parties)+1) for i,p in enumerate(parties)}
    for p,y in py.items(): nodes.append({'x':0,'y':y,'nome':p,'tipo':'Partido'})
    for i,r in q.iterrows():
        y=(i+1)/(len(q)+1)
        nodes.append({'x':1,'y':y,'nome':r.candidato,'tipo':'Candidatura'})
        edges.append({'x':0,'y':py[r.partido],'x2':1,'y2':y,'votos':int(r.votos),'nome':r.partido+' → '+r.candidato})
    x=alt.X('x:Q',scale=alt.Scale(domain=[-.30,1.8]),axis=None)
    y=alt.Y('y:Q',scale=alt.Scale(domain=[0,1]),axis=None)
    e=alt.Chart(pd.DataFrame(edges)).mark_rule(opacity=.55,color='#718096').encode(x=x,y=y,x2='x2:Q',y2='y2:Q',size=alt.Size('votos:Q',scale=alt.Scale(range=[1,7]),legend=None),tooltip=['nome:N','votos:Q'])
    n=alt.Chart(pd.DataFrame(nodes)).mark_circle(size=130).encode(x=x,y=y,color=alt.Color('tipo:N',scale=alt.Scale(range=['#087F8C','#C68B32'])),tooltip=['nome:N','tipo:N'])
    labels=alt.Chart(pd.DataFrame(nodes)).mark_text(align='left',dx=9,fontSize=11).encode(x=x,y=y,text='nome:N')
    show((e+n+labels).properties(height=460))
    st.caption('Até 15 candidaturas por votos nominais válidos no recorte, com vínculos partidários registrados no pleito. Espessura representa votos; não indica influência.')
def results(UF,fmt,pct,bars,csv_table):
    st.subheader('Resultados eleitorais')
    folder=DATA/'results'
    manifests=[]
    for p in sorted(folder.glob('manifest_*.json')):
        m=json.loads(p.read_text())
        if m.get('status')=='OK' and (folder/f'votos_uf_{m["ano"]}.parquet').exists(): manifests.append(m)
    with st.expander('Qualidade e conciliação por ano',expanded=not manifests):
        report=folder/'summary.csv'
        if report.exists():
            quality=pd.read_csv(report)
        else:
            quality=pd.DataFrame([{'ano':y,'status':next((json.loads(p.read_text()).get('status','SEM_RELATORIO') for p in folder.glob(f'manifest_{y}.json')),'SEM_RELATORIO')} for y in range(1994,2027,2)])
        table(quality,hide_index=True,width='stretch')
        st.caption('Percentual = chaves município/eleição/cargo/turno conciliadas, não percentual de votos. Anos sem relatório não significam ausência de votação.')
        available=[y for y in range(1994,2027,2) if (folder/f'quality_uf_{y}.csv').exists()]
        if available:
            quality_year=st.selectbox('Ano do relatório estadual',available,index=len(available)-1,key='quality_year_results')
            state=pd.read_csv(folder/f'quality_uf_{quality_year}.csv')
            table(state,hide_index=True,width='stretch')
            st.download_button('Baixar conciliação estadual',state.to_csv(index=False).encode('utf-8-sig'),f'conciliacao_uf_{quality_year}.csv',key='quality_results_download')
    if not manifests:
        st.info('Resultados por candidato e partido aguardam reconciliação da votação com o detalhe da apuração. Nenhum resultado simulado é exibido.')
        st.markdown('[Acompanhar carga e validação no GitHub](https://github.com/hugosgama/brasil-eleitoral/actions)')
        return
    uf_to_region={v[0]:v[2] for v in UF.values()}|{'ZZ':'Exterior'}
    uf_to_code={v[0]:k for k,v in UF.items()}
    uf_names={v[0]:v[1] for v in UF.values()}|{'ZZ':'Exterior'}
    year=st.selectbox('Ano eleitoral',sorted(m['ano'] for m in manifests),key='result_year')
    v=read_parquet(folder/f'votos_uf_{year}.parquet')
    d=read_parquet(folder/f'apuracao_uf_{year}.parquet')
    cols=st.columns(3)
    with cols[0]: reg=st.selectbox('Região',['Todas']+sorted({uf_to_region.get(x,'Outros') for x in d.uf.unique()}),key='result_region')
    if reg!='Todas': d=d[d.uf.map(uf_to_region)==reg];v=v[v.uf.map(uf_to_region)==reg]
    with cols[1]: uf=st.selectbox('UF',['Todas']+sorted(d.uf.unique()),format_func=lambda x:uf_names.get(x,x),key='result_uf')
    if uf!='Todas':
        vp=folder/f'votos_{year}_{uf}.parquet';dp=folder/f'apuracao_{year}_{uf}.parquet'
        if vp.exists() and dp.exists(): v=read_parquet(vp);d=read_parquet(dp)
        else: v=v[v.uf==uf];d=d[d.uf==uf]
    with cols[2]:
        mun='Todos'
        if 'codigo_tse' in d.columns:
            names=d[['codigo_tse','municipio']].drop_duplicates().sort_values('municipio')
            opts={str(r.codigo_tse):str(r.municipio) for r in names.itertuples()}
            mun=st.selectbox('Município',['Todos']+list(opts),format_func=lambda x:opts.get(x,x),key='result_mun')
        else: st.caption('Selecione uma UF para filtrar municípios.')
    if mun!='Todos': d=d[d.codigo_tse==mun];v=v[v.codigo_tse==mun]
    if d.empty: st.info('Sem resultados para o recorte.');return
    cols=st.columns(3)
    with cols[0]: eleicao=st.selectbox('Código da eleição',sorted(d.eleicao.unique()),key='result_eleicao')
    d=d[d.eleicao==eleicao];v=v[v.eleicao==eleicao]
    with cols[1]: turno=st.selectbox('Turno',sorted(d.turno.unique()),key='result_turno')
    d=d[d.turno==turno];v=v[v.turno==turno]
    with cols[2]: cargo=st.selectbox('Cargo',sorted(d.cargo.unique()),key='result_cargo')
    d=d[d.cargo==cargo];v=v[v.cargo==cargo]
    valid=d.nominais_validos.sum()+d.legenda_validos.sum()
    nominal=d.nominais_validos.sum()
    a,b,c=st.columns(3);a.metric('Eleitores aptos',fmt(d.aptos.sum()));b.metric('Comparecimento',fmt(d.comparecimento.sum()));c.metric('Votos válidos',fmt(valid))
    a,b,c=st.columns(3);a.metric('Abstenção',pct(d.abstencoes.sum()/d.aptos.sum()*100) if d.aptos.sum() else '—');b.metric('Brancos',fmt(d.brancos.sum()));c.metric('Nulos',fmt(d.nulos.sum()))
    st.caption('Totais do recorte de eleição, turno e cargo. Votos válidos = nominais válidos + legenda válida. Para cargos com mais de um voto por eleitor, não equivalem ao número de pessoas.')
    a,b=st.columns(2)
    with a: party=st.selectbox('Partido político',['Todos']+sorted(v.partido.unique()),key='result_party')
    q=v if party=='Todos' else v[v.partido==party]
    candidates=q[['candidato_id','candidato']].drop_duplicates().sort_values('candidato')
    labels={str(r.candidato_id):str(r.candidato)+' · '+str(r.candidato_id) for r in candidates.itertuples()}
    with b: cid=st.selectbox('Nome do candidato',['Todos']+list(labels),format_func=lambda x:labels.get(x,x),key='result_candidate')
    if cid!='Todos': q=q[q.candidato_id.astype(str)==cid]
    total=q.votos.sum()
    a,b,c=st.columns(3);a.metric('Votos nominais válidos selecionados',fmt(total));b.metric('% dos nominais válidos',pct(total/nominal*100) if nominal else '—');c.metric('% de todos os votos válidos',pct(total/valid*100) if valid else '—')
    st.caption('Os denominadores mantêm todo o recorte geográfico e cargo, independentemente do filtro de partido ou candidato. Votos de legenda não são atribuídos a candidatos ou partidos nestes gráficos.')
    parties=q.groupby('partido',as_index=False).votos.sum().sort_values('votos',ascending=False)
    candidates=q.groupby(['candidato_id','candidato','partido'],as_index=False).votos.sum().sort_values('votos',ascending=False)
    for df in (parties,candidates): df['pct_validos']=100*df.votos/valid if valid else 0
    candidates['rotulo']=candidates.candidato+' · '+candidates.partido+' · '+candidates.candidato_id.astype(str)
    st.markdown('**Votos nominais válidos por partido**');bars(parties,'partido','votos','Votos',limit=25)
    st.markdown('**Votos nominais válidos por candidatura**');bars(candidates,'rotulo','votos','Votos',limit=20)
    csv_table(candidates,'resultados_candidatos')
    st.markdown('**Grafo de partidos e candidaturas**');graph(q)
    st.markdown('**Distribuição geográfica da votação selecionada**')
    if uf=='Todas':
        totals=d.groupby('uf',as_index=False).nominais_validos.sum()
        counts=q.groupby('uf',as_index=False).votos.sum()
        m=totals.merge(counts,on='uf',how='left').fillna({'votos':0})
        m['codigo']=m.uf.map(uf_to_code);m['nome']=m.uf.map(uf_names)
        shape=DATA/'maps'/'BR_UF_2022.geojson'
    elif 'codigo_tse' in q.columns and (DATA/'crosswalk.csv').exists():
        x=pd.read_csv(DATA/'crosswalk.csv',dtype=str)
        d=d.copy();q=q.copy()
        for frame in (d,q): frame['codigo_tse']=frame.codigo_tse.astype(str).str.lstrip('0').replace('','0')
        totals=d.groupby(['codigo_tse','municipio'],as_index=False).nominais_validos.sum()
        counts=q.groupby('codigo_tse',as_index=False).votos.sum()
        m=totals.merge(counts,on='codigo_tse',how='left').fillna({'votos':0}).merge(x[x.uf==uf],on='codigo_tse',how='left',validate='many_to_one')
        st.caption(f'Correspondência TSE/IBGE: {m.codigo_ibge.notna().sum()} de {len(m)} municípios. Malha histórica de 2022.')
        m=m.dropna(subset=['codigo_ibge']).rename(columns={'codigo_ibge':'codigo','municipio':'nome'})
        shape=DATA/'maps'/f'{uf}_Municipios_2022.geojson'
    else:
        st.info('Mapa municipal eleitoral requer correspondência oficial TSE–IBGE e malha disponível.');return
    measure=st.radio('Medida eleitoral do mapa',['Votos nominais válidos','% dos nominais válidos'],horizontal=True,key='result_map_measure')
    m['valor']=m.votos if measure=='Votos nominais válidos' else (100*m.votos/m.nominais_validos.where(m.nominais_validos>0))
    map_chart(m.dropna(subset=['codigo']),shape,title=measure)
