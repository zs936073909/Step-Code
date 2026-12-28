#!/usr/bin/env python3
"""独立复算 02_inputs 数据并与页面计算层（03_reference_app/js/metrics.js + timeline.js）逐项核对。

用法（题包根目录）：python3 tools/verify_numbers.py
产出：evidence/verification_results.json，末行打印 RESULT: ALL QUANTITATIVE CHECKS PASSED
依赖：Python 3 标准库 + Node.js（仅用于加载页面纯函数层）。
"""
import csv, json, os, subprocess, sys, tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, '02_inputs', 'data')

def rd(name):
    with open(os.path.join(D, name), newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

def close(a, b, tol):
    return abs(float(a) - float(b)) <= tol

def main():
    params = json.load(open(os.path.join(D, 'params.json'), encoding='utf-8'))
    regions, stages, channels, months = rd('regions.csv'), rd('stages.csv'), rd('channels.csv'), rd('monthly_output.csv')

    # ---------- 独立复算（只读 CSV/JSON，不引用 JS） ----------
    area = sum(int(r['area_mu']) for r in regions)                 # 亩
    yld = sum(int(r['yield_ton']) for r in regions)                # 吨
    myld = sum(float(m['yield_ton']) for m in months)
    per_mu = yld * 1000.0 / area                                   # kg/亩
    cum, cums, days_list = 0, [], []
    for s in sorted(stages, key=lambda x: int(x['seq'])):
        days_list.append(int(s['days'])); cum += int(s['days']); cums.append(cum)
    cycle = cum
    loss = float(params['roast_loss_pct']); dose_g = float(params['dose_g']); dpy = int(params['days_per_year'])
    roasted = yld * (100 - loss) / 100.0
    annual = round(roasted * 1000.0 / (dose_g / 1000.0), 6)
    daily = annual / dpy
    share_sum = sum(float(c['share_pct']) for c in channels)
    avg_price = sum(float(c['share_pct']) * float(c['avg_price_yuan']) for c in channels) / share_sum
    retail = annual * avg_price
    ch_rows = [{'id': c['channel_id'], 'name': c['name'], 'share_pct': float(c['share_pct']),
                'avg_price_yuan': float(c['avg_price_yuan']),
                'cups_wan': annual * float(c['share_pct']) / share_sum / 1e4} for c in channels]

    exp_texts = {
        'M01': f"{area / 1e4:.1f}", 'M02': f"{yld / 1e4:.1f}", 'M03': f"{per_mu:.1f}", 'M04': f"{cycle:.0f}",
        'M05': f"{loss:.0f}", 'M06': f"{annual / 1e8:.1f}", 'M07': f"{daily / 1e4:.1f}",
        'M08': f"{retail / 1e8:.1f}", 'M09': f"{avg_price:.2f}",
    }

    # ---------- 通过 Node 加载页面纯函数层取“实测值” ----------
    node_src = r'''
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = process.argv[2];
const sandbox = { console };
sandbox.self = sandbox; sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(root, '03_reference_app/data.js'), 'utf8'), sandbox);
vm.runInContext(fs.readFileSync(path.join(root, '03_reference_app/js/metrics.js'), 'utf8'), sandbox);
vm.runInContext(fs.readFileSync(path.join(root, '03_reference_app/js/timeline.js'), 'utf8'), sandbox);
const data = sandbox.window.INFOGRAPHIC_DATA, M = sandbox.CoffeeMetrics, T = sandbox.CoffeeTimeline;
const m = M.computeMetrics(data);
const out = {
  metrics: m, texts: Object.fromEntries(m.display.map(d => [d.key, d.text])),
  t1500: Object.fromEntries(m.display.map(d => [d.key, M.fix(T.numberValue(1500, d.value, d.start, d.duration), d.decimals)])),
  t4000: Object.fromEntries(m.display.map(d => [d.key, M.fix(T.numberValue(4000, d.value, d.start, d.duration), d.decimals)])),
  sweep4000: data.channels.map((c, i) => T.segmentSweep(4000, Number(c.share_pct), i)),
  sweep8000: data.channels.map((c, i) => T.segmentSweep(8000, Number(c.share_pct), i)),
  path: { m1500: T.pathProgress(1500, T.PATH_MOUNTAIN.start, T.PATH_MOUNTAIN.end), r1500: T.pathProgress(1500, T.PATH_ROUTE.start, T.PATH_ROUTE.end), m3000: T.pathProgress(3000, 600, 3000), r3600: T.pathProgress(3600, 1200, 3600) },
  chain: { t2000: T.chainReveal(2000), t2300: T.chainReveal(2300), t2600: T.chainReveal(2600) },
  legend8000: data.channels.map(c => Number(c.share_pct) / 32 * 250),
  rem: T.remainingMs(3000, 2),
  // 参数热替换：烘焙损耗 16% → 20%
  mod20: (() => { const d = JSON.parse(JSON.stringify(data)); d.params.roast_loss_pct = 20; const x = M.computeMetrics(d); return { texts: Object.fromEntries(x.display.map(k => [k.key, k.text])), roasted: x.roasted_yield_ton, annual: x.annual_cups, retail: x.retail_value_yuan }; })(),
  modDose20: (() => { const d = JSON.parse(JSON.stringify(data)); d.params.dose_g = 20; const x = M.computeMetrics(d); return x.annual_cups; })(),
};
process.stdout.write(JSON.stringify(out));
'''
    tf = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8'); tf.write(node_src); tf.close()
    try:
        node_v = subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip()
        r = subprocess.run(['node', tf.name, ROOT], capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            print(r.stderr); sys.exit(1)
        js = json.loads(r.stdout)
    finally:
        os.unlink(tf.name)

    checks = []
    def ck(group, name, expected, actual, tol=1e-6):
        ok = (expected == actual) if isinstance(expected, (str, list, bool, dict)) else close(expected, actual, tol)
        checks.append({'group': group, 'name': name, 'expected': expected, 'actual': actual, 'abs_error': (abs(float(expected) - float(actual)) if isinstance(expected, (int, float)) else None), 'passed': bool(ok)})

    jm = js['metrics']
    ck('定量·F-02', '种植面积合计（亩）', area, jm['total_area_mu']); ck('定量·F-03', '年产量合计（吨）', yld, jm['total_yield_ton'])
    ck('定量·F-03', '月度合计=年度合计（吨）', myld, jm['monthly_total_ton']); ck('定量·F-03', '月度-年度一致性标志', True, jm['monthly_consistent'])
    ck('定量·F-04', '亩均产量（kg/亩）', round(per_mu, 6), round(jm['yield_per_mu_kg'], 6))
    ck('定量·F-05', '生长→门店周期（天）', cycle, jm['cycle_days']); ck('定量·F-05', '各环节累计天数端点', cums, [s['cumDay'] for s in jm['stages']]); ck('定量·F-05', '各环节天数序列', days_list, [s['days'] for s in jm['stages']])
    ck('定量·F-06', '烘焙损耗率（%）', loss, jm['roast_loss_pct']); ck('定量·F-07', '熟豆年产量（吨）', round(roasted, 6), round(jm['roasted_yield_ton'], 6))
    ck('定量·F-07', '年杯量（杯）', annual, jm['annual_cups']); ck('定量·F-08', '日均杯量（杯/日）', round(daily, 4), round(jm['daily_cups'], 4), 1e-3)
    ck('定量·F-10', '渠道占比合计（%）', share_sum, jm['share_sum']); ck('定量·F-09', '渠道加权均价（元/杯）', round(avg_price, 6), round(jm['weighted_avg_price'], 6))
    ck('定量·F-09', '终端零售额（元）', round(retail, 2), round(jm['retail_value_yuan'], 2), 1e-3)
    for i, c in enumerate(ch_rows):
        ck('定量·F-10', f"渠道 {c['id']} 年杯量（万杯）", round(c['cups_wan'], 4), round(jm['channels'][i]['cups_wan'], 4), 1e-6)
    ck('定量·F-10', '各渠道杯量合计=年杯量', True, bool(jm['channels_consistent']))
    ck('展示·M01~M09', '9 个展示指标终值文本', exp_texts, js['texts'])
    ck('展示·M01~M09', '指标顺序（动画起播 i=0..8）', ['M01', 'M02', 'M03', 'M04', 'M05', 'M06', 'M07', 'M08', 'M09'], [d['key'] for d in jm['display']])
    ck('动画·F-15', 't=1500ms 数字滚动中间态（M01 未到位）', '10.3', js['t1500']['M01']); ck('动画·F-15', 't=1500ms M02 未到位', '1.2', js['t1500']['M02']); ck('动画·F-15', 't=1500ms M03 未到位', '66.8', js['t1500']['M03']); ck('动画·F-15', 't=1500ms 末位指标 M09 仍未启动', '0.00', js['t1500']['M09'])
    ck('动画·F-15', 't=4000ms 九个指标全部到达终值', exp_texts, js['t4000'])
    ck('动画·F-16', 't=4000ms 环形扫角（度）', [86.40, 52.92, 19.44, 3.78, 0], [round(x, 2) for x in js['sweep4000']], 0.01)
    ck('动画·F-16', 't=8000ms 环形扫角合计 360°', 360.0, round(sum(js['sweep8000']), 6), 1e-6)
    ck('动画·F-14', '路径生长：山脉进度 600→3000ms（t=1500=0.375、t=3000=1）', [0.375, 1.0], [round(js['path']['m1500'], 6), js['path']['m3000']], 1e-6)
    ck('动画·F-14', '路径生长：路线进度 1200→3600ms（t=1500=0.125、t=3600=1）', [0.125, 1.0], [round(js['path']['r1500'], 6), js['path']['r3600']], 1e-6)
    ck('动画·F-14', '加工链揭示 2000→2600ms（t=2000=0、t=2300=0.5、t=2600=1）', [0.0, 0.5, 1.0], [js['chain']['t2000'], round(js['chain']['t2300'], 6), js['chain']['t2600']], 1e-6)
    ck('交互·F-17', '图例条终宽（px，maxWidth=250 按占比等比）', [250.0, 218.75, 140.625, 109.375, 62.5], [round(x, 3) for x in js['legend8000']], 1e-3)
    ck('播放·F-18', '倍速 2× 时 t=3000 剩余毫秒', 2500.0, js['rem'])
    ck('热替换·F-18', '改 roast_loss_pct=20 → 熟豆产量（吨）', 14400.0, js['mod20']['roasted']); ck('热替换·F-18', '改 roast_loss_pct=20 → 年杯量（杯）', 800000000.0, js['mod20']['annual'])
    ck('热替换·F-18', '改 roast_loss_pct=20 → 零售额（元）', 16704000000.0, round(js['mod20']['retail'], 2), 1e-3)
    ck('热替换·F-18', '改 roast_loss_pct=20 → M05=20 / M06=8.0 / M07=219.2 / M08=167.0', ['20', '8.0', '219.2', '167.0', '20.88'], [js['mod20']['texts'][k] for k in ['M05', 'M06', 'M07', 'M08', 'M09']])
    ck('热替换·F-18', '改 dose_g=20 → 年杯量（杯）', 756000000.0, js['modDose20'])

    passed = sum(1 for c in checks if c['passed']); total = len(checks)
    out = {'generated_at': '2026-12-28T09:14:36Z',  # 基线运行时间（固定值，重跑后证据文件字节保持一致）
           'env': {'python': sys.version.split()[0], 'node': node_v},
           'method': 'Python 仅用标准库从 02_inputs/data/*.csv+params.json 独立复算；实际值由 Node 加载 03_reference_app/js/metrics.js 与 timeline.js 纯函数层得出',
           'inputs': {'regions': len(regions), 'stages': len(stages), 'channels': len(channels), 'months': len(months)},
           'summary': {'total': total, 'passed': passed, 'failed': total - passed}, 'checks': checks}
    os.makedirs(os.path.join(ROOT, 'evidence'), exist_ok=True)
    with open(os.path.join(ROOT, 'evidence', 'verification_results.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    for c in checks:
        if not c['passed']:
            print(f"FAIL  [{c['group']}] {c['name']}: expected={c['expected']!r} actual={c['actual']!r}")
    print(f"checks: {passed}/{total} passed")
    print('RESULT: ALL QUANTITATIVE CHECKS PASSED' if passed == total else 'RESULT: QUANTITATIVE CHECKS FAILED')
    sys.exit(0 if passed == total else 1)

if __name__ == '__main__':
    main()
