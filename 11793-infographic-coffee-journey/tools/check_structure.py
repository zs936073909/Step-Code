#!/usr/bin/env python3
"""题包结构自检（5 项）。用法（题包根目录）：python3 tools/check_structure.py
产出 evidence/structure_check.txt，末行 STRUCTURE OK: 5/5 CHECKS PASSED
"""
import csv, hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDE = {'package_manifest.json', 'evidence/structure_check.txt', 'tools/browser_check.mjs', 'evidence/exported_frame_t4000.png'}
lines = []

def say(s=''):
    lines.append(s); print(s)

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''): h.update(b)
    return h.hexdigest()

def all_files():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        rel_dp = os.path.relpath(dp, ROOT).replace(os.sep, '/')
        if rel_dp == 'evidence/screenshots' or '__pycache__' in rel_dp or rel_dp.startswith('.git'):
            dn[:] = []; continue
        for f in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, '/')
            out.append(rel)
    return sorted(out)

REQUIRED_DIRS = ['01_requirement', '02_inputs', '03_reference_app', '04_rubric', 'evidence', 'tools']
REQUIRED_FILES = [
    'README.md', 'LICENSE', 'LICENSE-CC0.txt', 'LICENSE_AND_SOURCES.md',
    '01_requirement/demand_spec.md', '01_requirement/requirements_traceability.md',
    '02_inputs/data_dictionary.md', '02_inputs/design_mockup.svg', '02_inputs/data/params.json',
    '02_inputs/data/regions.csv', '02_inputs/data/stages.csv', '02_inputs/data/channels.csv', '02_inputs/data/monthly_output.csv',
    '03_reference_app/index.html', '03_reference_app/styles.css', '03_reference_app/data.js',
    '03_reference_app/js/metrics.js', '03_reference_app/js/timeline.js', '03_reference_app/js/charts.js', '03_reference_app/js/app.js',
    '04_rubric/rubric.csv', '04_rubric/rubric.md',
    'tools/gen_data.py', 'tools/build_data_js.py', 'tools/verify_numbers.py', 'tools/check_structure.py', 'tools/check_uniqueness.py',
    'tools/unpack_assets.py', 'tools/browser_check.mjs.gz.b64',
    'evidence/browser_check.txt', 'evidence/verification_results.json',
    'evidence/uniqueness_check.txt', 'evidence/source_traceability.csv', 'evidence/export_diff.txt',
]

def c1():
    miss = [d for d in REQUIRED_DIRS if not os.path.isdir(os.path.join(ROOT, d))]
    miss += [f for f in REQUIRED_FILES if not (os.path.isfile(os.path.join(ROOT, f)) and os.path.getsize(os.path.join(ROOT, f)) > 0)]
    ok = not miss
    say(f"[1/5] 目录与关键文件完整（{len(REQUIRED_DIRS)} 目录 + {len(REQUIRED_FILES)} 文件）: {'OK' if ok else 'FAIL ' + ','.join(miss)}")
    return ok

def c2():
    mp = os.path.join(ROOT, 'package_manifest.json')
    if not os.path.isfile(mp): say('[2/5] manifest 哈希校验: FAIL（缺 package_manifest.json）'); return False
    man = json.load(open(mp, encoding='utf-8'))
    listed = {e['path']: e for e in man['files']}
    disk = [p for p in all_files() if p not in EXCLUDE]
    bad, extra, missing = [], sorted(set(disk) - set(listed)), sorted(set(listed) - set(disk))
    for p in disk:
        e = listed.get(p)
        if not e: continue
        fp = os.path.join(ROOT, p)
        if e.get('encoded') == 'gzip+base64':
            if sha(fp) != e.get('artifact_sha256'): bad.append(p)
        else:
            if sha(fp) != e.get('sha256') or os.path.getsize(fp) != e.get('bytes'): bad.append(p)
    ok = not (bad or extra or missing)
    say(f"[2/5] package_manifest.json SHA-256 校验（{len(disk)} 个文件，排除 {sorted(EXCLUDE)}）: {'OK' if ok else 'FAIL'}"
        + ('' if ok else f' | mismatch={bad} unlisted={extra} missing={missing}'))
    return ok

