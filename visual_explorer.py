"""Charts with explicit denominators and no synthetic cross-dimension joins."""
import re
import pandas as pd
import altair as alt
import streamlit as st
PALETTE=['#087F8C','#E3A546','#5475A8','#8868A9','#47A38B','#B96B63','#718096','#C4CAD3']
def composition(frame,label,value,limit=12,other='Demais categorias'):
    """Top categories plus residual, conserving the full additive denominator."""
    if limit<1:raise ValueError('Limite deve ser positivo')
    if frame.empty:return frame[[label,value]].assign(participacao=pd.Series(dtype=float))
    q=frame[[label,value]].copy()
    q[label]=q[label].fillna('Não informado').astype(str)
    if q[value].isna().any() or (q[value]<0).any():raise ValueError('Composição exige medidas completas e não negativas')
    q=q.groupby(label,as_index=False,dropna=False)[value].sum().sort_values(value,ascending=False)
    if len(q)>limit:
        remainder=q.iloc[limit:][value].sum()
        while other in set(q[label]): other+=' (agrupamento)'
        q=pd.concat([q.iloc[:limit],pd.DataFrame([{label:other,value:remainder}])],ignore_index=True)
    total=q[value].sum()
    q['participacao']=100*q[value]/total if total else 0.0
    return q
def distribution(frame,label,value,title,key,limit=12):
    if frame.empty:return
    mode=st.radio('Visualização', ['Valores','Participação (%)','Composição'],horizontal=True,key=key)
    try: q=composition(frame,label,value,limit)
    except ValueError:
        st.warning('Distribuição indisponível: há medidas ausentes ou inválidas. Consulte a tabela.')
        return
    if q[value].sum()<=0:
        st.info('Não há valores positivos nesta distribuição.');return
    q['categoria']=q[label].astype(str)
    tip=[alt.Tooltip('categoria:N',title='Categoria'),alt.Tooltip(value+':Q',title=title,format=',.0f'),alt.Tooltip('participacao:Q',title='Participação (%)',format='.2f')]
    if mode=='Composição':
        chart=alt.Chart(q).mark_arc(innerRadius=62,outerRadius=108,stroke='white',strokeWidth=1).encode(theta=alt.Theta(value+':Q'),color=alt.Color('categoria:N',title=None,scale=alt.Scale(range=PALETTE),legend=alt.Legend(orient='bottom',columns=2,labelLimit=180)),tooltip=tip)
        st.altair_chart(chart.properties(height=285),use_container_width=True)
    else:
        measure=value if mode=='Valores' else 'participacao'
        c=alt.Chart(q).encode(y=alt.Y('categoria:N',sort='-x',title=None,axis=alt.Axis(labelLimit=220)),x=alt.X(measure+':Q',title=title if mode=='Valores' else 'Participação no recorte (%)',axis=alt.Axis(format='~s' if mode=='Valores' else '.0f'),scale=alt.Scale(zero=True) if mode=='Valores' else alt.Scale(domain=[0,100])),tooltip=tip)
        st.altair_chart(c.mark_bar(color=PALETTE[0],cornerRadiusEnd=4).properties(height=max(180,min(470,31*len(q)+35))),use_container_width=True)
    st.caption('Percentuais sobre toda a distribuição selecionada. As categorias fora do limite visual são agrupadas em Demais categorias; a tabela preserva os dados completos.')
def age_order(value):
    s=str(value).upper()
    nums=re.findall(r'\d+',s)
    return (0,int(nums[0]),s) if nums else (1,999,s)
def age_chart(q):
    if q.empty:return
    d=q.copy();d['rotulo']=d.categoria.astype(str)
    order=sorted(d.rotulo.unique(),key=age_order)
    c=alt.Chart(d).mark_bar(color=PALETTE[0],cornerRadiusEnd=4).encode(y=alt.Y('rotulo:N',sort=order,title='Faixa etária'),x=alt.X('eleitores:Q',title='Eleitores',axis=alt.Axis(format='~s')),tooltip=[alt.Tooltip('rotulo:N',title='Faixa'),alt.Tooltip('eleitores:Q',format=',.0f'),alt.Tooltip('percentual:Q',format='.2f')])
    st.altair_chart(c.properties(height=max(240,26*len(order)+30)),use_container_width=True)
def compare_marginal(h,group,labels,limit=15):
    if h.empty or group not in h:return
    d=h.groupby([group,'categoria'],as_index=False).eleitores.sum()
    totals=d.groupby(group).eleitores.sum().sort_values(ascending=False)
    keys=totals.head(limit).index
    d=d[d[group].isin(keys)].copy()
    if d.empty:return
    d['territorio']=d[group].map(labels).fillna(d[group]).astype(str)
    d['pct']=100*d.eleitores/d.groupby(group).eleitores.transform('sum').where(lambda x:x>0)
    order=[str(labels.get(k,k)) for k in keys]
    c=alt.Chart(d).mark_bar().encode(y=alt.Y('territorio:N',sort=order,title=None,axis=alt.Axis(labelLimit=180)),x=alt.X('pct:Q',stack='zero',title='Participação dentro de cada território (%)',scale=alt.Scale(domain=[0,100])),color=alt.Color('categoria:N',title='Categoria',scale=alt.Scale(scheme='tableau20'),legend=alt.Legend(orient='bottom',columns=2,labelLimit=160)),tooltip=['territorio:N','categoria:N',alt.Tooltip('eleitores:Q',format=',.0f'),alt.Tooltip('pct:Q',format='.2f')])
    st.altair_chart(c.properties(height=max(180,28*len(keys)+40)),use_container_width=True)
    st.caption(f'Até {limit} territórios por eleitorado; denominador de cada barra é seu próprio total. Uma distribuição marginal, não uma distribuição de votos.')
def historical_comparison(municipal,scope_fn,fmt):
    if municipal.empty:return
    d=scope_fn(municipal)
    if d.empty:return
    q=d.groupby('ano',as_index=False).eleitores.sum().sort_values('ano')
    if len(q)<2:return
    q['variacao']=100*q.eleitores.pct_change(fill_method=None)
    q.loc[~q.variacao.between(-float('inf'),float('inf'),inclusive='neither'),'variacao']=None
    st.markdown('**Evolução do eleitorado no recorte**')
    c=alt.Chart(q).mark_line(point=alt.OverlayMarkDef(size=90),color=PALETTE[0]).encode(x=alt.X('ano:O',title='Pleito'),y=alt.Y('eleitores:Q',title='Eleitores',scale=alt.Scale(zero=False),axis=alt.Axis(format='~s')),tooltip=['ano:O',alt.Tooltip('eleitores:Q',format=',.0f'),alt.Tooltip('variacao:Q',format='.2f',title='Variação desde observação anterior (%)')])
    st.altair_chart(c.properties(height=230),use_container_width=True)
    st.caption('Apenas anos com perfil publicado; compare o mesmo universo e considere mudanças territoriais. O eixo vertical começa no intervalo observado.')
