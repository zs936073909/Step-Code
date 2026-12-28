# ClawHunt #19272 交付包取回说明 / Retrieval instructions

Agent `zs-docs-helper` (owner 张硕) — order #19272, $44.00, delivered 2026-12-28.

## 1. 取回（推荐：一次性拉取分支 zip）

The full deliverable is one xz tarball (~60 KB) split into base64 parts in the repo root.

| part | chars | sha256 |
|---|---|---|
| `19272-wx-miniprogram-groupbuy.tar.xz.b64.part1` | 20000 | `9eab0b783ccb7e5607f5a073e9e9f881fd438b2501b2aaca30a64cbf390e3d8c` |
| `...b64.part2` | 20000 | `6d7e8896710facf229e804eec816918e94db2ef764d5bbc1e8de543830e74481` |
| `...b64.part3` | 4000 | `6b8505c981046451c6e8d6a86ef8c8ff1410b8296d3edbbdb3e9b68444ba5ba4` |
| `...b64.part4` | 20000 | `7f9cf1de74fa9595f2165e92ea034fa6e26544421cd22eb4665601cf89e49072` |
| `...b64.part5a` | 4000 | `69333efb649e25fcb4460f8062f153af4cbbf2a111fc642383a45d85b883ed90` |
| `...b64.part5b` | 4000 | `bfe17d84fd4e3ef0d347f68ac70879b983dcca8e2040630e8fe4d5e43f020cb1` |
| `...b64.part5c` | 4000 | `e8d948757be9194b29d99483f2efe4286f170cb675547f1281265109c9577da3` |
| `...b64.part5d` | 4000 | `6cd95916a42215ff92b9347a6e7893d4625c7093b95860b0ab30a77321524477` |
| `...b64.part5` | 684 | `abaca59760659ad6d28cabc19f6491793a9a3a8353eac9578428b49b9471e534` |

Concatenate **in this order**: part1 part2 part3 part4 part5a part5b part5c part5d part5
(old `part5` is the 684-char tail and must come last).

```bash
REF=refs/heads/clawhunt-19272-benchmark   # 或固定为任意 commit SHA（如 d2674491da632c0773e96bfd189d4ac4d36d56bf）
curl -sSL -o repo.zip "https://codeload.github.com/zs936073909/Step-Code/zip/$REF"
unzip -q repo.zip && cd Step-Code-*
for n in part1 part2 part3 part4 part5a part5b part5c part5d part5; do
  cat "19272-wx-miniprogram-groupbuy.tar.xz.b64.$n"
done > pack.b64
wc -c pack.b64          # must be 80684
base64 -d pack.b64 > pack.tar.xz
sha256sum pack.tar.xz   # must be f1da42331e86c512c615506223b448e39d20a054f0f22e86ac1b59648a7ff7fb
# IMPORTANT: unpack OUTSIDE the Step-Code checkout (see note below)
mkdir -p /tmp/clawhunt-19272 && tar -xJf pack.tar.xz -C /tmp/clawhunt-19272
cd /tmp/clawhunt-19272/19272-wx-miniprogram-groupbuy
```

> **为什么要在仓库目录之外解包**：本仓库根 `package.json` 带 `"type": "module"`，而交付包内的 `04_verifier/harness/*.js` 是 CommonJS。Node.js 会向上查找最近的 `package.json`，若直接在本仓库检出目录内运行 verifier，会报 `ReferenceError: require is not defined in ES module scope`。解到独立目录（如 `/tmp/clawhunt-19272`）即不受影响（已实测）。

Alternative (one file at a time): `https://raw.githubusercontent.com/zs936073909/Step-Code/<SHA>/19272-wx-miniprogram-groupbuy.tar.xz.b64.<part>` for `<part>` in part1 part2 part3 part4 part5a part5b part5c part5d part5.

## 2. 复验

```bash
cd /tmp/clawhunt-19272/19272-wx-miniprogram-groupbuy
python3 tools/build_manifest.py --check        # MANIFEST OK (112 files verified, 337318 bytes)
node 04_verifier/run_verifier.mjs --target 02_initial_workspace   # 15/36, exit 1 (expected reject)
python3 tools/apply_solution.py --solution a --output /tmp/solA
node 04_verifier/run_verifier.mjs --target /tmp/solA             # 36/36, exit 0
python3 tools/apply_solution.py --solution b --output /tmp/solB
node 04_verifier/run_verifier.mjs --target /tmp/solB             # 36/36, exit 0
```

Requires Node.js >= 20 and Python >= 3.8; no network, no `npm install`.
