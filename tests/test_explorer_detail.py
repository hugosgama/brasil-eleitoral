import tempfile,unittest
from pathlib import Path
import duckdb
from build_explorer_detail import export_sections,diagnostics
class ExplorerDetailTest(unittest.TestCase):
    def test_partitioned_copy_preserves_rows_and_votes(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as c:
            c.execute("CREATE TABLE sv AS SELECT * FROM (VALUES (1,10),(2,20),(1,30)) t(zona,votos)")
            export_sections(c,'SELECT * FROM sv ORDER BY zona',Path(tmp),limit=1)
            paths=sorted(str(p) for p in (Path(tmp)/'votos_secao_brutos').glob('zona_*.parquet'))
            self.assertEqual(len(paths),2)
            self.assertEqual(c.execute('SELECT zona,SUM(votos) FROM read_parquet(?) GROUP BY zona ORDER BY zona',[paths]).fetchall(),[(1,40),(2,20)])
    def test_diagnostics_does_not_erase_divergence(self):
        with tempfile.TemporaryDirectory() as tmp,duckdb.connect() as c:
            root=Path(tmp)
            self.assertEqual(diagnostics(c,'SELECT 1 zona, 7 observado, 8 referencia',root,'teste'),1)
            self.assertTrue((root/'diagnostico_teste.csv').exists())

    def test_regional_mirror_is_not_combined(self):
        import zipfile
        from build_explorer_detail import regional_members
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.zip'
            with zipfile.ZipFile(p,'w') as z:
                for n in ('votacao_2024_BRASIL.csv','votacao_2024_PA.csv','votacao_2024_RJ.csv'):
                    z.writestr(n,'header')
            self.assertEqual(regional_members(p,2024,'PA'),['votacao_2024_PA.csv'])
            self.assertEqual(regional_members(p,2024,'SP'),[])
            self.assertEqual(regional_members(p,2022,'PA'),[])
