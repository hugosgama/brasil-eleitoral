import unittest
import duckdb
from build_validation_mart import group,compare
class ValidationMartTests(unittest.TestCase):
    def test_missing_is_not_zero(self):
        with duckdb.connect() as c:
            a="SELECT 1 id,0 valor,1 linhas";b="SELECT 2 id,0 valor,1 linhas"
            q=compare(a,b,["id"],"teste")
            self.assertEqual(c.execute("SELECT status FROM ("+q+") ORDER BY id").fetchall(),[("SEM_REFERENCIA",),("SEM_OBSERVADO",)])
    def test_duplicates_are_not_approved_by_equal_sum(self):
        with duckdb.connect() as c:
            a="SELECT 1 id,10 valor,2 linhas";b="SELECT 1 id,10 valor,1 linhas"
            q=compare(a,b,["id"],"teste",True,True)
            self.assertEqual(c.execute("SELECT status FROM ("+q+")").fetchone()[0],"CHAVE_DUPLICADA")
    def test_null_measure_not_zero(self):
        with duckdb.connect() as c:
            a="(SELECT * FROM (VALUES (1,10),(1,NULL)) t(id,votos))"
            self.assertIsNone(c.execute(group(a,["id"],"votos")).fetchone()[1])
    def test_zone_sum_can_hide_section_difference(self):
        with duckdb.connect() as c:
            a="SELECT * FROM (VALUES (1,10,1),(2,20,1)) t(id,valor,linhas)"
            b="SELECT * FROM (VALUES (1,20,1),(2,10,1)) t(id,valor,linhas)"
            q=compare(a,b,["id"],"teste")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM ("+q+") WHERE status='DIVERGENTE'").fetchone()[0],2)

    def test_sparse_official_zero(self):
        with duckdb.connect() as c:
            a="SELECT 1 id,10 valor,1 linhas"
            b="SELECT * FROM (VALUES (1,10,1),(2,0,1),(3,4,1),(4,0,2)) t(id,valor,linhas)"
            q=compare(a,b,["id"],"nominais",False,True,True)
            self.assertEqual(c.execute("SELECT id,status,observado FROM ("+q+") ORDER BY id").fetchall(),
                [(1,"OK",10),(2,"OK",0),(3,"SEM_OBSERVADO",None),(4,"SEM_OBSERVADO",None)])
