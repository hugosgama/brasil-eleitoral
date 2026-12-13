"""Charts with explicit denominators and no synthetic cross-dimension joins."""
import re
import pandas as pd
import altair as alt
import streamlit as st
from charts import show,fmt_int,fmt_pct,MUTED,AXIS_NUM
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
    if st.session_state.get(key) not in ('Valores','Participação (%)','Composição'):st.session_state[key]='Valores'
    mode=st.segmented_control('Visualização',['Valores','Participação (%)','Composição'],key=key,label_visibility='collapsed') or 'Valores'
    try: q=composition(frame,label,value,limit)
    except ValueError:
        st.warning('Distribuição indisponível: há medidas ausentes ou inválidas. Consulte a tabela.')
        return
    if q[value].sum()<=0:
        st.info('Não há valores positivos nesta distribuição.');return
    q['categoria']=q[label].astype(str)
    q['_outro']=q.index==len(q)-1 if len(frame[label].unique())>limit else False
    order=q.categoria.tolist();q['ordem']=range(len(q))
    tip=[alt.Tooltip('categoria:N',title='Categoria'),alt.Tooltip(value+':Q',title=title,format=',.0f'),alt.Tooltip('participacao:Q',title='Participação (%)',format='.2f')]
    if mode=='Composição':
        colors=[PALETTE[i%len(PALETTE)] for i in range(len(q))]
        if q._outro.any():colors[-1]=MUTED
        base=alt.Chart(q).encode(theta=alt.Theta(value+':Q',stack=True),order=alt.Order('ordem:Q'),tooltip=tip)
        arc=base.mark_arc(innerRadius=70,outerRadius=120,stroke='white',strokeWidth=1.5).encode(color=alt.Color('categoria:N',title=None,sort=order,scale=alt.Scale(domain=order,range=colors),legend=alt.Legend(orient='right',labelLimit=220)))
        show(arc.properties(height=280))
    else:
        pct=mode!='Valores'
        hidden=None
        if q._outro.any() and len(q)>1 and q[value].iloc[-1]>1.5*q[value].iloc[:-1].max():
            hidden=q.iloc[-1];q=q.iloc[:-1].copy();order=order[:-1]
        measure='participacao' if pct else value
        q['rotulo']=q.participacao.map(fmt_pct) if pct else q.apply(lambda r:fmt_int(r[value])+'  ·  '+fmt_pct(r.participacao),axis=1)
        base=alt.Chart(q).encode(y=alt.Y('categoria:N',sort=order,title=None,axis=alt.Axis(labelLimit=240,domain=False,ticks=False)),x=alt.X(measure+':Q',title=title if not pct else 'Participação no recorte (%)',axis=alt.Axis(labelExpr=AXIS_NUM,grid=True,tickCount=5) if not pct else alt.Axis(format='.0f',grid=True,tickCount=5),scale=alt.Scale(zero=True)),tooltip=tip)
        bars=base.mark_bar(cornerRadiusEnd=3,height={'band':.72}).encode(color=alt.condition(alt.datum._outro,alt.value(MUTED),alt.value(PALETTE[0])))
        text=base.mark_text(align='left',dx=5).encode(text='rotulo:N')
        show((bars+text).properties(height=max(150,min(520,29*len(q)+40))))
        if hidden is not None:st.caption(f'Fora do gráfico: {hidden[label]} somam {fmt_int(hidden[value])} ({fmt_pct(hidden.participacao)}). Percentuais sobre o total do recorte.')
    if q._outro.any():st.caption('Percentuais sobre toda a distribuição selecionada. Categorias além do limite visual aparecem agrupadas em cinza; a tabela preserva os dados completos.')
def age_order(value):
    s=str(value).upper()
    nums=re.findall(r'\d+',s)
    return (0,int(nums[0]),s) if nums else (1,999,s)
