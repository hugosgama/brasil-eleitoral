import unittest
import pandas as pd
from visual_explorer import composition,age_order
class DistributionTest(unittest.TestCase):
    def test_remainder_preserves_totals(self):
        d=pd.DataFrame({'nome':['A','B','C','D'],'votos':[50,30,15,5]})
        q=composition(d,'nome','votos',2)
        self.assertEqual(q.votos.sum(),100)
        self.assertEqual(q.loc[q.nome=='Demais categorias','votos'].iloc[0],20)
        self.assertAlmostEqual(q.participacao.sum(),100)
    def test_duplicate_labels_are_aggregated(self):
        q=composition(pd.DataFrame({'nome':['A','A','B'],'votos':[10,20,30]}),'nome','votos')
        self.assertEqual(len(q),2)
        self.assertEqual(q.votos.sum(),60)
    def test_age_order(self):
        self.assertEqual(sorted(['100 anos ou mais','16 anos','Não informado','70 a 74 anos'],key=age_order),['16 anos','70 a 74 anos','100 anos ou mais','Não informado'])
