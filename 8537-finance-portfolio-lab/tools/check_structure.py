#!/usr/bin/env python3
"""题包结构与清单完整性自检（5 项）。用法（题包根目录）：python3 tools/check_structure.py
产出 evidence/structure_check.txt，末行 STRUCTURE OK: 5/5 CHECKS PASSED
"""
import csv, hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDE = {'package_manifest.json', '02_inputs/design_mockup.png', 'evidence/structure_check.txt', 'evidence/uniqueness_check.txt', 'evidence/browser_check.txt', 'evidence/browser_check.json'}
EXCLUDE_PREFIX = ('evidence/screenshots/',)
lines = []

def say(s=''):
    lines.append(s); print(s)

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 16), b''):
            h.update(b)
    return h.hexdigest()

def all_files():
    out = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = sorted(d for d in dn if d not in ('__pycache__', '.git'))
        for f in sorted(fn):
            rel = os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, '/')
            out.append(rel)
    return sorted(out)

REQUIRED_DIRS = ['01_requirement', '02_inputs', '02_inputs/data', '03_reference_app', '03_reference_app/js', '04_rubric', 'evidence', 'tools']
REQUIRED_FILES = [
    'README.md', 'LICENSE', 'LICENSE-CC0.txt', 'LICENSE_AND_SOURCES.md',
    '01_requirement/demand_spec.md', '01_requirement/requirements_traceability.md',
    '02_inputs/data_dictionary.md', '02_inputs/design_mockup.svg',
    '02_inputs/data/params.json', '02_inputs/data/allocation_presets.json', '02_inputs/data/quiz.json',
    '02_inputs/data/asset_classes.csv', '02_inputs/data/fee_tiers.csv', '02_inputs/data/market_scenarios.csv',
    '03_reference_app/index.html', '03_reference_app/styles.css', '03_reference_app/data.js',
    '03_reference_app/js/metrics.js', '03_reference_app/js/charts.js', '03_reference_app/js/app.js',
    '04_rubric/rubric.csv', '04_rubric/rubric.md',
    'tools/gen_data.py', 'tools/build_data_js.py', 'tools/verify_numbers.py', 'tools/browser_check.mjs',
    'tools/check_structure.py', 'tools/check_uniqueness.py', 'tools/build_manifest.py',
    'evidence/browser_check.txt', 'evidence/verification_results.json',
    'evidence/source_traceability.csv',
]
SHOTS = ['01_overview.png', '02_interaction_filter.png', '03_detail_view.png', '04_param_change.png', '05_edge_case.png', '06_export_result.png']

def c1():
    miss = [d for d in REQUIRED_DIRS if not os.path.isdir(os.path.join(ROOT, d))]
    miss += [f for f in REQUIRED_FILES if not (os.path.isfile(os.path.join(ROOT, f)) and os.path.getsize(os.path.join(ROOT, f)) > 0)]
    # PNG 截图属可重拍的运行产物：若本地存在则须 >8KB，纯源码 clone（未附截图）不强制要求
    shot_dir = os.path.join(ROOT, 'evidence', 'screenshots')
    tiny = []
    if os.path.isdir(shot_dir) and os.listdir(shot_dir):
        tiny = [f'evidence/screenshots/{s}' for s in SHOTS if not (os.path.isfile(os.path.join(shot_dir, s)) and os.path.getsize(os.path.join(shot_dir, s)) > 8000)]
    ok = not (miss or tiny)
    say(f"[1/5] 目录与关键源码/报告文件完整（{len(REQUIRED_DIRS)} 目录 + {len(REQUIRED_FILES)} 文件）: {'OK' if ok else 'FAIL ' + ','.join(miss + tiny)}")
    return ok

def c2():
    mp = os.path.join(ROOT, 'package_manifest.json')
    if not os.path.isfile(mp):
        say('[2/5] manifest 哈希校验: FAIL（缺 package_manifest.json）'); return False
    man = json.load(open(mp, encoding='utf-8'))
    listed = {e['path']: e for e in man['files']}
    disk = [p for p in all_files() if p not in EXCLUDE and not p.startswith(EXCLUDE_PREFIX)]
    bad = [p for p in disk if p in listed and (sha(os.path.join(ROOT, p)) != listed[p]['sha256'] or os.path.getsize(os.path.join(ROOT, p)) != listed[p]['bytes'])]
    extra = sorted(set(disk) - set(listed))
    missing = sorted(set(listed) - set(disk))
    ok = not (bad or extra or missing) and man.get("file_count") == len(listed)
    say(f"[2/5] package_manifest.json SHA-256 校验（{len(disk)} 个文件参与哈希登记，排除自引用与运行报告）: {'OK' if ok else 'FAIL'}"
        + ('' if ok else f' | mismatch={bad} unlisted={extra} missing={missing}'))
    return ok

