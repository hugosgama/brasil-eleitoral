import json,tempfile,unittest
from pathlib import Path
from publish_detail_guard import publish
class GuardTest(unittest.TestCase):
    def test_partial_regression_is_not_published(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/"old";b=p/"new";a.mkdir();b.mkdir()
            def manifest(path,status):
                (path/"manifest.json").write_text(json.dumps({"status":"PUBLICADO_PARCIAL","componentes":{"apuracao_zona":{"status":status}}}))
            manifest(a,"OK_APURACAO");manifest(b,"DIVERGENTE")
            self.assertFalse(publish(b,a))
            self.assertIn("OK_APURACAO",(a/"manifest.json").read_text())
    def test_nonregressing_snapshot_published(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);a=p/"old";b=p/"new";a.mkdir();b.mkdir()
            (a/"manifest.json").write_text('{"componentes":{"a":{"status":"OK"}}}')
            (b/"manifest.json").write_text('{"componentes":{"a":{"status":"OK"},"b":{"status":"OK"}}}')
            self.assertTrue(publish(b,a))
            self.assertIn('"b"',(a/"manifest.json").read_text())
