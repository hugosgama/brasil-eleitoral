import csv, tempfile, unittest
from pathlib import Path
import pipeline as p
from public_snapshot import export

class PublicSnapshotTest(unittest.TestCase):
    def test_seed_export_and_repeat(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            c=p.connect(root)
            try:
                p.ingest(c,root,p.ROOT/'data/seed/eleitorado_nacional.csv','nacional',0,'TSE')
                p.gold(c,root)
            finally: c.close()
            out=root/'public_data'
            export((root/'data/gold/eleitoral.sqlite').resolve(),out)
            before=(out/'nacional.csv').read_bytes()
            export((root/'data/gold/eleitoral.sqlite').resolve(),out)
            self.assertEqual(before,(out/'nacional.csv').read_bytes())
            with (out/'nacional.csv').open() as f: self.assertEqual(len(list(csv.DictReader(f))),5)
            self.assertFalse((out/'perfil.csv').exists())
