"""Coverage and safe selection of compact national snapshots."""
import json
from pathlib import Path
import pandas as pd
import streamlit as st
from dashboard_analytics import read_parquet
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
    empty=pd.DataFrame()
    root=data/'national_detail'/str(year);mf=root/'manifest.json'
    wanted=expected_ufs(year,region)
    if not wanted or not mf.exists():return empty,empty,empty
    info=json.loads(mf.read_text()).get('componentes',{})
    if not all(wanted.issubset(set(info.get(k,{}).get('ufs',[]))) and (root/f'{k}_uf.parquet').exists() for k in ('apuracao','votos')):
        return empty,empty,empty
    d=read_parquet(root/'apuracao_uf.parquet');v=read_parquet(root/'votos_uf.parquet')
    d=d[d.uf.isin(wanted)];v=v[v.uf.isin(wanted)]
    p=empty
    if wanted.issubset(set(info.get('partidos',{}).get('ufs',[]))) and (root/'partidos_uf.parquet').exists():
        p=read_parquet(root/'partidos_uf.parquet');p=p[p.uf.isin(wanted)]
    return d,v,p
def render_coverage(data,csv_table,year=None,region='Todos',uf='Todos',key='national'):
    q=coverage(data,year,region,uf)
    if q.empty:return
    st.markdown('**Cobertura do detalhamento eleitoral por UF**')
    applicable=q[q.status.ne('NAO_APLICAVEL')]
    good=applicable.status.eq('OK_COMPONENTES').sum()
    a,b,c=st.columns(3)
    a.metric('Recortes aplicáveis',len(applicable));b.metric('Componentes aprovados por UF/ano',int(good));c.metric('Recortes pendentes',len(applicable)-int(good))
    st.caption('O DF não tem eleição municipal. Exterior não integra os agregados domésticos. A aprovação de uma UF não representa aprovação nacional.')
    st.dataframe(q,hide_index=True,use_container_width=True)
    csv_table(q,key+'_coverage')
