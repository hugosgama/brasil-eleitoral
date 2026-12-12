from pathlib import Path
import pandas as pd
import streamlit as st
ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='Brasil Eleitoral',page_icon='📊',layout='wide')
st.title('Brasil Eleitoral | Observatório de dados')
st.caption('Dados públicos e metodologia transparente')
@st.cache_data
def load(name):
    path=ROOT/'public_data'/f'{name}.csv'
    if name=='nacional' and not path.exists(): path=ROOT/'data/seed/eleitorado_nacional.csv'
    return pd.read_csv(path,dtype={'territorio':str}) if path.exists() else pd.DataFrame()
def export(d,key):
    st.dataframe(d,hide_index=True)
    st.download_button('Exportar CSV',d.to_csv(index=False).encode('utf-8-sig'),key+'.csv',key=key)
def fmt(n): return f'{int(n):,}'.replace(',','.')
a,b,c,d=st.tabs(['Brasil','Perfil por UF','Censo 2022','Fontes e qualidade'])
with a:
    series=load('nacional')
    tipo=st.radio('Tipo de eleição',['Todas','Geral','Municipal'],horizontal=True)
    if tipo!='Todas': series=series[series.tipo==tipo]
    if not series.empty:
        anos=sorted(series.ano.unique().tolist())
        ano=st.selectbox('Ano',anos,index=len(anos)-1)
        r=series[series.ano==ano].iloc[0]
        st.metric('Eleitorado apto',fmt(r.eleitores))
        st.bar_chart(series.set_index('ano').eleitores)
        st.caption('Eleições gerais e municipais têm universos diferentes. Não somar anos.')
        export(series,'nacional')
with b:
    p=load('perfil')
    if p.empty: st.info('Aguardando agregados estaduais validados. Não há dados simulados.')
    else:
        y=st.selectbox('Ano do perfil',sorted(p.ano.unique()),key='perfil')
        u=st.selectbox('UF',['Brasil (UFs carregadas)']+sorted(p[p.ano==y].uf.unique()))
        dim=st.selectbox('Dimensão',['genero','idade','escolaridade','raca'])
        q=p[(p.ano==y)&(p.dimensao==dim)]
        if u!='Brasil (UFs carregadas)': q=q[q.uf==u]
        q=q.groupby('categoria',as_index=False).eleitores.sum().sort_values('eleitores',ascending=False)
        st.metric('Eleitores no recorte',fmt(q.eleitores.sum()))
        st.bar_chart(q.set_index('categoria').eleitores)
        export(q,'perfil')
        st.caption('Dimensões marginais; não permitem inferir características ou voto de indivíduos.')
with c:
    p=load('populacao')
    if p.empty: st.info('Aguardando publicação de dados SIDRA validados.')
    else:
        u=st.text_input('Prefixo de código IBGE (33 = RJ)','33')
        q=p[p.territorio.str.startswith(u)]
        st.metric('População residente no recorte',fmt(q.valor.sum()))
        export(q,'populacao')
        st.caption('População residente não é eleitorado. Referência: Censo 2022.')
with d:
    st.markdown('[TSE – Dados Abertos](https://dadosabertos.tse.jus.br/) · [FGV CPDOC](https://cpdoc.fgv.br/banco-de-dados-eleitorais) · [Base dos Dados](https://basedosdados.org/dataset/eef764df-bde8-4905-b115-6fc23b6ba9d6) · [SIDRA/IBGE](https://sidra.ibge.gov.br/tabela/4714)')
    p=load('cobertura')
    if p.empty: st.info('Base inicial: totais nacionais TSE; demais fontes em integração.')
    else: export(p,'cobertura')
    st.write('Dados históricos, não apuração em tempo real. FGV e Base dos Dados não são somadas ao TSE. Votos, candidaturas, abstenção e mapas aguardam validação antes de publicação pública.')
