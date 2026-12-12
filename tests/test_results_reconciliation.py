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
