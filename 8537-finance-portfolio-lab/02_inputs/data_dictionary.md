# 02_inputs/data · 数据字典与生成说明

全部数据均为**原创合成教学数据**，生成脚本 `tools/gen_data.py` 使用固定伪随机种子 `SEED = 20261228`，重复执行输出字节级一致；不含任何真实个人金融信息、客户信息或商业机密。品牌「恒远财富实验室」为虚构名称。

## 1. 文件总览

| 文件 | 格式 | 记录规模 | 主要用途 |
| --- | --- | --- | --- |
| `params.json` | JSON 对象 | 20 个顶层参数键 | 默认输入值、上下限、通胀区间、管理费档位、R1–R5 风险分数区间表 |
| `allocation_presets.json` | JSON 数组 | 5 条（R1–R5） | 各风险等级对应的中文名称、四类资产百分比配比与合成参考毛收益率 |
| `quiz.json` | JSON 数组 | 8 道题，每题 4 个选项 | 投资者风险测评问卷题干与选项分值（1–4 分） |
| `asset_classes.csv` | CSV（UTF-8） | 4 行 + 表头 | 四类资产英文键、中文名称与合成基准说明 |
| `fee_tiers.csv` | CSV（UTF-8） | 2 行 + 表头 | 低费率 0.2% 与主动管理 1.5% 两档管理费率示例 |
| `market_scenarios.csv` | CSV（UTF-8） | 60 行（12 情景 × 5 风险档） | 固定种子生成的宏观冲击情景下各档组合参考收益率（教学演示扩展数据） |

## 2. `params.json` 字段说明

| 字段 | 类型 | 单位/取值 | 说明 |
| --- | --- | --- | --- |
| `brand` | string | 恒远财富实验室 | 品牌名称 |
| `currency` | string | CNY | 记账币种（人民币元） |
| `principal_default` | number | 100000 元 | 可投资本金默认值 |
| `principal_min` / `principal_max` | number | 1000 / 10000000 元 | 本金软钳制下限与上限 |
| `years_default` | integer | 10 年 | 投资年限默认值 |
| `years_min` / `years_max` | integer | 1 / 20 年 | 投资年限合法范围（正整数） |
| `monthly_contrib_default` | number | 2000 元/月 | 月定投默认值 |
| `monthly_contrib_max` | number | 50000 元/月 | 月定投上限（下限为 0） |
| `inflation_default_pct` | number | 2.0 % | 年通胀率默认值 |
| `inflation_min_pct` / `inflation_max_pct` | number | 0.0 / 5.0 % | 年通胀率钳制范围 |
| `fee_low_pct` / `fee_high_pct` / `fee_default_pct` | number | 0.2 / 1.5 / 1.5 % | 管理费年费率档位与默认档 |
| `risk_bands` | array[5] | `{level,name,min_score,max_score}` | 风险测评分数区间（闭区间）：R1 8–12，R2 13–17，R3 18–22，R4 23–27，R5 28–32 |
| `fee_erode_years` | array[4] | `[5,10,15,20]` | 费用侵蚀默认展示年限节点 |
| `quiz_min_score` | integer | 8 | 8 题 × 1–4 分的理论最低总分 |
| `quiz_max_score` | integer | 32 | 8 题 × 1–4 分的理论最高总分 |

## 3. `allocation_presets.json` 字段说明

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `level` | string | 风险等级代码 `R1`–`R5` |
| `name` | string | 等级中文名称（保守型/稳健型/平衡型/成长型/进取型） |
| `equity_pct` | integer | 权益类占比（%），R1–R5 分别为 10 / 25 / 45 / 65 / 80 |
| `bond_pct` | integer | 固定收益类占比（%），分别为 60 / 50 / 35 / 20 / 10 |
| `cash_pct` | integer | 现金管理类占比（%），分别为 25 / 15 / 10 / 5 / 5 |
| `commodity_pct` | integer | 商品与另类占比（%），分别为 5 / 10 / 10 / 10 / 5 |
| `gross_return_pct` | number | 合成参考年化毛收益率假设（%），分别为 3.2 / 4.6 / 6.0 / 7.4 / 8.8（仅教学演示，非收益承诺） |

配比约束不变量：对任意一条记录，`equity_pct + bond_pct + cash_pct + commodity_pct == 100` 严格成立（由 `verify_numbers.py` 与 `browser_check` 双重断言）。

## 4. `quiz.json` 结构说明

每项结构为 `{ "id": "Q1".."Q8", "title": "题干", "options": [ { "label": "选项文案", "score": 1 } × 4 ] }`。
计分规则：用户每题选择一项，选项 `score` 为 1、2、3、4（索引 0–3 对应分值 1–4）；8 题分值相加得到总分 `score ∈ [8, 32]`，再按 `params.risk_bands` 的 `[min_score, max_score]` 闭区间映射为 R1–R5。

## 5. 三个 CSV 表结构说明

- `asset_classes.csv`：`asset_key`（equity/bond/cash/commodity）、`asset_name`（中文类别名称）、`benchmark_note`（合成基准收益与波动说明文字）。
- `fee_tiers.csv`：`tier_code`（LOW/STD）、`tier_name`（低费率指数组合/主动管理组合）、`annual_mgmt_fee_pct`（0.2 或 1.5，单位 %/年）、`description`（说明文字）。
- `market_scenarios.csv`：`scenario_id`（S01–S12，12 组固定种子宏观冲击情景）、`risk_level`（R1–R5）、`equity_return_pct`、`bond_return_pct`、`cash_return_pct`、`commodity_return_pct`、`portfolio_return_pct`（按该档权重加权后的组合收益率，保留 4 位小数）。该表为离线教学扩展数据，主计算器采用上表的长期参考毛收益中枢以保持口径直观。

## 6. 与前端 `data.js` 的关系

为支持浏览器 `file://` 直接打开（不依赖 `fetch` 和本地服务器），`tools/build_data_js.py` 把上述 6 个文件原样聚合为 `03_reference_app/data.js` 中的 `window.FINANCE_DATA`（含 `params`、`presets`、`quiz`、`asset_classes`、`fee_tiers`、`market_scenarios` 六个键）。修改 `02_inputs/data/` 后运行 `python3 tools/build_data_js.py` 即可同步前端数据。
