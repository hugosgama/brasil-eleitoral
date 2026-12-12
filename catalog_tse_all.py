"""Full official resource inventory, separate from the historical annual index."""
import csv,json,re,unicodedata
from pathlib import Path
from urllib.parse import urlencode,urlparse
from urllib.request import Request,urlopen
from collections import Counter
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'tse'
API='https://dadosabertos.tse.jus.br/api/3/action/package_search'
def normalized(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if not unicodedata.combining(c))
def classify(title,name,url):
    s=normalized(title+' '+name+' '+url)
    for pattern,kind in [
        ('boletim de urna|boletim_urna','boletim_urna'),('correspondencias esperadas','correspondencias_urna'),
        ('arquivos transmitidos|logs do sistema','auditoria_urna'),
        ('votacao_candidato_munzona','votos_candidato_municipio_zona'),('votacao_partido_munzona','votos_partido_municipio_zona'),
        ('detalhe_votacao_munzona','apuracao_municipio_zona'),('detalhe_votacao_secao','apuracao_secao'),
        ('votacao_secao','votos_secao'),('eleitorado_locais_votacao','locais_votacao'),
        ('perfil_eleitorado_secao','perfil_secao'),('perfil_eleitorado','perfil_eleitorado'),
        ('comparecimento|abstencao','comparecimento'),('consulta_cand_','candidaturas'),
        ('consulta_vagas','vagas'),('coligacao','coligacoes'),('prestacao de contas|prestacao_contas','contas'),
        ('transferencia do eleitorado','transferencia'),('municipio_tse_ibge','diretorio_territorial')]:
        if re.search(pattern,s):return kind
    return 'outros'
def turn_hint(title,name):
    s=normalized(title+' '+name)
    a=bool(re.search(r'\b1\s*[º°o]?\s*(?:e\s*2\s*[º°o]?\s*)?turno|\bprimeiro turno',s))
    b=bool(re.search(r'\b2\s*[º°o]?\s*turno|\bsegundo turno',s))
    return '1 e 2' if a and b else '1' if a else '2' if b else 'LER_ARQUIVO'
def run():
    OUT.mkdir(parents=True,exist_ok=True)
    rows=[];seen=set();start=0;packages=set()
    while True:
        url=API+'?'+urlencode({'rows':100,'start':start,'sort':'name asc'})
        with urlopen(Request(url,headers={'User-Agent':'BrasilEleitoral/4.0'}),timeout=90) as r:data=json.load(r)
        if not data.get('success'):raise ValueError('Falha CKAN')
        result=data['result'];items=result['results']
        if not items and start<result['count']:raise ValueError('Paginação incompleta')
        for d in items:
            if d['id'] in packages:raise ValueError('Pacote repetido na paginação')
            packages.add(d['id']);title=d['title'];years=sorted(set(re.findall(r'\b(?:18|19|20)\d{2}\b',title)))
            for r in d.get('resources',[]):
                if r['id'] in seen:continue
                seen.add(r['id']);name=r.get('name','');url=r.get('url','')
                rows.append(dict(ano=years[0] if len(years)==1 else '',dataset=title,recurso=name,tipo=classify(title,name,url),turno_catalogo=turn_hint(title,name),suplementar='SIM' if 'suplementar' in normalized(title) else 'NAO_IDENTIFICADO',formato=r.get('format',''),url=url,pagina='https://dadosabertos.tse.jus.br/dataset/'+d['name'],id_recurso=r['id'],atualizado=r.get('last_modified') or d.get('metadata_modified',''),status='CATALOGADO'))
        start+=len(items)
        if start>=result['count']:break
    if not rows or len(packages)!=result['count']:raise ValueError('Cobertura incompleta')
    with (OUT/'catalogo_integral.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    m={'status':'CATALOGADO','pacotes':len(packages),'recursos':len(rows),'tipos':dict(Counter(r['tipo'] for r in rows)),'turnos_catalogo':dict(Counter(r['turno_catalogo'] for r in rows)),'observacao':'Turno no catálogo é somente indicação textual; NR_TURNO no arquivo define o turno real. Catalogado não equivale a ingerido.'}
    (OUT/'catalogo_manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
    print(m,flush=True)
if __name__=='__main__':run()
