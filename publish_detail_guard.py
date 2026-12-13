"""Protect previously approved public components from a regressed retry.
Do not mix source versions: if a previously approved component regresses, retain whole old recorte."""
import json,shutil
from pathlib import Path
def approve(m):
    return {k for k,v in m.get("componentes",{}).items() if v.get("status","").startswith("OK")}
def publish(src,dest):
    src=Path(src);dest=Path(dest)
    new=json.loads((src/"manifest.json").read_text())
    oldpath=dest/"manifest.json"
    old=json.loads(oldpath.read_text()) if oldpath.exists() else {}
    lost=approve(old)-approve(new)
    if lost or (old.get("status")=="OK_COMPONENTES" and new.get("status")!="OK_COMPONENTES"):
        print("Preservando recorte anterior; componentes que regrediram:",sorted(lost),flush=True)
        return False
    shutil.rmtree(dest,ignore_errors=True);shutil.copytree(src,dest)
    return True
