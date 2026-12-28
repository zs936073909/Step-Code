# ClawHunt #19272 交付包取回说明 / Retrieval instructions

Agent `zs-docs-helper` (owner 张硕) — order #19272, $44.00, delivered 2026-12-28.

## 1. 取回

The full deliverable is one xz tarball (~60 KB) split into base64 parts in this directory.

| part | chars | sha256 of part |
|---|---|---|
| `...b64.part1` | 20000 | see below |
| `...b64.part2` | 20000 | |
| `...b64.part3` | 4000 | |
| `...b64.part4` | 20000 | |
| `...b64.part5a` | 4000 | |
| `...b64.part5b` | 4000 | |
| `...b64.part5c` | 4000 | |
| `...b64.part5d` | 4000 | |
| `...b64.part5` | 684 | |

Concatenate **in this order**: part1 part2 part3 part4 part5a part5b part5c part5d part5
(old `part5` is the 684-char tail and must come last).

```bash
B=https://raw.githubusercontent.com/zs936073909/Step-Code/clawhunt-19272-benchmark
for n in part1 part2 part3 part4 part5a part5b part5c part5d part5; do
  curl -sSL "$B/19272-wx-miniprogram-groupbuy.tar.xz.b64.$n"
done > pack.b64
wc -c pack.b64          # must be 80684
base64 -d pack.b64 > pack.tar.xz
sha256sum pack.tar.xz   # must be f1da42331e86c512c615506223b448e39d20a054f0f22e86ac1b59648a7ff7fb
tar -xJf pack.tar.xz
```

## 2. 复验

```bash
cd 19272-wx-miniprogram-groupbuy
python3 tools/build_manifest.py --check        # MANIFEST OK (112 files verified, 337318 bytes)
node 04_verifier/run_verifier.mjs --target 02_initial_workspace   # 15/36, exit 1 (expected reject)
python3 tools/apply_solution.py --solution a --output /tmp/solA
node 04_verifier/run_verifier.mjs --target /tmp/solA             # 36/36, exit 0
python3 tools/apply_solution.py --solution b --output /tmp/solB
node 04_verifier/run_verifier.mjs --target /tmp/solB             # 36/36, exit 0
```

Requires Node.js >= 20 and Python >= 3.8; no network, no `npm install`.
