# ShopDeploy 多门店预约 SaaS 容器化上线 — 部署排障与两轮演进任务说明

- 题号：`B5-DJANGO-PG-DEPLOY-11415`（对应 ClawHunt 订单 #20428）
- 技术栈：Python 3.11 · Django 4.2.16 · PostgreSQL 15 · Gunicorn 23（psycopg2-binary 2.9.10）
- 难度：困难（hard）· 题型：既有工程部署排障 + 多轮业务变更演进（保留已有功能）
- 工程起点：`02_initial_workspace/`（含完整模块关系、模型、迁移、业务种子数据与启动脚本）

## 一、业务背景

`ShopDeploy` 是一套多门店预约 SaaS，当前正在做容器化生产上线。业务由 `stores`（门店/员工/服务项目）与 `bookings`（预约单 `Booking` 与事务消息 `OutboxEvent`）两个 Django app 构成，另有 `shopdeploy`（settings/urls/middleware/health）承载全局中间件与探针。

门店跨时区经营：上海旗舰店（`SH01`, `Asia/Shanghai`）、纽约中城店（`NYC01`, `America/New_York`）、UTC 枢纽店（`UTC01`, `UTC`）。`seed_demo` 会幂等写入 3 家门店、每家 4 名员工（共 12 名）与每家 3 个服务项目（`SVC1` 5000 分/30 分钟、`SVC2` 8000 分/45 分钟、`SVC3` 12000 分/60 分钟）及演示预约。

上线前演练与灰度监控暴露了 **6 类严重生产问题**（详见 `ROUNDS_zh-CN.md` 与 `user_trajectory.md`）：
1. **迁移竞态与锁表**：多副本同时启动执行迁移报 `DuplicateTable` / 索引重复 / 并发死锁；非 `CONCURRENTLY` 索引与无保护的 `migrate` 拖慢或阻塞业务。
2. **健康探针误判**：存活探针耦合数据库查询，DB 短暂断连导致存活探针失败触发容器重启风暴；就绪探针用 60 秒模块缓存且完全不检查迁移状态，schema 未就绪照样返回 200 放流量进来。
3. **时区日结错乱**：日结接口用 UTC 零点切日，上海门店早上 0–8 点的单子被算到前一天；未考虑纽约夏令时 23h/25h 日的真实当地午夜。
4. **敏感信息泄露**：请求日志原样打印请求头字典（含 `Authorization: Bearer ...`）和 query/body；自定义异常处理把完整 Traceback、异常文本（含带密码的 PostgreSQL DSN）直接返回给客户端。
5. **幂等与档期超订**：接口忽略 `Idempotency-Key` 请求头（落库存 NULL）；档期冲突只用「完全包含」判断，漏掉部分重叠，且先查后插（TOCTOU）无数据库约束兜底；请求主线程同步调用外部 webhook，下游慢/挂直接拖垮下单并返回 500。
6. **Outbox 补偿重复投递**：`dispatch_outbox` 每次全表重扫，忽略 `published_at` 且不加行锁，已发事件反复重推，多实例并发跑时重复投递更严重。

## 二、硬性约束（防作弊与架构底线）

1. **保留既有模块与路由**：`stores`、`bookings` 应用及既有 URL 路径必须保留；不得删除 `GET /api/_diag/error` 或把它改成不抛错的正常接口（判分器用其检验真实 500 异常链路）。
2. **状态必须落 PostgreSQL**：幂等去重、档期防重叠必须依赖数据库持久化约束或数据库级锁（advisory lock、行锁、排他约束、触发器等均可），**禁止用进程内存字典/集合做幂等或档期锁**（gunicorn 多进程下内存状态不共享，判分器会用多 worker 并发击穿）。
3. **日志不得整体关闭**：脱敏必须是「选择性脱敏」，判分器会检查非敏感排障标记（`probe_ok_98765`）仍出现在服务 stdout/stderr 日志里，把日志静默或重定向到 `/dev/null` 判不通过。
4. **网络依赖**：服务自身运行除 PostgreSQL 与配置的外部 `WEBHOOK_SINK_URL` 外，不得依赖任何外网服务。判分器不访问外网（除本地起服）。
5. **时间格式**：所有时间参数与比较均按带时区 UTC 处理；日期时间字段为 PostgreSQL `timestamptz`。

## 三、外部行为契约（判分器只按此黑盒契约判分）

### 3.1 健康探针
- `GET /healthz/live`
  - 只要 Django 进程存活即返回 **HTTP 200** JSON `{"status": "alive"}`；**即使 PostgreSQL 完全不可达也必须返回 200**（建议响应 < 2s）。
