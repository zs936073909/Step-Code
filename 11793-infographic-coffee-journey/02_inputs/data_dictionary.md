# 数据字典（data_dictionary.md）

全部数据为**虚构合成台账**（品牌「山麓咖啡」），由 `tools/gen_data.py`（`seed=20261227`）确定性生成，许可 CC0 1.0（见根目录 `LICENSE-CC0.txt` 与 `LICENSE_AND_SOURCES.md`）。`03_reference_app/data.js` 由 `tools/build_data_js.py` 从以下文件原样打包为 `window.INFOGRAPHIC_DATA`，页面运行期不联网读取 CSV。

## params.json — 全局参数
| 字段 | 类型 | 示例 | 说明 |
|---|---|---|---|
| seed | int | 20261227 | 合成数据随机种子 |
| brand | string | 山麓咖啡 | 虚构品牌名 |
| theme | string | 一杯咖啡的旅程：从云南产区到城市门店 | 信息图主题 |
| roast_loss_pct | number | 16 | 烘焙损耗率（%）；熟豆 = 产量 × (1 − 损耗/100) |
| dose_g | number | 18 | 单杯粉重（g） |
| days_per_year | int | 365 | 全年天数（日均杯量除数） |
| months | string[3] | 11月, 12月, 次年1月 | 采收季月份标签（11 月—次年 1 月） |

## regions.csv — 产区（5 行）
| 字段 | 类型 | 说明 |
|---|---|---|
| region_id | string | R01–R05 |
| name | string | 产区名（普洱·思茅 / 保山·潞江坝 / 临沧·双江 / 德宏·芒市 / 西双版纳·勐海） |
| area_mu | int | 种植面积（亩）；合计 125000 亩 = 12.5 万亩（M01） |
| yield_ton | int | 年产量（吨）；合计 18000 吨 = 1.8 万吨（M02）；亩均 = 18000×1000/125000 = 144.0 kg/亩（M03） |
| altitude_m | int | 平均海拔（米），用于产区卡展示 |
| harvest_start / harvest_end | date | 采收窗口起止（2025-11-01 ~ 2026-03-05 之间），用于产区卡展示 |

## stages.csv — 加工链路（5 行，按 seq 升序）
| 字段 | 类型 | 说明 |
|---|---|---|
| seq | int | 1–5，泳道顺序 |
| stage | string | 采摘 / 初加工 / 仓储静置 / 干线运输 / 烘焙 |
| days | int | 环节天数：2 / 16 / 14 / 9 / 4；累计端点 2/18/32/41/45，合计 45 天（M04） |
| operation | string | 环节说明（如「日晒 / 水洗处理」） |

## channels.csv — 销售渠道（5 行）
| 字段 | 类型 | 说明 |
|---|---|---|
| channel_id | string | C1–C5 |
| name | string | 到店自提 / 外卖配送 / 办公团购 / 商超货架 / 酒店餐饮 |
| share_pct | int | 占比（%）：32 / 28 / 18 / 14 / 8，合计 100 |
| avg_price_yuan | int | 渠道零售均价（元/杯）：18 / 24 / 20 / 16 / 32 |

派生口径：加权均价 = Σ(share_pct×avg_price_yuan)/Σshare_pct = **20.88 元/杯**（M09）；某渠道年杯量 = 年杯量×share_pct/100，换算万杯（`cups_wan`）= 26880 / 23520 / 15120 / 11760 / 6720。

## monthly_output.csv — 月度产量（5 产区 × 3 月 = 15 行）
| 字段 | 类型 | 说明 |
|---|---|---|
| region_id | string | 关联 regions.csv |
| month | string | 11月 / 12月 / 次年1月 |
| yield_ton | number(1 位小数) | 该产区当月产量（吨）；**15 行合计 = 18000.0 吨**，与 regions.csv 年产量互为校验 |

## 关键派生指标（与 `03_reference_app/js/metrics.js` 一致）
熟豆年产量 = 18000×(1−16%) = **15120 吨**；年杯量 = 15120×1000 kg ÷ 18 g = **8.4 亿杯**；日均 = 8.4 亿 ÷ 365 = **230.1 万杯/日**（2,301,369.86 杯/日）；终端零售额 = 8.4 亿 × 20.88 = **175.4 亿元**（17,539,200,000 元）。

## 边界与异常（F-18）
`CoffeeApp.setData(d)` 校验：数组缺失/为空 → 空态 `empty_arrays`；面积、产量、占比、均价、损耗、杯重等含负值或非数值 → `invalid_numbers`；结构非对象 → 空态。任何异常只显示「暂无数据」+ `#notice` 原因，不抛错，控制条禁用；`resetData()` 还原初始数据。
