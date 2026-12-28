# 恒远财富投资者资产配置网站（金融理财 · 资产配置 · 风险测评 · 复利模拟）— 订单 #8537 题包

本包是 ClawHunt 订单 **#8537**（`[客户代发] B1 Visual Coding 网站开发·金融理财·专家·#00258`，平台托管预算 $56）的完整原创题包，围绕虚拟财富教育品牌 **「恒远财富实验室」** 的投资者资产配置网站构建：含两轮演进需求书与验收追溯、固定种子合成数据、可直接离线运行的纯前端参考网站（四件套核心代码 + 内嵌数据）、22 条可判定评分细则（视觉 7 / 功能 8 / 定量 7），以及可一键重跑的量化与浏览器自检工具链。

> 风险提示与虚构声明：恒远财富实验室为本题虚构教学品牌，页面中的资产配比、年化毛收益 3.2%–8.8%、管理费率 0.2%/1.5% 均为教学假设，不构成任何真实投资建议或收益承诺。

## 1. 一键打开参考网站

- **离线方式**：直接用浏览器打开 `03_reference_app/index.html`（数据已内嵌于 `data.js`，`file://` 协议下无需服务器、无跨域问题）。
- **本地 HTTP 方式**：在题包根目录执行 `python3 -m http.server 8765 --directory 03_reference_app`，访问 `http://127.0.0.1:8765/`。
- 纯原生 HTML/CSS/JavaScript/SVG，无任何 npm 依赖、无 CDN 字体/脚本、运行期零外部网络请求。

## 2. 目录结构

```text
01_requirement/
  demand_spec.md               两轮需求演进（R0 → R1 口径严谨化 → R2 离线/可访问性强化）、F-01~F-18 详细规格与公式口径
  requirements_traceability.md F-01~F-18、AC1–AC5 与 22 条 Rubric 的双向追溯矩阵
02_inputs/
  design_mockup.svg / .png     1440×900 视觉设计稿（SVG 矢量稿 + 像素标注 + PNG 渲染图）
  data_dictionary.md           全部数据文件与字段、单位、区间说明
  data/                        固定种子（20261228）合成数据：params.json、allocation_presets.json、quiz.json 及 3 个 CSV
03_reference_app/              参考网站完整实现
  index.html                   页面语义结构与全部挂载节点（横幅/KPI/计算器/配比/曲线/费率侵蚀/方案对比/问卷/导出）
  styles.css                   深蓝金融主题样式、卡片栅格、响应式断点与打印样式
  data.js                      由 02_inputs/data 聚合生成的 window.FINANCE_DATA（免 fetch）
  js/metrics.js                UMD 纯函数层：配比读取、输入校验、复利终值、序列与购买力、费率侵蚀、问卷计分、CSV 生成
  js/charts.js                 原生 SVG 渲染：4 段扇环配比图（data-pct/data-frac）与三序列增长曲线（刻度/锚点/十字线层）
  js/app.js                    页面状态、DOM 同步、事件绑定、方案快照、问卷交互、导出与 window.HengyuanApp 测试接口
04_rubric/
  rubric.csv / rubric.md       22 条评分细则（VIS-01~07、FUN-01~08、QUA-01~07），含步骤、预期与容差
tools/                         gen_data.py、build_data_js.py、verify_numbers.py、browser_check.mjs、check_structure.py、check_uniqueness.py、build_manifest.py
evidence/                      量化与浏览器实测报告、6 张场景截图、来源追溯表
package_manifest.json          全包文件 SHA-256 与字节数清单
```

## 3. 复现自检（全部脚本在题包根目录执行）

| 顺序 | 命令 | 预期输出 / 产物 |
| --- | --- | --- |
| 1 | `python3 tools/gen_data.py` | 固定种子重新生成 `02_inputs/data/`（幂等） |
| 2 | `python3 tools/build_data_js.py` | 重新生成 `03_reference_app/data.js` |
| 3 | `python3 tools/verify_numbers.py` | `checks: 58/58 passed \| RESULT: ALL QUANTITATIVE CHECKS PASSED`，写入 `evidence/verification_results.json` |
| 4 | `node tools/browser_check.mjs` | 无头 Chromium 实测（≥80 项断言，覆盖全部 22 条 Rubric、HTTP 与 `file://` 双协议、零外部请求），重拍 6 张截图并写入 `evidence/browser_check.txt` |
| 5 | `python3 tools/build_manifest.py` | 重新生成 `package_manifest.json`（稳定哈希清单，排除自引用与运行报告类文件） |
| 6 | `python3 tools/check_structure.py` | `STRUCTURE OK: 5/5 CHECKS PASSED`（检查目录文件、manifest 哈希、零外链、rubric 结构、追溯闭环与量化报告全过） |
| 7 | `python3 tools/check_uniqueness.py` | `UNIQUENESS OK: 5/5 CHECKS PASSED`（校验订单号、品牌贴合度、领域词覆盖、非其他题包换皮且无占位符） |

注：`tools/browser_check.mjs` 依赖 Node 18+（使用内置 `fetch` 与 WebSocket 客户端，Node 24 实测通过）与本机 Chromium（可通过 `--chromium /path/to/chromium` 或环境变量 `CHROMIUM` 指定）。

## 4. 核心计算口径速查

- 净年化收益率 `r_net = r_gross − fee_pct`：R1–R5 毛收益假设为 3.2% / 4.6% / 6.0% / 7.4% / 8.8%，管理费默认 1.5%，低费率开关开启后为 0.2%。
- 名义终值（按年计息、定投折算年末投入）：`FV(t) = P·(1+r)^t + (PMT·12)·[((1+r)^t − 1)/r]`。
- 实际购买力：`Real(t) = Nominal(t) / (1 + π)^t`（默认年通胀率 `π = 2.0%`）。
- 管理费侵蚀：固定对比管理费 0.2%（净 `r_gross−0.2%`）与 1.5%（净 `r_gross−1.5%`）两档终值，差额 `drag = fv_low − fv_high`。
- 默认参数（P=100,000、Y=10、PMT=2,000、R3、费率 1.5%、通胀 2.0%）：名义终值 **450,213.97 元**；低费率终值 **489,117.90 元**；10 年费率侵蚀差额 **38,903.94 元**。
- 风险测评：8 题各 1–4 分，总分 8–32；区间 R1 8–12、R2 13–17、R3 18–22、R4 23–27、R5 28–32。

## 5. 授权与原创声明

代码采用 MIT License（见 `LICENSE`），需求文档、数据、设计稿与评分细则采用 CC0 1.0 公有领域贡献（见 `LICENSE-CC0.txt`），明确授权用于 AI 模型训练、评测、改写与商业再分发。详见 `LICENSE_AND_SOURCES.md` 与 `evidence/source_traceability.csv`。
