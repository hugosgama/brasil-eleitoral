"""Official result panels: independent data components, precise section identity."""
import json
import pandas as pd
import streamlit as st
from charts import show,share_bar,table
from filter_contract import code,complete_sum,select_vote
from dashboard_analytics import read_parquet
ALL='Todos'
def part(root,file,component=None):
    p=root/file
    if not p.exists():return pd.DataFrame()
    if component:
        m=root/'manifest.json'
        if not m.exists() or not json.loads(m.read_text()).get('componentes',{}).get(component,{}).get('status','').startswith('OK'):return pd.DataFrame()
    return read_parquet(p)
def section_keys(d):
    return d.codigo_tse.map(code)+' / '+d.zona.map(code)+' / '+d.secao.map(code)
def section_scope(d,key):
    if d.empty or key==ALL:return d
    if 'secao' not in d:return d.iloc[:0]
    return d[section_keys(d).eq(key)]
def section_options(d):
    if d.empty:return {}
    q=d.copy();q['key']=section_keys(q)
    return {r.key:f'Seção {code(r.secao)} · Zona {code(r.zona)} · {r.municipio}' for r in q.drop_duplicates('key').sort_values(['zona','secao']).itertuples()}
def summary_metrics(d,fmt,pct,raw=False):
    keys=('aptos','comparecimento','abstencoes','nominais_validos','legenda_validos','brancos','nulos','total','nominais_brutos','legenda_bruta','nulos_brutos')
    n={k:complete_sum(d,k) for k in keys}
    def show(x):return fmt(x) if x is not None else '—'
    def rate(x,y):return pct(100*x/y) if x is not None and y is not None and y>0 else '—'
    st.markdown('**Participação eleitoral**')
    cols=st.columns(3)
    cols[0].metric('Eleitores aptos',show(n['aptos']))
    cols[1].metric('Comparecimento',show(n['comparecimento']),delta=rate(n['comparecimento'],n['aptos']),delta_color='off')
    cols[2].metric('Abstenções (não compareceram)',show(n['abstencoes']),delta=rate(n['abstencoes'],n['aptos']),delta_color='off')
    st.markdown('**Totalização dos votos**')
    valid=n['nominais_validos']+n['legenda_validos'] if n['nominais_validos'] is not None and n['legenda_validos'] is not None else None
    cols=st.columns(3)
    cols[0].metric('Votos válidos',show(valid));cols[1].metric('Votos nominais válidos',show(n['nominais_validos']));cols[2].metric('Votos de legenda válidos',show(n['legenda_validos']))
    cols=st.columns(3)
    cols[0].metric('Votos brancos',show(n['brancos']),delta=rate(n['brancos'],n['total']),delta_color='off');cols[1].metric('Votos nulos (total oficial)',show(n['nulos']),delta=rate(n['nulos'],n['total']),delta_color='off');cols[2].metric('Total de votos (fonte)',show(n['total']))
    if raw:
        cols=st.columns(3)
        for col,k,label in zip(cols,('nominais_brutos','legenda_bruta','nulos_brutos'),('Nominais brutos','Legenda bruta','Nulos brutos')):col.metric(label,show(n[k]))
        st.caption('Medidas brutas por seção não comprovam a destinação jurídica final do voto.')
    parts=[('Nominais válidos',n['nominais_validos']),('Legenda válida',n['legenda_validos']),('Brancos',n['brancos']),('Nulos',n['nulos'])]
    if all(v is not None for _,v in parts) and n['total'] is not None and sum(v for _,v in parts)==n['total'] and n['total']>0:
        st.markdown('**Composição do total de votos**')
        share_bar(parts)
    st.caption('Comparecimento e abstenção: percentual sobre aptos. Brancos e nulos não são abstenções; votos não equivalem necessariamente a pessoas. — = medida não publicada.')
    return n
