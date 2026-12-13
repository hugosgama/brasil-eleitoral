import tempfile,unittest
from pathlib import Path
from build_medallion import classify,build,quality
class MedallionTests(unittest.TestCase):
    def test_source_semantics(self):
        self.assertEqual(classify("explorer_detail/2024/RJ/votos_secao_brutos/zona_10.parquet")["layer"],"silver")
        self.assertEqual(classify("explorer_detail/2024/RJ/candidatos_zona.parquet")["layer"],"gold")
        self.assertEqual(classify("tse/candidaturas/cadastro_2024_RJ.parquet")["layer"],"silver")
        self.assertEqual(classify("tse/candidaturas/resumo_2024.csv")["layer"],"gold")
        self.assertEqual(classify("govbr/recursos_quarentena.csv")["layer"],"governanca")
        self.assertEqual(classify("results/quality_2024.csv")["layer"],"governanca")
    def test_unknown(self):
        with self.assertRaises(ValueError):classify("novo.csv")
    def test_materialize_without_copy(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/"public_data";source.mkdir()
            p=source/"nacional.csv";p.write_text("ano,eleitores\n2024,10\n")
            out=root/"lake";m=build(source,out,materialize=True)
            link=out/"gold/fato_eleitorado_nacional/nacional.csv"
            self.assertTrue(link.is_symlink());self.assertEqual(link.resolve(),p.resolve())
            self.assertEqual(m["arquivos_publicados"],1)
            self.assertTrue(p.exists())

    def test_manifest_list(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'maps').mkdir()
            (root/'maps/manifest.json').write_text('[{"arquivo":"RJ_Municipios_2022.geojson","sha256":"abc"}]')
            p=Path('maps/RJ_Municipios_2022.geojson')
            self.assertEqual(quality(p,classify(p),root)[0],'INVENTARIADO_COM_HASH')

    def test_manifest_list_exact_reference(self):
        import json
        from build_medallion import quality
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/"maps").mkdir()
            p=Path("maps/BR_UF_2022.geojson")
            (root/"maps/manifest.json").write_text(json.dumps([{"arquivo":p.name,"sha256":"x"}]))
            self.assertEqual(quality(p,classify(p),root),("INVENTARIADO_COM_HASH","maps/manifest.json"))

    def test_manifest_list_missing_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/"maps").mkdir()
            p=Path("maps/BR_UF_2022.geojson")
            (root/"maps/manifest.json").write_text('[{"arquivo":"BR_UF_2022.geojson"}]')
            self.assertEqual(quality(p,classify(p),root)[0],"CONSULTAR_MANIFESTO_LISTA")
    def test_duckdb_materialization(self):
        import duckdb
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/"public";source.mkdir()
            (source/"nacional.csv").write_text("ano,eleitores\n2024,10\n")
            db=root/"catalog.duckdb"
            result=build(source,root/"out",db=db)
            self.assertEqual(result["status_views"],"OK")
            with duckdb.connect(str(db),read_only=True) as c:
                self.assertEqual(c.execute("SELECT eleitores FROM gold.fato_eleitorado_nacional").fetchone()[0],"10")
