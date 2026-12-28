# 需求说明书：山麓咖啡产业链动态数据信息图

> 委托编号：CH-B1-02782（平台订单 #11793） · 场景：信息图 · 题型：Visual Coding SVG 与动画 · 难度：中等
> 交付物：一张 1080×1920 竖版、纯原生 SVG 绘制、带时间轴动画与交互的产业链数据信息图（单页静态 Web 工程）
> 数据：全部为虚构品牌「山麓咖啡」的合成数据（随机种子 20261227），不含任何真实企业或个人数据

## 0. 委托背景与使用角色

山麓咖啡是一家虚构的云南咖啡品牌，准备在年度经销商大会上用一块竖屏（1080×1920）展示「从产地到门店」的产业链故事。市场部给出了一组合成前的原始台账（`02_inputs/data/`），希望设计团队用代码生成一张可反复播放、可用于大屏也能嵌入公众号长图的动态数据信息图。

| 角色 | 关心什么 | 对应需求 |
| --- | --- | --- |
| 品牌市场负责人（需求提出方） | 数字与口径不能出错；要能在大屏上自动播放 | R1、R2 |
| 大会现场导播 | 要能停在某一秒定格、能倒回去重看、能导出成图片 | R2、R3 |
| 经销商观众 | 一眼看懂五座产区、五段工艺、五条渠道 | R1、R2、R3 |
| 品牌数据同事 | 明年换了新数据，不用改代码就能重出图 | R3 |

初始台账：`02_inputs/data/regions.csv`（5 个产区）、`stages.csv`（5 段工艺）、`channels.csv`（5 条渠道）、`monthly_output.csv`（5 产区 × 3 个月份）、`params.json`（损耗率、杯均粉重、全年天数等参数）。字段含义见 `02_inputs/data_dictionary.md`。视觉基准见 `02_inputs/design_mockup.svg`（1440×900 设计标注稿）。

---

## 1. R1 初始需求：一张口径正确、可无损缩放的竖版矢量信息图

> 「先给我一张静态的、能放大印刷的竖版图：1080×1920，深色背景，从上到下把产区、工艺、渠道讲清楚。所有数字都从台账算，不要手填。」

R1 功能点：F-01（离线可运行的数据注入）、F-02 ~ F-05（规模与周期口径）、F-11（画布与矢量纯度）、F-12（响应式）、F-13（版式与视觉规范）。

R1 验收口径：
1. 指标计算必须是**纯函数层**（输入原始台账，输出 9 个展示指标与派生量），不依赖 DOM，可被单元测试直接调用。
2. 所有展示值经过「计算 → 舍入 → 格式化」三步，舍入规则统一为四舍五入（`Math.round((x + EPS) × 10^d) / 10^d`），格式化保留固定小数位。
3. 图形只允许原生 SVG 元素（`<path>`、`<circle>`、`<rect>`、`<text>`、`<line>`、`<polyline>`、渐变与裁剪），不得用 `<img>`、`<image>`、`<foreignObject>`、CSS `background-image` 位图或任何外链资源。

## 2. R2 第二轮演进：让它动起来，而且任意时刻都要「可复现」

> 「图很好，但大会上要自己播。给我一条 8 秒的时间轴：山形先长出来，数字从 0 滚上去，最后环形图一段段展开。导播拖到哪一秒，画面就必须停在那一秒该有的样子，不能是随机的。」

R2 功能点：F-06 ~ F-10（损耗、杯量、价格、渠道口径）、F-14（路径生长）、F-15（数字滚动）、F-16（环形分段展开）。

R2 关键设计约束：**时间 → 画面是闭式函数**，即任意时刻 `t ∈ [0, 8000] ms` 的所有动画量都由公式直接算出（不用 CSS keyframes 的不可控进度，不依赖已播放时长累计）。因此「拖动进度条到 4000 ms」与「自然播放到 4000 ms」必须得到逐字节相同的画面属性。

