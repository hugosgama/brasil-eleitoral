import unittest
import pandas as pd
from build_rj_open_data import compare_level,valid_url
class RJOpenDataTest(unittest.TestCase):
    def test_hierarchy_and_versions(self):
        ref=pd.DataFrame([{'codigo':'001','ap':'1','ra':'2'},{'codigo':'002','ap':'1','ra':'2'}])
        features=[{'properties':{'codbairro':'001','area_plane':'1','codra':2}},{'properties':{'codbairro':'003','area_plane':'2','codra':3}}]
        q=compare_level('bairro',features,ref)
        self.assertEqual([r['status'] for r in q],['OK_CODIGO_HIERARQUIA','AUSENTE_ATUAL','NOVO_OU_AUSENTE_2022'])
    def test_urls(self):
        self.assertTrue(valid_url('https://dadosabertos.rj.gov.br/dataset/isp-divisao-territorial'))
        self.assertFalse(valid_url('file:///etc/passwd'))
