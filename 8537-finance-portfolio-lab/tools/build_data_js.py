#!/usr/bin/env python3
"""把 02_inputs/data/ 的合成数据打包为浏览器免 fetch 的 03_reference_app/data.js（确定性、幂等）。"""
import csv, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, '02_inputs', 'data')

def load_csv(name):
    with open(os.path.join(D, name), encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))

def main():
    bundle = {
        'params': json.load(open(os.path.join(D, 'params.json'), encoding='utf-8')),
        'presets': json.load(open(os.path.join(D, 'allocation_presets.json'), encoding='utf-8')),
        'quiz': json.load(open(os.path.join(D, 'quiz.json'), encoding='utf-8')),
        'asset_classes': load_csv('asset_classes.csv'),
        'fee_tiers': load_csv('fee_tiers.csv'),
        'market_scenarios': load_csv('market_scenarios.csv'),
    }
    body = json.dumps(bundle, ensure_ascii=False, indent=1)
    out = '/* 由 tools/build_data_js.py 依据 02_inputs/data/ 生成，请勿手改。 */\nwindow.FINANCE_DATA = ' + body + ';\n'
    p = os.path.join(ROOT, '03_reference_app', 'data.js')
    with open(p, 'w', encoding='utf-8') as f:
        f.write(out)
    print('data.js written:', len(out.encode('utf-8')), 'bytes')

if __name__ == '__main__':
    main()
