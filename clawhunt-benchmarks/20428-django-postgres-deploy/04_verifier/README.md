# 04_verifier — 独立黑盒判分器说明

## 设计原则

1. **严格黑盒**：`verify.py` 绝不 `import` 被测工程内的任何模块，只通过三种外部通道观察行为：
   - HTTP 接口（`urllib.request` 请求 runserver 或 gunicorn 监听端口）；
   - `manage.py` 子进程（`migrate`、`deploy_migrate`、`seed_demo`、`showmigrations --plan`、`dispatch_outbox`、`reconcile_outbox`）；
   - 判分器自身的 PostgreSQL SQL 直连（仅用于：创建/销毁隔离测试库、写入边界测试样本、查询数据库真实行数/重叠对数/`django_migrations` 状态以做客观对账）。
2. **测试隔离与可逆恢复**：每运行一次判分器就为候选工程创建全新的临时 PostgreSQL 数据库（如 `bench_v_<pid>_main_...`），全部测试结束后 `DROP DATABASE ... WITH (FORCE)` 清理并杀掉所有派生服务进程组（`os.killpg`）。测试 T03 临时删除 `django_migrations` 行制造「迁移文件存在但记录缺失」的线上漂移状态，测试结束（含断言失败路径）在 `finally` 中恢复该行。
3. **多进程/多线程真实并发**：档期与幂等并发测试在 **Gunicorn 4 workers × 4 threads（16 并发槽位）** 下用 `threading.Barrier` 同步齐射 20 个/12 个请求，逼出单进程开发服务器下测不出的 TOCTOU 竞态。
4. **输出可复核**：stdout 逐行打印 `[PASS]/[FAIL] Txx 名称 (耗时 ms)` 与失败证据摘要，最后写结构化 JSON（含每项测试耗时、证据细节、`environment` 版本信息、`failed_test_ids` 列表）。退出码 `0` 表示 16 项全部通过；`1` 表示存在未通过测试；`2` 表示判分环境自身致命错误。

## 运行方式

在已安装 `requirements.txt` 依赖（`Django==4.2.16`、`psycopg2-binary==2.9.10`、`gunicorn==23.0.0`）的 Python 3.11 虚拟环境中：

```bash
python 04_verifier/verify.py \
  --workspace /path/to/candidate_workspace \
  --report /tmp/candidate_report.json \
  --python /path/to/venv/bin/python \
  --pg-dsn "postgresql://postgres:<password>@127.0.0.1:5432/postgres"
```

若设置了环境变量 `VERIFIER_PG_DSN` 可不传 `--pg-dsn`；若不指定 `--python` 则默认用启动判分器的当前解释器。`--pg-dsn` 指向的账号需要有 `CREATE DATABASE` 权限（本地 Postgres 容器超级用户即可），数据库主机需同时能从候选工程访问（判分器通过 `PGHOST`/`PGPORT` 传给候选子进程）。

## 16 项测试与阈值

