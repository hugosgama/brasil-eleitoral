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


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--ano', type=int, required=True)
    a.add_argument('--uf', required=True)
    a.add_argument('--out', type=Path, required=True)
    x = a.parse_args()
    run(x.ano, x.uf, ROOT / 'public_data/explorer_detail' / str(x.ano) / x.uf, x.out)
