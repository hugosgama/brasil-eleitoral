"""Acesso aos snapshots públicos quando o app roda no Databricks Apps.

Localmente (e no Streamlit Cloud) nada muda: os arquivos já estão em public_data/.
No Databricks Apps, o código-fonte é publicado sem public_data (1,7 GB) e os dados
ficam no volume do Unity Catalog indicado por BRASIL_ELEITORAL_VOLUME. Na partida,
o app baixa os arquivos leves listados em _indice.json; as partições pesadas do
detalhamento (explorer_detail/ANO/UF) são baixadas só quando o recorte é aberto.
O índice traz o sha256 de cada arquivo, então só o que mudou é baixado de novo.
"""
import hashlib
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'public_data'
INDEX = '_indice.json'
def _volume_path(value):
    """Aceita '/Volumes/cat/esq/vol' ou o nome completo 'cat.esq.vol' do recurso do app."""
    value = (value or '').strip().rstrip('/')
    if value and not value.startswith('/'):
        value = '/Volumes/' + '/'.join(value.split('.'))
    return value


VOLUME = _volume_path(os.environ.get('BRASIL_ELEITORAL_VOLUME'))
LAZY_PREFIX = 'explorer_detail/'
_lock = threading.Lock()
_done = set()


def enabled():
    return bool(VOLUME)


def is_lazy(rel):
    """Partições do detalhamento são sob demanda; manifestos e diagnósticos vêm na partida."""
    if not rel.startswith(LAZY_PREFIX):
        return False
    return not rel.endswith(('manifest.json', '.csv'))


def _client():
    from databricks.sdk import WorkspaceClient  # importado só no Databricks
    return WorkspaceClient()


def _sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def _download(w, rel, sha):
    dest = DATA / rel
    if dest.exists() and _sha(dest) == sha:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name('.' + dest.name + '.part')
    resp = w.files.download(f'{VOLUME}/{rel}')
    with open(tmp, 'wb') as f:
        for block in iter(lambda: resp.contents.read(1 << 20), b''):
            f.write(block)
    os.replace(tmp, dest)
    return True


def _index(w):
    resp = w.files.download(f'{VOLUME}/{INDEX}')
    return json.loads(resp.contents.read().decode('utf-8'))['arquivos']


def sync(select, workers=8):
    """Baixa os arquivos do índice que satisfazem select(rel). Retorna quantos mudaram."""
    w = _client()
    files = {f['caminho']: f['sha256'] for f in _index(w) if select(f['caminho'])}
    with ThreadPoolExecutor(workers) as pool:
        return sum(pool.map(lambda kv: _download(w, *kv), files.items()))


def bootstrap():
    """Chamado uma vez por processo, antes da primeira página."""
    if not enabled():
        return 0
    with _lock:
        if 'base' in _done:
            return 0
        n = sync(lambda rel: not is_lazy(rel))
        _done.add('base')
        return n


def ensure_detail(year, uf):
    """Garante as partições de explorer_detail/ANO/UF antes de lê-las."""
    if not enabled():
        return
    key = f'{LAZY_PREFIX}{int(year)}/{uf}/'
    with _lock:
        if key in _done:
            return
        sync(lambda rel: rel.startswith(key))
        _done.add(key)


def build_index(root=DATA):
    """Usado no deploy: lista todo o public_data com tamanho e sha256."""
    files = []
    for p in sorted(root.rglob('*')):
        if p.is_file() and p.name != INDEX and not p.name.startswith('.'):
            files.append({'caminho': p.relative_to(root).as_posix(), 'bytes': p.stat().st_size, 'sha256': _sha(p)})
    return {'versao': 1, 'arquivos': files}
