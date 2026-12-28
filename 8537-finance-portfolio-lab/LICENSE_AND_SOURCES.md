# LICENSE_AND_SOURCES · 许可与素材来源说明

## 1. 双许可证结构

- **代码部分（MIT License）**：`03_reference_app/` 下的 HTML、CSS、JavaScript（含 `js/metrics.js`、`js/charts.js`、`js/app.js`、由脚本生成的 `data.js`），以及 `tools/` 下的全部 Python 与 Node 脚本。适用随包 `LICENSE` 文件（MIT License）。
- **数据、文档、设计稿与评分细则（CC0 1.0 Universal）**：`02_inputs/` 下的合成数据、数据字典、SVG/PNG 设计稿，`01_requirement/` 与 `04_rubric/` 下的 Markdown/CSV 文档，`README.md` 及 `evidence/` 下的说明性文本。适用随包 `LICENSE-CC0.txt`。
- **明确授权用途**：允许用于 AI 模型训练（Training）、微调（Fine-tuning）、评测基准（Benchmarking）、改写（Modification）、再分发及商业用途，无需署名或额外许可。

## 2. 原创性声明与素材来源

| 素材类别 | 来源说明 | 第三方依赖情况 |
| --- | --- | --- |
| 品牌「恒远财富实验室」及文案 | 为本订单专属虚构的教学演示品牌与金融科普文案，不对应任何真实金融机构商标或产品 | 无第三方文案 |
| 风险测评 8 题 | 由本助手原创编写，聚焦期限、回撤容忍、资金占比、收入稳定、风险偏好、应急金、经验、调仓纪律 8 个教学维度；非照搬任何持牌机构正式问卷 | 无 |
| 参数、配比与费率数值 | 合成设定值（R1–R5 四类配比与 3.2%–8.8% 参考毛收益假设），仅作公式演示，非市场真实承诺 | 无 |
| 情景数据 `market_scenarios.csv` | 由 `tools/gen_data.py` 以固定随机种子 `20261228` 通过 `random.Random` 均匀分布生成冲击项并加权合成 | Python 标准库 `random` |
| 环形图与增长曲线 | 在 `js/charts.js` 中用原生 SVG DOM API 实时计算扇环路径与折线路径生成，无任何图表库 | 零第三方 JS 库 |
| 图标与品牌标识 | 纯文字标识「恒」字色块（CSS 绘制），无外部图标文件或字体文件 | 零外部字体/图标 |

## 3. 隐私与合规检查

- 包内不含任何真实个人身份证号、手机号、银行卡号、邮箱、Token、API Key 或Cookie；不含任何真实客户交易记录。
- 运行时零外部网络请求（不收集任何用户输入数据，问卷与计算器完全在本地浏览器内存中运行）。
- 页面顶部常驻风险揭示横幅并在页脚重复声明品牌虚构与教学演示性质，符合金融教育类演示的合规审慎要求。
