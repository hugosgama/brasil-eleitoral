"""Coverage and safe selection of compact national snapshots."""
import json
from pathlib import Path
import pandas as pd
GROUPS={
 'Norte':'AC AM AP PA RO RR TO'.split(),
 'Nordeste':'AL BA CE MA PB PE PI RN SE'.split(),
 'Centro-Oeste':'DF GO MS MT'.split(),
 'Sudeste':'ES MG RJ SP'.split(),
 'Sul':'PR RS SC'.split(),
}
YEARS=(2018,2020,2022,2024,2026)
COMPONENTS=('apuracao_zona','candidatos_zona','partidos_zona','apuracao_secao','votos_secao_brutos')
def expected_ufs(year,region='Todos'):
    if region!='Todos' and region not in GROUPS:return set()
    ufs={u for g,us in GROUPS.items() if region=='Todos' or g==region for u in us}
    return ufs-({'DF'} if year%4==0 else set())
def coverage(data,year=None,region='Todos',uf='Todos'):
    rows=[]
    for y in YEARS:
        if year is not None and year!=y:continue
        for g,us in GROUPS.items():
            if region!='Todos' and region!=g:continue
            for u in us:
                if uf!='Todos' and uf!=u:continue
                m=data/'explorer_detail'/str(y)/u/'manifest.json'
                info=json.loads(m.read_text()) if m.exists() else {}
                components={c:info.get('componentes',{}).get(c,{}).get('status','PENDENTE') for c in COMPONENTS}
                if y%4==0 and u=='DF':
                    status='NAO_APLICAVEL';components={c:status for c in COMPONENTS}
                else:status=info.get('status','PENDENTE')
                rows.append(dict(ano=y,regiao=g,uf=u,status=status,**components))
    return pd.DataFrame(rows)
def national_parts(data,year,region):
    """Do not treat a subset of UFs as a national or regional total."""
    from dashboard_analytics import read_parquet
    empty=pd.DataFrame()
    root=data/'national_detail'/str(year);mf=root/'manifest.json'
    wanted=expected_ufs(year,region)
    if not wanted or not mf.exists():return empty,empty,empty
    info=json.loads(mf.read_text()).get('componentes',{})
    def load_complete(k):
        f=root/f'{k}_uf.parquet'
        if not wanted.issubset(set(info.get(k,{}).get('ufs',[]))) or not f.exists():return empty
        d=read_parquet(f)
        if d.empty or 'uf' not in d or not wanted.issubset(set(d.uf)):return empty
        return d[d.uf.isin(wanted)]
    d=load_complete('apuracao')
    if d.empty:return empty,empty,empty
    return d,load_complete('votos'),load_complete('partidos')
def render_coverage(data,csv_table,year=None,region='Todos',uf='Todos',key='national'):
    import streamlit as st
    from charts import table
    q=coverage(data,year,region,uf)
    if q.empty:return
    st.markdown('**Cobertura do detalhamento eleitoral por UF**')
    applicable=q[q.status.ne('NAO_APLICAVEL')]
    good=applicable.status.eq('OK_COMPONENTES').sum()
    a,b,c=st.columns(3)
    a.metric('Recortes aplicáveis',len(applicable));b.metric('Componentes aprovados por UF/ano',int(good));c.metric('Recortes pendentes',len(applicable)-int(good))
    st.caption('O DF não tem eleição municipal. Exterior não integra os agregados domésticos. A aprovação de uma UF não representa aprovação nacional.')
    coverage_heatmap(q)
    with st.expander('Tabela de cobertura por componente'):
        table(q,hide_index=True,width='stretch')
    csv_table(q,key+'_coverage')
LABELS={'apuracao_zona':'Apuração/zona','candidatos_zona':'Candidatos/zona','partidos_zona':'Partidos/zona','apuracao_secao':'Apuração/seção','votos_secao_brutos':'Votos/seção'}
def _cell(status):
    s=str(status)
    if s=='NAO_APLICAVEL':return 'Não aplicável'
    if s.startswith('OK'):return 'Aprovado'
    return 'Pendente'
def coverage_heatmap(q):
    """Matriz UF × ano (ou UF × componente, com um único ano) com status semântico."""
    import altair as alt
    from charts import show,table
    order=[u for g in GROUPS for u in sorted(GROUPS[g])]
    if q.ano.nunique()>1:
        d=q.assign(coluna=q.ano.astype(str),situacao=q.status.map(_cell))
        d['pendentes']=d.apply(lambda r:', '.join(LABELS[c] for c in COMPONENTS if not str(r[c]).startswith('OK') and r[c]!='NAO_APLICAVEL') or '—',axis=1)
        cols=sorted(d.coluna.unique());title=None
    else:
        d=q.melt(id_vars=['ano','regiao','uf'],value_vars=list(COMPONENTS),var_name='comp',value_name='st')
        d=d.assign(coluna=d.comp.map(LABELS),situacao=d.st.map(_cell),pendentes=d.st)
        cols=[LABELS[c] for c in COMPONENTS];title=None
    ufs=[u for u in order if u in set(d.uf)]
    base=alt.Chart(d).encode(
        x=alt.X('coluna:N',sort=cols,title=title,axis=alt.Axis(orient='top',labelAngle=0,domain=False,ticks=False)),
        y=alt.Y('uf:N',sort=ufs,title=None,axis=alt.Axis(domain=False,ticks=False)),
        tooltip=[alt.Tooltip('uf:N',title='UF'),alt.Tooltip('regiao:N',title='Região'),alt.Tooltip('coluna:N',title='Recorte'),alt.Tooltip('situacao:N',title='Situação'),alt.Tooltip('pendentes:N',title='Pendências')])
    rect=base.mark_rect(cornerRadius=3,stroke='white',strokeWidth=2).encode(color=alt.Color('situacao:N',title=None,scale=alt.Scale(domain=['Aprovado','Pendente','Não aplicável'],range=['#087F8C','#E3A546','#E2E8F0']),legend=alt.Legend(orient='top',direction='horizontal')))
    show(rect.properties(height=alt.Step(26)))

