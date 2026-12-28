# 需求追溯矩阵（F-01 ~ F-18 × 验收标准 AC1–AC5 × 22 条评分细则）

买家订单验收标准（AC）拆解：
- **AC1（视觉与领域贴合）**：金融理财品牌「恒远财富实验室」视觉体系完整，配色、卡片栅格、风险提示横幅与设计稿一致，图表清晰可读且不同尺寸视口不串位。
- **AC2（计算器与复利/通胀口径正确）**：本金、年限、月定投、通胀四参数联动准确，复利终值与通胀折现符合公式，R1–R5 配比加总恒为 100%。
- **AC3（风险测评、费率模拟与方案对比闭环）**：8 题问卷完整性校验与 R1–R5 映射准确并可应用到主面板；0.2% vs 1.5% 管理费侵蚀对比数值正确；A/B/C 方案独立保存互不干扰。
- **AC4（导出、异常保护与离线可用）**：CSV 带 BOM 导出与预览正常、打印入口可用；非法/越界输入有明确中文提示且不产生 NaN；纯本地离线零外链打开可用。
- **AC5（原创性与可复现自检）**：题包为订单 #8537 专属原创构建（非咖啡/其他场景换皮），附完整源码、固定种子数据、可重跑的自检脚本与实测证据。

## 1. 功能需求 → 验收标准 → Rubric → 验证方式 追溯表

| 需求编号 | 功能名称 | 对应验收标准 | 关联评分细则（Rubric） | 自动化验证入口 |
| --- | --- | --- | --- | --- |
| F-01 | 纯前端离线加载与零外链 | AC4、AC5 | VIS-03、VIS-06 | browser_check：HTTP 与 file:// 双协议加载断言 + Network 零外部请求断言 |
| F-02 | 顶部常驻风险揭示横幅与品牌导航 | AC1 | VIS-01 | browser_check：#risk-banner / .site-header 计算样式与高度断言 |
| F-03 | 首屏 4 张核心指标卡 | AC1、AC2 | VIS-02、VIS-06、QUA-05 | browser_check：4 卡几何对齐断言 + #kpi-* data-value 数值断言 |
| F-04 | 可投资本金参数 | AC2、AC4 | FUN-01、QUA-07 | browser_check：#principal-num 与 #principal-range 双向同步断言 + 负数/零/空值断言 |
| F-05 | 投资年限参数 | AC2、AC4 | FUN-01、QUA-07 | browser_check：#years-num 与 #years-range 同步断言 + 0 / 25 边界断言 |
| F-06 | 每月定投参数 | AC2 | FUN-01、QUA-02 | verify_numbers：FV 含定投公式复算 + browser_check 月投联动断言 |
| F-07 | 年通胀率假设与购买力折现 | AC2 | QUA-05、FUN-01 | verify_numbers：Real(t)=Nominal(t)/(1+π)^t 复算 + browser_check 调高通胀购买力下降断言 |
| F-08 | R1–R5 风险等级与固定配比 | AC2 | FUN-02、QUA-03 | browser_check：5 个等级按钮点击 + 图例百分比加总断言；verify_numbers 配比表核验 |
| F-09 | 环形资产配比图与图例 | AC1、AC2 | VIS-05、VIS-04、QUA-03 | browser_check：.donut-seg 色值/data-pct 与 swatch、中心标签断言 |
| F-10 | 复利增长三序列曲线与刻度 | AC1、AC2 | VIS-04、VIS-05、QUA-01、QUA-02 | browser_check：3 条 path 的 stroke/d/刻度文本断言 + verify_numbers 公式锚点复算 |
| F-11 | 曲线图例显隐开关与悬停详情 | AC1、AC3 | FUN-04、FUN-05 | browser_check：点击图例切换 opacity + 派发 mousemove/mouseleave 检查浮层与十字线 |
| F-12 | 8 题投资者风险测评问卷 | AC3 | FUN-03、QUA-04 | browser_check：7 题拦截 → 8 题满分 R5 → applyQuiz 主面板联动 + 边界分数 levelFromScore 测试 |
| F-13 | 低费率模式开关 | AC3 | FUN-06、QUA-06 | browser_check：勾选 #fee-low-switch 后 fee_pct、#kpi-net 与费率面板一致性断言 |
| F-14 | 管理费侵蚀专项模拟 | AC3 | QUA-06 | verify_numbers + browser_check：489117.90 / 450213.97 / 38903.94 三值及 5 个年份单调递增断言 |
| F-15 | A/B/C 三方案独立保存对比 | AC3 | FUN-07 | browser_check：保存 A → 改参保存 B → 校验 A 不变 → 清除 B 后 A 仍不变断言 |
| F-16 | 非法输入保护与越界提示 | AC4 | QUA-07 | browser_check：-100/0/'' 输入下错误提示、aria-invalid、无 NaN 及 500→1000 / 25→20 钳制提示断言 |
| F-17 | CSV 导出与即时预览 | AC4 | FUN-08 | browser_check：点击导出后 BOM、行数 21+years、lastExport.bytes、#csv-preview-wrap.open 断言 + verify_numbers CSV 内容校验 |
| F-18 | 打印导出与响应式适配 | AC1、AC4 | FUN-08、VIS-07 | browser_check：window.print 桩调用计数 = 1 + 1280/1024/900 三视口零重叠断言 |

