import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

class DashboardTest(unittest.TestCase):
    def test_navigation(self):
        a=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'public_app.py'),default_timeout=45).run()
        self.assertFalse(a.exception)
        self.assertEqual(a.title[0].value,'Brasil Eleitoral')
        self.assertTrue(any(m.label=='Eleitores aptos' for m in a.metric))
        a.selectbox[0].select('Municipal').run()
        self.assertFalse(a.exception)
        self.assertEqual(a.selectbox[1].value,2024)
        for page in ('Perfil eleitoral','Censo e territórios','Rio de Janeiro','Fontes e qualidade'):
            a.sidebar.radio[0].set_value(page).run()
            self.assertFalse(a.exception, page)
        a.sidebar.radio[0].set_value('Censo e territórios').run()
        if a.selectbox:
            a.selectbox[0].select('Sudeste').run()
            self.assertFalse(a.exception)
            a.selectbox[1].select('Rio de Janeiro').run()
            self.assertFalse(a.exception)
            a.text_input[0].set_value('3304557').run()
            self.assertFalse(a.exception)
