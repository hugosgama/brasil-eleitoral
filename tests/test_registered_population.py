import unittest
from reconcile import registered_electors
class RegisteredPopulationTest(unittest.TestCase):
    def test_total_is_distinct_from_eligible(self):
        self.assertEqual(registered_electors({'QT_ELEITOR_SECAO':'123','QT_ELEITOR_ELEICAO_FEDERAL':'118'}),123)
    def test_missing_total_not_replaced(self):
        with self.assertRaises(ValueError):registered_electors({'QT_ELEITOR_ELEICAO_FEDERAL':'118'})
