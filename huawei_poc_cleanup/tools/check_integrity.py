#!/usr/bin/env python3
"""Verify the shipped SHA-256 manifest. No SDK and no network."""
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]

def verify(root):
    root=Path(root).resolve()
    manifest=json.loads((root/'SHA256SUMS.json').read_text(encoding='utf-8'))
    issues=[]
    for rel,expected in manifest.items():
        file=(root/rel).resolve()
        if not file.is_relative_to(root):issues.append({'file':rel,'status':'outside_root'});continue
        if not file.is_file():issues.append({'file':rel,'status':'missing'});continue
        actual=hashlib.sha256(file.read_bytes()).hexdigest()
        if actual!=expected:issues.append({'file':rel,'status':'changed'})
    return {'checked':len(manifest),'passed':not issues,'issues':issues,
            'note':'Hashes verificam consistencia do pacote; nao sao assinatura de autoria. Arquivos extras nao sao verificados.'}

if __name__=='__main__':
    result=verify(ROOT);print(json.dumps(result,indent=2,ensure_ascii=False));sys.exit(0 if result['passed'] else 1)
