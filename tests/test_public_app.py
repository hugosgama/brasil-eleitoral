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
        a.selectbox(key='ix_region').select('Sudeste').run()
        a.selectbox(key='ix_uf').select('RJ').run()
        a.text_input(key='ix_mun_search').set_value('3304557').run()
        a.selectbox(key='ix_mun').select('I:3304557').run()
        self.assertFalse(a.exception)
        a.sidebar.radio[0].set_value('Perfil eleitoral').run()
        self.assertEqual(a.selectbox(key='ix_mun').value,'I:3304557')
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

    def test_integrated_territorial_drilldown(self):
        root=Path(__file__).resolve().parents[1]
        if not (root/'public_data/populacao.csv').exists(): self.skipTest('Sem Censo')
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=60).run()
        a.sidebar.radio[0].set_value('Exploração integrada').run()
        self.assertFalse(a.exception)
        a.selectbox(key='ix_region').select('Sudeste').run()
        self.assertFalse(a.exception)
        a.text_input(key='ix_state_search').set_value('rio de janeiro').run()
        a.selectbox(key='ix_uf').select('RJ').run()
        self.assertFalse(a.exception)
        a.text_input(key='ix_mun_search').set_value('3304557').run()
        a.selectbox(key='ix_mun').select('I:3304557').run()
        self.assertFalse(a.exception)
        self.assertTrue(any(m.label=='População residente (2022)' and m.value=='6.211.223' for m in a.metric))
        a.selectbox(key='ix_region').select('Sul').run()
        self.assertFalse(a.exception)
        self.assertEqual(a.selectbox(key='ix_uf').value,'Todos')
        self.assertEqual(a.selectbox(key='ix_mun').value,'Todos')

    def test_integrated_approved_voting(self):
        root=Path(__file__).resolve().parents[1]
        if not (root/'public_data/results/votos_uf_1994.parquet').exists(): self.skipTest('Sem votação publicada')
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=60).run()
        a.sidebar.radio[0].set_value('Exploração integrada').run()
        a.selectbox(key='ix_year').select(1994).run()
        self.assertFalse(a.exception)
        a.selectbox(key='ix_region').select('Sudeste').run()
        a.selectbox(key='ix_uf').select('RJ').run()
        self.assertFalse(a.exception)
        # Search by actual party/candidacy options, without fabricated names.
        party=a.selectbox(key='ix_party').options[1]
        a.text_input(key='ix_party_search').set_value(party).run()
        a.selectbox(key='ix_party').select(party).run()
        self.assertFalse(a.exception)
        candidate=a.selectbox(key='ix_candidate').options[1]
        a.text_input(key='ix_candidate_search').set_value(candidate.split(' · ')[0]).run()
        a.selectbox(key='ix_candidate').select(candidate).run()
        self.assertFalse(a.exception)
        self.assertTrue(any(m.label=='Votos selecionados' for m in a.metric))

    def test_zone_and_rio(self):
        root=Path(__file__).resolve().parents[1]
        if not (root/'public_data/zones/eleitorado_2024.csv').exists(): self.skipTest('Sem zonas publicadas')
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=60).run()
        a.sidebar.radio[0].set_value('Exploração integrada').run()
        a.selectbox(key='ix_year').select(2024).run()
        a.selectbox(key='ix_region').select('Sudeste').run()
        a.selectbox(key='ix_uf').select('RJ').run()
        a.selectbox(key='ix_mun').select('I:3304557').run()
        self.assertFalse(a.exception)
        self.assertTrue(len(a.selectbox(key='ix_zone').options)>1)
        a.selectbox(key='ix_zone').select_index(1).run()
        self.assertFalse(a.exception)
        self.assertTrue(len(a.selectbox(key='ix_section').options)>1)
        a.selectbox(key='ix_section').select_index(1).run()
        self.assertFalse(a.exception)
        self.assertNotEqual(a.selectbox(key='ix_section').value,'Todos')
        self.assertTrue(any(m.label=='População residente (2022)' and m.value=='—' for m in a.metric))
        a.sidebar.radio[0].set_value('Resultados eleitorais').run()
        self.assertFalse(a.exception)
        self.assertNotEqual(a.selectbox(key='ix_zone').value,'Todos')

    def test_round_context_persists(self):
        root=Path(__file__).resolve().parents[1]
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=60).run()
        a.sidebar.radio[0].set_value('Resultados eleitorais').run()
        a.selectbox(key='ix_round').select('2').run()
        self.assertFalse(a.exception)
        self.assertEqual(a.selectbox(key='ix_round').value,'2')
        a.sidebar.radio[0].set_value('Locais e seções').run()
        self.assertFalse(a.exception)
        self.assertEqual(a.selectbox(key='ix_round').value,'2')
        self.assertTrue(any('segundo turno ainda não publicados' in x.value for x in a.info))

    def test_reset_and_all_pages(self):
        root=Path(__file__).resolve().parents[1]
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=60).run()
        for page in ('Exploração integrada','Socioeconomia e violência','Locais e seções'):
            a.sidebar.radio[0].set_value(page).run()
            self.assertFalse(a.exception,page)
        a.selectbox(key='ix_region').select('Sudeste').run()
        a.selectbox(key='ix_uf').select('RJ').run()
        a.button(key='ix_reset').click().run()
        self.assertFalse(a.exception)
        self.assertEqual(a.selectbox(key='ix_region').value,'Todos')
        self.assertEqual(a.selectbox(key='ix_uf').value,'Todos')

    def test_published_rj_2024_first_round(self):
        root=Path(__file__).resolve().parents[1]
        if not (root/'public_data/explorer_detail/2024/RJ/manifest.json').exists():self.skipTest('Sem detalhe RJ publicado')
        a=AppTest.from_file(str(root/'public_app.py'),default_timeout=90)
        a.query_params.update({'pagina':'resultados','ano':'2024','uf':'RJ','turno':'1'})
        a.run()
        self.assertFalse(a.exception)
        self.assertEqual(a.selectbox(key='ix_uf').value,'RJ')
        self.assertEqual(a.selectbox(key='ix_year').value,2024)
        for label in ('Votos selecionados','Votos de legenda válidos','Votos brancos','Votos nulos (total oficial)','Abstenções (não compareceram)'):
            self.assertTrue(any(m.label==label and m.value!='—' for m in a.metric),label)
        self.assertTrue(len(a.selectbox(key='ix_party').options)>1)
        a.selectbox(key='ix_zone').select_index(1).run()
        self.assertFalse(a.exception)
        self.assertTrue(len(a.selectbox(key='ix_section').options)>1)
        a.selectbox(key='ix_section').select_index(1).run()
        self.assertFalse(a.exception)
        self.assertTrue(any(m.label=='Abstenções (não compareceram)' and m.value!='—' for m in a.metric))
