import tempfile,unittest
from pathlib import Path
import duckdb
from build_quality_mart import key_query,compare_query,control,ROOT,run
class QualityMartTests(unittest.TestCase):
    def test_duplicate_and_null(self):
        with duckdb.connect() as c:
            rel="(SELECT * FROM (VALUES (1),(1),(2),(NULL)) t(k))"
            self.assertEqual(dict(c.execute("SELECT status,COUNT(*) FROM ("+key_query(rel,["k"])+") GROUP BY status").fetchall()),{"CHAVE_INVALIDA":1,"CHAVE_DUPLICADA":1,"OK":1})
    def test_sparse_zero_only(self):
        a="(SELECT 1 k,7 n)";b="(SELECT * FROM (VALUES (1,7),(2,0),(3,5)) t(k,n))"
        with duckdb.connect() as c:
            q=compare_query(a,b,["k"],"n","n",True)
            self.assertEqual(c.execute("SELECT k,status FROM ("+q+") ORDER BY k").fetchall(),[(1,"OK"),(2,"OK"),(3,"SEM_VOTACAO")])
    def test_missing_reference_not_zero(self):
        with duckdb.connect() as c:
            c.execute((ROOT/"sql/quality_mart.sql").read_text())
            control(c,2024,"RJ","r",reason="missing")
            self.assertEqual(c.execute("SELECT status,verificadas FROM governanca.fato_execucao_regra").fetchone(),("SEM_REFERENCIA",None))
    def test_detail_occurrence(self):
        with duckdb.connect() as c:
            c.execute((ROOT/"sql/quality_mart.sql").read_text())
            control(c,2024,"RJ","r","SELECT 1 k,7 observado,8 referencia,'DIVERGENTE' status",["k"],"evidence")
            self.assertEqual(c.execute("SELECT status,divergentes FROM governanca.fato_execucao_regra").fetchone(),("DIVERGENTE",1))
            self.assertEqual(c.execute("SELECT diferenca FROM governanca.fato_ocorrencia").fetchone(),(-1,))
    def test_empty_recorte_is_pending(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/"public").mkdir()
            m=run(root/"public",root/"out",[2024],["RJ"])
            self.assertEqual(m["status"],"PENDENTE")
            self.assertEqual(m["tabelas"]["governanca.fato_cobertura"],5)
            self.assertEqual(m["regras_por_status"]["SEM_REFERENCIA"],14)
