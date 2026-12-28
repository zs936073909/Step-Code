# 评分细则（rubric.md）

> 适用对象：山麓咖啡《一杯咖啡的旅程》产业链动态**信息图**（1080×1920 竖版 SVG，B1 Visual Coding · 信息图 · 中等，订单 #11793 / 委托 #02782）。

本 rubric 共 **22 条**，与 `rubric.csv` 一一对应（列：`id,category,criterion,steps,expected,tolerance`）。评分者（人或 LLM 评审）按 `steps` 在干净环境中打开 `03_reference_app/index.html` 取证，再对照 `expected` 与 `tolerance` 判分。

| 类别 | 条数 | 编号 | 考察面 |
|---|---|---|---|
| 视觉 | 7 | VIS-01 ~ VIS-07 | 版式六分区、夜间咖啡色板与 WCAG 对比度、字号层级、文本不重叠不越界、产区卡/加工链/环形图与图例样式 |
| 功能 | 8 | FUN-01 ~ FUN-08 | 零依赖离线启动、自动播放与时间轴、播放/暂停/重播、拖动与键盘定位、清除联动/倍速切换、图例联动与明细条、导出 SVG/PNG、数据热替换与异常保护 |
| 定量 | 7 | QUA-01 ~ QUA-07 | 面积/产量/亩产、加工周期、烘焙损耗与熟豆产量、年杯量与日均杯量、渠道加权均价、终端零售额、渠道杯量分配 |

## 判分口径
- 每条 **通过 = 1 / 不通过 = 0**，无部分分。`tolerance` 为空的条目要求精确匹配（显示层允许的舍入已在 `expected` 中写明）。
- 总分 = 通过条数 / 22。建议门槛：**≥ 20/22（≈91%）且定量类 7/7 全过** 视为合格参考成品。
- 视觉与功能条目须以**实际运行页面**（Chromium 实测）为准，不以代码阅读代替。
- 定量条目允许用 `python3 tools/verify_numbers.py`（独立复算，末行 `RESULT: ALL QUANTITATIVE CHECKS PASSED`）交叉核对。

## 与需求书的映射
- 视觉类对应 `01_requirement/demand_spec.md` 的 R3「视觉与版式规范」与 F-11 ~ F-13。
- 功能类对应 F-01（离线零依赖）、F-14 ~ F-17（动画与联动）、F-18（控制条、导出、异常态）。
- 定量类对应 F-02 ~ F-10。逐条代码落点见 `01_requirement/requirements_traceability.md`。

## 参考证据
- `evidence/browser_check.txt`：Chromium 真实运行 63 项断言（浏览器实测，环境版本见文件头）。
- `evidence/verification_results.json`：40 项定量核对（Python 独立复算 vs 页面纯函数层）。
- `evidence/structure_check.txt`、`evidence/uniqueness_check.txt`、`evidence/source_traceability.csv`、`evidence/export_diff.txt`（导出保真核对；t=4000ms 导出矢量帧由 `browser_check.mjs` 重拍）。
- 6 张 1080×1920 实拍截图（01_overview / 02_interaction_filter / 03_detail_view / 04_param_change / 05_edge_case / 06_export_result）由 `node tools/browser_check.mjs` 一键重拍并写入 `evidence/screenshots/`。
