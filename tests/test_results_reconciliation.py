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

    def test_export_creates_expected_files_and_keeps_turns(self):
        from build_results import export_approved
        with tempfile.TemporaryDirectory() as tmp, duckdb.connect() as con:
            out=Path(tmp)
            con.execute("""CREATE TABLE v_gold AS SELECT '2022' ano,'544' eleicao,turno,'1' cargo_id,'PRESIDENTE' cargo,'RJ' uf,'120' codigo_tse,'TESTE' municipio,'P' partido,'123' candidato_id,'C' candidato,17::BIGINT votos FROM (VALUES ('1'),('2')) t(turno)""")
            con.execute("CREATE TABLE d_gold AS SELECT ano,eleicao,turno,cargo_id,cargo,uf,codigo_tse,municipio,"+','.join("17::BIGINT AS "+m for m in MEAS)+" FROM v_gold")
            files=export_approved(con,out,2022,{'RJ'})
            self.assertEqual({x['arquivo'] for x in files},{'votos_2022_RJ.parquet','apuracao_2022_RJ.parquet','votos_uf_2022.parquet','apuracao_uf_2022.parquet'})
            self.assertTrue(all(x['linhas']==2 and x['bytes']>0 and len(x['sha256'])==64 for x in files))
            self.assertEqual(con.read_parquet(str(out/'votos_2022_RJ.parquet')).project('turno').distinct().order('turno').fetchall(),[('1',),('2',)])
