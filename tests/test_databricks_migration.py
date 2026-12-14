import json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'databricks' / 'jobs'))
import datastore  # noqa: E402
import detalhamento  # noqa: E402


class DatastoreTest(unittest.TestCase):
    def test_volume_path_forms(self):
        self.assertEqual(datastore._volume_path('brasil_eleitoral.arquivos.public_data'), '/Volumes/brasil_eleitoral/arquivos/public_data')
        self.assertEqual(datastore._volume_path('/Volumes/a/b/c/'), '/Volumes/a/b/c')
        self.assertEqual(datastore._volume_path(None), '')

    def test_lazy_split_keeps_manifests_eager(self):
        self.assertTrue(datastore.is_lazy('explorer_detail/2024/RJ/apuracao_zona.parquet'))
        self.assertFalse(datastore.is_lazy('explorer_detail/2024/RJ/manifest.json'))
        self.assertFalse(datastore.is_lazy('explorer_detail/2024/RJ/diagnostico_partidos_zona.csv'))
        self.assertFalse(datastore.is_lazy('sections/secoes_2024_RJ.csv'))

    def test_disabled_locally(self):
        self.assertFalse(datastore.enabled())
        self.assertEqual(datastore.bootstrap(), 0)
        datastore.ensure_detail(2024, 'RJ')  # não acessa rede quando desabilitado

    def test_index_has_sha_for_every_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / 'a').mkdir()
            (root / 'a' / 'x.csv').write_text('c\n1\n')
            (root / '.oculto').write_text('x')
            idx = datastore.build_index(root)
            self.assertEqual([f['caminho'] for f in idx['arquivos']], ['a/x.csv'])
            self.assertEqual(len(idx['arquivos'][0]['sha256']), 64)

    def test_sync_downloads_only_changed(self):
        with tempfile.TemporaryDirectory() as d:
            data = Path(d)
            (data / 'a.csv').write_text('igual')
            same = datastore._sha(data / 'a.csv')
            fake = mock.MagicMock()
            fake.files.download.side_effect = lambda p: mock.Mock(contents=__import__('io').BytesIO(b'novo'))
            with mock.patch.object(datastore, 'DATA', data), mock.patch.object(datastore, 'VOLUME', '/Volumes/c/s/v'):
                self.assertFalse(datastore._download(fake, 'a.csv', same))
                self.assertTrue(datastore._download(fake, 'b/c.csv', 'outro'))
            self.assertEqual((data / 'b' / 'c.csv').read_text(), 'novo')


class DetalhamentoTest(unittest.TestCase):
    def test_mirror_replaces_and_prunes(self):
        with tempfile.TemporaryDirectory() as d:
            src, dest = Path(d) / 'src', Path(d) / 'dest'
            (src / 'votos_secao_brutos').mkdir(parents=True)
            (src / 'manifest.json').write_text('{"novo":1}')
            (src / 'apuracao_zona.parquet').write_bytes(b'n')
            (src / 'votos_secao_brutos' / 'zona_1.parquet').write_bytes(b'z')
            (dest / 'antigo').mkdir(parents=True)
            (dest / 'antigo' / 'x.parquet').write_bytes(b'o')
            (dest / 'manifest.json').write_text('{"velho":1}')
            detalhamento.mirror(src, dest)
            files = sorted(p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file())
            self.assertEqual(files, ['apuracao_zona.parquet', 'manifest.json', 'votos_secao_brutos/zona_1.parquet'])
            self.assertEqual(json.loads((dest / 'manifest.json').read_text()), {'novo': 1})

    def test_update_index_marks_origin(self):
        with tempfile.TemporaryDirectory() as d:
            vol = Path(d)
            (vol / 'explorer_detail/2018/AM').mkdir(parents=True)
            (vol / 'explorer_detail/2018/AM/manifest.json').write_text('{}')
            (vol / '_indice.json').write_text(json.dumps({'versao': 1, 'arquivos': [
                {'caminho': 'municipios.csv', 'bytes': 1, 'sha256': 'a'},
                {'caminho': 'explorer_detail/2018/AM/velho.parquet', 'bytes': 1, 'sha256': 'b'}]}))
            detalhamento.update_index(vol, ['explorer_detail/2018/AM/'])
            idx = {f['caminho']: f for f in json.loads((vol / '_indice.json').read_text())['arquivos']}
            self.assertEqual(set(idx), {'municipios.csv', 'explorer_detail/2018/AM/manifest.json'})
            self.assertEqual(idx['explorer_detail/2018/AM/manifest.json']['origem'], 'databricks')


class BundleTest(unittest.TestCase):
    def test_bundle_excludes_public_data_and_app_reads_volume(self):
        import yaml
        b = yaml.safe_load((ROOT / 'databricks.yml').read_text())
        self.assertIn('public_data/**', b['sync']['exclude'])
        self.assertEqual(b['targets']['prod']['variables']['app_name'], 'brasil-eleitoral')
        app = yaml.safe_load((ROOT / 'app.yaml').read_text())
        self.assertEqual(app['env'][0], {'name': 'BRASIL_ELEITORAL_VOLUME', 'valueFrom': 'dados'})
        res = yaml.safe_load((ROOT / 'databricks/resources/app.app.yml').read_text())['resources']['apps']['brasil_eleitoral']
        self.assertEqual(res['resources'][0]['name'], 'dados')
        self.assertEqual(res['resources'][0]['uc_securable']['permission'], 'READ_VOLUME')

    def test_every_public_file_is_classified(self):
        import re
        rules = json.loads((ROOT / 'lakehouse/rules.json').read_text())
        missing = [p.relative_to(ROOT / 'public_data').as_posix() for p in (ROOT / 'public_data').rglob('*')
                   if p.is_file() and not any(re.search(r['pattern'], p.relative_to(ROOT / 'public_data').as_posix()) for r in rules)]
        self.assertEqual(missing, [])
