import tempfile,unittest,json
from pathlib import Path
import duckdb
from schema_evidence import validate,drift_compatible,shapes
from section_semantics import explain_zero_sections
from audit_schema_contracts import inspect
from publish_detail_guard import publish
class RestructureTests(unittest.TestCase):
    def test_evidence_contract_not_fact_approval(self):
        with tempfile.TemporaryDirectory() as tmp,duckdb.connect() as c:
            p=Path(tmp)/"quality.csv"
            p.write_text("uf,codigo_tse,zona,observado,referencia\nRJ,60011,1,2,3\n")
            self.assertEqual(inspect(c,p,Path("sections/quality_2024.csv"))["status"],"CONTRATO_EVIDENCIA_OK")
            p.write_text("uf,codigo_tse,zona,observado\nRJ,60011,1,2\n")
            self.assertEqual(inspect(c,p,Path("sections/quality_2024.csv"))["status"],"DIVERGENTE")
    def test_versioned_drift(self):
        f="explorer_detail/ANO/UF/apuracao_secao.parquet"
        self.assertTrue(drift_compatible(f,[{"ano":"int64"},{"ano":"int64","nao_instaladas":"int64"}]))
        self.assertFalse(drift_compatible(f,[{"ano":"int64"},{"ano":"string","nao_instaladas":"int64"}]))
        f="results/manifest_ANO.json"
        self.assertTrue(drift_compatible(f,shapes(f)))
        self.assertFalse(drift_compatible(f,shapes(f)+[{"status":"str"}]))
    def test_sparse_zero_is_explained_not_fabricated(self):
        with duckdb.connect() as c:
            sec="(SELECT * FROM (VALUES (1,0,0,0,0,0),(2,1,0,0,0,0),(3,0,NULL,0,0,0),(4,0,0,0,0,0),(4,0,0,0,0,0)) t(k,comparecimento,brancos,nulos_brutos,nominais_brutos,legenda_bruta))"
            q="SELECT k,NULL::BIGINT observado,0 referencia,'SEM_VOTACAO' status FROM range(1,5) t(k)"
            sql=explain_zero_sections(q,sec,["k"],"SEM_VOTACAO")
            self.assertEqual(c.execute("SELECT k,observado,status FROM ("+sql+") ORDER BY k").fetchall(),[(1,None,"SEM_VOTOS_DECLARADOS"),(2,None,"SEM_VOTACAO"),(3,None,"SEM_VOTACAO"),(4,None,"SEM_VOTACAO")])
    def test_published_approval_requires_file(self):
        with tempfile.TemporaryDirectory() as t:
            a=Path(t)/"old";b=Path(t)/"new";a.mkdir();b.mkdir()
            (a/"manifest.json").write_text('{"componentes":{}}')
            (b/"manifest.json").write_text('{"componentes":{"apuracao_zona":{"status":"OK"}}}')
            self.assertFalse(publish(b,a))
            self.assertEqual(json.loads((a/"manifest.json").read_text()),{"componentes":{}})
