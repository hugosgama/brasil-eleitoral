import unittest,tempfile,json
from pathlib import Path
from national_coverage import expected_ufs,coverage,national_parts
class NationalCoverageTest(unittest.TestCase):
    def test_eligible(self):
        self.assertEqual(len(expected_ufs(2022)),27)
        self.assertEqual(len(expected_ufs(2024)),26)
        self.assertEqual(expected_ufs(2024,'Centro-Oeste'),{'GO','MT','MS'})
        self.assertFalse(expected_ufs(2024,'Exterior'))
    def test_missing_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);q=coverage(root)
            self.assertEqual(len(q),135)
            self.assertEqual(int(q.status.eq('NAO_APLICAVEL').sum()),2)
            self.assertEqual(int(q.status.eq('PENDENTE').sum()),133)
            d,v,p=national_parts(root,2024,'Todos')
            self.assertTrue(d.empty and v.empty and p.empty)
    def test_partial_national_not_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'national_detail/2024';p.mkdir(parents=True)
            (p/'manifest.json').write_text(json.dumps({'componentes':{'apuracao':{'ufs':['RJ']},'votos':{'ufs':['RJ']}}}))
            d,v,party=national_parts(root,2024,'Sudeste')
            self.assertTrue(d.empty and v.empty and party.empty)
