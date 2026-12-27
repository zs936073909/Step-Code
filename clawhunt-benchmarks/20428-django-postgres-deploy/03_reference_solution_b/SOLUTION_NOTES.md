# 参考解 B 设计说明（原生 SQL / 触发器派）

本解与参考解 A 结构完全不同，用于证明 verifier 只考核外部可观察行为而非特定实现路径：

- **代码分层**：`bookings/api_views/`（HTTP 视图）与 `bookings/domain/`（`sql_store.py`、`time_windows.py`、`webhook_publisher.py`）分离；A 采用集中式 `services.py` + ORM。
- **防超订机制**：使用 PL/pgSQL `BEFORE INSERT OR UPDATE` 触发器 + 事务级二维咨询锁 `pg_advisory_xact_lock(7741001, staff_id)` 串行化同一员工的并发预约并执行半开区间 `[start, end)` 相交检查，冲突抛 `SQLSTATE 23P01`；A 使用 `ExclusionConstraint` 约束。对取消（`cancelled`）后释放档期两者行为一致。
- **写入方式**：`insert_booking_raw` 使用参数化 `INSERT ... RETURNING id`（捕获 `IntegrityError` 后回查 `idempotency_key`），A 使用 ORM `create` + `select_for_update` 取消锁。
- **索引迁移**：与 A 同样保证 `atomic=False` + `CREATE INDEX CONCURRENTLY IF NOT EXISTS`，并由 `deploy_migrate` 外置 psycopg2 会话锁串行化。
- **迁移状态检查**：直接 `SELECT app, name FROM django_migrations` 与 `MigrationLoader.disk_migrations` 集合比对，不依赖 `MigrationExecutor.migration_plan`。
- **日志脱敏**：使用自定义 `SafeJsonFormatter` 白名单 JSON 格式化器（仅输出 `ts/level/logger/msg` 四个键，永不序列化 headers 字典），采用不同正则策略对 Bearer、URL 口令、键值口令与手机号脱敏。
- **HTTP 派发客户端**：使用 `http.client.HTTPConnection` 代替 `urllib.request`；Outbox 单条 `FOR UPDATE SKIP LOCKED` 领取，成功投递后同事务写 `published_at`。
- **对账命令**：使用 SQL `NOT EXISTS` 子查询定位缺失 Outbox 的预约，再用 `get_or_create` 保证幂等，`--dry-run` 只读不落库。

> 工程细节补丁：咨询锁采用非阻塞 `pg_try_advisory_lock` 轮询而非阻塞 `SELECT pg_advisory_lock`，并在执行 `migrate` 前提交 `dj_conn` 会话级超时设置事务，消除「等锁会话快照阻塞 `CREATE INDEX CONCURRENTLY`」这一真实 Postgres 并发死锁。
