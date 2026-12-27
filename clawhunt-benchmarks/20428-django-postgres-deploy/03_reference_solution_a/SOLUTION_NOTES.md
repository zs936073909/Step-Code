# 参考解 A 设计说明（ORM 约束派）

本解采用「Django ORM + 数据库原生排他约束（ExclusionConstraint）+ 中间件异常封装 + 正则脱敏 Filter」路线，与参考解 B（原生 SQL + PL/pgSQL 触发器 + 白名单结构化日志格式化器 + 服务包分层）在架构机制上完全不同。

## 关键设计决策
1. **部署迁移安全**：`deploy_migrate` 通过独立 psycopg2 会话持有 `pg_advisory_lock(91720428)`，把 `migrate` 串行化并带重试；索引迁移 `0002_add_index` 声明 `atomic = False` 并使用 `CREATE INDEX CONCURRENTLY IF NOT EXISTS`，不长时间锁表且幂等。
2. **健康探针解耦**：`/healthz/live` 零外部依赖立即返回 200；`/healthz/ready` 每次实时检查 `SELECT 1` 与 `MigrationExecutor` 的磁盘迁移 vs `django_migrations` 已应用集合差集，无缓存延迟，异常响应绝不带连接串密码。
3. **本地时区与 DST**：`ZoneInfo(store.timezone)` 计算当地 `[0点, 次日0点)` 半开区间再转 UTC，精确覆盖夏令时 23/25 小时日。
4. **并发幂等与防超订**：数据库 `ExclusionConstraint` 对 `staff_id` 与半开区间 `tstzrange(start_at, end_at, '[)')` 在 `status IN ('confirmed','completed')` 上禁止重叠；`idempotency_key` 数据库唯一约束配合 `transaction.atomic()` 内原子写入 Booking + Outbox，冲突后整事务回滚再按幂等键回查返回原单（HTTP 200）或判为档期冲突（HTTP 409）。请求链路不同步调 webhook。
5. **Outbox 不重复派发**：`select_for_update(skip_locked=True)` 行级锁跳过已领取记录，投递成功与更新 `published_at` 在同一事务提交。
6. **日志与异常脱敏**：日志 Handler 挂 `RedactSecretsFilter`，覆盖 Bearer Token、`scheme://user:pass@` 口令、`password/token/secret/api_key` 键值与 11 位手机号，但保留非敏感排障标记；`process_exception` 返回统一 `{"error": "internal_error"}` 500 JSON。
7. **第二轮演进（退款净额与 Outbox 对账）**：新增 `refund_cents`（迁移自动补齐）与 `cancel` 接口（`select_for_update` 防并发重入、超额/负值 400、重复取消幂等），`daily-summary` 保持 `booking_count/gross_revenue_cents` 原语义不变并新增 `refund_cents/net_revenue_cents`；`reconcile_outbox` 支持 `--dry-run` 预览与幂等回填。

> 工程细节补丁：咨询锁采用非阻塞 `pg_try_advisory_lock` 轮询而非阻塞 `SELECT pg_advisory_lock`，并在执行 `migrate` 前提交 `dj_conn` 会话级超时设置事务，消除「等锁会话快照阻塞 `CREATE INDEX CONCURRENTLY`」这一真实 Postgres 并发死锁。
