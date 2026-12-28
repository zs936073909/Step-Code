# 山麓咖啡产业链动态数据信息图《一杯咖啡的旅程》— B1 Visual Coding · 信息图 · 中等 · 订单 #11793（#02782）参考题包

> 委托编号 CH-B1-02782（ClawHunt 订单 #11793）· 交付物：一张 **1080×1920 竖版**、**纯原生 SVG + CSS + ES6（零依赖）**、带时间轴动画与交互的产业链数据信息图（单页静态 Web 工程）及其配套「需求书 / 合成台账 / 设计标注稿 / 评分 rubric / 验证证据 / 工具脚本」。
> 全部数据为虚构品牌「山麓咖啡」的原创合成数据（`seed=20261227`）；代码 MIT、数据与文档 CC0 1.0。

## 1. 一键复核对（干净环境，无需安装任何依赖）

```bash
cd 11793-infographic-coffee-journey
python3 tools/verify_numbers.py      # 40/40 定量核对 → 末行 RESULT: ALL QUANTITATIVE CHECKS PASSED
python3 tools/check_uniqueness.py    # 5/5 唯一性 → 末行 UNIQUENESS OK: 5/5 CHECKS PASSED
python3 tools/check_structure.py     # 5/5 结构自检 → 末行 STRUCTURE OK: 5/5 CHECKS PASSED
```
- 运行环境（本次实测）：Debian 12 (bookworm) · Python 3.11.2 · Node.js v24.22.1 · Chromium 156.0.8078.73 · Pillow 13.0.0。`verify_numbers.py` 需 Node（仅标准库加载页面纯函数层），其余仅 Python 3 标准库。
- 预期结果已固化在 `evidence/verification_results.json`、`evidence/structure_check.txt`、`evidence/uniqueness_check.txt`。

## 2. 看参考成品（30 秒）

```bash
python3 -m http.server 8080 -d 03_reference_app
# 浏览器打开 http://localhost:8080/   （也可直接双击 03_reference_app/index.html，file:// 离线可用）
```
- 页面打开即从 0 → 8000 ms 自动播放：路径生长 → 9 个指标数字滚动 → 加工链揭示 → 环形图展开 → 图例条生长；播放完自动停住。
- 控制条：播放/暂停（空格）、重播、0.5×/1×/2×、进度条（拖动，←/→ ±100 ms、Home/End）、导出 SVG、导出 PNG。
- 交互：图例 hover / 点击 / 聚焦（Tab）联动高亮对应扇区（3 px 描边、其余 30% 透明度），底部明细条显示「名称 · 占比 · 万杯 · 均价」；Esc 或再点一次取消。
- 控制台可调 `CoffeeApp.setData(...)`（如把 `params.roast_loss_pct` 改成 20 看全页联动）、`CoffeeApp.resetData()`、`CoffeeApp.seek(4000)`、`CoffeeApp.exportSVG()`、`CoffeeApp.exportPNG()`。

## 3. 目录结构与交付清单