def c3():
    bad = []
    allow = ('http://www.w3.org', 'https://www.w3.org')
    for rel in ['03_reference_app/index.html', '03_reference_app/styles.css', '03_reference_app/data.js', '03_reference_app/js/metrics.js', '03_reference_app/js/timeline.js', '03_reference_app/js/charts.js', '03_reference_app/js/app.js']:
        s = open(os.path.join(ROOT, rel), encoding='utf-8').read()
        for m in re.finditer(r'(?:https?:)?//[A-Za-z0-9.\-]+', s):
            if not m.group(0).startswith(allow): bad.append(f'{rel}:{m.group(0)}')
        if re.search(r'@import\s+url|url\(\s*["\']?https?:', s): bad.append(f'{rel}:css-url')
    html = open(os.path.join(ROOT, '03_reference_app/index.html'), encoding='utf-8').read()
    refs = re.findall(r'(?:src|href)="([^"]+)"', html)
    broken = [r for r in refs if not r.startswith('data:') and not os.path.isfile(os.path.join(ROOT, '03_reference_app', r))]
    ok = not bad and not broken and len(refs) >= 5
    say(f"[3/5] 零外链与本地引用完整性（{len(refs)} 个 src/href）: {'OK' if ok else 'FAIL ' + str(bad + broken)}")
    return ok

def c4():
    rows = list(csv.DictReader(open(os.path.join(ROOT, '04_rubric/rubric.csv'), encoding='utf-8')))
    hdr = open(os.path.join(ROOT, '04_rubric/rubric.csv'), encoding='utf-8').readline().strip()
    cnt = {}
    for r in rows: cnt[r['category']] = cnt.get(r['category'], 0) + 1
    ids = [r['id'] for r in rows]
    ok = (hdr == 'id,category,criterion,steps,expected,tolerance' and len(rows) == 22 and cnt == {'视觉': 7, '功能': 8, '定量': 7}
          and len(set(ids)) == 22 and all(r['criterion'] and r['steps'] and r['expected'] and r['tolerance'] for r in rows))
    say(f"[4/5] rubric.csv 结构（表头 6 列 / 22 行 / 视觉 7·功能 8·定量 7 / id 唯一 / 字段非空）: {'OK' if ok else 'FAIL'} | rows={len(rows)} counts={cnt} header={hdr}")
    return ok

def c5():
    tr = open(os.path.join(ROOT, '01_requirement/requirements_traceability.md'), encoding='utf-8').read()
    sp = open(os.path.join(ROOT, '01_requirement/demand_spec.md'), encoding='utf-8').read()
    miss = []
    for i in range(1, 19):
        f = f'F-{i:02d}'
        if not re.search(r'\| ' + f + r' \|', tr): miss.append('trace:' + f)
        if f not in sp: miss.append('spec:' + f)
    rids = {r['id'] for r in csv.DictReader(open(os.path.join(ROOT, '04_rubric/rubric.csv'), encoding='utf-8'))}
    refs = set(re.findall(r'\b(?:VIS|FUN|QUA)-\d\d\b', tr))
    unk = sorted(refs - rids)
    covered = {x for x in re.findall(r'\b(?:VIS|FUN|QUA)-\d\d\b', tr)}
    uncov = sorted(rids - covered)
    ok = not miss and not unk and not uncov
    say(f"[5/5] 需求追溯闭环（F-01~F-18 均出现在需求书与追溯表；rubric 22 条全部被追溯表引用）: {'OK' if ok else 'FAIL ' + str(miss + unk + uncov)}")
    return ok

def main():
    say('== 11793-infographic-coffee-journey structure check ==')
    say(f'python={sys.version.split()[0]} root={ROOT}')
    res = [c1(), c2(), c3(), c4(), c5()]
    n = sum(1 for x in res if x)
    say(f'STRUCTURE OK: {n}/5 CHECKS PASSED' if n == 5 else f'STRUCTURE CHECK FAILED: {n}/5')
    with open(os.path.join(ROOT, 'evidence', 'structure_check.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    sys.exit(0 if n == 5 else 1)

if __name__ == '__main__':
    main()
