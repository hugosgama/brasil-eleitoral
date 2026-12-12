"""Dimensão municipal oficial para os códigos presentes no Censo 2022."""
from pathlib import Path
from urllib.request import urlopen,Request
import json,csv,hashlib
ROOT=Path(__file__).resolve().parent
URL='https://servicodados.ibge.gov.br/api/v1/localidades/municipios'
def build():
    target=ROOT/'public_data'
    with (target/'populacao.csv').open(encoding='utf-8',newline='') as f:
        codes={r['territorio'] for r in csv.DictReader(f)}
    with urlopen(Request(URL,headers={'User-Agent':'BrasilEleitoral/2.0'}),timeout=60) as response:
        raw=response.read()
    data=json.loads(raw)
    names={str(r['id']):r['nome'] for r in data}
    missing=codes-names.keys()
    if missing: raise ValueError(f'Códigos históricos não encontrados: {sorted(missing)}')
    with (target/'municipios.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['codigo_ibge','municipio','fonte','sha256'])
        for code in sorted(codes): w.writerow([code,names[code],URL,hashlib.sha256(raw).hexdigest()])
    print(f'Dimensão municipal: {len(codes)} códigos reconciliados')
if __name__=='__main__': build()
