import unittest
import pandas as pd
from election_result_panel import section_options,section_scope
class SectionFilterTest(unittest.TestCase):
    def test_composite_identity(self):
        d=pd.DataFrame({'codigo_tse':['60011','60011','123'],'zona':['001','2','1'],'secao':[1,1,1],'municipio':['A','A','B']})
        self.assertEqual(len(section_options(d)),3)
        self.assertEqual(len(section_scope(d,'60011 / 1 / 1')),1)
        self.assertEqual(len(section_scope(d,'Todos')),3)
    def test_absent_section_is_not_zone(self):
        self.assertTrue(section_scope(pd.DataFrame({'codigo_tse':['60011'],'zona':['1']}),'60011 / 1 / 1').empty)