def party_table(p,d,csv_table,party=ALL):
    if p.empty:
        if 'cargo_id' in d and not d.empty and not d.cargo_id.map(code).isin(['6','7','8','13']).any():
            st.caption('Cargo majoritário: consulte os votos nominais por partido abaixo; legenda proporcional não se aplica.')
            return
        st.info('Legenda por partido ainda não conciliada neste recorte. Consulte o total oficial de legenda acima.')
        return
    q=p.groupby(['numero_partido','partido'],as_index=False,dropna=False).agg(nominais_validos=('nominais_validos',lambda x:x.sum(min_count=len(x))),legenda_validos=('legenda_validos',lambda x:x.sum(min_count=len(x))))
    if any(complete_sum(q,k) is None or complete_sum(q,k)!=complete_sum(d,k) for k in ('nominais_validos','legenda_validos')):
        st.warning('Votação partidária não fecha com a totalização deste recorte.');return
    q['votos_validos_partido']=q.nominais_validos+q.legenda_validos
    total=complete_sum(q,'votos_validos_partido')
    q['percentual_validos']=100*q.votos_validos_partido/total if total else None
    if party!=ALL:q=q[q.partido.eq(party)]
    q=q.sort_values('votos_validos_partido',ascending=False)
    st.markdown('**Votos por partido: nominais + legenda**');table(q,hide_index=True,width='stretch');csv_table(q,'ix_partidos_legenda')
def raw_section_panel(root,sec,turn,choose,fmt,pct,bars,csv_table):
    a=select_vote(section_scope(part(root,'apuracao_secao.parquet','apuracao_secao'),sec),turn)
    m,z,s=map(int,sec.split(' / '))
    f=root/'votos_secao_brutos.parquet'
    if not f.exists():f=root/'votos_secao_brutos'/f'zona_{z}.parquet'
    v=pd.DataFrame()
    mf=root/'manifest.json'
    if f.exists() and mf.exists() and json.loads(mf.read_text()).get('componentes',{}).get('votos_secao_brutos',{}).get('status')=='OK_BRUTOS_ZONA':
        v=pd.read_parquet(f,filters=[('codigo_tse','==',m),('zona','==',z),('secao','==',s),('turno','==',int(turn))])
    src=a if not a.empty else v
    if src.empty:
        st.info('Seção selecionada, mas apuração/votação do turno ainda não publicada. O total da zona não será usado como se fosse da seção.');return
    e=choose('Código da eleição',sorted(src.eleicao.unique()),'ix_election',reset=('ix_cargo','ix_party','ix_candidate'))
    choices=src[src.eleicao==e];labels=dict(zip(choices.cargo_id,choices.cargo))
    c=choose('Cargo',sorted(labels,key=lambda k:labels[k]),'ix_cargo',labels,reset=('ix_party','ix_candidate'))
    a=select_vote(a,turn,e,c);v=select_vote(v,turn,e,c)
    if not a.empty:summary_metrics(a,fmt,pct,raw=True);csv_table(a,'ix_secao_apuracao')
    else:st.info('Comparecimento, abstenção e totalização da seção ainda não publicados.')
    if v.empty:st.info('Votos por votável ainda não disponíveis nesta seção/cargo.');return
    st.markdown('**Votos por seção — registros brutos da urna**')
    st.caption('Soma por zona conferida com o total oficial; não certifica a destinação jurídica individual dos votos.')
    cand=v[v.candidato_id.gt(0)].copy();cand['partido']=cand.partido.replace('','Não identificado')
    party=choose('Partido político',[ALL]+sorted(cand.partido.unique()),'ix_party',reset=('ix_candidate',))
    if party!=ALL:cand=cand[cand.partido.eq(party)]
    names={code(r.candidato_id):f'{r.nome_votavel} · {r.partido} · {r.numero}' for r in cand.itertuples()}
    cid=choose('Candidatura',[ALL]+list(names),'ix_candidate',names)
    if cid!=ALL:cand=cand[cand.candidato_id.map(code).eq(cid)]
    if not cand.empty:
        q=cand.groupby(['nome_votavel','partido','numero'],as_index=False).votos.sum();q['rotulo']=q.nome_votavel+' · '+q.partido
        st.metric('Votos brutos das candidaturas selecionadas',fmt(complete_sum(cand,'votos')))
        bars(q,'rotulo','votos','Votos brutos',limit=15);table(q,hide_index=True,width='stretch');csv_table(q,'ix_secao_candidatos')
        st.markdown('**Votos brutos nominais por partido**');csv_table(cand.groupby('partido',as_index=False).votos.sum(),'ix_secao_partidos')
    st.markdown('**Demais votáveis: legenda, brancos, nulos e códigos especiais**')
    other=v.loc[v.candidato_id.le(0),['numero','nome_votavel','votos']]
    table(other,hide_index=True,width='stretch')
    csv_table(other,'ix_secao_outros')
    csv_table(v,'ix_secao_todos_votos')
