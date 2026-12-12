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
        for page in ('Resultados eleitorais','Acervo histórico','Perfil eleitoral','Censo e territórios','Rio de Janeiro','Fontes e qualidade'):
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

    def test_historical_catalog(self):
        root=Path(__file__).resolve().parents[1]
        if not (root/'public_data/historico/cobertura_tse.csv').exists():
            self.skipTest('Catálogo não publicado neste checkout')
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=45).run()
        self.assertFalse(a.exception)
        self.assertTrue(any(m.label=='Anos catalogados' for m in a.metric))
        a.sidebar.radio[0].set_value('Acervo histórico').run()
        self.assertFalse(a.exception)
        a.selectbox(key='history_year').select(1933).run()
        self.assertFalse(a.exception)
        a.selectbox(key='history_group').select('resultados').run()
        self.assertFalse(a.exception)
        self.assertTrue(any(m.label=='ZIPs históricos íntegros' for m in a.metric))
