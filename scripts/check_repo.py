"""Refuse proprietary binaries, private keys and non-text files in Git."""
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    files=subprocess.check_output(["git","-C",str(ROOT),"ls-files","-z"],text=False).split(b"\0")
    count=0
    for raw in files:
        if not raw:continue
        rel=Path(raw.decode("utf8"));p=ROOT/rel
        if rel.parts[0] in {"inputs",".tools",".work",".keys","dist","cache",".venv"}:
            raise ValueError("Generated/private path in Git: "+str(rel))
        if p.suffix.lower() not in {".py",".patch",".json",".md",".txt",".sh",".awk",".xml",".prop",".rule",".yml",".yaml",".c",".h"} and p.name not in {".gitignore",".gitattributes",".dockerignore","Dockerfile"}:
            raise ValueError("Unexpected file type: "+str(rel))
        b=p.read_bytes()
        if b"\0" in b or len(b)>2_000_000:raise ValueError("Non-text or oversized tracked file: "+str(rel))
        s=b.decode("utf-8-sig")
        if "-----BEGIN PRIVATE KEY-----" in s or "-----BEGIN RSA PRIVATE KEY-----" in s:
            # The audit itself documents the marker, not a key.
            if p.name!="check_repo.py":raise ValueError("Private key marker: "+str(rel))
        count+=1
    if not count:raise ValueError("No tracked/staged files")
    print("Source-only Git audit passed:",count,"text files")
if __name__=="__main__":main()
