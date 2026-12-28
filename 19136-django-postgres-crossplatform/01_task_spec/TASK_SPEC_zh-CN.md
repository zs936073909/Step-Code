# 任务说明（TASK_SPEC）· 拾光自习室三端跨端适配

> 交付对象：ClawHunt 题目 #19136「B5 跨端适配·Django + Postgres·中等」
> 题包版本：v1.0（2026-12-28）· 语言：简体中文 · 全部代码与数据为原创合成

## 1. 业务背景

「拾光自习室」是一家连锁共享自习室品牌，在 上海人民广场店、杭州西湖文化广场店、深圳科技园 24h 店 各有 12 个付费座位。
现有系统是两年前外包做的 **Django 4.2 + PostgreSQL 15 桌面 Web 版**（`02_initial_workspace/`）：门店列表、座位列表、预约创建/取消、PC 看板与 `/healthz` 都能跑，PC 端接口契约被前端和老客情系统依赖，**不能改坏**。

现在业务要同时上两条新渠道：

1. **手机 H5**（`/m/` 页面 + 给 H5 用的 JSON 接口）：学生到店扫桌上二维码，在手机上选座下单；
2. **微信小程序**（给小程序用的 JSON 接口）：小程序已按自己的命名规范写好了请求层，后端要按它的契约出数据。

三端共用同一套数据库与同一批接口路径（`/api/v1/seats/`、`/api/v1/reservations/`），**靠请求头 `X-Client-Platform` 区分平台**（取值 `pc` / `h5` / `miniapp`）。这就是本题的“跨端适配”：一个后端、三种呈现契约、一份数据真相。

## 2. 初始工程现状（`02_initial_workspace/`）

| 模块 | 现状 |
|---|---|
| `studyhub/settings.py` | Django 4.2；`TIME_ZONE="Asia/Shanghai"`、`USE_TZ=True`；PostgreSQL（`CONN_MAX_AGE=60`，环境变量 `PGHOST/PGPORT/PGUSER/PGPASSWORD/PGDATABASE`） |
| `rooms/models.py` | `Site`（门店：code/name/city/open_hour/close_hour）、`Seat`（座位：site/code/zone∈{quiet,discussion,window}/has_power/hourly_price_cents/active）、`Reservation`（预约：seat/customer_name/phone/start_at/end_at/status∈{booked,cancelled}/source∈{pc,h5,miniapp}/reference 唯一） |
| `rooms/views.py` | 仅 PC 桌面版：`/api/v1/seats/` 数字分页（`count/page/page_size/results`，默认 20、上限 100）；`/api/v1/reservations/` 列表（`count/results`）与创建（返回 8 键字典，不带 `reference`）；`POST /api/v1/reservations/<id>/cancel/`；`/healthz`；`/dashboard/` 三栏看板 |
| `rooms/management/commands/seed_demo.py` | `python manage.py seed_demo --seed 20261227`：幂等重建 **3 门店 / 36 座位 / 8 条历史预约**（6 booked + 2 cancelled，全部 `source="pc"`，日期 2026-12-27） |
| `rooms/templates/rooms/pc_dashboard.html` + `static/rooms/pc.css` | PC 看板（三栏），既有回归对象 |

**已知缺口（工单来源）**：
- 服务端完全不看 `X-Client-Platform`，H5 与小程序拿到的都是 PC 那一套字段；
- `POST /api/v1/reservations/` 只有 PC 入参、只有“先查后插”的朴素写法：**两个并发请求能同时订到同一座位同一时段**；
- 错误返回是 DRF 风格的 `{"detail": "..."}` 或直接 500，没有统一错误码，小程序无法按码提示；
- 没有 `/m/` 移动页面；
- 列表 `date` 过滤按 UTC 切天，北京时间凌晨的单会被算到前一天。

## 3. 目标契约

### 3.1 平台协商（所有 `/api/v1/*` 生效）

1. 读 `X-Client-Platform`：**去首尾空白 + 转小写**后必须 ∈ `{pc, h5, miniapp}`；其它任何非空取值 → **400** `unsupported_platform`。头缺失或为空白时回退嗅探 `User-Agent`（含 `Mobile`，不区分大小写 → `h5`，否则 `pc`）。
2. 错误响应统一信封：`{"error": {"code": "<机器码>", "message": "<中文说明>"}}`，HTTP 状态码按下表。

### 3.2 座位列表 `GET /api/v1/seats/`

