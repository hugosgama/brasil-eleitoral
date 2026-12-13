"""Browser smoke tests; public network errors remain explicit, not passes."""
import argparse,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
def run(url,out):
    out.mkdir(parents=True,exist_ok=True);results=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        for name,viewport in [('desktop',{'width':1440,'height':900}),('mobile',{'width':390,'height':844})]:
            page=browser.new_page(viewport=viewport,device_scale_factor=1)
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            start=time.perf_counter()
            try:
                page.goto(url.rstrip('/')+'/?pagina=resultados&ano=2024&uf=RJ&turno=1',wait_until='domcontentloaded',timeout=90000)
                page.get_by_text('Brasil Eleitoral',exact=True).first.wait_for(timeout=120000)
                page.get_by_text('Abstenções (não compareceram)',exact=True).first.wait_for(timeout=120000)
                page.get_by_text('Votos de legenda válidos',exact=True).first.wait_for(timeout=60000)
                page.get_by_text('Votos brancos',exact=True).first.wait_for(timeout=60000)
                page.get_by_text('Votos nulos (total oficial)',exact=True).first.wait_for(timeout=60000)
                assert not page.get_by_test_id('stException').count(),'Streamlit exception'
                assert not errors,errors
                results.append(dict(viewport=name,status='OK',seconds=round(time.perf_counter()-start,3)))
            except Exception as e:
                results.append(dict(viewport=name,status='FALHA',seconds=round(time.perf_counter()-start,3),reason=str(e)[:700],page_errors=errors))
            finally:
                try:page.screenshot(path=str(out/f'{name}.png'),full_page=True,timeout=30000)
                except Exception:pass
                page.close()
        browser.close()
    (out/'manifest.json').write_text(json.dumps(dict(url=url,results=results),ensure_ascii=False,indent=2));return all(x['status']=='OK' for x in results)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--url',required=True);p.add_argument('--out',type=Path,required=True);x=p.parse_args()
    if not run(x.url,x.out):raise SystemExit(1)
