# 验收标准（acceptance_criteria）· 逐条映射

## A. 题面 5 条验收标准（来自 ClawHunt #19136 原文）

| # | 题面 AC 原文 | 本包如何满足 | 可复核证据 |
|---|---|---|---|
| 1 | 一道完整的「Django + Postgres·跨端适配」题：任务说明、初始 workspace、参考解、verifier 齐全。 | `01_task_spec/{TASK_SPEC_zh-CN,ROUNDS_zh-CN,acceptance_criteria,user_trajectory}.md`；`02_initial_workspace/`（可独立运行 Django 工程 + `seed_demo` + `scripts/bootstrap.sh`）；`03_reference_solution_a/`、`03_reference_solution_b/`；`04_verifier/verify.py` | `package_manifest.json` 逐文件 SHA-256；`evidence/run_summary.json` |
| 2 | 环境能独立启动并稳定复现。 | Python 3.11 + Django 4.2.16 + psycopg2 + PostgreSQL 15；`migrate` + `seed_demo --seed 20261227` 两次输出逐字一致 `SEED OK: 20261227 sites=3 seats=36 reservations=8`；`tools/verify_numbers.py` 按公开公式独立重算 36 座/8 预约全部字段一致 | `evidence/seed_numbers.json`（`all_match: true`） |
| 3 | verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互。 | `04_verifier/verify.py`：**32** 个黑盒用例 = A 契约/适配矩阵 18 + B 并发一致性 4（20 线程 barrier 齐射）+ C 回归 6 + D 移动页面/大数据游标/时区 4；只走 HTTP、`manage.py` 子进程与 SQL 只读对账，不 import 被测代码；gunicorn 4 workers×4 threads 真实起服计时（并发用例 40–100 ms 级） | `evidence/verify_initial.json`（初始 **7/32**） |
| 4 | 不完整实现与规避测试不通过；不同正确实现均通过。 | 变异体 3 组全部被拦（M1 去并发防线 → B01/B02 挂；M2 H5 契约漂移 → A02/A03/A07 挂；M3 小程序时间/游标退化 → A10/A11/A12/D04 挂）；参考解 A = 排他约束、参考解 B = 行锁 + 签名游标，结构独立均 **32/32** | `evidence/mutation_results.json`、`evidence/verify_solution_a.json`、`evidence/verify_solution_b.json` |
| 5 | 附来源与授权说明。 | `LICENSE`（代码 MIT）、`LICENSE_AND_SOURCES.md`（文档/数据 CC0-1.0，允许 AI 训练、评测与改写加工）、`source_traceability.csv`（逐文件来源）、`THIRD_PARTY_NOTICES.md`（仅 Django/psycopg2/gunicorn 等 MIT/BSD/LGPL 运行依赖，未内嵌其源码） | 同左，均进 `package_manifest.json` |

## B. 题目内部验收点（verifier 用例 ⇄ 契约条款 ⇄ 变异体）

