"""Regras de recorte e conciliação independentes da interface."""
import re
import pandas as pd
ALL='Todos'
def code(value):
    if pd.isna(value):return ''
    s=str(value).strip()
    if re.fullmatch(r'\d+(?:\.0+)?',s):return s.split('.')[0].lstrip('0') or '0'
    return s
def trusted_crosswalk(frame,uf=None):
    cols=['uf','codigo_tse','codigo_ibge']
    if frame.empty:return pd.DataFrame(columns=cols)
    d=frame[cols].copy()
    if uf and uf!=ALL:d=d[d.uf==uf]
    for k in ('codigo_tse','codigo_ibge'):d[k]=d[k].map(code)
    d=d[d.codigo_tse.str.fullmatch(r'\d+') & d.codigo_ibge.str.fullmatch(r'\d{7}')].drop_duplicates()
    ambiguous=d.groupby(['uf','codigo_tse']).codigo_ibge.transform('nunique').ne(1)
    return d.loc[~ambiguous].reset_index(drop=True)
def municipal_scope(frame,mun,walk):
    if frame.empty or mun==ALL:return frame
    if 'codigo_tse' not in frame:return frame.iloc[:0]
    if mun.startswith('T:'):return frame[frame.codigo_tse.map(code).eq(code(mun[2:]))]
    if not mun.startswith('I:') or walk.empty:return frame.iloc[:0]
    w=trusted_crosswalk(walk)
    w=w[w.codigo_ibge.eq(code(mun[2:]))]
    allowed=pd.MultiIndex.from_frame(w[['uf','codigo_tse']])
    actual=pd.MultiIndex.from_arrays([frame.uf,frame.codigo_tse.map(code)])
    return frame.loc[actual.isin(allowed)]
def select_vote(frame,turn,election=None,cargo=None):
    if frame.empty:return frame
    d=frame[frame.turno.map(code).eq(code(turn))]
    if election is not None:d=d[d.eleicao.map(code).eq(code(election))]
    if cargo is not None:d=d[d.cargo_id.map(code).eq(code(cargo))]
    return d
def complete_sum(frame,col):
    if frame.empty or col not in frame:return None
    x=pd.to_numeric(frame[col],errors='coerce')
    if x.isna().any() or (x<0).any() or (x%1!=0).any():return None
    return int(x.sum())
def vote_contract(votes,detail):
    keys=['ano','eleicao','turno','cargo_id','uf']
    result=dict(status='SEM_DADOS',chaves=0,divergencias=None,nominais=None,votos=None)
    if detail.empty or votes.empty:return result
    if any(k not in votes or k not in detail for k in keys):return result|{'status':'GRAO_INVALIDO'}
    for k in ('codigo_tse','zona'):
        if (k in votes)!=(k in detail):return result|{'status':'GRAO_INCOMPATIVEL'}
        if k in votes:keys.append(k)
    if any(detail[k].isna().any() or votes[k].isna().any() for k in keys):return result|{'status':'CHAVE_INVALIDA'}
    if 'votos' not in votes or 'nominais_validos' not in detail:return result|{'status':'MEDIDA_AUSENTE'}
    a=votes[keys+['votos']].copy();b=detail[keys+['nominais_validos']].copy()
    for k in keys:
        if k!='uf':a[k]=a[k].map(code);b[k]=b[k].map(code)
    if b.duplicated(keys).any():return result|{'status':'APURACAO_DUPLICADA'}
    if complete_sum(a,'votos') is None or complete_sum(b,'nominais_validos') is None:return result|{'status':'MEDIDA_INVALIDA'}
    a['votos']=pd.to_numeric(a.votos);b['nominais_validos']=pd.to_numeric(b.nominais_validos)
    g=a.groupby(keys,as_index=False,dropna=False).votos.sum()
    j=b.merge(g,on=keys,how='outer',validate='one_to_one',indicator=True)
    j.loc[j._merge.eq('left_only') & j.nominais_validos.eq(0),'votos']=0
    bad=j.votos.isna()|j.nominais_validos.isna()|j.votos.ne(j.nominais_validos)
    return dict(status='OK' if not bad.any() else 'DIVERGENTE',chaves=len(j),divergencias=int(bad.sum()),nominais=complete_sum(b,'nominais_validos'),votos=complete_sum(a,'votos'))
def filtered_votes(votes,party=ALL,candidate=ALL):
    d=votes
    if party!=ALL:d=d[d.partido.eq(party)]
    if candidate!=ALL:d=d[d.candidato_id.map(code).eq(code(candidate))]
    return d
def election_breakdown(votes):
    q=votes.copy()
    for col in ('partido','candidato'):q[col]=q[col].fillna('Não informado').astype(str)
    parties=q.groupby('partido',as_index=False,dropna=False).votos.sum().sort_values('votos',ascending=False)
    candidates=q.groupby(['candidato_id','candidato','partido'],as_index=False,dropna=False).votos.sum().sort_values('votos',ascending=False)
    return parties,candidates
