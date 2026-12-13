import unittest
import duckdb
from party_identity import equivalent_sql
from audit_section_grain import measure_available
from build_validation_mart import candidate_check
class SemanticQualityTest(unittest.TestCase):
    def test_optional_null_not_divergent_or_zero(self):
        with duckdb.connect() as c:
            self.assertFalse(measure_available(c,"(SELECT NULL::BIGINT nulos)","nulos"))
            self.assertFalse(measure_available(c,"(SELECT 1 n)","nulos"))
            self.assertTrue(measure_available(c,"(SELECT 0 nulos)","nulos"))
    def test_documented_alias_only(self):
        with duckdb.connect() as c:
            expr=equivalent_sql("ano","v","r","numero")
            q=f"""SELECT {expr} FROM (VALUES (2018,'PR','PL',22),(2018,'PR','PL',10),(2024,'PR','PL',22),
              (2018,'DEM','UNIÃO',25),(2018,'PHS','PODE',19),(2018,'PRB','REPUBLICANOS',10)) t(ano,v,r,numero)"""
            self.assertEqual(c.execute(q).fetchall(),[(True,),(False,),(False,),(False,),(False,),(True,)])
    def test_candidate_alias_preserves_both_labels(self):
        with duckdb.connect() as c:
            v="(SELECT 2018 ano,297 eleicao,1 turno,6 cargo_id,'RJ' uf,60011 codigo_tse,1 zona,123 candidato_id,'A' candidato,'PR' partido)"
            r="(SELECT 2018 ano,297 eleicao,6 cargo_id,'RJ' uf,'RJ' unidade_eleitoral,123 candidato_id,'A' candidato,'PL' partido,22 numero_partido)"
            row=c.execute("SELECT partido_voto,partido_cadastro,status FROM ("+candidate_check(v,r)+")").fetchone()
            self.assertEqual(row,("PR","PL","SIGLA_HISTORICA_EQUIVALENTE"))