def c3():
    bad = []
    allow = ('http://www.w3.org', 'https://www.w3.org')
    app_files = ['03_reference_app/index.html', '03_reference_app/styles.css', '03_reference_app/data.js', '03_reference_app/js/metrics.js', '03_reference_app/js/charts.js', '03_reference_app/js/app.js']
    for rel in app_files:
        s = open(os.path.join(ROOT, rel), encoding='utf-8').read()
        for m in re.finditer(r'(?:https?:)?//[A-Za-z0-9.\-]+', s):
            if not m.group(0).startswith(allow):
                bad.append(f'{rel}:{m.group(0)}')
        if re.search(r'@import\s+url|url\(\s*["\']?https?:|\bfetch\s*\(', s):
            bad.append(f'{rel}:external-css-or-fetch')
    html = open(os.path.join(ROOT, '03_reference_app/index.html'), encoding='utf-8').read()
    refs = re.findall(r'(?:src|href)="([^"]+)"', html)
    local_refs = [r for r in refs if not r.startswith('#') and not r.startswith('data:')]
    broken = [r for r in local_refs if not os.path.isfile(os.path.join(ROOT, '03_reference_app', r))]
    ok = not bad and not broken and len(local_refs) >= 5
    say(f"[3/5] 零外链与本地引用完整性（{len(local_refs)} 个本地 src/href 引用，零 fetch/CDN）: {'OK' if ok else 'FAIL ' + str(bad + broken)}")
    return ok

def c4():
    cp = os.path.join(ROOT, '04_rubric/rubric.csv')
    rows = list(csv.DictReader(open(cp, encoding='utf-8')))
    hdr = open(cp, encoding='utf-8').readline().strip()
    cnt = {}
    for r in rows: cnt[r['category']] = cnt.get(r['category'], 0) + 1
    ids = [r['id'] for r in rows]
    ok = (hdr == 'id,category,criterion,steps,expected,tolerance' and len(rows) == 22 and cnt == {'视觉': 7, '功能': 8, '定量': 7}
          and len(set(ids)) == 22 and all(r['criterion'] and r['steps'] and r['expected'] and r['tolerance'] for r in rows))
    say(f"[4/5] rubric.csv 结构（表头 6 列 / 22 行 / 视觉 7·功能 8·定量 7 / id 唯一 / 字段非空）: {'OK' if ok else 'FAIL'} | rows={len(rows)} counts={cnt}")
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
    covered = set(re.findall(r'\b(?:VIS|FUN|QUA)-\d\d\b', tr))
    unk = sorted(covered - rids)
    uncov = sorted(rids - covered)
    vp = os.path.join(ROOT, 'evidence/verification_results.json')
    vok = False
    if os.path.isfile(vp):
        v = json.load(open(vp, encoding='utf-8'))
        vok = v.get('summary', {}).get('failed') == 0 and v.get('summary', {}).get('passed', 0) >= 58
    else:
        miss.append('missing:verification_results.json')
    ok = not (miss or unk or uncov) and vok
    say(f"[5/5] 需求追溯闭环与量化自检报告（F-01~F-18 齐、rubric 22 条全部被引用、58 项复算全过）: {'OK' if ok else 'FAIL ' + str(miss + unk + uncov) + ' vok=' + str(vok)}")
    return ok

def main():
    say('== 8537-finance-portfolio-lab structure check ==')
    say(f'python={sys.version.split()[0]} root={ROOT}')
    res = [c1(), c2(), c3(), c4(), c5()]
    n = sum(1 for x in res if x)
    say(f'STRUCTURE OK: {n}/5 CHECKS PASSED' if n == 5 else f'STRUCTURE CHECK FAILED: {n}/5')
    with open(os.path.join(ROOT, 'evidence', 'structure_check.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    sys.exit(0 if n == 5 else 1)

if __name__ == '__main__':
    main()
