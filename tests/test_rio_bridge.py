import unittest
import pandas as pd
from rio_bridge import electorate_by_area, votes_by_area, RIO_TSE
BRIDGE=pd.DataFrame({'zona':[1,1,2],'secao':[10,11,20],'bairro':['133','137','133'],'ra':['24','33','24'],'ap':['4','5','4']})
class RioBridgeTest(unittest.TestCase):
    def test_electorate_conserves_total_and_flags_missing(self):
        s=pd.DataFrame({'codigo_tse':[str(RIO_TSE)]*4+['58009'],'zona':['1','1','2','3','1'],'secao':['10','11','20','30','10'],'local':['1']*5,'eleitores':[100,200,50,7,999]})
        q,total,missing=electorate_by_area(s,BRIDGE,'bairro')
        self.assertEqual(total,357);self.assertEqual(missing,1)
        self.assertEqual(int(q.valor.sum()),357)
        self.assertEqual(dict(zip(q.chave,q.valor)),{'133':150,'137':200,'Sem área':7})
    def test_votes_keep_unbridged_sections(self):
        v=pd.DataFrame({'zona':[1,1,2,9],'secao':[10,10,20,99],'votos':[5,6,7,8]})
        q=votes_by_area(v,BRIDGE,'ap')
        self.assertEqual(int(q.valor.sum()),26)
        self.assertEqual(dict(zip(q.chave,q.valor)),{'4':18,'Sem área':8})