R2 验收口径：
1. 路径生长：`stroke-dasharray = L`（路径总长，实测 `getTotalLength()`），`stroke-dashoffset = L × (1 − f)`，`f = clamp((t − start) / (end − start), 0, 1)`。
2. 数字滚动：`v(t) = target × easeOutCubic(clamp((t − start) / 1600, 0, 1))`，`easeOutCubic(p) = 1 − (1 − p)^3`，再按各指标 `decimals` 做 `toFixed`。
3. 环形分段：第 `i` 段（i=0..4）起始 `3400 + 180×i` ms，持续 `800` ms；扫角 `sweep_i(t) = share_i × 3.6 × clamp((t − start_i) / 800, 0, 1)`（单位：度）。

## 3. R3 第三轮演进：交互筛选、导出与换数重出

> 「再补三件事：① 鼠标移到或点到某条渠道上，环上对应的那段要亮起来，旁边给出这条渠道的占比、杯量和均价；② 加播放/暂停、重播、0.5×/1×/2× 倍速和可拖动的进度条，能一键导出当前帧的 SVG 和 PNG；③ 明年换了数据，我把 CSV 换掉重跑脚本，页面必须整体跟着变，空数据或脏数据也不能白屏。」

R3 功能点：F-17（图例联动高亮与明细）、F-18（控制条、键盘、导出、异常态与数据热替换）。

R3 验收口径：
1. 图例每行 `tabindex=0`、`role=button`，鼠标 `mouseenter/mouseleave`、点击切换固定、键盘 `Enter/Space/Esc` 四种入口的最终视觉状态一致：当前渠道环段描边高亮、其他段透明度降到 0.30、底部明细行显示「名称 · 占比 x.x% · xxxx.x 万杯 · 均价 xx.xx 元/杯」。
2. 导出 SVG 必须是**独立可打开**的完整 SVG（内联 `<style>`、`viewBox="0 0 1080 1920"`、不含 `tabindex` 等交互属性，数值与扫角为导出时刻的帧值）；导出 PNG 为 1080×1920。
3. 数据热替换：`window.CoffeeApp.setData(nextData)` 后，全部指标、图形与文案按同一公式重算；`resetData()` 恢复初始数据。换数示例：仅把 `params.roast_loss_pct` 由 16 改为 20，则熟豆从 15,120 吨降为 14,400 吨，年杯量 8.4 亿 → 8.0 亿杯，日均 230.1 → 219.2 万杯/日，零售额 175.4 → 167.0 亿元。

---

## 4. 功能需求清单（F-01 ~ F-18）

> 约定：`round(x, d)` 为四舍五入到 d 位小数；`clamp01(x)` 为截断到 [0,1]；面积单位「亩」、产量「吨」、杯量「杯」、金额「元」，展示时按表中「展示单位」换算。所有展示值以 `02_inputs/data/` 台账为唯一数据源。

