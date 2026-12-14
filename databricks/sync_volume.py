"""Espelha public_data/ no volume do Unity Catalog, enviando só o que mudou.

Compara o sha256 de cada arquivo com o _indice.json já publicado no volume. Ordem:
1) envia arquivos novos ou alterados; 2) publica o novo índice; 3) remove do volume
os arquivos que saíram do repositório. Leitores sempre veem um índice coerente com
arquivos já presentes. Uso: python databricks/sync_volume.py /Volumes/cat/esq/vol
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datastore import DATA, INDEX, build_index  # noqa: E402


def remote_index(w, volume):
    try:
        return {f['caminho']: f for f in json.loads(w.files.download(f'{volume}/{INDEX}').contents.read())['arquivos']}
    except Exception as e:  # primeiro deploy: índice ainda não existe
        if 'NOT_FOUND' in str(e).upper() or '404' in str(e):
            return {}
        raise


def main(volume, dry_run=False):
    from databricks.sdk import WorkspaceClient
    w = WorkspaceClient()
    volume = volume.rstrip('/')
    new = build_index()
    old = remote_index(w, volume)
    # Partições publicadas pelo job de detalhamento no Databricks são a versão vigente:
    # o repositório não as sobrescreve nem remove. Toda a pasta ANO/UF fica com o Databricks.
    owned = {rel.rsplit('/', 1)[0] + '/' for rel, f in old.items() if f.get('origem') == 'databricks'}
    mine = lambda rel: not any(rel.startswith(p) for p in owned)
    new['arquivos'] = [f for f in new['arquivos'] if mine(f['caminho'])] + [f for rel, f in old.items() if not mine(rel)]
    new['arquivos'].sort(key=lambda f: f['caminho'])
    current = {f['caminho']: f['sha256'] for f in new['arquivos'] if mine(f['caminho'])}
    upload = [rel for rel, sha in current.items() if old.get(rel, {}).get('sha256') != sha]
    stale = sorted(rel for rel in set(old) - set(current) if mine(rel))
    size = sum(f['bytes'] for f in new['arquivos'] if f['caminho'] in set(upload))
    print(f'arquivos={len(new["arquivos"])} enviar={len(upload)} ({size/1e6:.1f} MB) remover={len(stale)} '
          f'pastas_do_databricks={len(owned)}', flush=True)
    if dry_run:
        return

    def put(rel):
        with open(DATA / rel, 'rb') as f:
            w.files.upload(f'{volume}/{rel}', f, overwrite=True)
        return rel

    with ThreadPoolExecutor(8) as pool:
        for i, _ in enumerate(pool.map(put, upload), 1):
            if i % 200 == 0:
                print(f'  {i}/{len(upload)}', flush=True)
    w.files.upload(f'{volume}/{INDEX}', BytesIO(json.dumps(new, ensure_ascii=False).encode('utf-8')), overwrite=True)
    for rel in stale:
        w.files.delete(f'{volume}/{rel}')
    print('volume sincronizado', flush=True)


if __name__ == '__main__':
    main(sys.argv[1], dry_run='--dry-run' in sys.argv)
