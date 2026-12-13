import unittest
import duckdb
from build_explorer_detail import classify_not_installed
K='ano,eleicao,turno,cargo_id,uf,codigo_tse,zona'
class NotInstalledTest(unittest.TestCase):
    def setup(self,zone_ni):
        c=duckdb.connect()
        c.execute(f"CREATE TABLE d AS SELECT 2022 ano,546 eleicao,1 turno,6 cargo_id,'AM' uf,2550 codigo_tse,68 zona,{zone_ni} nao_instaladas")
        c.execute("""CREATE TABLE sd AS SELECT * FROM (VALUES
            (2022,546,1,6,'AM',2550,68,797,81,0,0,NULL),
            (2022,546,1,6,'AM',2550,68,798,300,250,50,NULL)) t(ano,eleicao,turno,cargo_id,uf,codigo_tse,zona,secao,aptos,comparecimento,abstencoes,nao_instaladas)""")
        return c
    def test_exact_zone_match_is_classified(self):
        c=self.setup(81)
        self.assertEqual(classify_not_installed(c,K),1)
        self.assertEqual(c.execute('SELECT nao_instaladas FROM sd WHERE secao=797').fetchone()[0],81)
        self.assertIsNone(c.execute('SELECT nao_instaladas FROM sd WHERE secao=798').fetchone()[0])
    def test_mismatch_changes_nothing(self):
        for zone_ni in (80,'NULL'):
            c=self.setup(zone_ni)
            self.assertEqual(classify_not_installed(c,K),0)
            self.assertIsNone(c.execute('SELECT nao_instaladas FROM sd WHERE secao=797').fetchone()[0])