def age_chart(q):
    if q.empty:return
    d=q.copy();d['rotulo']=d.categoria.astype(str)
    order=sorted(d.rotulo.unique(),key=age_order)
    d['texto']=d.percentual.map(fmt_pct) if 'percentual' in d else ''
    base=alt.Chart(d).encode(y=alt.Y('rotulo:N',sort=order,title=None,axis=alt.Axis(domain=False,ticks=False)),x=alt.X('eleitores:Q',title='Eleitores',axis=alt.Axis(labelExpr=AXIS_NUM,grid=True)),tooltip=[alt.Tooltip('rotulo:N',title='Faixa'),alt.Tooltip('eleitores:Q',title='Eleitores',format=',.0f'),alt.Tooltip('percentual:Q',title='Participação (%)',format='.2f')])
    show((base.mark_bar(color=PALETTE[0],cornerRadiusEnd=3,height={'band':.75})+base.mark_text(align='left',dx=5).encode(text='texto:N')).properties(height=max(240,24*len(order)+30)))
import unicodedata
EDUCATION=['analfabeto','le e escreve','ensino fundamental incompleto','ensino fundamental completo','ensino medio incompleto','ensino medio completo','superior incompleto','superior completo']
MISSING=('nao informado','nao divulgavel','invalido')
def norm_cat(x):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(x).casefold()) if not unicodedata.combining(c)).strip()
def category_rank(value):
    """(0, n) para escolaridade, (1, idade) para faixas etárias, (2, …) para categorias nominais, (3, …) ausentes."""
    n=norm_cat(value)
    if n in MISSING:return (3,0,n)
    if n in EDUCATION:return (0,EDUCATION.index(n),n)
    if re.search(r'\d',n) and 'ano' in n:return (1,age_order(value)[1],n)
    return (2,0,n)
def sequential(cats):
    """Rampa teal clara→escura para categorias ordinais; ausentes em cinza."""
    ramp=['#CFE8E8','#A6D4D4','#7DBFC1','#53A8AE','#2E9099','#167884','#0C5F6B','#084652','#05303A','#031F26']
    known=[c for c in cats if norm_cat(c) not in MISSING]
    out=[];k=len(known)
    for c in cats:
        if norm_cat(c) in MISSING:out.append('#CBD5E1');continue
        i=known.index(c);out.append(ramp[round(i*(len(ramp)-1)/max(1,k-1))])
    return out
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
    cats=sorted(d.categoria.astype(str).unique(),key=category_rank)
    ordinal=all(category_rank(c)[0]<2 for c in cats if norm_cat(c) not in ('nao informado','nao divulgavel','invalido'))
    # Escolaridade e idade são ordinais: rampa sequencial do menor ao maior nível; "não informado" em cinza.
    rng=sequential(cats) if ordinal and len(cats)>2 else (PALETTE+['#94A3B8','#CBD5E1','#64748B','#0E4F57','#E9C98B'])[:len(cats)]
    d['ordem']=d.categoria.astype(str).map({c:i for i,c in enumerate(cats)})
    c=alt.Chart(d).mark_bar(height={'band':.78}).encode(y=alt.Y('territorio:N',sort=order,title=None,axis=alt.Axis(labelLimit=180,domain=False,ticks=False)),x=alt.X('pct:Q',stack='zero',title='Participação dentro de cada território (%)',scale=alt.Scale(domain=[0,100]),axis=alt.Axis(grid=True)),order=alt.Order('ordem:Q'),color=alt.Color('categoria:N',title=None,sort=cats,scale=alt.Scale(domain=cats,range=rng),legend=alt.Legend(orient='bottom',columns=3,labelLimit=200)),tooltip=[alt.Tooltip('territorio:N',title='Território'),alt.Tooltip('categoria:N',title='Categoria'),alt.Tooltip('eleitores:Q',title='Eleitores',format=',.0f'),alt.Tooltip('pct:Q',title='Participação (%)',format='.2f')])
    show(c.properties(height=max(180,28*len(keys)+40)))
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
    show(c.properties(height=230))
    st.caption('Apenas anos com perfil publicado; compare o mesmo universo e considere mudanças territoriais. O eixo vertical começa no intervalo observado.')
