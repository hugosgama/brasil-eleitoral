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

class RealLayoutTest(unittest.TestCase):
    def test_tse_2024_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            f=root/'perfil.csv'
            f.write_text('AA_ELEICAO;SG_UF;CD_MUNICIPIO;NM_MUNICIPIO;NR_ZONA;DS_GENERO;DS_FAIXA_ETARIA;DS_GRAU_ESCOLARIDADE;DS_RACA_COR;QT_ELEITORES\n2024;RJ;60011;RIO DE JANEIRO;1;FEMININO;25 A 29;SUPERIOR;PARDA;10\n',encoding='latin-1')
            c=p.connect(root)
            try:
                p.ingest(c,root,f,'perfil',2024,'fixture layout 2024')
                self.assertEqual(c.execute('SELECT raca,eleitores FROM silver_perfil').fetchone(),('PARDA',10))
                p.gold(c,root)
                with self.assertRaisesRegex(ValueError,'incompleto'):
                    export((root/'data/gold/eleitoral.sqlite').resolve(),root/'public_data')
            finally: c.close()
