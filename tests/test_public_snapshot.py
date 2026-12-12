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

class ArchiveSelectionTest(unittest.TestCase):
    def test_national_not_combined_with_partial_states(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'perfil.zip'
            with zipfile.ZipFile(f,'w') as z:
                z.writestr('perfil_BR.csv','SG_UF;X\nRJ;1\nSP;2\n')
                z.writestr('perfil_RJ.csv','SG_UF;X\nRJ;1\n')
            rows=list(p.read_rows(f,'perfil'))
            self.assertEqual(len(rows),2)
            self.assertTrue(all(r[0]=='perfil_BR.csv' for r in rows))
    def test_complete_states_not_combined_with_br(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'perfil.zip'
            with zipfile.ZipFile(f,'w') as z:
                z.writestr('perfil_BR.csv','SG_UF;X\nRJ;1\n')
                for uf in sorted(p.UF-{'ZZ'}):
                    z.writestr(f'perfil_{uf}.csv',f'SG_UF;X\n{uf};1\n')
            rows=list(p.read_rows(f,'perfil'))
            self.assertEqual(len(rows),27)
            self.assertFalse(any(r[0]=='perfil_BR.csv' for r in rows))
    def test_state_file_mismatch(self):
        import zipfile
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'perfil.zip'
            with zipfile.ZipFile(f,'w') as z: z.writestr('perfil_RJ.csv','SG_UF;X\nSP;1\n')
            with self.assertRaisesRegex(ValueError,'UF divergente'): list(p.read_rows(f,'perfil'))

class ReconciliationTest(unittest.TestCase):
    def test_municipal_scope_and_wrong_totals(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            c=p.connect(root)
            try:
                c.execute("INSERT INTO silver_nacional VALUES (2024,'Municipal',26,'fixture','hash')")
                for idx,uf in enumerate(sorted(p.UF)):
                    c.execute('INSERT INTO silver_perfil VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (2024,uf,'1','MUNICIPIO',1,'F','IDADE','ESCOLARIDADE','RACA',1,'hash','fixture',idx+1,str(idx)))
                c.commit()
                p.gold(c,root)
                out=root/'public_data'
                export((root/'data/gold/eleitoral.sqlite').resolve(),out)
                with (out/'perfil.csv').open() as f:
                    rows=list(csv.DictReader(f))
                self.assertEqual(len(rows),26*4)
                self.assertFalse(any(r['uf'] in ('DF','ZZ') for r in rows))
                previous=(out/'perfil.csv').read_bytes()
                c.execute("UPDATE silver_nacional SET eleitores=27");c.commit()
                p.gold(c,root)
                with self.assertRaisesRegex(ValueError,'divergência'): export((root/'data/gold/eleitoral.sqlite').resolve(),out)
                self.assertEqual(previous,(out/'perfil.csv').read_bytes())
            finally: c.close()

class AuditedDeduplicationTest(unittest.TestCase):
    def test_exact_duplicates_are_audited(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); f=root/'perfil.csv'
            header='AA_ELEICAO;SG_UF;CD_MUNICIPIO;NM_MUNICIPIO;NR_ZONA;DS_GENERO;DS_FAIXA_ETARIA;DS_GRAU_ESCOLARIDADE;DS_RACA_COR;QT_ELEITORES\n'
            row='2024;RJ;60011;RIO DE JANEIRO;1;FEMININO;25 A 29;SUPERIOR;PARDA;10\n'
            f.write_text(header+row+row+row.replace(';10',';11'),encoding='latin-1')
            c=p.connect(root)
            try:
                p.ingest(c,root,f,'perfil',2024,'fixture',deduplicate_exact=True)
                self.assertEqual(c.execute('SELECT SUM(eleitores) FROM silver_perfil').fetchone()[0],21)
                self.assertEqual(c.execute('SELECT lidas,inseridas,duplicadas,medida_lida,medida_inserida FROM qualidade_perfil').fetchone(),(3,2,1,31,21))
            finally: c.close()
