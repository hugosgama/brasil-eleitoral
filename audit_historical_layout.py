"""Inspect verified historical archives without guessing columns in legacy text."""
import argparse,csv,io,json,re,zipfile
from pathlib import Path
from urllib.parse import urlsplit
import pipeline as p
ROOT=Path(__file__).resolve().parent
def inspect_member(z,name):
    # Record schema/shape only; never write historical individual records or sample values.
    with z.open(name) as f:
        text=io.TextIOWrapper(f,encoding='latin-1',newline='')
        first=text.readline().strip('\r\n')
        if not first:return dict(estado='VAZIO',linhas=0)
        candidates=[(sep,len(next(csv.reader([first],delimiter=sep)))) for sep in (';','\t',',','|')]
        sep,n=max(candidates,key=lambda x:x[1])
        if n<=1:
            lengths={len(first)};count=1
            for row in text:count+=1;lengths.add(len(row.rstrip('\r\n')))
            return dict(estado='LARGURA_FIXA_OU_OUTRO',linhas=count,larguras=sorted(lengths)[:40])
        fields=next(csv.reader([first],delimiter=sep))
        normalized=[x.strip().strip('\ufeff').upper() for x in fields]
        # Only official-looking field identifiers; never publish raw values.
        header=all(re.fullmatch(r'[A-Z][A-Z0-9_]{1,70}',x) for x in normalized) and len(set(normalized))==n
        count=1;bad=0
        for row in csv.reader(text,delimiter=sep):
            count+=1;bad+=int(len(row)!=n)
        return dict(estado='CABECALHO_IDENTIFICADO' if header else 'LEIAUTE_SEM_CABECALHO',separador=repr(sep),colunas=n,campos=normalized if header else [],linhas=count-int(header),linhas_irregulares=bad)
def run(out):
    out.mkdir(parents=True,exist_ok=True);rows=[]
    with (ROOT/'public_data/historico/aquisicao_1933_1990.csv').open(encoding='utf-8') as f:
        refs=list(csv.DictReader(f))
    for ref in refs:
        url=ref['url'];year=int(ref['ano']);name=Path(urlsplit(url).path).name
        r=dict(ano=year,recurso=ref['recurso'],url=url,sha256_referencia=ref['sha256'])
        try:
            if urlsplit(url).scheme!='https' or urlsplit(url).hostname!='cdn.tse.jus.br' or not name.endswith('.zip'):raise ValueError('Fonte não autorizada')
            path=p.fetch(ROOT,url,name);raw,sha=p.save_bronze(ROOT,path,'resultados_historicos',year,url)
            r['sha256']=sha;r['versao_igual']=sha==ref['sha256']
            with zipfile.ZipFile(raw) as z:
                if z.testzip():raise ValueError('CRC inválido')
                selected=[n for n in z.namelist() if n.lower().endswith(('.txt','.csv')) and 'leiame' not in n.lower()]
                r['membros']=[dict(arquivo=n,**inspect_member(z,n)) for n in selected]
                r['status']='LEIAUTE_INVENTARIADO' if selected else 'SEM_TABELAS'
        except Exception as e:r.update(status='ERRO',motivo=str(e)[:400])
        rows.append(r);print(year,name,r['status'],flush=True)
    m=dict(status='INVENTARIADO' if all(r['status']=='LEIAUTE_INVENTARIADO' for r in rows) else 'PARCIAL',recursos=len(rows),inventariados=sum(r['status']=='LEIAUTE_INVENTARIADO' for r in rows),observacao='Inventário estrutural, sem afirmar interpretação semântica ou reconciliação de votos.')
    (out/'leiautes.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    (out/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2));return m
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--out',type=Path,required=True);x=a.parse_args();m=run(x.out)
    if m['status']!='INVENTARIADO':raise SystemExit(1)