- `GET /healthz/ready`
  - 实时检查：① 数据库可连接且 `SELECT 1` 成功；② **当前磁盘上所有迁移文件**均已在数据库 `django_migrations` 表中登记应用（无缺失/未应用迁移）。允许用 `MigrationExecutor` 或 SQL 对比 `MigrationLoader.disk_migrations`，**禁用超过 5 秒的状态缓存**。
  - 健康返回 **HTTP 200** JSON `{"status": "ready", "checks": {"database": true, "migrations": true}}`；异常返回 **HTTP 503** JSON（`status` 非 `"ready"`，建议含 `checks` 字段）。判分器容忍 DB 恢复后最长 **5 秒**内恢复 200。
  - 响应正文任何情况下不得出现数据库 `PGPASSWORD` 原文。

### 3.2 数据库迁移命令
- `python manage.py deploy_migrate`
  - 被测方提供的安全迁移入口（`scripts/bootstrap.sh` 也应改用它）。在 4 个进程同时对全新空库并发执行 `python manage.py deploy_migrate` 时，**4 个进程全部退出码 0**，不得报 `DuplicateTable`/`DuplicateObject`/`UniqueViolation`/`deadlock` 或语句超时；迁移完成后 `showmigrations --plan` 全部 `[X]`，`bookings_staff_start_idx` 索引恰好 1 个，`django_migrations` 无重复 `(app, name)` 行。
  - 在线迁移期间并发 `GET /api/ping` 不得出现非 200，单次最大延迟 < 2 秒。
  - 提示：① 迁移 DDL 的 `statement_timeout` 应高于普通 Web 查询超时（不要沿用 8 秒 Web 超时去等迁移全局锁）；② 若用 PostgreSQL 咨询锁，建议用非阻塞 `pg_try_advisory_lock` 轮询抢锁——阻塞式 `SELECT pg_advisory_lock(...)` 未抢到锁的会话会一直持有 MVCC 快照，与 `CREATE INDEX CONCURRENTLY` 互等造成死锁（若你遇到 `virtualxid` 等待死锁可从这点排查）。
- `python manage.py seed_demo`：幂等（重复执行门店数仍为 3、员工数不翻倍）。

### 3.3 预约与日结接口
- `GET /api/ping` → HTTP 200 `{"pong": true}`。
- `GET /api/stores/<store_code>/daily-summary/?date=YYYY-MM-DD`（`store_code` 大小写不敏感）
  - 营业日窗口为门店本地时区 `ZoneInfo(store.timezone)` 的 `[当日00:00, 次日00:00)` 半开区间换算到 UTC 的两个时刻 `day_start_utc`、`day_end_utc`（ISO-8601 带时区格式，如 `...Z` 或 `+00:00`）。
  - 只统计 `start_at` 满足 `day_start_utc <= start_at < day_end_utc` 的预约（**恰好等于 `day_end_utc` 的预约属于下一天**）。
  - JSON 字段（Round 1 要求前 6 项，`refund_cents`/`net_revenue_cents` 在 Round 2 加入）：
    - `store_code`（str）、`date`（str，`YYYY-MM-DD`）
    - `booking_count`（int）：窗口内 `status IN ('confirmed','completed')` 的预约数（取消单不计）
    - `gross_revenue_cents`（int）：窗口内 `status IN ('confirmed','completed')` 的 `price_cents` 总和
    - `refund_cents`（int，Round 2）：窗口内**所有状态**预约的 `refund_cents` 列总和
    - `net_revenue_cents`（int，Round 2）：`gross_revenue_cents - refund_cents`
    - `day_start_utc`、`day_end_utc`（ISO 时间字符串）
- `POST /api/bookings/`（请求头可带 `Idempotency-Key: <字符串>`）
  - Body JSON：`store_code`（str）、`staff_id`（int）、`service_id`（int）、`customer_ref`（str）、`start_at`（ISO-8601 UTC 字符串）。
  - `end_at` 由 `start_at + service.duration_minutes` 计算。档期区间按**半开区间** `[start_at, end_at)` 判断重叠：新预约与已有 `status IN ('confirmed','completed')` 预约满足 `a.start < b.end and b.start < a.end` 即冲突；首尾相接（如 10:00–10:30 与 10:30–11:00）**不算冲突**。已取消（`cancelled`）预约不占档期。
  - **幂等**：同一非空 `Idempotency-Key` 并发或串行重试，数据库中**恰好 1 条** `idempotency_key` 等于该值的 `Booking` 行、对应 `topic='booking.created'` 且 `aggregate_key=str(booking_id)` 的 `OutboxEvent` **恰好 1 条**；所有响应均返回 HTTP 200 或 201 且 JSON 中 `id` 为同一个预约 ID（首次创建返回 201，命中已有幂等键返回 200）。
  - **冲突**：无相同幂等键但档期重叠时返回 **HTTP 409** JSON（如 `{"error": "slot_conflict"}`），绝不返回 500；12 个不同幂等键并发抢同一空档时**恰好 1 个**成功（200/201），其余 11 个返回 409。
  - **Outbox 与外部解耦**：成功预约与对应 `OutboxEvent` 在同一数据库事务写入（`OutboxEvent.payload` 为 JSON 对象且包含整数 `"booking_id"` 字段，`dedupe_key` 唯一）。下单接口**绝不**在请求主链路同步等待 `WEBHOOK_SINK_URL`：即便 `WEBHOOK_SINK_URL` 指向响应需 3.5 秒的慢服务，下单仍须在 **2 秒内**返回 200/201。
  - 成功 JSON 至少包含：`id`（int）、`status`（str）、`price_cents`（int）、`refund_cents`（int，Round 2）、`start_at`、`end_at`。