| 编号 | 需求 | 公式 / 口径 | 展示（单位，小数位） |
| --- | --- | --- | --- |
| F-01 | 离线零依赖运行与数据注入 | 页面不发起任何网络请求（含 fetch/XHR/外链字体/图片/脚本）；台账由 `tools/build_data_js.py` 转成 `03_reference_app/data.js`（`window.INFOGRAPHIC_DATA = {...}`）以 `<script src>` 注入；http 静态服务与 `file://` 双击均可运行，控制台 0 报错 | — |
| F-02 | 种植面积合计 | `Σ regions.area_mu = 32000+28000+25000+22000+18000 = 125000 亩` | M01 = `125000 / 10000 = 12.5` 万亩（1 位） |
| F-03 | 年产量合计（与月度互校） | `Σ regions.yield_ton = 18000 吨`；`Σ monthly_output.yield_ton` 必须等于 `18000 ± 0.1`（各产区 3 个月之和 = 该产区年产量，逐月保留 1 位小数） | M02 = `18000 / 10000 = 1.8` 万吨（1 位） |
| F-04 | 亩均产量 | `18000 吨 × 1000 / 125000 亩 = 144.0 kg/亩` | M03 = `144.0` kg/亩（1 位） |
| F-05 | 生长至烘焙周期 | 按 `seq` 升序累加 `days`：采摘 2 → 初加工 16 → 仓储静置 14 → 干线运输 9 → 烘焙 4；累计端点 `[2, 18, 32, 41, 45]`，合计 `45 天`；泳道条宽 = `days / max(days) × 520 px` | M04 = `45` 天（0 位） |
| F-06 | 烘焙损耗率与熟豆产量 | 损耗率取 `params.roast_loss_pct = 16%`；熟豆 `= 18000 × (1 − 16/100) = 15120 吨` | M05 = `16` %（0 位）；熟豆 15120 吨用于 F-07 |
| F-07 | 年杯量 | `annualCups = 熟豆 kg / 杯均粉重 kg = 15120 × 1000 / (18 / 1000) = 840,000,000 杯`（计算后 round 到 6 位以消除浮点尾数） | M06 = `840000000 / 1e8 = 8.4` 亿杯（1 位） |
| F-08 | 日均杯量 | `dailyCups = annualCups / params.days_per_year = 840000000 / 365 = 2301369.863… 杯/日` | M07 = `dailyCups / 1e4 = 230.1` 万杯/日（1 位） |
| F-09 | 渠道加权均价与终端零售额 | `avg = Σ(share_pct × avg_price_yuan) / Σ share_pct = (32×18 + 28×24 + 18×20 + 14×16 + 8×32) / 100 = 2088 / 100 = 20.88 元/杯`；`retail = annualCups × avg = 840000000 × 20.88 = 17,539,200,000 元` | M09 = `20.88` 元/杯（2 位）；M08 = `retail / 1e8 = 175.4` 亿元（1 位） |
| F-10 | 渠道结构占比、渠道杯量与图例条宽 | `share_sum = Σ share_pct = 100`；第 i 条渠道 `cups_i = annualCups × share_i / share_sum`；图例百分比标签 `toFixed(1) + '%'`；杯量标签 `cups_i / 1e4` 万杯（1 位）；条宽 `= share_i / max(share) × 250 × g_i(t) px`，`max(share)=32`，`g_i(t)` 同 F-16 展开进度；Σ cups_i 必须 = annualCups（±0.001） | C1 32% / 26880.0 万杯；C2 28% / 23520.0；C3 18% / 15120.0；C4 14% / 11760.0；C5 8% / 6720.0；终态条宽 250 / 218.75 / 140.63 / 109.38 / 62.50 px |
| F-11 | 画布、矢量纯度与导出保真 | 主画布 `viewBox="0 0 1080 1920"`，满幅背景渐变 `#1A1411 → #14100D → #0E0B09`；DOM 中 `<img>`=0、SVG 内 `<image>`=0、`<foreignObject>`=0、`background-image` 非 none 的元素=0、SVG 外链 `href`=0；导出 SVG 内联 `<style>` 且可被 XML 解析器独立解析；导出 PNG 为 1080×1920 | — |
| F-12 | 响应式适配 | 375×812、768×1024、1280×720、1440×900、1920×1080 五档视口均 `documentElement.scrollWidth ≤ innerWidth`（无横向滚动）；舞台按 `min(可用宽/1080, 可用高/1920)` 等比缩放并水平居中，不裁切、不变形 | — |
| F-13 | 六分区版式与视觉规范 | 自上而下：① hero（y 0–300：品牌胶囊 + 眉标 + 主标题 + 副标题 + 强调短线）② metrics（312–734：2×2 大卡 464×138 rx22，起点 (64,312)/(580,312)/(64,440)/(580,440)；五联条带 (64,618) 952×116 rx22）③ origin（760–1190：五峰剖面 + 产区标注 + 运输路线）④ chain（1200–1420：五段工艺泳道）⑤ channels（1432–1880：环形图 + 五条图例 + 明细行）⑥ footer（1900–1920 数据与许可脚注）；安全边距 64px；主色 `#F5EDE3`、次级 `#B8A794`、弱 `#8C7B6B`、强调金 `#E8A94F`、卡片 `#1E1814`、描边 `#3A2E24`、轨道 `#2C231C`；渠道色序 `#E8A94F, #E2725B, #79C99E, #6FB3D9, #C9A7EB`；字号：H1 96 / 副标题 32 / 大指标值 66（单位 28）/ 小指标值 38（单位 17）/ 指标名 24（条带 20）/ 分区序号与名 40 / 产区名 24 / 产区注 19 / 工艺序号 15 / 工艺名 22 / 天数 21 / 累计 20 / 环心值 60 / 图例名 25 / 图例百分比 26 / 图例杯量 19 / 明细 24 / 脚注 17 | — |
| F-14 | 路径生长动画 | 山脉轮廓 `start=600, end=3000 ms`、运输路线 `start=1200, end=3600 ms`；`f = clamp01((t − start)/(end − start))`；`stroke-dasharray = L.toFixed(2)`，`stroke-dashoffset = (L × (1 − f)).toFixed(3)`；路线箭头透明度 `opacity = f_route.toFixed(3)`。路径由 5 个产区 `(x_i, y_i)` 实测 `getTotalLength()` 长度 L 驱动，不硬编码 | — |
| F-15 | 数字滚动动画 | 9 个展示指标按 M01…M09 顺序，`start_i = 800 + 200 × i` ms，`duration = 1600` ms；`v(t) = target × easeOutCubic(clamp01((t − start_i)/1600))`；`easeOutCubic(p) = 1 − (1 − p)^3`；文本 `v.toFixed(decimals)`；`t ≥ 4000 ms` 时全部到达终值 | — |
| F-16 | 环形图分段展开 | 圆心 (290, 1672)，外半径 182，内半径 132；五段按渠道顺序从 12 点方向顺时针首尾相接排布（`a0` 逐段累加 `share_i × 3.6`）；第 i 段 `start_i = 3400 + 180×i`，`sweep_i(t) = share × 3.6 × clamp01((t − start_i)/800)`（度）；终态扫角 `115.2° / 100.8° / 64.8° / 50.4° / 28.8°`，合计 360°；`data-sweep` 属性保留 2 位小数；环心显示「8.4 亿杯 / 年杯量 · 合成数据」 | — |
| F-17 | 图例联动高亮与明细 | 图例行 `tabindex=0 role=button aria-label="名称，占比 x.x%，xxxx.x 万杯"`；`mouseenter / focus` 临时高亮，`mouseleave / blur` 恢复，`click / Enter / Space` 固定或取消固定，`Esc` 清除固定；高亮态：该渠道环段 `stroke=#F5EDE3 stroke-width=3`、`data-active="true"`，其余环段 `opacity=0.30` 且去描边；该图例行加 `.is-active`（名称加粗）并置 `aria-pressed="true"`；底部明细行 `#channel-detail`：「名称 · 占比 x.x% · xxxx.x 万杯 · 均价 xx.xx 元/杯」；无高亮时明细恢复引导文案 | — |
| F-18 | 控制条、键盘、导出与异常态保护 | 控件：`#btn-play`（文案 播放↔暂停，`aria-pressed` 同步）、`#btn-replay`（t→0 并播放）、`#speed-group` 三个 `0.5×/1×/2×` 按钮（`aria-pressed` 与 `.is-active` 同步；`remainingMs(t, speed) = (8000 − t)/speed`）、`#timeline`（`type=range min=0 max=8000 step=20`，`input` 事件先取值再暂停并定位，读数 `#time-readout` 固定 `x.xx s / 8.00 s`）、`#btn-export-svg`、`#btn-export-png`；全局键（焦点不在 `input/textarea/button` 时生效）：空格 播放/暂停、`←/→` ±100 ms、`Home/End` 0/8000 ms、`Esc` 清除高亮与固定；图例行内：`Enter/Space` 固定或取消、`Esc` 清除；导出：SVG 由当前 DOM 克隆序列化（保留内联 `<style>`，移除 `tabindex` 等交互属性）；PNG 经 1080×1920 canvas（底色 `#14100D`）把导出的 SVG 作为图像绘入后 `toDataURL('image/png')`；异常：数据缺失/空数组/负面积/负产量/非数值时清空画面并显示 `#empty-state`「暂无数据」与 `#notice` 说明，控件全部 `disabled`、不抛错；`resetData()` 恢复初始数据（`setData` 返回 `{ok, reason}`） | — |

