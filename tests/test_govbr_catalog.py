import unittest
from catalog_govbr import normalize,page_rows
class GovbrTest(unittest.TestCase):
    def test_valid_metadata(self):
        r=normalize({'id':'123','titulo':'Eleitorado','nome':'eleitorado','organizacao':{'nome':'TSE'}},'eleitorado')
        self.assertEqual(r['situacao'],'CATALOGADO_API')
        self.assertEqual(r['orgao'],'TSE')
    def test_invalid_schema(self):
        with self.assertRaises(ValueError):page_rows({'error':'403'})
        with self.assertRaises(ValueError):normalize({'id':'123'},'eleitorado')
