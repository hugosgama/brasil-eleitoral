import tempfile,unittest
from pathlib import Path
from publish_reconciliation import run,rows,write,approved,validate_facts
class PublishReconciliationTest(unittest.TestCase):
    def report(self):
        return [dict(fonte="TSE",ano="2024",nivel=l,uf="RJ" if l!="brasil" else "",codigo="60011" if l=="municipio" else "RJ" if l=="uf" else "BR",teste=t,observado="10",referencia="10",status="OK") for l,t in (("brasil","perfil_vs_total_oficial"),("brasil","perfil_vs_locais_votacao"),("uf","perfil_vs_locais_votacao"),("municipio","perfil_vs_locais_votacao"))]
    def test_preserve_previous_on_source_failure(self):
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/"attempt";out=Path(t)/"public";src.mkdir()
            report=self.report();old=out/"reconciliation"/"tse_2024.csv"
            write(old,report,list(report[0]))
            bad=[dict(r,status="SEM_REFERENCIA") for r in report];write(src/"tse_2024.csv",bad,list(bad[0]))
            result=run(src,out)
            self.assertIn(("TSE",2024,False),result)
            self.assertTrue(approved(rows(old),"TSE"))
    def test_margin_and_key_required(self):
        m=[dict(ano="2024",uf="RJ",codigo_tse="60011",municipio="RIO",eleitores="10")]
        p=[dict(ano="2024",uf="RJ",dimensao=d,categoria="A",eleitores="10") for d in ("genero","idade","escolaridade","raca")]
        self.assertTrue(validate_facts(self.report(),m,p,2024))
        self.assertFalse(validate_facts(self.report(),m,p[:-1],2024))
        self.assertFalse(validate_facts(self.report(),m+m,p,2024))
