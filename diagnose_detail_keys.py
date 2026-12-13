"""Diagnóstico somente leitura das chaves divergentes do detalhamento por UF/ano.

Para cada chave registrada em diagnostico_*.csv, extrai dos arquivos originais do TSE
todas as colunas das linhas correspondentes (candidato, partido e detalhe da apuração),
os cabeçalhos de cada membro do ZIP e a contagem de linhas do município em outras zonas.
Não altera manifestos nem partições publicadas; serve para classificar a causa raiz.
"""
import argparse, json, zipfile
from pathlib import Path
import pandas as pd
from audit_section_candidate import acquire

ROOT = Path(__file__).resolve().parent
SOURCES = {
    'candidato': ('votacao_candidato_munzona', 'diagnostico_candidatos_zona.csv'),
    'partido': ('votacao_partido_munzona', 'diagnostico_partidos_zona.csv'),
    'detalhe': ('detalhe_votacao_munzona', None),
}


def members(z):
    return [n for n in z.namelist() if n.lower().endswith('.csv') and not Path(n).name.lower().startswith('leiame')]


def scan(path, uf, keys, by_zone=False):
    """Linhas originais (todas as colunas) dos municípios das chaves, por membro do ZIP."""
    muns = {str(k).lstrip('0') for k in keys.codigo_tse.unique()}
    zones = {str(m).lstrip('0') + '/' + str(z).lstrip('0') for m, z in zip(keys.codigo_tse, keys.zona)}
    out, headers = [], {}
    with zipfile.ZipFile(path) as z:
        for name in members(z):
            suffix = Path(name).stem.split('_')[-1].upper()
            if suffix not in (uf, 'BR', 'BRASIL') and not by_zone:
                continue
            with z.open(name) as f:
                for d in pd.read_csv(f, sep=';', encoding='latin-1', dtype=str, keep_default_na=False, chunksize=200000):
                    d.columns = d.columns.str.strip().str.replace('ï»¿', '', regex=False)
                    headers.setdefault(name, list(d.columns))
                    d = d[(d.SG_UF == uf) & d.CD_MUNICIPIO.str.lstrip('0').isin(muns)]
                    if by_zone:
                        d = d[(d.CD_MUNICIPIO.str.lstrip('0') + '/' + d.NR_ZONA.str.lstrip('0')).isin(zones)]
                    if not d.empty:
                        out.append(d.assign(_membro=name))
    rows = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    return rows, headers


