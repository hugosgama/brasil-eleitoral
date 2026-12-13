import tempfile,unittest,zipfile
from pathlib import Path
import geopandas as gpd,pandas as pd
from shapely.geometry import Polygon
from audit_rio_locations import spatial_join
from audit_historical_layout import inspect_member
class ComplementaryAuditsTest(unittest.TestCase):
    def test_spatial_bridge_marks_outside(self):
        q=pd.DataFrame({'id':['a','b'],'latitude':[-22.9,-23.9],'longitude':[-43.2,-44.2]})
        a=gpd.GeoDataFrame({'bairro':['1'],'ra':['1'],'ap':['1']},geometry=[Polygon([(-43.3,-23),(-43.1,-23),(-43.1,-22.8),(-43.3,-22.8)])],crs=4326)
        r=spatial_join(q,a)
        self.assertEqual(r.status.tolist(),['OK_LOCAL_IPP','SEM_CORRESPONDENCIA_IPP'])
    def test_layout_inventory_no_person_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'a.zip'
            with zipfile.ZipFile(f,'w') as z:z.writestr('a.txt','ANO_ELEICAO;SG_UF;QT_VOTOS\n1933;RJ;12\n')
            with zipfile.ZipFile(f) as z:r=inspect_member(z,'a.txt')
            self.assertEqual(r['estado'],'CABECALHO_IDENTIFICADO')
            self.assertEqual(r['linhas'],1)
            self.assertEqual(r['campos'],['ANO_ELEICAO','SG_UF','QT_VOTOS'])