| 字段 | pc（保持不变） | h5 | miniapp |
|---|---|---|---|
| 外层 | `{count, page, page_size, results}` | `{items, page:{number,size,total,has_next}}` | `{code:0, data:{list, nextCursor, total}}`（`nextCursor` 为 null 表示没有下一页） |
| 分页方式 | `page`/`page_size` 默认 20 上限 100 | `page`/`page_size` **默认 10 上限 50** | `limit` **默认 20 上限 50** + `cursor` 游标 |
| 排序 | `(site.code, seat.code, seat.id)` 升序，仅 `active=True` | 同左 | 同左，游标翻页沿同一顺序 |
| 单条字段 | `id, code, site_code, site_name, zone, has_power, hourly_price_yuan, active` | `id, code, site_name, zone_label, price_yuan, available_now` | `id, code, siteName, siteCode, zone, zoneLabel, hasPower, priceCents, active` |
| 面元/单位 | `hourly_price_yuan` 两位小数字符串 | `price_yuan` 两位小数字符串 | `priceCents` 整数（分） |

- `zone_label / zoneLabel` 映射：`quiet→静音区`、`discussion→讨论区`、`window→窗边区`。
- `available_now`（仅 h5）：`true` 当且仅当 ①门店当前处于营业时段（`open_hour ≤ 当前当地时刻 < close_hour`，跨零点门店如 `0–24`/`0–0` 按自然日小时解释）且 ②该座位**此刻**不存在 `status=booked` 且 `start_at ≤ now < end_at` 的预约。取消的单（`cancelled`）不占用。
- 分页参数校验：`page<1`、非整数 → 400 `invalid_page`；`page_size`（或 miniapp 的 `limit`）越界/非整数 → 400 `invalid_page_size`。越界页码（超出末页）返回 200 + 空列表 + `has_next=false`。

### 3.3 小程序游标分页（miniapp 专属）

- 游标为**不透明字符串**，内容必须足以把下一页定位到 `(site_code, code, id)` 三元组的严格后继（keyset）；翻页期间即使有更小或更大的新座位插入/删除，已翻页数据**不重不漏**。
- 任何无法解析、被截断、签名/结构非法的 `cursor` → **400 `invalid_cursor`**（严禁静默当成第一页）。
- `nextCursor` 仅在确实还有下一页时返回字符串；末页为 `null`。

### 3.4 预约列表 `GET /api/v1/reservations/`

- 支持查询参数 `seat_id`（整数，非法 → 400 `invalid_seat_id`）与 `date=YYYY-MM-DD`（按 **Asia/Shanghai 自然日** 过滤：`start_at ∈ [当日 00:00+08:00, 次日 00:00+08:00)`；非法格式 → 400 `invalid_date`）。
- pc：`{count, results}`，单条 8 键 `id, seat_id, seat_code, customer_name, phone, status, start_at, end_at`，时间为 `"YYYY-MM-DD HH:MM"`（北京时间）。
- h5：`{items:[{id, seat_id, seat_code, customer_name, status, start_at, end_at}], total}` —— **不得包含 phone**，时间为 `"YYYY-MM-DDTHH:MM:SS+08:00"`。
- miniapp：`{code:0, data:{list:[{id, seatId, seatCode, customerName, status, startAt, endAt, reference}], total}}`，时间为 `"...+08:00"`。

### 3.5 创建预约 `POST /api/v1/reservations/`

| 入参 | pc / h5（snake_case） | miniapp（camelCase） |
|---|---|---|
| 座位 | `seat_id` | `seatId` |
| 姓名 | `customer_name` | `customerName` |
| 手机 | `phone` | `phone` |
| 起止 | `start_at`、`end_at` | `startAt`、`endAt` |

**时间入参口径**：pc/h5 允许 `"YYYY-MM-DD HH:MM"`、`"YYYY-MM-DDTHH:MM"`（无偏移，按北京时间解释）或带偏移的 ISO；**miniapp 必须带时区偏移**（`+08:00` 或 `Z`），无偏移串 → 400 `invalid_datetime`。

**成功响应（201）**：
- pc：与原版一致的 8 键预约字典（`start_at/end_at` 为 `"YYYY-MM-DD HH:MM"`）；
- h5：`{id, reference, seat_id, start_at, end_at, status}`，时间为 `+08:00` ISO；
- miniapp：`{code:0, data:{reservation:{…camelCase…}}}`。
- 数据库 `rooms_reservation.source` 必须记为实际平台（`pc`/`h5`/`miniapp`）；`reference` 平台内唯一，形如 `R-XXXXXXXX`。

**业务规则与错误码（校验顺序即优先级）**：

| 顺序 | 条件 | HTTP | code |
|---|---|---|---|
| 1 | 请求体不是 JSON 对象 | 400 | `invalid_json` |
| 2 | 时间字段缺失/无法解析（miniapp 另含“无时区偏移”） | 400 | `invalid_datetime` |
| 3 | `end_at ≤ start_at` | 400 | `invalid_range` |
| 4 | 起止分钟/秒非 0，或时长不是 1–4 的整数小时 | 400 | `invalid_slot` |
| 5 | 手机号不匹配 `^1[3-9]\d{9}$`（允许入参去空白后校验） | 400 | `invalid_phone` |
| 6 | 姓名去空白后为空或 > 40 字 | 400 | `invalid_customer_name` |
| 7 | 座位不存在或 `active=false` | 404 | `seat_not_found` |
| 8 | 预约时段超出**开始时刻所在自然日**的门店营业时间（`[当日 open_hour, 当日 close_hour]`，允许 `end_at` 恰好等于次日 00:00 的 24h 店闭店边界） | 400 | `outside_opening_hours` |
| 9 | 同座位同时段（半开区间 `[start,end)` 相交）已有 `status=booked` 预约 | 409 | `seat_conflict` |

