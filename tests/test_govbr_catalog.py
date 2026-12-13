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

    def test_auth_header(self):
        from unittest.mock import patch,MagicMock
        from catalog_govbr import get
        import io
        with patch('catalog_govbr.urlopen') as call:
            call.return_value.__enter__.return_value=io.BytesIO(b'[]')
            self.assertEqual(get('https://dados.gov.br/test','fixture-key'),[])
            req=call.call_args.args[0]
            self.assertEqual(req.get_header('Chave-api-dados-abertos'),'fixture-key')
            self.assertIsNone(req.get_header('Authorization'))

    def test_resources(self):
        from catalog_govbr import resource_rows
        dataset={'id':'1','titulo':'Resultados'}
        r=resource_rows(dataset,{'recursos':[{'titulo':'CSV','link':'https://example.org/a.zip','formato':'CSV'}]})
        self.assertEqual(r[0]['situacao'],'RECURSO_CATALOGADO_NAO_BAIXADO')
        with self.assertRaises(ValueError):
            resource_rows(dataset,{'recursos':[{'titulo':'CSV','link':'file:///etc/passwd'}]})

    def test_quarantine_preserves_valid_siblings(self):
        from catalog_govbr import resource_rows
        q=[]
        r=resource_rows({'id':'1','titulo':'Resultados'},{'recursos':[{'titulo':'A','link':'https://example.org/a.zip'},{'titulo':'B','link':'file:///x'}]},q)
        self.assertEqual(len(r),1)
        self.assertEqual(len(q),1)
        self.assertEqual(q[0]['posicao'],1)