| 路径 | 内容 |
|---|---|
| `01_requirement/demand_spec.md` | 需求说明书（R1–R3 场景与视觉规范、F-01 ~ F-18 逐条口径与公式、边界、色板/字号/栅格、动效参数） |
| `01_requirement/requirements_traceability.md` | 需求追溯矩阵：F-01 ~ F-18 → 代码落点 → rubric → 证据 |
| `02_inputs/data/{regions,stages,channels,monthly_output}.csv`、`params.json` | 合成台账（5 产区 / 5 段工艺 / 5 渠道 / 15 行月度产量 / 全局参数） |
| `02_inputs/data_dictionary.md` | 数据字典与派生口径、异常态约定 |
| `02_inputs/design_mockup.svg` | 1440×900 设计标注稿（六分区线框 + 色板 + 字号 + 栅格 + 动效时间轴） |
| `03_reference_app/` | **参考成品**：`index.html`、`styles.css`、`data.js`、`js/{metrics,timeline,charts,app}.js`（零依赖，约 44KB 源码） |
| `04_rubric/rubric.csv`、`04_rubric/rubric.md` | 评分 rubric **22 条**（视觉 7 / 功能 8 / 定量 7），列：`id,category,criterion,steps,expected,tolerance` |
| `tools/` | `gen_data.py`（种子生成数据）、`build_data_js.py`（CSV→data.js）、`verify_numbers.py`、`check_structure.py`、`check_uniqueness.py`、`browser_check.mjs.gz.b64` + `unpack_assets.py`（还原浏览器实测脚本） |
| `evidence/` | 实测与校验证据：`browser_check.txt`（63/63 PASS 逐项日志）、`browser_check.json`（精简摘要）、`verification_results.json`（40 项定量核对）、`structure_check.txt`、`uniqueness_check.txt`、`source_traceability.csv`（23 项数据溯源）、`export_diff.txt`（导出保真核对）、`exported_frame_t4000.svg`（t=4000 ms 导出矢量帧） |
| `LICENSE`、`LICENSE-CC0.txt`、`LICENSE_AND_SOURCES.md` | MIT 全文、CC0 1.0 法律文本全文、许可与来源说明 |
| `package_manifest.json` | 全包文件清单：bytes + SHA-256（gzip+base64 资产另登记解码后 sha256） |

> 6 张 1080×1920 实拍截图（`01_overview` / `02_interaction_filter` / `03_detail_view` / `04_param_change` / `05_edge_case` / `06_export_result`）与辅助帧为 PNG 二进制，随**交付 ZIP** 提供，不在本仓库正文；可按下方「浏览器实测」在任一干净环境一键重拍（写入 `evidence/screenshots/`）。

## 4. 浏览器实测（重拍证据 / 复现 63 项断言）

```bash
python3 tools/unpack_assets.py        # 还原 tools/browser_check.mjs（约 42KB，gzip+base64 存档）
node tools/browser_check.mjs          # 需 Node 24（内置 WebSocket）+ Chromium；可用 --chromium /路径/chromium 指定
```
- 脚本零 npm 依赖：自起本地静态服务器托管 `03_reference_app/`，通过 Chromium DevTools Protocol 驱动无头浏览器，逐项断言 F-01 ~ F-18（含 5 档视口响应式、键盘、倍速、图例联动、空数组/非法值/空数据异常态、`setData(roast_loss_pct=20)` 联动、导出 SVG 以 file:// 独立复测），并写出 `evidence/browser_check.{txt,json}`、`evidence/exported_frame_t4000.{svg,png}` 与 `evidence/screenshots/*.png`。
- 本次真实运行记录见 `evidence/browser_check.txt`（63/63 PASS，0 FAIL；外部网络请求 0，控制台错误 0）。

## 5. 关键数字速查（详见 demand_spec 与 verification_results.json）

12.5 万亩 · 1.8 万吨 · 144.0 kg/亩 · 45 天 · 16% · 8.4 亿杯 · 230.1 万杯/日 · 175.4 亿元 · 20.88 元/杯；熟豆 15120 吨；渠道杯量 26880/23520/15120/11760/6720 万杯。

## 6. 验收对照建议

1. 先跑 `verify_numbers.py`（定量 7 条 → QUA-01 ~ QUA-07）与 `browser_check.mjs`（视觉/功能 15 条 → VIS-01 ~ VIS-07、FUN-01 ~ FUN-08 对应断言）。
2. 逐条按 `04_rubric/rubric.csv` 的 `steps` 人工抽查 `expected` 与 `tolerance`；建议门槛 ≥ 20/22 且定量 7/7。
3. 数据口径有疑问时查 `02_inputs/data_dictionary.md` 与 `evidence/source_traceability.csv`。

许可：代码 MIT（`LICENSE`）；数据、文档、视觉稿 CC0 1.0（`LICENSE-CC0.txt`、`LICENSE_AND_SOURCES.md`）。
