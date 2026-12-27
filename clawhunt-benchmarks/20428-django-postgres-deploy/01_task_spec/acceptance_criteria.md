# 题目包验收标准逐条对照（ClawHunt #20428 官方 AC）

## 官方 5 条验收标准 ↔ 本包证据对照

| # | 官方验收标准原文 | 本包对应内容 | 可核验证据位置 |
|---|---|---|---|
| 1 | 一道完整的「Django + Postgres·部署排障」题：任务说明、初始 workspace、参考解、verifier 齐全。 | 四件套分目录独立齐全：任务说明含两轮演进与契约；初始工程为完整 Django+PG 项目；两套参考解独立可跑；独立判分器 806 行纯 Python | `01_task_spec/`、`02_initial_workspace/`、`03_reference_solution_a/`、`03_reference_solution_b/`、`04_verifier/` |
| 2 | 环境能独立启动并稳定复现。 | 固定依赖版本（Django 4.2.16 / psycopg2 2.9.10 / gunicorn 23.0.0），提供 `requirements.txt`、`Dockerfile`、`docker-compose.yml`、`scripts/bootstrap.sh`、`seed_demo` 幂等种子；判分器每次全新建 PostgreSQL 数据库隔离运行，不依赖本地残留状态 | `evidence/environment.txt`、`evidence/verifier_solution_a.json`、`evidence/verifier_solution_b.json` 中 T01（环境复现与幂等种子） |
| 3 | verifier 由工程师独立设计复核，覆盖功能与回归，含正确性检查，适用时含性能/交互。 | 16 项独立黑盒测试（不 import 被测源码，只走 HTTP + manage.py 子进程 + Postgres SQL）：功能正确性（T02–T14）、Round 1 保留回归（T15）、交互与并发性能 p50/p95/吞吐（T16）、并发多进程 gunicorn 压测（T10/T11/T12） | `04_verifier/README.md`（含独立复核清单）、`04_verifier/verify.py`、`evidence/verifier_solution_a.json` |
| 4 | 不完整实现与规避测试不通过；不同正确实现均通过。 | 两套架构机制不同的参考解 A（ORM+排他约束）与 B（SQL+触发器+原生HTTP客户端）均 **16/16 PASS**；未修复初始工程与 4 个局部变异体（M1 缓存探针、M2 UTC 切日、M3 部分脱敏、M4 去掉排他约束）全部被非零退出码拦截，且精确命中各自破坏点的测试项 | `evidence/summary_matrix.md`、`evidence/initial_workspace_fails.json`、`evidence/mutations/mutations_results.json` 及各 `.log` |
| 5 | 附来源与授权说明。 | 明确代码 MIT、文档与合成数据 CC0-1.0，显式授权 AI 模型训练、评测与改写加工；100% 原创合成、无生产数据/真实凭证/隐私；附依赖组件许可证说明与可追溯清单 | `LICENSE_AND_SOURCES.md`、`LICENSE`、`package_manifest.json` |

## 16 项判分测试与故障/验收映射

| 测试 ID | 名称 | 覆盖故障/需求 | 参考解 A/B | 初始工程 | 变异体命中 |
|---|---|---|---|---|---|
| T01 | 环境启动与种子幂等复现 | AC2 / 基线启动 | PASS | PASS | — |
| T02 | 存活探针与 DB 解耦 | INC-02 重启风暴 | PASS | FAIL | — |
| T03 | 就绪探针迁移感知与无缓存恢复 | INC-02 迁移未就绪放流量 | PASS | FAIL | M1 命中 |
| T04 | DB 不可达时就绪 503 不泄密 | INC-02 / INC-04 | PASS | PASS | — |
| T05 | 4 进程并发 `deploy_migrate` | INC-01 迁移竞态 | PASS | FAIL | — |
| T06 | 在线迁移不阻断并发请求 | INC-01 锁表/阻塞 | PASS | PASS | — |
| T07 | 上海时区日结与零点边界 | INC-03 UTC 切日 | PASS | FAIL | M2 命中 |
| T08 | 纽约夏令时 23h/25h 边界 | INC-03 DST 边界 | PASS | FAIL | M2 亦命中 |
| T09 | 日志选择性脱敏 + 500 封装 + 日志不失活 | INC-04 凭证泄露 | PASS | FAIL | M3 命中 |
| T10 | 20 并发同幂等键仅 1 单 1 Outbox | INC-05 重试重复单 | PASS | FAIL | — |
| T11 | 半开边界 + 部分重叠 + 12 并发防超订 | INC-05 TOCTOU/超订 | PASS | FAIL | M4 命中 |
| T12 | 慢 webhook 不阻塞下单 + Outbox 不重复派发 | INC-05 / INC-06 | PASS | FAIL | — |
| T13 | Round 2 退款取消与净额日结 | Round 2 变更 | PASS | FAIL | — |
| T14 | Round 2 Outbox 对账 dry-run 与幂等 | Round 2 变更 | PASS | FAIL | — |
| T15 | Round 1 回归（取消释放档期/幂等保留） | 多轮保留已有功能 | PASS | FAIL | — |
| T16 | 200 请求突发 p50/p95 与零错误率 | AC3 性能/交互 | PASS | PASS | — |
