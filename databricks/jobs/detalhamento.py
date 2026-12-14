"""Etapa 2: detalhamento eleitoral por zona e seção rodando no Databricks.

Equivale ao workflow explorer_detail.yml, mas publica no volume do Unity Catalog:
1. copia o código do bundle para um diretório temporário (bronze e downloads ficam fora do workspace);
2. roda build_explorer_detail.py para cada ano da UF;
3. aplica a mesma regra de publish_detail_guard.allowed: componente aprovado nunca regride;
4. grava os arquivos aprovados em <volume>/explorer_detail/ANO/UF (manifesto por último,
   arquivos que saíram são removidos) e atualiza o _indice.json com origem=databricks.
O sync do GitHub (databricks/sync_volume.py) não sobrescreve entradas com origem=databricks.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

YEARS = (2018, 2020, 2022, 2024, 2026)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def stage_code(bundle_root, work):
    code = work / 'codigo'
    code.mkdir(parents=True)
    for p in Path(bundle_root).glob('*.py'):
        shutil.copy2(p, code / p.name)
    return code


def mirror(src, dest):
    """Copia arquivo a arquivo (volumes não garantem rename de diretório); manifesto por último."""
    src, dest = Path(src), Path(dest)
    files = sorted(p for p in src.rglob('*') if p.is_file())
    dest.mkdir(parents=True, exist_ok=True)
    for p in files:
        if p.name == 'manifest.json':
            continue
        target = dest / p.relative_to(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, target)
    keep = {p.relative_to(src) for p in files}
    for p in sorted(dest.rglob('*'), reverse=True):
        rel = p.relative_to(dest)
        if p.is_file() and rel not in keep:
            p.unlink()
        elif p.is_dir() and not any(p.iterdir()):
            p.rmdir()
    shutil.copyfile(src / 'manifest.json', dest / 'manifest.json')


def update_index(volume, prefixes):
    path = Path(volume) / '_indice.json'
    index = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'versao': 1, 'arquivos': []}
    keep = [f for f in index['arquivos'] if not any(f['caminho'].startswith(p) for p in prefixes)]
    for prefix in prefixes:
        root = Path(volume) / prefix
        for p in sorted(root.rglob('*')) if root.exists() else []:
            if p.is_file():
                keep.append({'caminho': p.relative_to(volume).as_posix(), 'bytes': p.stat().st_size,
                             'sha256': sha256(p), 'origem': 'databricks'})
    index['arquivos'] = sorted(keep, key=lambda f: f['caminho'])
    tmp = path.with_name('._indice.json.part')
    tmp.write_text(json.dumps(index, ensure_ascii=False), encoding='utf-8')
    shutil.copyfile(tmp, path)
    tmp.unlink()


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--uf', required=True)
    a.add_argument('--anos', default=','.join(map(str, YEARS)))
    a.add_argument('--volume', required=True)
    a.add_argument('--bundle-root', required=True)
    x = a.parse_args()
    uf = x.uf.upper()
    assert len(uf) == 2 and uf.isalpha()
    volume = Path(x.volume)
    work = Path(tempfile.mkdtemp(prefix='detalhamento-'))
    code = stage_code(x.bundle_root, work)
    sys.path.insert(0, str(code))
    from publish_detail_guard import allowed  # noqa: E402
    published, results = [], {}
    for year in [int(y) for y in x.anos.split(',') if y.strip()]:
        out = work / 'detail' / str(year) / uf
        run = subprocess.run([sys.executable, str(code / 'build_explorer_detail.py'), '--ano', str(year), '--uf', uf, '--out', str(out)],
                             cwd=code, capture_output=True, text=True)
        print(run.stdout[-4000:], run.stderr[-4000:], sep='\n', flush=True)
        if not (out / 'manifest.json').exists():
            results[year] = 'SEM_MANIFESTO'
            continue
        manifest = json.loads((out / 'manifest.json').read_text())
        dest = volume / 'explorer_detail' / str(year) / uf
        if allowed(out, dest):
            mirror(out, dest)
            published.append(f'explorer_detail/{year}/{uf}/')
            results[year] = 'PUBLICADO:' + manifest.get('status', '?')
        else:
            results[year] = 'PRESERVADO:' + manifest.get('status', '?')
    if published:
        update_index(volume, published)
    print(json.dumps({'uf': uf, 'resultado': results}, ensure_ascii=False), flush=True)
    shutil.rmtree(work, ignore_errors=True)
    if not any(v.startswith(('PUBLICADO', 'PRESERVADO')) for v in results.values()):
        raise SystemExit('Nenhum ano produziu manifesto; consulte o log')


if __name__ == '__main__':
    main()
