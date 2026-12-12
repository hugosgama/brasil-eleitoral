"""Contexto territorial: fontes independentes, sem inferência de voto por grupo."""
import argparse,hashlib,io,json,time
from pathlib import Path
from urllib.request import urlopen,Request
from urllib.error import URLError,HTTPError
import pandas as pd
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public_data'/'context'
SIDRA='https://apisidra.ibge.gov.br/values'
ISP='https://www.ispdados.rj.gov.br/Arquivos/BaseMunicipioMensal.csv'
def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'BrasilEleitoral/4.1','Accept':'*/*'}),timeout=90) as r:
                data=r.read()
                if not data:raise ValueError('Resposta vazia')
                return data
        except (URLError,TimeoutError,ConnectionError) as exc:
            if isinstance(exc,HTTPError) and exc.code not in (408,429,500,502,503,504):raise
            if attempt==2:raise
            print(f'Tentativa {attempt+1} falhou: {url}: {exc}',flush=True)
            time.sleep(5*(attempt+1))
def ibge():
    pop=pd.read_csv(ROOT/'public_data/populacao.csv',dtype={'territorio':str})
    expected={1:{'1'},2:set('1 2 3 4 5'.split()),3:set(pop.territorio.str[:2]),6:set(pop.territorio)}
    rows=[];sources=[]
    for label,table,var,year,unit,extra in [
        ('PIB a preços correntes',5938,37,2022,'Mil Reais',''),
        ('Taxa de alfabetização (15+)',9543,2513,2022,'%','/c2/6794/c86/95251/c287/100362'),
        ('Rendimento domiciliar médio mensal per capita',10295,13431,2022,'Reais','/c2/6794/c86/95251/c58/95253'),
        ('Rendimento domiciliar mediano mensal per capita',10295,13534,2022,'Reais','/c2/6794/c86/95251/c58/95253')]:
        for level,codes in expected.items():
            url=f'{SIDRA}/t/{table}/n{level}/all/v/{var}/p/{year}{extra}'
            raw=fetch(url);data=json.loads(raw)
            seen=set()
            for r in data[1:]:
                k=r['D1C']
                if k in seen:raise ValueError(f'Duplicata {label} {k}')
                seen.add(k)
                if label.startswith('Taxa') and r['MN'] not in ('%','Percentual'):raise ValueError(f'Unidade inesperada: {r["MN"]}')
                if not r['D2C']==str(var):raise ValueError('Variável inesperada')
                value=pd.to_numeric(r['V'],errors='coerce')
                if pd.isna(value) or value<0 or (unit=='%' and value>100):raise ValueError(f'Medida inválida {label} {k}')
                rows.append(dict(ano=year,nivel=level,codigo=k,nome=r['D1N'],indicador=label,valor=float(value),unidade=unit,fonte=url))
            if seen!=codes:raise ValueError(f'Cobertura {label} N{level}: {len(seen)}, esperada {len(codes)}')
            sources.append(dict(url=url,sha256=hashlib.sha256(raw).hexdigest(),linhas=len(seen)))
    d=pd.DataFrame(rows)
    # PIB municipal is published in rounded thousands; report rounding differences separately.
    p=d[d.indicador=='PIB a preços correntes']
    comparisons=[]
    for k in expected[3]:
        q=p[(p.nivel==6)&p.codigo.str.startswith(k)]
        ref=p[(p.nivel==3)&(p.codigo==k)].valor.iloc[0]
        diff=float(q.valor.sum()-ref)
        comparisons.append(dict(uf=k,diferenca_mil_reais=diff,tolerancia_mil_reais=(len(q)+1)*.5))
    if any(abs(r['diferenca_mil_reais'])>r['tolerancia_mil_reais']+1e-6 for r in comparisons):raise ValueError('PIB estadual fora da tolerância de arredondamento')
    d.to_csv(OUT/'ibge.csv',index=False)
    (OUT/'ibge_manifest.json').write_text(json.dumps(dict(status='OK',fontes=sources,comparacao_pib=comparisons,observacoes='Taxas oficiais por nível; não calcular média de taxas municipais.'),ensure_ascii=False,indent=2))
    print('IBGE',len(d),flush=True)
def isp():
    raw=fetch(ISP)
    d=pd.read_csv(io.BytesIO(raw),sep=';',encoding='latin-1',dtype=str)
    if len(d.columns)==1:d=pd.read_csv(io.BytesIO(raw),sep=',',encoding='latin-1',dtype=str)
    d.columns=d.columns.str.strip().str.lower()
    col=next((c for c in ('fmun_cod','cod_munic','cod_municipio','codigo_ibge','codmun') if c in d),None)
    if col is None:raise ValueError(f'Código municipal ausente: {list(d.columns)}')
    indicators={'hom_doloso':'Homicídio doloso','latrocinio':'Latrocínio','estupro':'Estupro','lesao_corp_dolosa':'Lesão corporal dolosa','roubo_veiculo':'Roubo de veículo','letalidade_violenta':'Letalidade violenta'}
    missing=set(indicators)-set(d)
    if missing:raise ValueError(f'Colunas ausentes: {missing}; {list(d.columns)}')
    d['codigo']=d[col].str.strip().str.replace(r'\.0$','',regex=True)
    pop=pd.read_csv(ROOT/'public_data/populacao.csv',dtype={'territorio':str})
    expected=set(pop[pop.territorio.str.startswith('33')].territorio)
    # Only official IBGE municipality identifiers; never join on spelling.
    excluded=sorted(set(d.codigo.dropna())-expected)
    print('Códigos fora do universo municipal do RJ:',excluded,flush=True)
    d=d[d.codigo.isin(expected)].copy()
    d['ano']=pd.to_numeric(d.ano,errors='raise').astype(int);d['mes']=pd.to_numeric(d.mes,errors='raise').astype(int)
    d=d[d.ano>=2014]
    if d.duplicated(['ano','mes','codigo']).any() or not d.mes.between(1,12).all():raise ValueError('Grão mensal inválido')
    for c in indicators:
        d[c]=pd.to_numeric(d[c],errors='coerce')
        if (d[c]<0).any():raise ValueError('Contagem negativa')
    rows=[]
    for year,q in d.groupby('ano'):
        if len(q)!=12*len(expected) or set(q.codigo)!=expected:continue
        for c,label in indicators.items():
            if q[c].isna().any():continue
            for k,g in q.groupby('codigo'):
                rows.append(dict(ano=int(year),codigo=k,indicador=label,valor=int(g[c].sum()),unidade='Registros / vítimas conforme ISP',fonte=ISP))
    if not rows:raise ValueError('Nenhum ano completo e válido; conferir códigos municipais e meses')
    out=pd.DataFrame(rows);out.to_csv(OUT/'isp.csv',index=False)
    (OUT/'isp_manifest.json').write_text(json.dumps(dict(status='OK',fonte=ISP,sha256=hashlib.sha256(raw).hexdigest(),anos=sorted(out.ano.unique().tolist()),municipios=len(expected),linhas=len(out),codigos_fora_do_universo=excluded,observacoes='Anos completos; contagens registradas, não risco individual; validação de cobertura e integridade, não auditoria independente.'),ensure_ascii=False,indent=2))
    print('ISP',len(out),flush=True)
if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    a=argparse.ArgumentParser();a.add_argument('source',choices=['ibge','isp']);x=a.parse_args();{'ibge':ibge,'isp':isp}[x.source]()
