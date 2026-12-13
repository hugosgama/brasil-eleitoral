import unittest,tempfile
from pathlib import Path
import duckdb
from audit_schema_contracts import contract, family, inspect

class SchemaTests(unittest.TestCase):
    def test_section_grain(self):
        s=contract(Path("explorer_detail/2024/RJ/votos_secao_brutos/zona_10.parquet"))
        self.assertIn("secao",s["keys"])
        self.assertIn("numero",s["keys"])
        self.assertNotIn("candidato_id",s["keys"])
    def test_registry_is_not_turn_based(self):
        s=contract(Path("tse/candidaturas/cadastro_2024_RJ.parquet"))
        self.assertIn("unidade_eleitoral",s["keys"])
        self.assertNotIn("turno",s["keys"])
    def test_csv_repeated_keys(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as c:
            p=Path(tmp)/"nacional.csv"
            p.write_text("ano,tipo,eleitores,fonte_url\n2024,Municipal,12,x\n2024,Municipal,12,x\n")
            r=inspect(c,p,Path(p.name))
            self.assertEqual(r["status"],"DIVERGENTE")
            self.assertEqual(r["controles"]["chaves_duplicadas"],1)
    def test_uncontracted_not_approved(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as c:
            p=Path(tmp)/"other.csv";p.write_text("a,b\n1,2\n")
            self.assertEqual(inspect(c,p,Path(p.name))["status"],"INVENTARIADO_SEM_CONTRATO")
    def test_missing_column(self):
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as c:
            p=Path(tmp)/"perfil.csv";p.write_text("ano,uf,dimensao,eleitores\n2024,RJ,raca,10\n")
            self.assertEqual(inspect(c,p,Path(p.name))["status"],"DIVERGENTE")
