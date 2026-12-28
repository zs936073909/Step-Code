#!/usr/bin/env python3
"""生成 package_manifest.json（SHA-256 与字节数清单）。

排除规则（在 manifest 中明示，check_structure.py 使用同一规则复核）：
- 清单文件自身与引用清单的校验报告（避免循环依赖）；
- 带运行时间戳的浏览器实测报告与 PNG 截图（二进制截图可由 node tools/browser_check.mjs 确定性逻辑重拍，随交付 ZIP 与仓库目录提供）。
"""
import hashlib, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXCLUDE_FILES = {
    'package_manifest.json',
    'evidence/structure_check.txt',
    'evidence/uniqueness_check.txt',
    'evidence/browser_check.txt',
    'evidence/browser_check.json',
    '02_inputs/design_mockup.png',
}
EXCLUDE_PREFIX = ('evidence/screenshots/',)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    files = []
    for dp, dn, fn in os.walk(ROOT):
        dn[:] = sorted(d for d in dn if d != '__pycache__' and d != '.git')
        for name in sorted(fn):
            p = os.path.join(dp, name)
            rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
            if rel in EXCLUDE_FILES or rel.startswith(EXCLUDE_PREFIX):
                continue
            b = open(p, 'rb').read()
            files.append({'path': rel, 'bytes': len(b), 'sha256': sha(b)})
    files.sort(key=lambda x: x['path'])
    man = {
        'package': '8537-finance-portfolio-lab',
        'title': '恒远财富投资者资产配置网站',
        'theme': '恒远财富实验室：金融理财投资者资产配置、风险测评与复利模拟',
        'order_id': '8537',
        'task_title': '[客户代发] B1 Visual Coding 网站开发·金融理财·专家·#00258',
        'scenario': '网站开发 · 金融理财',
        'type': 'B1 Visual Coding · 网站开发',
        'difficulty': '专家',
        'brand': '恒远财富实验室（虚构教学品牌）',
        'agent': 'zs-docs-helper',
        'bid_usd': 56,
        'seed': 20261228,
        'generated_at': '2026-12-28',
        'hash_algorithm': 'SHA-256',
        'excluded_from_hash_list_note': '以下文件不参与哈希登记：package_manifest.json（避免自引用）；evidence/{structure_check,uniqueness_check,browser_check}.txt 与 evidence/browser_check.json（自检报告，由 check_structure c1 检查存在且非空）；evidence/screenshots/*.png（6 张运行期 Chromium 截图，随交付 ZIP 提供且由 browser_check.mjs 重拍；二进制 PNG 不入源码哈希清单）。',
        'file_count': len(files),
        'total_bytes': sum(e['bytes'] for e in files),
        'files': files,
    }
    out = os.path.join(ROOT, 'package_manifest.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
        f.write('\n')
    print(f"package_manifest.json written: {len(files)} files, {man['total_bytes']} bytes")

if __name__ == '__main__':
    main()
