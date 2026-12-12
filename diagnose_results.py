"""Diagnóstico auditável dos leiautes e das divergências, sem alterar votos."""
import argparse,csv,json,zipfile
from pathlib import Path
from collections import Counter,defaultdict
import pandas as pd
import pipeline as p
from build_results import files, KEY, COMMON, DETAIL
ROOT=Path(__file__).resolve().parent
def run(year,out):
    out.mkdir(parents=True,exist_ok=True)
    manifests={}
    for kind in ('votacao_candidato_munzona','detalhe_votacao_munzona'):
        url=p.URL+f'/{kind}/{kind}_{year}.zip'
        path=p.fetch(ROOT,url,f'{kind}_{year}.zip')
        path,sha=p.save_bronze(ROOT,path,kind,year,url)
        counts=Counter(); negative=Counter(); dest=Counter(); schema=set(); examples=[]
        with zipfile.ZipFile(path) as z:
            chosen=files(z,year)
            for n in chosen:
                with z.open(n) as f:
                    for chunk in pd.read_csv(f,sep=';',encoding='latin-1',dtype=str,keep_default_na=False,chunksize=150000):
                        chunk.columns=chunk.columns.str.strip().str.replace('ï»¿','',regex=False)
                        schema.update(chunk.columns)
                        for col in [c for c in chunk if c.startswith('QT_')]:
                            vals=pd.to_numeric(chunk[col],errors='coerce')
                            for value,count in vals[vals<0].value_counts().items(): negative[(col,str(value))]+=int(count)
                        cols=[k for k in ('CD_SIT_TOT_TURNO','DS_SIT_TOT_TURNO','NM_TIPO_DESTINACAO_VOTOS','ST_VOTO_EM_TRANSITO') if k in chunk]
                        if cols:
                            for keys,count in chunk.groupby(cols,dropna=False).size().items(): dest[str(keys)]+=int(count)
                        if kind.startswith('detalhe') and {'QT_APTOS','QT_COMPARECIMENTO','QT_ABSTENCOES'}.issubset(chunk.columns):
                            a,b,c=(pd.to_numeric(chunk[x],errors='coerce') for x in ('QT_APTOS','QT_COMPARECIMENTO','QT_ABSTENCOES'))
                            bad=chunk[(a!=b+c)&a.notna()&b.notna()&c.notna()]
                            counts['linhas_comparecimento_divergente']+=len(bad)
                            keys=[k for k in ('SG_UF','CD_MUNICIPIO','NR_ZONA','CD_CARGO','CD_ELEICAO','NR_TURNO','ST_VOTO_EM_TRANSITO','QT_APTOS','QT_COMPARECIMENTO','QT_ABSTENCOES') if k in bad]
                            for r in bad[keys].head(max(0,100-len(examples))).to_dict('records'): examples.append(r)
                        counts['linhas']+=len(chunk)
            manifests[kind]={'url':url,'sha256':sha,'arquivos':chosen,'colunas':sorted(schema),'contagens':dict(counts),'sentinelas':[{'campo':k[0],'valor':k[1],'linhas':v} for k,v in sorted(negative.items())],'situacoes':dict(dest),'amostras_comparecimento':examples}
    (out/f'diagnostico_{year}.json').write_text(json.dumps(manifests,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(manifests,ensure_ascii=False)[:16000],flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--ano',type=int,required=True);a.add_argument('--out',type=Path,default=Path('diagnostics'));x=a.parse_args();run(x.ano,x.out)