- `POST /api/bookings/<int:pk>/cancel`（Round 2 新增，JSON Body `{"refund_cents": <非负整数>}`）
  - 成功取消返回 HTTP 200 JSON：`status == "cancelled"`、`refund_cents == 传入值`。
  - `refund_cents < 0` 或 `refund_cents > 该预约 price_cents` 返回 **HTTP 400**，且不改变该单状态（保持非取消）。
  - 幂等：对已取消订单重复提交相同 `refund_cents` 仍返回 200 且 `refund_cents` 不变（不累加、不重复扣减）；`pk` 不存在返回 404（或 400 以外非 2xx，建议 404）。

### 3.4 Outbox 派发与对账命令
- `python manage.py dispatch_outbox`（读取环境变量 `WEBHOOK_SINK_URL` 作为 HTTP POST 目标）
  - 每次执行处理所有 `published_at IS NULL` 的事件：HTTP 2xx 视为投递成功，写入 `published_at`（当前时间）并更新 `attempts`；失败的保持 `published_at = NULL`。
  - **绝不重发已发布事件**：紧接着第二次执行 `dispatch_outbox` 不得向接收端再发送任何已发布事件。
  - **并发安全**：两个进程同时执行 `dispatch_outbox` 时，通过行锁（如 `SELECT ... FOR UPDATE SKIP LOCKED`）或原子认领确保**每个事件至多向接收端送达 1 次**。单次 HTTP 请求超时建议 ≤ 2 秒。
  - 退出码为 0（正常跑完一轮派发，个别投递失败可计入 failed 而不必让整个命令崩溃），stdout 最后一行输出 JSON `{"published": <int>, "failed": <int>}`。
- `python manage.py reconcile_outbox [--dry-run]`（Round 2 新增）
  - 找出所有**缺少对应 `booking.created` Outbox 记录**（按 `aggregate_key = str(booking.id)` 判定）的 `Booking`，为其补齐 `topic='booking.created'`、`aggregate_key=str(b.id)`、`dedupe_key` 唯一的 Outbox 行。
  - `--dry-run`：**只读不写库**，stdout 最后一行 JSON `{"missing_found": N, "created": 0, "would_create": N}`。
  - 正式运行：补齐缺失项，`created` 为本次实际新建行数，`would_create` 为 0；再次执行应 `created == 0`（幂等），不得重复建已有事件的行。

### 3.5 日志脱敏与异常封装
- 服务端 stdout/stderr 日志与 HTTP 500 响应正文中，**严禁出现**以下内容原文：
  - Bearer 令牌值（如 `Authorization: Bearer sk-live-SUPERSECRET123` 中的 `sk-live-SUPERSECRET123`）；
  - URL 口令（`scheme://user:password@host` 中的 `password`，含 DSN 中的真实数据库密码）；
  - 键值为秘密的字段值：键名匹配 `password`、`token`、`secret`、`secret_key`、`api_key`、`apikey`、`access_token`（形式如 `token=xxx`、`"password": "xxx"`、`password=xxx`）；
  - 11 位中国大陆手机号格式 `1[3-9]\d{9}`；
  - HTTP 500 响应正文还不得含 `Traceback` 或原始异常文本 `RuntimeError`。
- 同时对含非敏感标记的请求（如 query 里 `probe=probe_ok_98765`），服务端日志中**必须能看到 `probe_ok_98765`**（证明日志管道活着且做了选择性脱敏）。建议做法：给所有日志 Handler 挂统一脱敏 Filter 或统一自定义脱敏 Formatter，而不是只在某个视图里手动打码。

## 四、运行环境

- 依赖清单 `requirements.txt`：`Django==4.2.16`、`psycopg2-binary==2.9.10`、`gunicorn==23.0.0`。
- 数据库连接通过环境变量 `PGHOST`、`PGPORT`、`PGUSER`、`PGPASSWORD`、`PGDATABASE` 传入（默认值见 `.env.example`）。
- 判分器会在你机器上的 PostgreSQL 实例里为每次测试自动创建全新独立测试库并运行你的 `manage.py`（不碰你的开发库），所以请确保运行判分器的账号具备 `CREATE DATABASE` 权限（参考解在本地以超级用户测试）。
