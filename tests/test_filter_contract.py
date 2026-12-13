import unittest
import pandas as pd
from filter_contract import *
class FilterContractTest(unittest.TestCase):
    def setUp(self):
        base=dict(ano=2022,eleicao=544,turno=1,cargo_id=1,uf='RJ')
        self.v=pd.DataFrame([base|dict(codigo_tse=60011,candidato_id=1,partido='A',candidato='Um',votos=7),base|dict(codigo_tse=60011,candidato_id=2,partido='B',candidato='Dois',votos=3)])
        self.d=pd.DataFrame([base|dict(codigo_tse='60011',nominais_validos=10)])
    def test_denominator_conservation(self):
        self.assertEqual(vote_contract(self.v,self.d)['status'],'OK')
        q=filtered_votes(self.v,'A','1')
        p,c=election_breakdown(q)
        self.assertEqual(complete_sum(p,'votos'),7)
        self.assertEqual(complete_sum(c,'votos'),7)
        self.assertEqual(complete_sum(self.d,'nominais_validos'),10)
    def test_missing_grain(self):
        self.assertEqual(vote_contract(self.v,self.d.drop(columns='codigo_tse'))['status'],'GRAO_INCOMPATIVEL')
    def test_different_turn(self):
        d=self.d.assign(turno=2)
        self.assertEqual(vote_contract(self.v,d)['status'],'DIVERGENTE')
        self.assertTrue(select_vote(d,'1').empty)
    def test_duplicate_detail(self):
        self.assertEqual(vote_contract(self.v,pd.concat([self.d,self.d]))['status'],'APURACAO_DUPLICADA')
    def test_missing_or_negative(self):
        self.assertEqual(vote_contract(self.v.assign(votos=-1),self.d)['status'],'MEDIDA_INVALIDA')
    def test_crosswalk_conflict_and_uf(self):
        w=pd.DataFrame([('RJ','060011','3304557'),('RJ','060011','3301009'),('SP','60011','3550308')],columns=['uf','codigo_tse','codigo_ibge'])
        self.assertTrue(municipal_scope(self.v,'I:3304557',w).empty)
        self.assertTrue(municipal_scope(self.v,'I:3550308',w).empty)
        self.assertEqual(len(municipal_scope(self.v,'I:3304557',w.iloc[:1])),2)
    def test_missing_zero_and_nonzero(self):
        self.assertEqual(vote_contract(self.v,pd.concat([self.d,self.d.assign(codigo_tse='1',nominais_validos=0)]))['status'],'OK')
        self.assertEqual(vote_contract(self.v,pd.concat([self.d,self.d.assign(codigo_tse='1',nominais_validos=1)]))['status'],'DIVERGENTE')

    def test_actual_rj_snapshot(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/'public_data/results'
        for year in (1994,2022):
            vp=root/f'votos_{year}_RJ.parquet';dp=root/f'apuracao_{year}_RJ.parquet'
            if not vp.exists() or not dp.exists():continue
            v=pd.read_parquet(vp);d=pd.read_parquet(dp)
            for k in d[['turno','eleicao','cargo_id']].drop_duplicates().itertuples(index=False):
                x=select_vote(v,k.turno,k.eleicao,k.cargo_id)
                y=select_vote(d,k.turno,k.eleicao,k.cargo_id)
                if x.empty and complete_sum(y,'nominais_validos')==0:continue
                self.assertEqual(vote_contract(x,y)['status'],'OK',(year,k))
