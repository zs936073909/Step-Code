# 需求追溯矩阵（requirements_traceability.md）

每条需求 F-01 ~ F-18 → 实现落点（文件 → 符号/元素）→ `04_rubric/rubric.csv` 对应条目 → 证据。路径相对 `03_reference_app/`，除非另注。

| 需求 | 要点 | 实现落点 | rubric | 证据 |
|---|---|---|---|---|
| F-01 | 离线零依赖运行、数据注入（无 fetch/外链） | `index.html` 按序加载 `data.js → js/metrics.js → js/timeline.js → js/charts.js → js/app.js`；`data.js` 内嵌 `window.INFOGRAPHIC_DATA`（由 `tools/build_data_js.py` 生成） | FUN-01 | `evidence/browser_check.txt`：运行期外部请求=0、控制台 error=0、file:// 直接打开 5 段/12.5 通过 |
| F-02 | 种植面积合计 → M01 12.5 万亩 | `js/metrics.js` `computeMetrics().total_area_mu` → `display[M01]` | QUA-01 | `evidence/verification_results.json` |
| F-03 | 年产量合计 → M02 1.8 万吨，与月度合计互校 | `computeMetrics().total_yield_ton / monthly_total_ton / monthly_consistent` | QUA-01 | 同上「月度合计=年度合计」「一致性标志」 |
| F-04 | 亩均产量 → M03 144.0 kg/亩 | `computeMetrics().yield_per_mu_kg` | QUA-01 | 同上 |
| F-05 | 生长至烘焙周期 → M04 45 天；累计端点 [2,18,32,41,45] | `computeMetrics().stageRows / cycleDays`；`js/timeline.js` 无（静态值随数字滚动） | QUA-02 | 同上「各环节累计天数端点」 |
| F-06 | 烘焙损耗率与熟豆产量 → M05 16%；15120 吨 | `computeMetrics().roast_loss_pct / roasted_yield_ton` | QUA-03、FUN-08 | 同上 + 热替换 20% 联动 |
| F-07 | 年杯量 → M06 8.4 亿杯 | `computeMetrics().annual_cups`（round 6 位消浮点） | QUA-04 | 同上 |
| F-08 | 日均杯量 → M07 230.1 万杯/日 | `computeMetrics().daily_cups` | QUA-04 | 同上 |
| F-09 | 渠道加权均价 M09 20.88 元/杯；终端零售额 M08 175.4 亿元 | `computeMetrics().weighted_avg_price / retail_value_yuan` | QUA-05、QUA-06 | 同上 |
| F-10 | 渠道占比、渠道杯量（万杯）与图例条宽 | `computeMetrics().channels[].cups_wan`；`js/charts.js` `build()` 图例条 `maxWidth 250` 按 `share_pct` 等比 | QUA-07、VIS-07 | 同上 + browser_check 图例条终宽 [250,218.75,140.63,109.38,62.5] |
| F-11 | 画布 1080×1920、矢量纯度、导出保真 | `index.html` `<svg id="infographic" viewBox="0 0 1080 1920">`；`js/charts.js` `build()`（全矢量、无外链图片）；`js/app.js` `buildExportSVG()` / `buildPNGDataURL()` | VIS-01、FUN-07 | browser_check：导出 SVG XML 可解析/含内联样式/6 分区/无 tabindex/独立打开一致；导出 PNG 1080×1920；`evidence/export_diff.txt`（t=4000ms 导出矢量帧可由 `browser_check.mjs` 重拍，并与交付 ZIP 中 `evidence/exported_frame_t4000.png` 互校） |
| F-12 | 响应式 375/768/1280/1440/1920 五档 | `js/app.js` `measure() / fit()`；`styles.css` `#stage` 等比缩放 | VIS-01 | browser_check F-12 五档视口无横向滚动 + scale 值 |
| F-13 | 六分区版式（hero→metrics→origin→chain→channels→footer）与视觉规范 | `js/charts.js` `build()` 分区绘制；`styles.css`；色板/字号见 `02_inputs/design_mockup.svg` | VIS-01 ~ VIS-07 | browser_check 版式三项（文本边界/重叠/指标组边界） |
| F-14 | 路径生长（山脉 600–3000ms、路线 1200–3600ms、加工链揭示 2000–2600ms） | `js/timeline.js` `PATH_MOUNTAIN/PATH_ROUTE/pathProgress/chainReveal`；`js/charts.js` `renderFrame()` | — （视觉动画类） | verification_results「路径生长」「加工链揭示」；截图 frame_t1500_paths_growing 由 harness 输出 |
| F-15 | 数字滚动（start=800+200i、dur=1600、easeOutCubic） | `js/metrics.js` `display[i].start/duration`；`js/timeline.js` `numberValue()`；`js/charts.js` `renderFrame()` 写 `.metric-value` | — | verification_results「t=1500 中间态」「t=4000 终值」 |
| F-16 | 环形分段展开（圆心 290,1672、ro182/ri132、3400+180i、800ms） | `js/timeline.js` `DONUT`、`segmentSweep()`；`js/charts.js` `sectorPath()` | VIS-07 | verification_results「t=4000 扫角」「t=8000 合计 360°」 |
| F-17 | 图例联动高亮（3px #F5EDE3、其余 opacity 0.30）与底部明细条 | `js/app.js` `applyActive() / bindLegend() / onHover/onToggle/clearActive`；`#channel-detail` | FUN-06 | browser_check 图例 hover/click/focus 联动与 Esc 清除断言 |
| F-18 | 控制条、键盘、导出、数据热替换与异常态保护 | `js/app.js` `bindControls() / play/ pause/ toggle/ replay/ seek/ setSpeed/ exportSVG/ exportPNG/ validate/ showEmpty/ setData/ resetData`；对外 `window.CoffeeApp` | FUN-02 ~ FUN-08 | browser_check：键盘、倍速、导出、空态/非法值/空数组、`setData(roast_loss_pct=20)` 五项联动、`resetData` 还原 |

## rubric 全量对照（补充）
- VIS-02 色板与 WCAG 对比度、VIS-03 字号与字体回退栈、VIS-04 文本不重叠不越界 → 对应 F-13 的视觉规范与 F-11 的矢量纯度。
- VIS-05 产区卡 5 字段一致、VIS-06 加工链路 5 段与累计端点标注 → 对应 F-13 分区内容与 F-05 / F-10 的显示口径。
- FUN-03 播放/暂停/重播、FUN-04 时间轴拖动与键盘定位、FUN-05 清除联动与倍速切换 → 对应 F-18 控制条、键盘与 CoffeeApp 状态。

## 复核方式（干净环境）
```bash
cd 11793-infographic-coffee-journey
python3 tools/verify_numbers.py       # 期望末行 RESULT: ALL QUANTITATIVE CHECKS PASSED
python3 tools/check_structure.py      # 期望末行 STRUCTURE OK: 5/5 CHECKS PASSED
python3 tools/check_uniqueness.py     # 期望末行 UNIQUENESS OK: 5/5 CHECKS PASSED
```
浏览器实测（需 Node 18+ 与本机 Chromium）：见 `README.md`「浏览器实测」一节。
