import sqlite3,tempfile,unittest,zipfile
from pathlib import Path
import pipeline as p

class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.c=p.connect(self.root)
    def tearDown(self): self.c.close();self.temp.cleanup()
    def profile(self,rows):
        f=self.root/'perfil.csv'
        f.write_text('ANO_ELEICAO;SG_UF;CD_MUNICIPIO;NM_MUNICIPIO;NR_ZONA;DS_GENERO;DS_FAIXA_ETARIA;DS_GRAU_ESCOLARIDADE;QT_ELEITORES_PERFIL\n'+rows,encoding='latin-1')
        return f
    def row(self): return '2024;RJ;60011;RIO DE JANEIRO;1;FEMININO;25 A 29;SUPERIOR;10\n'
    def test_seed_idempotent(self):
        for _ in range(2): p.ingest(self.c,self.root,p.ROOT/'data/seed/eleitorado_nacional.csv','nacional',0,'TSE')
        p.gold(self.c,self.root)
        with sqlite3.connect(self.root/'data/gold/eleitoral.sqlite') as g:
            self.assertEqual(g.execute('SELECT COUNT(*) FROM gold_nacional').fetchone()[0],5)
    def test_profile_and_rollback(self):
        p.ingest(self.c,self.root,self.profile(self.row()),'perfil',2024,'fixture')
        p.gold(self.c,self.root)
        self.assertEqual(self.c.execute('SELECT SUM(eleitores) FROM gold_perfil').fetchone()[0],10)
        self.assertEqual(self.c.execute('SELECT raca FROM gold_perfil').fetchone()[0],'NÃO INFORMADO')
        with self.assertRaises(ValueError): p.ingest(self.c,self.root,self.profile(self.row().replace(';10',';-1')),'perfil',2024,'fixture')
        self.assertEqual(self.c.execute('SELECT SUM(eleitores) FROM silver_perfil').fetchone()[0],10)
    def test_duplicate_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError): p.ingest(self.c,self.root,self.profile(self.row()*2),'perfil',2024,'fixture')
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM silver_perfil').fetchone()[0],0)
    def test_zip_prefer_uf(self):
        f=self.root/'dados.zip'
        with zipfile.ZipFile(f,'w') as z:
            z.writestr('perfil_BRASIL.csv','A;B\n1;2\n');z.writestr('perfil_RJ.csv','A;B\n1;2\n')
        self.assertEqual(len(list(p.read_rows(f,'perfil'))),1)
    def test_votes(self):
        f=self.root/'votos.csv'
        f.write_text('ANO_ELEICAO;CD_ELEICAO;NR_TURNO;SG_UF;CD_MUNICIPIO;NM_MUNICIPIO;NR_ZONA;DS_CARGO;SQ_CANDIDATO;NM_URNA_CANDIDATO;SG_PARTIDO;QT_VOTOS_NOMINAIS\n2024;1;1;RJ;60011;RIO DE JANEIRO;1;PREFEITO;100;TESTE;TESTE;25\n',encoding='latin-1')
        p.ingest(self.c,self.root,f,'votos',2024,'fixture');p.gold(self.c,self.root)
        self.assertEqual(self.c.execute('SELECT SUM(votos) FROM gold_votos').fetchone()[0],25)
    def test_reference(self):
        f=self.root/'ref.csv';f.write_text('ano,territorio,indicador,valor,referencia\n2024,BRASIL,TESTE,12,fixture\n')
        p.ingest(self.c,self.root,f,'FGV',2024,'fixture');p.gold(self.c,self.root)
        self.assertEqual(self.c.execute('SELECT valor FROM gold_referencia').fetchone()[0],12)
if __name__=='__main__': unittest.main()
