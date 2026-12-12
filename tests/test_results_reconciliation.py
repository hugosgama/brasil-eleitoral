import unittest, tempfile, zipfile
from pathlib import Path
import duckdb
from build_results import aggregate, COMMON, VOTES, DETAIL, MEAS, KEY

class ResultsReconciliationTest(unittest.TestCase):
    def test_leading_zero_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'v.zip'
            header=list((COMMON|VOTES).keys())
            row=['2024','0619','01','011','RJ','00120','TESTE','PREFEITO','123','CANDIDATO TESTE','TESTE','17']
            with zipfile.ZipFile(f,'w') as z: z.writestr('votacao_BRASIL.csv',';'.join(header)+'\n'+';'.join(row)+'\n')
            with duckdb.connect() as con:
                aggregate(con,f,'v',COMMON|VOTES,['votos'],2024)
                self.assertEqual(con.execute('SELECT eleicao,turno,cargo_id,codigo_tse,votos FROM v_gold').fetchone(),('619','1','11','120',17))

    def test_national_mirror_preserves_presidential(self):
        from build_results import files
        from pipeline import UF
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'v.zip'
            with zipfile.ZipFile(f,'w') as z:
                for uf in sorted(UF-{'ZZ'}): z.writestr(f'v_{uf}.csv','test')
                z.writestr('v_BR.csv','presidential')
                z.writestr('v_BRASIL.csv','consolidated')
            with zipfile.ZipFile(f) as z: self.assertEqual(files(z,2018),['v_BRASIL.csv'])
    def test_presidential_without_consolidated(self):
        from build_results import files
        from pipeline import UF
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'v.zip'
            with zipfile.ZipFile(f,'w') as z:
                for uf in sorted(UF-{'ZZ'}): z.writestr(f'v_{uf}.csv','test')
                z.writestr('v_BR.csv','presidential')
            with zipfile.ZipFile(f) as z:
                self.assertEqual(len(files(z,2018)),28)
                self.assertIn('v_BR.csv',files(z,2018))

    def test_missing_measure_not_summed_as_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'v.zip'
            header=list((COMMON|VOTES).keys())
            row=['2024','619','1','11','RJ','120','TESTE','PREFEITO','123','CANDIDATO TESTE','TESTE']
            with zipfile.ZipFile(f,'w') as z: z.writestr('v_BRASIL.csv',';'.join(header)+'\n'+';'.join(row+['17'])+'\n'+';'.join(row+['-1'])+'\n')
            with duckdb.connect() as con:
                audit={}
                aggregate(con,f,'v',COMMON|VOTES,['votos'],2024,audit)
                self.assertIsNone(con.execute('SELECT votos FROM v_gold').fetchone()[0])
                self.assertEqual(audit,{'v.votos.-1':1})
    def test_legacy_raw_mode(self):
        from build_results import candidate_mode
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'v.zip'
            with zipfile.ZipFile(f,'w') as z: z.writestr('v_BRASIL.csv','QT_VOTOS_NOMINAIS\n12\n')
            self.assertEqual(candidate_mode(f,2002),'brutos')

    def test_transit_is_not_a_state(self):
        from build_results import territorial_codes
        from pipeline import UF
        self.assertIn('VT',territorial_codes(2010))
        self.assertNotIn('VT',UF)
        self.assertNotIn('VT',territorial_codes(2024))
