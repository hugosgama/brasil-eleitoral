"""Protect previously approved public components from a regressed retry.
Do not mix source versions: if a previously approved component regresses, retain whole old recorte."""
import json,shutil,tempfile,os
from pathlib import Path
def approve(m):
    return {k for k,v in m.get("componentes",{}).items() if v.get("status","").startswith("OK")}
COMPONENTS={"apuracao_zona","candidatos_zona","partidos_zona","apuracao_secao","votos_secao_brutos"}
def valid_files(root,component):
    single=root/(component+".parquet")
    parts=sorted((root/component).glob("zona_*.parquet"))
    if single.exists() and parts:return False
    files=[single] if single.is_file() else parts if component=="votos_secao_brutos" else []
    return bool(files) and all(p.is_file() and 0<p.stat().st_size<90*1024**2 for p in files)
def allowed(src,dest):
    """Decide se o recorte novo em src pode substituir o publicado em dest (mesmas regras de publish)."""
    src=Path(src);dest=Path(dest)
    new=json.loads((src/"manifest.json").read_text())
    oldpath=dest/"manifest.json"
    old=json.loads(oldpath.read_text()) if oldpath.exists() else {}
    invalid={comp for comp in approve(new)&COMPONENTS if not valid_files(src,comp)}
    if invalid or (new.get("status")=="OK_COMPONENTES" and not COMPONENTS.issubset(approve(new))):
        print("Publicação recusada: manifesto aprovado sem partição válida",sorted(invalid),flush=True)
        return False
    lost=approve(old)-approve(new)
    if lost or (old.get("status")=="OK_COMPONENTES" and new.get("status")!="OK_COMPONENTES"):
        print("Preservando recorte anterior; componentes que regrediram:",sorted(lost),flush=True)
        return False
    return True
def publish(src,dest):
    src=Path(src);dest=Path(dest)
    if not allowed(src,dest):return False
    # Copy first; preserve old contents if copying fails. Both renames occur on the same volume.
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent,prefix=".publish-") as tmp:
        stage=Path(tmp)/"new";backup=Path(tmp)/"old"
        shutil.copytree(src,stage)
        if dest.exists():os.replace(dest,backup)
        try:os.replace(stage,dest)
        except BaseException:
            if backup.exists():os.replace(backup,dest)
            raise
    return True
