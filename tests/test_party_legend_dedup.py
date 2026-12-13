import unittest
import duckdb
from build_explorer_detail import agg_party
COLS='ano,eleicao,turno,cargo_id,uf,codigo_tse,zona,numero_partido,municipio,cargo,partido,nominais_validos,legenda_validos'
def con(rows):
    c=duckdb.connect()
    c.execute(f"CREATE TABLE pz ({COLS.replace(',',' VARCHAR,').replace('VARCHAR,','VARCHAR,')} VARCHAR)")
    c.execute('DROP TABLE pz')
    vals=','.join('('+','.join(repr(v) for v in r)+')' for r in rows)
    c.execute(f"CREATE TABLE pz AS SELECT * FROM (VALUES {vals}) t({COLS})")
    return c
BASE=(2018,297,1,6,'AM',2550,2)
class PartyLegendTest(unittest.TestCase):
    def test_isolated_plus_coalition_counts_legend_once(self):
        c=con([BASE+(12,'MANAUS','Dep','PDT',1199,196),BASE+(12,'MANAUS','Dep','PDT',0,196),BASE+(13,'MANAUS','Dep','PT',500,40)])
        agg_party(c,True)
        r=dict(c.execute('SELECT numero_partido,legenda_validos FROM party').fetchall())
        self.assertEqual(r,{12:196,13:40})
        self.assertEqual(c.execute('SELECT SUM(nominais_validos) FROM party').fetchone()[0],1699)
    def test_default_sums_rows(self):
        c=con([BASE+(12,'MANAUS','Dep','PDT',1199,196),BASE+(12,'MANAUS','Dep','PDT',0,196)])
        agg_party(c,False)
        self.assertEqual(c.execute('SELECT legenda_validos FROM party').fetchone()[0],392)
    def test_distinct_legend_values_are_summed(self):
        c=con([BASE+(12,'MANAUS','Dep','PDT',1199,196),BASE+(12,'MANAUS','Dep','PDT',0,50)])
        agg_party(c,True)
        self.assertEqual(c.execute('SELECT legenda_validos FROM party').fetchone()[0],246)
    def test_two_nominal_rows_are_summed(self):
        c=con([BASE+(12,'MANAUS','Dep','PDT',10,196),BASE+(12,'MANAUS','Dep','PDT',20,196)])
        agg_party(c,True)
        self.assertEqual(c.execute('SELECT legenda_validos FROM party').fetchone()[0],392)