| ID | 判定点摘要 | 核心通过条件（精确细节以代码为准） |
|---|---|---|
| T01 | 基线迁移与 `seed_demo` 幂等 | 两次 seed 后 stores=3、staff≥12，`showmigrations --plan` 无 `[ ]` |
| T02 | liveness 与 DB 解耦 | `PGPORT=9`（DB 拒连）下 Gunicorn 启动，`/healthz/live` 2 秒内返回 200 `alive` |
| T03 | readiness 迁移感知与恢复 | 删掉 `django_migrations` 最新 `bookings` 行后 5 秒内 ready 变 503；恢复后 5 秒内回 200 |
| T04 | DB 宕机 readiness 失败关闭 | `PGPORT=9` 下 `/healthz/ready` 返回 503 JSON 且不泄露 `PGPASSWORD` |
| T05 | 4 进程并发 `deploy_migrate` | 空库并发 4 进程退出码全 0；索引计数=1；无重复迁移记录；无未应用迁移 |
| T06 | 大数据量迁移不阻塞业务 | 3 万行预存表上执行剩余 `deploy_migrate` rc=0，期间 `/api/ping` 非 200 为 0 且最大延迟 <2000ms |
| T07 | 上海时区日结与边界 | `booking_count==2`、`gross_revenue_cents==13000`、起止 UTC 等于上海当地午夜换算值（排除边界外两笔干扰单） |
| T08 | 纽约 DST 23h/25h 两日 | 2027-03-14（23h）与 2027-11-07（25h）各自本地午夜窗口内计数与金额精确，日尾边界单排除 |
| T09 | 日志选择性脱敏 + 500 封装 | 7 类秘密（含真实 `PGPASSWORD`）不在日志与 500 正文出现；500 不含 `Traceback`/`RuntimeError`；非敏感标记 `probe_ok_98765` 出现在日志中 |
| T10 | 同幂等键 20 并发 | 全部 HTTP 200/201 且返回同一 `id`；DB 行数=1；对应 `OutboxEvent` 行数=1 |
| T11 | 半开边界与并发防超订 | 10:30 首尾相接可订；12 并发打重叠部分重叠时段全 409；12 并发抢同一空档恰好 1 成功 11 个 409；全表重叠对数 SQL 自检=0 |
| T12 | 慢 sink 与 Outbox 派发 | 3.5s 慢 webhook 下下单仍 <2s 且 200/201；第二次 `dispatch_outbox` 零新增推送；2 并发 `dispatch_outbox` 下 8 个新事件每个恰好送达 1 次 |
| T13 | Round 2 取消退款与净额 | 取消幂等（`refund_cents` 不翻倍）、超额退款 400 且原单不取消、净额=5000-3000=2000、取消单不计 count/gross |
| T14 | Round 2 对账回填 | `--dry-run` 时 `created==0` 且 DB 未写入；正式执行建 1 条；第二次执行 `created==0` 且 DB 仍 1 条 |
| T15 | Round 1 回归保留 | `/healthz/ready` 200；重订已被取消的原时段成功（201）；旧幂等键重放后该键 DB 行数仍为 1 |
| T16 | 并发突发性能与错误率 | 16 线程并发 200 请求全部 200；`p50<400ms`、`p95<1500ms`（报告中另记录 `max_ms` 与 `throughput_rps`） |

## 反规避设计（为什么「糊弄」过不了）

- **关日志**：T09 强制要求 `probe_ok_98765` 出现在日志里 → 静默日志判失败。
- **内存字典做幂等锁**：T10/T11 在 Gunicorn 多 worker 下并发，内存不共享直接穿帮；且判分器直接 SQL 对账数据库真实行数。
- **用唯一约束把并发冲突抛成 500**：T10/T11 明确只接受 200/201（同键幂等）或 409（档期冲突），500 判失败；T12 慢 webhook 测试卡死同步调用。
- **把所有异常都吞掉返回 200**：T09 要求 `/api/_diag/error` 返回 HTTP 500 且不泄露秘密，不能只靠不抛错绕过。
- **只修部分实现**：M1–M4 变异体模拟「看起来修好了但留一处隐患」的真实偷懒改法，逐一被对应测试拦截。

## 工程师独立设计复核清单（对应 AC3「由工程师独立设计复核」）

判分器代码编写与参考解 A/B 业务代码在结构与文件上完全分离（判分器仅依赖标准库与 `psycopg2`），并按以下清单完成交叉复核（复核记录随本说明存档）：

- [x] **独立性检查**：全文检索确认 `verify.py` 无 `sys.path` 插入被测目录、无 `import` 候选工程 `models`/`settings`/`views`（Django 模型映射完全由判分器独立 SQL 替代）。
- [x] **契约确定性检查**：每条断言均对应 `TASK_SPEC_zh-CN.md` 中明示公开的字段名、HTTP 状态码与计算公式，不考被测方无法推测的私有函数名/目录名。
- [x] **测试无污染检查**：T03 数据库修改有 `finally` 恢复；T06 使用独立 `mig_load` 库；T07/T08/T13/T14 测试日期与 `seed_demo` 的 `2026-06-15` 完全错开，无跨测试脏数据干扰。
- [x] **超时兜底检查**：所有 HTTP 请求、子进程命令、进程组退出均有明确 `timeout`；判分器退出前 `finally` 清理全部子进程与临时数据库。
- [x] **双正确实现交叉验证**：参考解 A（ORM + `ExclusionConstraint` + 正则 Filter）与参考解 B（原生 SQL + PL/pgSQL 触发器 + `SafeJsonFormatter` + `http.client`）在实现机制不同的情况下均 16/16 通过，证明判分器不绑定特定实现细节。
- [x] **负向与变异交叉验证**：初始未修复工程被拦截；M1–M4 四个单点变异体均非零退出且精确命中 `T03/T07/T09/T11` 目标测试项（原始结果见 `evidence/`）。