## 5. 非功能约束

1. **零依赖**：不引入任何第三方库、不联网加载字体（用系统字体栈 `Noto Sans CJK SC / Noto Sans SC / Source Han Sans SC / PingFang SC / Microsoft YaHei / WenQuanYi Micro Hei / system-ui`），无构建步骤、无 npm、无后端。
2. **结构分层**：`js/metrics.js`（指标计算纯函数层，可 Node 直接 `require`）、`js/timeline.js`（时间轴纯函数层）、`js/charts.js`（SVG 建树与按帧渲染层）、`js/app.js`（状态与交互层，暴露 `window.CoffeeApp`）。
3. **确定性**：同一 `t` 重复渲染得到相同属性值；暂停后画面完全静止（500 ms 间隔两次 DOM 快照一致）。
4. **可用性**：所有控件有可见焦点样式与中文可读标签；颜色对比度：正文 `#F5EDE3` 对卡片 `#1E1814` = 15.14:1、次级 `#B8A794` 对 `#1E1814` = 7.52:1、强调 `#E8A94F` 对 `#1E1814` = 8.54:1、脚注 `#8C7B6B` 对 `#14100D` = 4.65:1，均 ≥ 4.5:1。
5. **可维护**：换数只需替换 `02_inputs/data/*.csv|json` 后重跑 `python3 tools/build_data_js.py`；页面不写死任何展示数值。

