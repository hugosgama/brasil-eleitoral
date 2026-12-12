from pathlib import Path
import sqlite3
import pandas as pd
import streamlit as st

st.set_page_config(page_title='Brasil Eleitoral',layout='wide')
st.title('Brasil Eleitoral | Observatório de dados')
st.caption('2018–2026 · TSE · FGV · Base dos Dados · IBGE')
DB=Path(__file__).resolve().parent/'data/gold/eleitoral.sqlite'
if not DB.exists():
    st.error('Execute python pipeline.py seed.')
    st.stop()
@st.cache_data
def query(sql,params=(),version=DB.stat().st_mtime_ns):
    with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True) as c: return pd.read_sql_query(sql,c,params=params)
def export(d,key):
    st.dataframe(d,hide_index=True)
    st.download_button('Exportar CSV',d.to_csv(index=False).encode('utf-8-sig'),key+'.csv',key=key)
def geography(table,where,params,key):
    ufs=query(f'SELECT DISTINCT uf FROM {table} WHERE {where} ORDER BY uf',tuple(params)).uf.tolist()
    uf=st.selectbox('UF',['Todas disponíveis']+ufs,key=key+'uf')
    if uf!='Todas disponíveis':
        where+=' AND uf=?';params.append(uf)
        d=query(f'SELECT DISTINCT municipio_id,municipio FROM {table} WHERE {where} ORDER BY municipio',tuple(params))
        options={f'{r.municipio} ({r.municipio_id})':r.municipio_id for r in d.itertuples()}
        m=st.selectbox('Município',['Todos']+list(options),key=key+'mun')
        if m!='Todos': where+=' AND municipio_id=?';params.append(options[m])
    return where,params
def fmt(v): return f'{int(v):,}'.replace(',','.')
tabs=st.tabs(['Brasil','Eleitorado','Votação','Censo e referências','Mapa RJ','Qualidade'])
with tabs[0]:
    d=query('SELECT * FROM gold_nacional ORDER BY ano')
    tipo=st.radio('Eleição',['Todas','Geral','Municipal'],horizontal=True)
    if tipo!='Todas': d=d[d.tipo==tipo]
    if not d.empty:
        year=st.selectbox('Ano',d.ano.tolist(),index=len(d)-1)
        r=d[d.ano==year].iloc[0]
        st.metric('Eleitorado apto',fmt(r.eleitores))
        st.bar_chart(d.set_index('ano').eleitores)
        export(d,'nacional')
        st.caption('Universos gerais e municipais diferem. Não somar anos.')
with tabs[1]:
    years=query('SELECT DISTINCT ano FROM gold_perfil ORDER BY ano').ano.tolist()
    if not years: st.info('Aguardando microdados TSE.')
    else:
        y=st.selectbox('Ano',years,key='perfil')
        w,p=geography('gold_perfil','ano=?',[y],'p')
        dim=st.selectbox('Dimensão',['genero','idade','escolaridade','raca'])
        d=query(f'SELECT {dim} categoria,SUM(eleitores) eleitores FROM gold_perfil WHERE {w} GROUP BY {dim} ORDER BY eleitores DESC',tuple(p))
        st.metric('Eleitores nos dados carregados',fmt(d.eleitores.sum()))
        st.bar_chart(d.set_index('categoria'));export(d,'perfil')
        st.caption('Não informado não equivale a zero. Não permite inferir voto individual.')
with tabs[2]:
    years=query('SELECT DISTINCT ano FROM gold_votos ORDER BY ano').ano.tolist()
    if not years: st.info('Aguardando votação nominal.')
    else:
        y=st.selectbox('Ano',years,key='voto')
        e=st.selectbox('Eleição',query('SELECT DISTINCT eleicao FROM gold_votos WHERE ano=?',(y,)).eleicao.tolist())
        t=st.selectbox('Turno',query('SELECT DISTINCT turno FROM gold_votos WHERE ano=? AND eleicao=?',(y,e)).turno.tolist())
        cargo=st.selectbox('Cargo',query('SELECT DISTINCT cargo FROM gold_votos WHERE ano=? AND eleicao=? AND turno=?',(y,e,t)).cargo.tolist())
        w,p=geography('gold_votos','ano=? AND eleicao=? AND turno=? AND cargo=?',[y,e,t,cargo],'v')
        d=query(f'SELECT candidato_id,candidato,partido,SUM(votos) votos FROM gold_votos WHERE {w} GROUP BY candidato_id,candidato,partido ORDER BY votos DESC',tuple(p))
        st.metric('Votos nominais importados',fmt(d.votos.sum()))
        if d.votos.sum(): d['pct_nominal']=100*d.votos/d.votos.sum()
        st.bar_chart(d.head(15).assign(rotulo=lambda x:x.candidato+' ('+x.candidato_id+')').set_index('rotulo').votos);export(d,'votos')
        st.caption('Não é declaração de eleitos. Percentual exclui legenda, brancos e nulos.')
with tabs[3]:
    d=query('SELECT * FROM gold_referencia ORDER BY fonte,ano,territorio')
    if d.empty: st.info('Aguardando importações IBGE/FGV/BD.')
    else:
        source=st.selectbox('Fonte',d.fonte.unique().tolist());export(d[d.fonte==source],'referencias')
    st.caption('População residente não é eleitorado. IDs TSE e IBGE exigem correspondência.')
with tabs[4]:
    p=DB.parent/'locais_rj.parquet'
    if p.exists():
        d=pd.read_parquet(p);st.map(d.dropna(subset=['latitude','longitude']));export(d,'locais_rj')
        st.caption('Local de votação não é endereço residencial.')
    else: st.info('Aguardando coordenadas oficiais e limites do IPP.')
with tabs[5]:
    export(query('SELECT * FROM gold_cobertura ORDER BY ano,dataset'),'cobertura')
    st.warning('Confira cobertura antes de comparar totais. O seed contém somente totais nacionais.')
