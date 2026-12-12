import unittest
import pandas as pd
from reconcile_basedosdados import compare
class BDComparisonTest(unittest.TestCase):
    def test_full_join_and_normalized_keys(self):
        common={'ano':'2022','eleicao':'0544','turno':'01','uf':'RJ','codigo_tse':'00012','cargo_id':'1'}
        b=pd.DataFrame([{**common,'votos_bd':'20','linhas_bd':'2'},{**common,'codigo_tse':'13','votos_bd':'5','linhas_bd':'1'}])
        t=pd.DataFrame([{**common,'eleicao':'544','turno':'1','codigo_tse':'12','observado':'20','referencia':'20'},{**common,'codigo_tse':'14','observado':'9','referencia':'9'}])
        d=compare(b,t,'nominais_validos')
        self.assertEqual(d.status.value_counts().to_dict(),{'SEM_PAR':2,'IGUAL':1})
    def test_difference_is_preserved(self):
        key={'ano':'2022','eleicao':'544','turno':'1','uf':'RJ','codigo_tse':'12','cargo_id':'1'}
        d=compare(pd.DataFrame([{**key,'votos_bd':'7','linhas_bd':'2'}]),pd.DataFrame([{**key,'observado':'5','referencia':'7'}]),'nominais_validos')
        self.assertEqual(d.iloc[0].status,'DIVERGENTE')
        self.assertEqual(d.iloc[0].diferenca_bd_tse,2)
        self.assertEqual(d.iloc[0].diferenca_bd_apuracao,0)
