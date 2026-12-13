"""Eleitorado e votos brutos de urna por bairro, RA e AP da capital do Rio.

Usa a ponte local de votação → limite IPP 2022 publicada por audit_rio_locations.py
(public_data/rio/ponte/ANO). A ponte localiza o LOCAL DE VOTAÇÃO, não a residência do
eleitor; os números descrevem onde se vota. Só é exibida quando o manifesto do ano é
OK_PONTE_LOCAL (todas as seções com local localizado em exatamente um bairro).
"""
import json
from pathlib import Path
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'public_data'
RIO_TSE = 60011
LEVELS = {'bairro': 'Bairro', 'ra': 'Região administrativa', 'ap': 'Área de planejamento'}


def bridge_years(data=DATA):
    years = []
    for m in sorted((data / 'rio' / 'ponte').glob('*/manifest.json')):
        info = json.loads(m.read_text(encoding='utf-8'))
        if info.get('status') == 'OK_PONTE_LOCAL' and (m.parent / 'secoes_ipp.csv').exists():
            years.append(int(info['ano']))
    return years


@st.cache_data(show_spinner=False)
def _bridge(path, mtime):
    b = pd.read_csv(path, dtype=str)
    for k in ('codigo_tse', 'zona', 'local', 'secao'):
        b[k] = b[k].astype(int)
    return b[b.status.eq('OK_LOCAL_IPP')]


def load_bridge(year, data=DATA):
    f = data / 'rio' / 'ponte' / str(year) / 'secoes_ipp.csv'
    return _bridge(str(f), f.stat().st_mtime_ns)


def attach_names(q, level, data=DATA):
    names = pd.read_csv(data / 'rio' / f'{level}.csv', dtype=str)[['codigo', 'nome']].rename(columns={'codigo': 'chave'})
    q = q.merge(names, on='chave', how='left', validate='one_to_one')
    q['nome'] = q.nome.fillna(q.chave)
    return q


def electorate_by_area(sections, bridge, level):
    """Soma eleitores por área a partir das seções do cadastro; conserva o total da capital."""
    s = sections[sections.codigo_tse.astype(int).eq(RIO_TSE)].copy()
    for k in ('zona', 'secao', 'local'):
        s[k] = s[k].astype(int)
    m = s.merge(bridge[['zona', 'secao', level]], on=['zona', 'secao'], how='left', validate='one_to_one')
    q = m.groupby(level, as_index=False, dropna=False).eleitores.sum().rename(columns={level: 'chave', 'eleitores': 'valor'})
    q['chave'] = q.chave.fillna('Sem área').astype(str)
    return q, int(s.eleitores.sum()), int(m[level].isna().sum())


def votes_by_area(votes, bridge, level):
    """Votos brutos de urna por área. Seções sem ponte ficam em 'Sem área', nunca descartadas."""
    m = votes.merge(bridge[['zona', 'secao', level]], on=['zona', 'secao'], how='left', validate='many_to_one')
    q = m.groupby(level, as_index=False, dropna=False).votos.sum().rename(columns={level: 'chave', 'votos': 'valor'})
    q['chave'] = q.chave.fillna('Sem área').astype(str)
    return q


def render(year, turn, fmt, bars, csv_table, map_chart):
    years = bridge_years()
    if year not in years:
        st.info('Ponte local de votação → bairro publicada para: ' + (', '.join(map(str, years)) if years else 'nenhum ano') +
                '. Selecione um desses anos para ver eleitorado e votos por bairro.')
        return
    bridge = load_bridge(year)
    st.markdown('**Onde se vota: eleitorado e votos por bairro, RA e AP**')
    st.caption('Cada seção é associada ao bairro do seu local de votação (limites IPP 2022). '
               'Isso descreve onde as pessoas votam, não onde moram.')
    level = st.segmented_control('Nível', list(LEVELS), format_func=LEVELS.get, key='ix_rio_bridge_level') or 'bairro'
    sec_file = DATA / 'sections' / f'secoes_{year}_RJ.csv'
    if sec_file.exists():
        sections = pd.read_csv(sec_file, dtype={'codigo_tse': str, 'zona': str, 'secao': str, 'local': str})
        q, total, missing = electorate_by_area(sections, bridge, level)
        q = attach_names(q, level) if level else q
        c1, c2 = st.columns(2)
        c1.metric(f'Eleitores na capital ({year})', fmt(total))
        c2.metric('Seções sem área associada', fmt(missing))
        bars(q, 'nome', 'valor', 'Eleitores aptos', limit=20)
        map_chart(q.rename(columns={'chave': 'codigo'}), DATA / 'rio' / f'{level}.geojson', title='Eleitores aptos')
        csv_table(q, f'rio_eleitorado_{level}')
    root = DATA / 'explorer_detail' / str(year) / 'RJ'
    import datastore
    datastore.ensure_detail(year, 'RJ')
    mf = root / 'manifest.json'
    status = json.loads(mf.read_text()).get('componentes', {}).get('votos_secao_brutos', {}).get('status') if mf.exists() else None
    files = [root / 'votos_secao_brutos.parquet'] if (root / 'votos_secao_brutos.parquet').exists() else sorted((root / 'votos_secao_brutos').glob('zona_*.parquet'))
    if status != 'OK_BRUTOS_ZONA' or not files:
        st.info('Votos brutos por seção não aprovados para este ano; a votação por bairro não é exibida.')
        return
    v = pd.concat([pd.read_parquet(f, filters=[('codigo_tse', '==', RIO_TSE), ('turno', '==', int(turn))]) for f in files], ignore_index=True)
    if v.empty:
        st.info(f'Sem votos de seção no {turn}º turno para a capital.')
        return
    cargos = v[['cargo_id', 'cargo']].drop_duplicates().sort_values('cargo_id')
    labels = dict(zip(cargos.cargo_id, cargos.cargo))
    cargo = st.selectbox('Cargo (votos por bairro)', list(labels), format_func=labels.get, key='ix_rio_bridge_cargo')
    v = v[v.cargo_id.eq(cargo)]
    cands = v[v.candidato_id.gt(0)].groupby(['candidato_id', 'nome_votavel', 'partido'], as_index=False).votos.sum().sort_values('votos', ascending=False)
    clabels = {int(r.candidato_id): f'{r.nome_votavel} · {r.partido or "—"}' for r in cands.itertuples()}
    cid = st.selectbox('Candidatura', [0] + list(clabels), format_func=lambda k: 'Todos os votos do cargo' if k == 0 else clabels[k], key='ix_rio_bridge_cand')
    total = votes_by_area(v, bridge, level)
    if cid:
        sel = votes_by_area(v[v.candidato_id.eq(cid)], bridge, level).rename(columns={'valor': 'votos'})
        q = total.merge(sel, on='chave', how='left').fillna({'votos': 0})
        q['valor'] = 100 * q.votos / q.valor.where(q.valor > 0)
        title = '% dos votos brutos do cargo'
    else:
        q, title = total, 'Votos brutos de urna'
    q = attach_names(q, level)
    st.metric('Votos brutos no recorte', fmt(int(q.votos.sum() if cid else q.valor.sum())))
    bars(q, 'nome', 'valor', title, limit=20)
    map_chart(q.rename(columns={'chave': 'codigo'}), DATA / 'rio' / f'{level}.geojson', title=title)
    csv_table(q, f'rio_votos_{level}')
    st.caption('Votos brutos de urna por seção (conferidos por zona com o total oficial). Não certificam a destinação '
               'jurídica final de cada voto nem indicam o voto de moradores do bairro.')