## 6. 边界与异常

| 场景 | 输入 | 期望行为 |
| --- | --- | --- |
| 空数据 | `{regions:[], stages:[], channels:[], monthly_output:[], params:{}}` | SVG 清空并显示 `#empty-state` 文本「暂无数据」；`state.empty=true`；所有控件 `disabled`；`renderAt/play/seek` 不抛错 |
| 全部产区面积为 0 | `area_mu` 全 0 | 亩均产量返回 0（不产生 `NaN/Infinity`） |
| 渠道占比合计为 0 | `share_pct` 全 0 | 加权均价与渠道杯量返回 0（不产生 `NaN/Infinity`） |
| 倍速边界 | `t=0, speed=2` | `remainingMs = 4000 ms`（实时播放 2× 时 700 ms 实际时间推进约 1400 ms） |
| 拖动越界 | 进度值 <0 或 >8000 | `seek` 截断到 `[0, 8000]` |
| 导出时刻 | t=4000 暂停时导出 | 导出 SVG 中数值为 `12.5, 1.8, 45, 16, 144.0, 8.4, 230.1, 175.4, 20.88`，扫角 `86.40,52.92,19.44,3.78,0.00` |

## 7. 交付物清单（对应「原始需求 / 输入素材 / 参考成品 / rubric」四件套）

| 四件套 | 目录/文件 | 说明 |
| --- | --- | --- |
| ① 原始需求 | `01_requirement/demand_spec.md` | 本文件：R1/R2/R3 + F-01~F-18 + 非功能约束 + 边界 |
| ② 输入素材 | `02_inputs/data/*`、`02_inputs/data_dictionary.md`、`02_inputs/design_mockup.svg` | 合成台账（CSV/JSON）、字段字典、1440×900 设计标注稿（矢量，可直接用浏览器打开查看） |
| ③ 参考成品 | `03_reference_app/`（`index.html`、`styles.css`、`data.js`、`js/*.js`）、`requirements_traceability.md`、`README.md` | 可直接运行的参考实现（参考解，非唯一解）与需求追踪表 |
| ④ 验收 rubric | `04_rubric/rubric.csv`、`04_rubric/rubric.md` | 22 条可判「是/否」的验收项（视觉 7 / 功能 8 / 定量 7） |
| 授权与证据 | `LICENSE`、`LICENSE_AND_SOURCES.md`、`package_manifest.json`、`evidence/*`、`tools/*` | 许可证全文、来源追溯、文件清单与 SHA-256、可复现验证脚本与实测证据 |
