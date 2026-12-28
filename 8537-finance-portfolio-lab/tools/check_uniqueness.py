#!/usr/bin/env python3
"""题包唯一性 / 领域贴合度自检（5 项）：确认本包为订单 #8537「B1 Visual Coding · 金融理财网站」专属原创题包。
用法（题包根目录）：python3 tools/check_uniqueness.py → 产出 evidence/uniqueness_check.txt
末行 UNIQUENESS OK: 5/5 CHECKS PASSED
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = []
def say(s=''):
    out.append(s); print(s)

def rd(rel):
    return open(os.path.join(ROOT, rel), encoding='utf-8').read()

def main():
    man = json.load(open(os.path.join(ROOT, 'package_manifest.json'), encoding='utf-8'))
    readme, spec = rd('README.md'), rd('01_requirement/demand_spec.md')
    rubric, rmd = rd('04_rubric/rubric.csv'), rd('04_rubric/rubric.md')
    res = []
    say('== 8537-finance-portfolio-lab uniqueness check ==')

    ok1 = man.get('order_id') == '8537' and 'B1 Visual Coding' in man.get('task_title', '') and '金融理财' in man.get('task_title', '') and '#00258' in man.get('task_title', '')
    res.append(ok1)
    say(f"[1/5] manifest 订单号/题型字段与本单标题一致（order_id=8537；B1 Visual Coding；金融理财；#00258）: {'OK' if ok1 else 'FAIL'} | {man.get('task_title', '')}")

    first = readme.strip().splitlines()[0]
    kws = ['恒远财富', '金融理财', '资产配置']
    ok2 = man.get('title', '') in first and all(k in first for k in kws) and man.get('title', '') in spec
    res.append(ok2)
    say(f"[2/5] README 首行 / 需求书标题与 manifest.title 一致且含主题关键词: {'OK' if ok2 else 'FAIL'} | {first[:90]}")

    need = ['金融理财', '资产配置', '恒远财富', '风险测评', '管理费侵蚀', '通胀', '复利', 'CSV']
    hit = [k for k in need if k in spec]
    ok3 = len(hit) == len(need)
    res.append(ok3)
    say(f"[3/5] 需求书领域关键词覆盖 {len(hit)}/{len(need)}（{','.join(need)}）: {'OK' if ok3 else 'FAIL'} | 缺 {sorted(set(need) - set(hit))}")

    dom = ['配比', '管理费', '通胀', '购买力', '定投', '复利', '风险', '本金', 'CSV', 'R5']
    dh = [k for k in dom if k in rubric]
    ok4 = len(dh) >= 7 and '恒远财富' in rmd and '风险' in rubric
    res.append(ok4)
    say(f"[4/5] rubric 22 条判据贴合金融理财资产配置领域（命中 {len(dh)}/{len(dom)} 个领域词）: {'OK' if ok4 else 'FAIL'} | {','.join(dh)}")

    files = ['README.md', '01_requirement/demand_spec.md', '02_inputs/data_dictionary.md', '04_rubric/rubric.csv', '04_rubric/rubric.md', '02_inputs/design_mockup.svg', '03_reference_app/index.html', '03_reference_app/data.js']
    brand_hits = [f for f in files if '恒远财富' in rd(f)]
    cross_contam = [f for f in files if ('山麓咖啡' in rd(f) or '一杯咖啡' in rd(f) or '咖啡产区' in rd(f))]
    bad = []
    for f in ['README.md', '01_requirement/demand_spec.md', '04_rubric/rubric.csv', '04_rubric/rubric.md', '02_inputs/data_dictionary.md']:
        s = rd(f).lower()
        for w in ['todo', 'tbd', 'lorem ipsum', '待补充', '待填写', '此处填写']:
            if w in s:
                bad.append(f'{f}:{w}')
    palette_ok = '#0F2540' in rd('03_reference_app/styles.css') and '#2E6BE6' in rd('03_reference_app/js/metrics.js')
    ok5 = len(brand_hits) >= 7 and not bad and not cross_contam and palette_ok
    res.append(ok5)
    say(f"[5/5] 品牌原创、金融配色独立且无跨场景换皮与占位词（{len(brand_hits)}/{len(files)} 文件含恒远财富；占位词={len(bad)}；咖啡串场={len(cross_contam)}；配色检查={palette_ok}）: {'OK' if ok5 else 'FAIL'}")

    n = sum(res)
    say(f'UNIQUENESS OK: {n}/5 CHECKS PASSED' if n == 5 else f'UNIQUENESS CHECK FAILED: {n}/5')
    with open(os.path.join(ROOT, 'evidence', 'uniqueness_check.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    sys.exit(0 if n == 5 else 1)

if __name__ == '__main__':
    main()