def run(year, uf, detail, out):
    out.mkdir(parents=True, exist_ok=True)
    sources, report = {}, {'ano': year, 'uf': uf, 'componentes': {}}
    frames = [pd.read_csv(detail / f, dtype=str) for _, f in SOURCES.values() if f and (detail / f).exists()]
    for extra in ('diagnostico_votos_secao_brutos.csv', 'diagnostico_apuracao_secao.csv'):
        if (detail / extra).exists():
            frames.append(pd.read_csv(detail / extra, dtype=str))
    if not frames:
        raise SystemExit('Sem diagnósticos publicados para ' + f'{year}/{uf}')
    keys = pd.concat(frames, ignore_index=True)[['eleicao', 'turno', 'cargo_id', 'codigo_tse', 'zona']].drop_duplicates()
    keys.to_csv(out / 'chaves.csv', index=False)
    plan = [(label, name, f'{name}_{year}', False) for label, (name, _) in SOURCES.items()]
    if (detail / 'diagnostico_votos_secao_brutos.csv').exists() or (detail / 'diagnostico_apuracao_secao.csv').exists():
        plan += [('secao_votos', 'votacao_secao', f'votacao_secao_{year}_{uf}', True),
                 ('secao_detalhe', 'detalhe_votacao_secao', f'detalhe_votacao_secao_{year}', True)]
    for label, folder, name, by_zone in plan:
        raw = acquire(year, folder, name, sources)
        rows, headers = scan(raw, uf, keys, by_zone)
        (out / f'cabecalhos_{label}.json').write_text(json.dumps(headers, ensure_ascii=False, indent=1))
        if rows.empty:
            report['componentes'][label] = {'linhas_municipio': 0}
            continue
        rows.to_csv(out / f'linhas_{label}.csv', index=False)
        k = rows.assign(chave=rows.CD_CARGO + '/' + rows.CD_MUNICIPIO.str.lstrip('0') + '/' + rows.NR_ZONA.str.lstrip('0'))
        wanted = set(keys.cargo_id + '/' + keys.codigo_tse.str.lstrip('0') + '/' + keys.zona.str.lstrip('0'))
        hit = k[k.chave.isin(wanted)]
        text = [c for c in rows.columns if c.startswith(('DS_', 'NM_TIPO', 'ST_', 'TP_', 'NM_SITUACAO')) and rows[c].nunique() < 40]
        report['componentes'][label] = {
            'linhas_municipio': int(len(rows)),
            'linhas_chaves_divergentes': int(len(hit)),
            'chaves_com_linhas': int(hit.chave.nunique()),
            'chaves_esperadas': len(wanted),
            'valores_categoricos_nas_chaves': {c: hit[c].value_counts().to_dict() for c in text},
            'membros': sorted(rows._membro.unique()),
        }
    report['fontes'] = sources
    (out / 'relatorio.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(json.dumps(report, ensure_ascii=False)[:4000], flush=True)


if __name__ == '__main__' and not __import__('os').environ.get('EXPLICAR') and not __import__('os').environ.get('FOCO'):
    a = argparse.ArgumentParser()
    a.add_argument('--ano', type=int, required=True)
    a.add_argument('--uf', required=True)
    a.add_argument('--out', type=Path, required=True)
    x = a.parse_args()
    run(x.ano, x.uf, ROOT / 'public_data/explorer_detail' / str(x.ano) / x.uf, x.out)


def explain(year, uf, detail):
    """Resumo compacto no log: cabeçalhos, decomposição partidária e seções sem par."""
    sources = {}
    keys = pd.concat([pd.read_csv(f, dtype=str) for f in detail.glob('diagnostico_*zona.csv')] +
                     [pd.read_csv(f, dtype=str) for f in detail.glob('diagnostico_votos_secao_brutos.csv')], ignore_index=True)
    keys = keys[['eleicao', 'turno', 'cargo_id', 'codigo_tse', 'zona']].drop_duplicates()
    want = set(keys.cargo_id + '/' + keys.codigo_tse.str.lstrip('0') + '/' + keys.zona.str.lstrip('0'))
    def rows(folder, name, by_zone=False):
        raw = acquire(year, folder, name, sources)
        r, h = scan(raw, uf, keys, by_zone)
        r = r[~r._membro.str.upper().str.contains('BRASIL')] if r._membro.str.upper().str.contains('BRASIL').any() and r._membro.nunique() > 1 else r
        r = r[(r.CD_CARGO + '/' + r.CD_MUNICIPIO.str.lstrip('0') + '/' + r.NR_ZONA.str.lstrip('0')).isin(want)]
        return r, h
    q = lambda d: [c for c in d.columns if c.startswith('QT_')]
    for label, folder in (('partido', 'votacao_partido_munzona'), ('detalhe', 'detalhe_votacao_munzona')):
        r, h = rows(folder, f'{folder}_{year}')
        print('CABECALHO', label, json.dumps(next(iter(h.values()), []), ensure_ascii=False), flush=True)
        for c in q(r): r[c] = pd.to_numeric(r[c], errors='coerce')
        if label == 'partido':
            g = r.groupby(['NR_PARTIDO', 'SG_PARTIDO'])[q(r)].sum()
            print('PARTIDOS', g[g.abs().sum(axis=1) > 0].to_csv(), flush=True)
        else:
            print('DETALHE_TOTAIS', r[q(r)].sum().to_json(), flush=True)
    if (detail / 'diagnostico_votos_secao_brutos.csv').exists():
        v, h = rows('votacao_secao', f'votacao_secao_{year}_{uf}', True)
        print('CABECALHO secao_votos', json.dumps(next(iter(h.values()), []), ensure_ascii=False), flush=True)
        s, h2 = rows('detalhe_votacao_secao', f'detalhe_votacao_secao_{year}', True)
        print('CABECALHO secao_detalhe', json.dumps(next(iter(h2.values()), []), ensure_ascii=False), flush=True)
        v['QT_VOTOS'] = pd.to_numeric(v.QT_VOTOS)
        a = v.groupby(['CD_MUNICIPIO', 'NR_ZONA', 'NR_SECAO', 'CD_CARGO']).QT_VOTOS.sum().rename('votos_secao')
        for c in q(s): s[c] = pd.to_numeric(s[c], errors='coerce')
        b = s.set_index(['CD_MUNICIPIO', 'NR_ZONA', 'NR_SECAO', 'CD_CARGO'])[q(s)]
        m = b.join(a, how='outer')
        tot = [c for c in ('QT_VOTOS', 'QT_COMPARECIMENTO') if c in m]
        print('SECOES_TOTAL', len(m), 'SEM_VOTOS', int(m.votos_secao.isna().sum()), flush=True)
        print('SECOES_SUSPEITAS', m[m.votos_secao.isna() | (m.votos_secao != m.get('QT_VOTOS', m.votos_secao))].head(40).to_csv(), flush=True)
        print('SECOES_COMPARECIMENTO_TOTAL', m[tot + ['votos_secao']].sum().to_json(), flush=True)


if __name__ == '__main__' and __import__('os').environ.get('EXPLICAR') and not __import__('os').environ.get('FOCO'):
    explain(int(__import__('os').environ['ANO']), __import__('os').environ['UF'], ROOT / 'public_data/explorer_detail' / __import__('os').environ['ANO'] / __import__('os').environ['UF'])


def focus(year, uf):
    """Terceira passada: linhas brutas de um partido/chave e conferência seção a seção."""
    sources = {}
    if (year, uf) == (2018, 'AM'):
        raw = acquire(year, 'votacao_partido_munzona', f'votacao_partido_munzona_{year}', sources)
        keys = pd.DataFrame({'codigo_tse': ['2550', '2038'], 'zona': ['2', '33']})
        r, _ = scan(raw, uf, keys)
        r = r[(r.CD_CARGO == '6') & r.NR_ZONA.str.lstrip('0').isin(['2', '33'])]
        print('PDT_LINHAS', r[r.SG_PARTIDO == 'PDT'].to_csv(index=False), flush=True)
        dup = r.drop(columns=['_membro']).duplicated(keep=False)
        print('DUPLICADAS_EXATAS', int(dup.sum()), 'DE', len(r), flush=True)
        g = r.groupby(['_membro', 'NR_ZONA', 'SG_PARTIDO']).size()
        print('PARTIDO_REPETIDO', g[g > 1].to_csv(), flush=True)
    if (year, uf) == (2018, 'MT'):
        keys = pd.DataFrame({'codigo_tse': ['90883', '98930'], 'zona': ['43', '43']})
        v, _ = scan(acquire(year, 'votacao_secao', f'votacao_secao_{year}_{uf}', sources), uf, keys, True)
        s, _ = scan(acquire(year, 'detalhe_votacao_secao', f'detalhe_votacao_secao_{year}', sources), uf, keys, True)
        v, s = v[v.CD_CARGO == '5'], s[s.CD_CARGO == '5']
        v['QT_VOTOS'] = pd.to_numeric(v.QT_VOTOS)
        q = [c for c in s if c.startswith('QT_')]
        for c in q: s[c] = pd.to_numeric(s[c])
        a = v.groupby(['CD_MUNICIPIO', 'NR_SECAO']).QT_VOTOS.sum().rename('bruto')
        b = s.drop_duplicates(['CD_MUNICIPIO', 'NR_SECAO']).set_index(['CD_MUNICIPIO', 'NR_SECAO'])[q]
        m = b.join(a, how='outer')
        m['esperado_2x'] = 2 * m.QT_COMPARECIMENTO
        bad = m[m.bruto.fillna(-1) != m.esperado_2x]
        print('MT_SECOES', len(m), 'DIVERGENTES', len(bad), 'SOMA_BRUTO', m.bruto.sum(), 'SOMA_2X', m.esperado_2x.sum(), flush=True)
        print('MT_DIV', bad.to_csv(), flush=True)
        print('MT_VOTAVEIS', v.groupby(['NR_VOTAVEL', 'NM_VOTAVEL']).QT_VOTOS.sum().to_csv(), flush=True)


if __name__ == '__main__' and __import__('os').environ.get('FOCO'):
    focus(int(__import__('os').environ['ANO']), __import__('os').environ['UF'])
