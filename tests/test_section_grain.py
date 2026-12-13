import unittest
import duckdb
from audit_section_grain import diff_sql,grouped,S
class TestSectionGrain(unittest.TestCase):
    def test_equal_zone_totals_do_not_prove_sections(self):
        with duckdb.connect() as c:
            a="SELECT * FROM (VALUES (1,10,1),(2,20,1)) t(secao,n,present)"
            b="SELECT * FROM (VALUES (1,20,1),(2,10,1)) t(secao,n,present)"
            self.assertEqual(c.execute("SELECT COUNT(*) FROM ("+diff_sql(a,b,["secao"])+") WHERE status='DIVERGENTE'").fetchone()[0],2)
    def test_missing_is_not_zero(self):
        with duckdb.connect() as c:
            a="SELECT 1 secao,0 n,1 present"
            b="SELECT 2 secao,0 n,1 present"
            result=c.execute("SELECT status FROM ("+diff_sql(a,b,["secao"])+") ORDER BY status").fetchall()
            self.assertEqual(result,[("SEM_APURACAO",),("SEM_VOTACAO",)])
    def test_key(self):
        self.assertEqual(set(S),set("ano eleicao turno cargo_id uf codigo_tse zona secao".split()))
    def test_unknown_category_propagates(self):
        with duckdb.connect() as c:
            rel="(SELECT 1 secao, 5 brancos, NULL::BIGINT nulos)"
            self.assertIsNone(c.execute(grouped(rel,["secao"],"brancos+nulos")).fetchone()[1])

    def test_optional_measure_not_invented(self):
        from audit_section_grain import columns
        with duckdb.connect() as c:
            self.assertEqual(columns(c,"(SELECT 1 secao,10 aptos)"),{"secao","aptos"})
            self.assertNotIn("nao_instaladas",columns(c,"(SELECT 1 secao,10 aptos)"))
