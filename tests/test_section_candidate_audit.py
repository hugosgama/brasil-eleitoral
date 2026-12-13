import tempfile,unittest
from pathlib import Path
import duckdb
from audit_section_candidate import audit

class SectionCandidateAuditTest(unittest.TestCase):
    def run_case(self,extra_section=None,extra_registry=None,expected_total=13,second_candidate=False,technical=0,year=2024,null_total=0):
        with tempfile.TemporaryDirectory() as tmp,duckdb.connect() as c:
            c.execute("CREATE TABLE registry(ano VARCHAR,eleicao VARCHAR,cargo_id VARCHAR,uf VARCHAR,unidade_eleitoral VARCHAR,candidato_id VARCHAR,numero VARCHAR,numero_partido VARCHAR)")
            c.execute("INSERT INTO registry VALUES ('2024','619','13','RJ','60011','100','12345','12')")
            if extra_registry:c.execute("INSERT INTO registry VALUES (?,?,?,?,?,?,?,?)",extra_registry)
            c.execute('CREATE TABLE party_registry AS SELECT DISTINCT ano,numero_partido FROM registry')
            common="ano BIGINT,eleicao BIGINT,turno BIGINT,cargo BIGINT,uf VARCHAR,municipio BIGINT,zona BIGINT"
            c.execute(f"CREATE TABLE vz({common},numero BIGINT,candidato_id BIGINT,brutos BIGINT,validos BIGINT)")
            c.execute("INSERT INTO vz VALUES (2024,619,1,13,'RJ',60011,1,12345,100,10,10)")
            c.execute(f"CREATE TABLE dz({common},nominais BIGINT,total_votos BIGINT,nulos_tecnicos BIGINT,anulados BIGINT,subjudice BIGINT,nulos_total BIGINT,secoes_principais BIGINT)")
            c.execute("INSERT INTO dz VALUES (2024,619,1,13,'RJ',60011,1,10,?,?,0,0,?,1)",[expected_total,technical,null_total])
            c.execute(f"CREATE TABLE sv({common},secao BIGINT,numero BIGINT,sec_candidato_id BIGINT,nome_votavel VARCHAR,votos BIGINT)")
            c.execute("INSERT INTO sv VALUES (2024,619,1,13,'RJ',60011,1,1,12345,100,'CANDIDATO A',10),(2024,619,1,13,'RJ',60011,1,1,95,-1,'Voto em branco',1),(2024,619,1,13,'RJ',60011,1,1,12,-1,'PARTIDO',2)")
            if extra_section:c.execute("INSERT INTO sv VALUES (2024,619,1,13,'RJ',60011,1,1,?,?,?,?)",extra_section)
            if second_candidate:
                c.execute("INSERT INTO vz VALUES (2024,619,1,13,'RJ',60011,1,12345,200,0,0)")
                c.execute("INSERT INTO registry VALUES ('2024','619','13','RJ','60011','200','12345','12')")
            return audit(c,year,'RJ',Path(tmp))
    def test_nominal_special_and_party_conservation(self):
        m=self.run_case()
        self.assertEqual(m['status'],'OK_COMPARACOES')
        self.assertEqual(m['chaves_por_status'],{'OK':1,'NAO_NOMINAL':2})
        self.assertEqual(m['pendencias_total_votos_zona'],0)
    def test_unmatched_known_candidate_is_not_silently_approved(self):
        m=self.run_case((54321,200,'OUTRO CANDIDATO',4),('2024','619','13','RJ','60011','200','54321','54'),17)
        self.assertEqual(m['status'],'DIVERGENTE')
        self.assertEqual(m['chaves_por_status']['CADASTRADO_SEM_TOTALIZACAO'],1)
        self.assertEqual(m['pendencias_total_votos_zona'],0)
    def test_wrong_candidate_id_is_not_matched_by_number(self):
        m=self.run_case((12345,999,'OUTRO',2),expected_total=15)
        self.assertEqual(m['status'],'DIVERGENTE')
        self.assertEqual(m['chaves_por_status']['ID_SECAO_SEM_REFERENCIA'],1)
    def test_total_difference_blocks_approval(self):
        m=self.run_case(expected_total=14)
        self.assertEqual(m['status'],'DIVERGENTE')
        self.assertEqual(m['pendencias_total_votos_zona'],1)
    def test_unknown_two_digit_number_not_automatically_party(self):
        m=self.run_case((88,-1,'DESCONHECIDO',3),expected_total=16)
        self.assertEqual(m['chaves_por_status']['VOTAVEL_SEM_IDENTIFICACAO'],1)
        self.assertEqual(m['status'],'DIVERGENTE')
    def test_negative_measure_blocks_approval(self):
        m=self.run_case((98,-1,'VOTO ANULADO',-1))
        self.assertEqual(m['linhas_secao_invalidas'],1)
        self.assertEqual(m['status'],'DIVERGENTE')
    def test_technical_nulls_only_resolved_at_exact_zone_total(self):
        args=((54321,200,'OUTRO CANDIDATO',4),('2024','619','13','RJ','60011','200','54321','54'))
        m=self.run_case(*args,expected_total=17,technical=4)
        self.assertEqual(m['status'],'OK_COMPARACOES')
        self.assertEqual(m['chaves_nulos_tecnicos_conciliados'],1)
        self.assertEqual(m['pendencias_nulos_tecnicos_zona'],0)
        m=self.run_case(*args,expected_total=17,technical=5)
        self.assertEqual(m['status'],'DIVERGENTE')
        self.assertEqual(m['chaves_nulos_tecnicos_conciliados'],0)
        self.assertEqual(m['pendencias_nulos_tecnicos_zona'],1)
    def test_historical_null_balance_is_not_technical_identity(self):
        args=((54321,200,'OUTRO CANDIDATO',4),('2024','619','13','RJ','60011','200','54321','54'))
        m=self.run_case(*args,expected_total=17,technical=0,year=2020,null_total=4)
        self.assertEqual(m['status'],'OK_AGREGADO_HISTORICO')
        self.assertEqual(m['chaves_nulos_agregados_historicos'],1)
        self.assertEqual(m['pendencias_nulos_nao_explicados'],0)
        self.assertEqual(m['pendencias_nulos_tecnicos_zona'],1)
        m=self.run_case(*args,expected_total=17,technical=0,year=2020,null_total=3)
        self.assertEqual(m['status'],'DIVERGENTE')