- **半开区间语义**：`10:00–11:00` 与 `11:00–12:00` 相邻不算冲突，两者都必须能成功；`11:00–12:00` 被取消（`cancelled`）后，该时段必须可以重新预订。
- 规则校验失败一律**不得写入数据库**。
- 取消接口 `POST /api/v1/reservations/<id>/cancel/`：pc/h5 返回 `{id, status:"cancelled"}`，miniapp 返回 `{code:0, data:{reservation:{…}}}`；不存在 → 404 `not_found`。

### 3.6 并发一致性（核心考点）

同一座位、同一（或互相重叠的）时段的 N 个并发创建请求，**只能有 1 个成功（201），其余全部 409 `seat_conflict`，且数据库里最终只有 1 条 booked 记录**。要求在真实的多进程/多线程 WSGI 部署（如 gunicorn 4 workers × 4 threads）下成立，不依赖“前端防抖”或进程内内存锁。

### 3.7 移动 H5 页面 `GET /m/`

- 200，`text/html; charset=utf-8`，含 `<meta name="viewport" content="width=device-width, initial-scale=1…">`；
- 含 `data-role="seat-list"` 的座位列表容器；页面脚本以 `X-Client-Platform: h5` 调 `/api/v1/seats/` 取数渲染；
- 引用（内联或 `<link>`）的 CSS 必须显式包含三档响应式断点：`@media (max-width: 767px)`（手机单列）、`@media (min-width: 768px) and (max-width: 1023px)`（平板两列）、`@media (min-width: 1024px)`（桌面三列）；全页 `overflow-x: hidden`/`max-width:100%` 不产生横向滚动；按钮/可点控件 `min-height ≥ 44px` 且 `min-width ≥ 44px`。

### 3.8 回归红线（pc）

- `/api/v1/seats/`（pc）、`/api/v1/reservations/`（pc，含 `seat_id`/`date` 过滤）、`POST /api/v1/reservations/`（snake_case 创建 201 的 8 键字段与 `"YYYY-MM-DD HH:MM"` 时间格式）、`/healthz`、`/dashboard/` 三栏看板 **必须保持原行为**。
- pc 端规则校验失败同样升级为统一错误信封（`invalid_range`、`seat_conflict` 等），不再返回 `{"detail"}`。

## 4. 非功能与边界

- 环境：Python 3.11、Django 4.2.16、psycopg2 2.9.x、PostgreSQL 15；依赖见 `02_initial_workspace/requirements.txt`，零外网依赖、零第三方付费服务、不 import 测试私货。
- 时间一律 UTC 入库（`USE_TZ=True`），对外输出北京时间 `+08:00`。
- 规模：36 座位为演示种子；verifier 另造 436 座位验证游标稳定翻页。
- 全部数据为合成数据（姓名如“王同学”、手机号 `1380000xxxx` 均为明显虚构），不含任何真实个人信息或凭证。

## 5. 验收标准（题面 5 条）→ 证据映射

| 题面 AC | 本包对应物 | 证据 |
|---|---|---|
| 1. 完整的 Django+Postgres·跨端适配 题：任务说明、初始 workspace、参考解、verifier 齐全 | `01_task_spec/`、`02_initial_workspace/`、`03_reference_solution_a|b/`、`04_verifier/verify.py` | `package_manifest.json`、`README.md` |
| 2. 环境能独立启动并稳定复现 | `scripts/bootstrap.sh`；`seed_demo` 幂等；固定 seed 20261227 | `evidence/seed_numbers.json`（逐字段对账 all_match=true） |
| 3. verifier 独立设计复核，覆盖功能与回归，含正确性、适用时含性能/交互 | `04_verifier/verify.py`（32 例：A 契约 18 / B 并发 4 / C 回归 6 / D 页面与游标 4，纯 HTTP + DB 只读对账） | `evidence/verify_initial.json`（初始 7/32） |
| 4. 不完整实现/规避测试不过；不同正确实现均过 | 变异体 M1–M3（3/3 拦截）；参考解 A、B 结构独立均 32/32 | `evidence/mutation_results.json`、`evidence/verify_solution_a.json`、`evidence/verify_solution_b.json` |
| 5. 附来源与授权说明 | `LICENSE`、`LICENSE_AND_SOURCES.md`、`source_traceability.csv`、`package_manifest.json` | 同左 |
