# 许可与来源（LICENSE_AND_SOURCES）

| 内容 | 路径 | 许可 |
|---|---|---|
| 全部源代码（参考应用、生成与校验脚本、浏览器实测脚本） | `03_reference_app/**`、`tools/**` | MIT（全文见 `LICENSE`） |
| 合成数据、需求书、设计标注稿、数据字典、rubric、追溯表与其余文档 | `02_inputs/**`、`01_requirement/**`、`04_rubric/**`、`evidence/**`、`README.md` 等 | CC0 1.0 Universal（法律文本全文见 `LICENSE-CC0.txt`） |

## 来源说明
- **全部数据为原创虚构合成**：品牌「山麓咖啡」、五个产区、五段加工链路、五条渠道、月度产量均由 `tools/gen_data.py`（随机种子 `seed=20261227`，Python 标准库）确定性生成；不存在对任何真实企业台账、第三方数据库或版权素材的复制。产区名使用云南真实地名仅作叙事背景，数值均为虚构。
- **参考应用与视觉稿**：`03_reference_app/**` 与 `02_inputs/design_mockup.svg` 为本包原创手写（原生 SVG + CSS + ES6，无第三方库、无 CDN、无外部字体文件）；字体仅引用系统字体回退栈（Noto Sans CJK SC / Noto Sans SC / Microsoft YaHei 等），**不随包分发任何字体文件**。
- **无第三方素材**：包内不含任何外链图片、图标库、模板或生成式素材；`evidence/screenshots/*.png` 为自写 harness 对自写参考应用的真实截屏。
- **许可全文**：`LICENSE`（MIT，22 行，标准文本）；`LICENSE-CC0.txt`（CC0 1.0 Universal 法律文本，来源 https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt，与官方文本逐字一致）。
- 若需将代码用于商业交付：MIT 与 CC0 均允许，保留 `LICENSE` 版权声明即可。
