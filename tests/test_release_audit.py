import tempfile,unittest
from pathlib import Path
import duckdb
from audit_project import differences,grouped
class ReleaseAuditTest(unittest.TestCase):
    def test_exact_comparison_including_missing_rows(self):
        with duckdb.connect() as c:
            self.assertEqual(differences(c,'SELECT 1 a, 2 b','SELECT 1 a, 2 b'),0)
            self.assertEqual(differences(c,'SELECT 1 a, 2 b','SELECT 1 a, 3 b'),2)
    def test_aggregation_preserves_nulls(self):
        with tempfile.TemporaryDirectory() as tmp,duckdb.connect() as c:
            f=Path(tmp)/'a.parquet'
            c.execute('COPY (SELECT * FROM (VALUES (1,2),(1,NULL),(2,5)) t(id,v)) TO ? (FORMAT PARQUET)',[str(f)])
            self.assertEqual(c.execute(grouped([f],['id'],['v'])+' ORDER BY id').fetchall(),[(1,None),(2,5)])
