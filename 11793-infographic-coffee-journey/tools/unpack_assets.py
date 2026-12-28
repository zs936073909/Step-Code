#!/usr/bin/env python3
"""还原以 gzip+base64 文本形式提交的资产：tools/browser_check.mjs.gz.b64 → tools/browser_check.mjs。
用法（题包根目录）：python3 tools/unpack_assets.py
"""
import base64, gzip, hashlib, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def main():
    man = {}
    mp = os.path.join(ROOT, 'package_manifest.json')
    if os.path.isfile(mp):
        man = {e['path']: e for e in json.load(open(mp, encoding='utf-8'))['files']}
    n = 0
    for dp, _, fn in os.walk(ROOT):
        for f in sorted(fn):
            if not f.endswith('.gz.b64'): continue
            src = os.path.join(dp, f); dst = src[:-len('.gz.b64')]
            raw = gzip.decompress(base64.b64decode(open(src, 'rb').read()))
            open(dst, 'wb').write(raw)
            rel = os.path.relpath(dst, ROOT).replace(os.sep, '/')
            sha = hashlib.sha256(raw).hexdigest(); exp = (man.get(rel) or {}).get('sha256')
            ok = (exp is None) or (exp == sha)
            print(f"unpacked {rel}  bytes={len(raw)}  sha256={sha}  manifest={'MATCH' if ok else 'MISMATCH'}")
            n += 1
    if n == 0: print('no .gz.b64 assets found')
    print(f"UNPACK OK: {n} file(s) restored")
if __name__ == '__main__': main()