## 2. 22 条 Rubric 反向覆盖核对

- 视觉 7 条全部挂接：VIS-01（F-02）、VIS-02（F-03）、VIS-03（F-01）、VIS-04（F-09、F-10）、VIS-05（F-09、F-10）、VIS-06（F-03）、VIS-07（F-18）。
- 功能 8 条全部挂接：FUN-01（F-04/F-05/F-06/F-07）、FUN-02（F-08）、FUN-03（F-12）、FUN-04（F-11）、FUN-05（F-11）、FUN-06（F-13）、FUN-07（F-15）、FUN-08（F-17/F-18）。
- 定量 7 条全部挂接：QUA-01（F-10）、QUA-02（F-06/F-10）、QUA-03（F-08/F-09）、QUA-04（F-12）、QUA-05（F-03/F-07）、QUA-06（F-13/F-14）、QUA-07（F-04/F-05/F-16）。

## 3. 验收标准（AC1–AC5）覆盖声明

- **AC1**：由 VIS-01~VIS-07 全部 7 条视觉判据、F-01~F-03 与 F-09/F-10/F-18 实测覆盖，并附 6 张 Chromium 实拍截图。
- **AC2**：由 FUN-01、FUN-02 与 QUA-01、QUA-02、QUA-03、QUA-05 共 6 条判据及 `evidence/verification_results.json`（58 项 Python 独立复算）覆盖。
- **AC3**：由 FUN-03、FUN-04、FUN-05、FUN-06、FUN-07 与 QUA-04、QUA-06 共 7 条判据覆盖。
- **AC4**：由 FUN-08、QUA-07 及 browser_check 的离线 `file://` 复测与零外部网络请求断言覆盖。
- **AC5**：由 `tools/check_structure.py`、`tools/check_uniqueness.py`、`tools/build_manifest.py` 与 `package_manifest.json`（SHA-256 清单）共同证明，全部素材原创合成、MIT/CC0 双授权明确。

## 4. 实测证据索引（随包提供）

- 量化独立复算：`evidence/verification_results.json`（58/58 PASS，固定时间戳，重复运行字节一致）。
- 浏览器端实测：`evidence/browser_check.txt` 与 `evidence/browser_check.json`（覆盖本表全部 Rubric ID）。
- 截图取证：`evidence/screenshots/01_overview.png`（首屏总览）、`02_interaction_filter.png`（风险等级与参数联动）、`03_detail_view.png`（悬停详情视图）、`04_param_change.png`（低费率参数变更）、`05_edge_case.png`（非法输入边界提示）、`06_export_result.png`（CSV 导出与预览结果）。
- 结构与唯一性报告：`evidence/structure_check.txt`、`evidence/uniqueness_check.txt`。