| 组 | 用例 | 覆盖契约 | 能拦住的变异/坏实现 |
|---|---|---|---|
| C05（先行） | seed_demo 幂等（3/36/8） | 3.0 种子 | 种子被改坏、非幂等 |
| A01 | PC 默认信封与排序（count=36/page_size=20/8 键/排序/price 字符串） | 3.8 回归 | 把 pc 也改成 h5 信封 |
| A02 | Mobile UA 自动路由 h5（默认 size=10） | 3.1 | UA 回退失效、h5 默认 20（M2） |
| A03 | H5 头归一（大小写/空格）/默认 10/size=50 全量/末页 6 条 has_next=false/越界页空 | 3.1、3.2 | 头未归一、has_next 计算错、默认 20（M2） |
| A04 | miniapp 信封/字段/单位/zoneLabel（camelCase、priceCents 整数、code=0） | 3.2、3.3 | 输出成 h5 字段、价格用了元、zoneLabel 写错（M2 连带） |
| A05 | 未知平台头 → 400 `unsupported_platform`（seats 与 reservations 均生效） | 3.1 | 未知头静默回退 pc |
| A06 | H5 分页参数校验（page<1、非整数、size 越界 → 400；page=2 元数据） | 3.2 | 无参数校验 |
| A07 | H5 字段投影与 `zone_label`/`price_yuan` 全量 36 座对账 | 3.2 | zone_label 错（M2）、price 格式错、多出 phone 类字段 |
| A08 | H5 `available_now` 全量对账（营业时段 + 实时占用；含刚被 booked 的座位） | 3.2 | available_now 恒 true/恒 false、把 cancelled 当占用 |
| A09 | miniapp 游标分页全量遍历（limit=7 → 6 页，36 个 id 无重无漏，顺序 = (site_code,code,id)；默认 limit=20） | 3.3 | 页码伪装游标、排序不一致 |
| A10 | 非法/伪造/篡改游标 → 400 `invalid_cursor`；limit 越界 → 400 `invalid_page_size` | 3.3 | 非法游标静默回首页（M3） |
| A11 | 预约列表三端投影与时间格式（miniapp +08:00/camelCase/reference；h5 无 phone；pc 旧格式） | 3.4 | 时间输出 UTC Z（M3）、h5 泄露 phone |
| A12 | miniapp camelCase 创建 → 201，入库 UTC 往返、source=miniapp、时间 +08:00 | 3.4、3.5 | 时间 +08:00 丢失（M3）、source 记错 |
| A13 | `end ≤ start` → 400 `invalid_range` 且不落库（h5 与 miniapp） | 3.5 | 不校验区间 |
| A14 | 非整点 / 超 4 小时 → `invalid_slot`；整点 1 小时 201 | 3.5 | 只按小时截断 |
| A15 | 营业时间边界（07:00 拒、21–23 拒、跨日拒；24h 店 23:00–24:00 成功且落库为次日 00:00） | 3.5 规则 8 | 用 UTC 判营业时间、跨零点门店误拒 |
| A16 | 5 种非法手机号 → `invalid_phone` | 3.5 规则 5 | 不校验/正则太宽 |
| A17 | 坏 JSON → `invalid_json`；miniapp 无偏移时间 → `invalid_datetime`；未知座位 404 `seat_not_found`；空姓名 → `invalid_customer_name` | 3.5 规则 1/2/6/7 | 抛 500、错误码对不上、校验顺序错 |
| A18 | PC 端规则错误也走统一信封（`invalid_range` / `seat_conflict`） | 3.8 | pc 仍返回 `{"detail"}` |
| B01 | 20 线程齐射同一座位同一时段 → 201×1 + 409 `seat_conflict`×19，DB 仅 1 行 | 3.6 | 先查后插无保护（M1） |
| B02 | 12 线程两两重叠区间族（08–12）→ 仅 1 成功，DB 仅 1 行 | 3.6 | 只做“完全相同时段”唯一约束 |
| B03 | 相邻时段 14–15 / 15–16 并发 → 双 201，不误杀 | 3.6 半开区间 | 闭区间误判、全局互斥锁过严 |
| B04 | 取消（cancelled）释放时段，可再订；DB = booked 1 + cancelled 1 | 3.5 | 取消不释放 / 约束条件没写 status |
| C01 | PC 座位分页回归（1..100、默认 20、字段集不变） | 3.8 | 改坏 pc |
| C02 | PC 预约列表旧格式回归（seat_id/date 过滤，count=1） | 3.8、3.4 | pc 字段/时间格式被改 |
| C03 | PC snake_case 本地时间文本创建 201，8 键 + 时间格式兼容旧版 | 3.8 | 给 pc 也塞 reference / 改信封 |
| C04 | `/healthz` 200；`/dashboard/` 仍渲染 PC 三栏看板 | 3.8 | 改 urls 把旧页面弄丢 |
| C06 | H5 创建信封（{id,reference,...} + ISO 时间）与 DB source 按渠道记 h5/pc | 3.5 | h5 时间格式漂移（M3 连带）、source 没记平台 |
| D01 | `/m/` 200 且 viewport / `data-role="seat-list"` / `X-Client-Platform` / `/api/v1/seats/` 引用齐全 | 3.7 | 只交 JSON 不交页面 |
| D02 | `/m/` 响应式 CSS 三档断点齐全 + 44px 触控目标 + 无横向溢出规则 | 3.7 | 只有 2 档断点、触控 26px |
| D03 | 436 座位 limit=50 → 9 页无重无漏；翻页中途插入新行第二页仍 200 且无重复 | 3.3 | OFFSET 分页重复/漏行 |
| D04 | `date=2026-12-31` 按 +08:00 自然日切分（00:00 单归 12-31 而非 UTC 12-30） | 3.4 | UTC 切天（M3 连带） |

## C. 未纳入本轮 verifier 的项（诚实声明）

- **浏览器真实渲染几何测量**（375/768/1440 视口 `scrollWidth≤innerWidth`、像素级按钮高度）未做：判分环境无 Playwright/Chromium 依赖，D02 以“抓取 `/m/` 引用的 CSS 做静态规则断言”代替，属**静态近似**，不等价于真实渲染；`README.md` 已注明。
- **长期压力/吞吐**未做基准测试，仅并发正确性；并发用例耗时（B01 ≈ 100 ms、B02 ≈ 50 ms）只作参考不作阈值。
- `POST /api/v1/reservations/<id>/cancel/` 的 404 `not_found` 分支在 B04 之外未单列用例。
