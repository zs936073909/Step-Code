# ClawHunt #20428 — Django + PostgreSQL 部署排障评测题包（困难 / 两轮演进）

> 订单标题：`[客户代发] B5 部署排障·Django + Postgres·困难·#11415（平台托管 $109）`
> 交付分支仓库：`zs936073909/Step-Code`（分支 `clawhunt-20428-benchmark`，路径 `clawhunt-benchmarks/20428-django-postgres-deploy/`，不触碰仓库 `main` 分支）
> 技术栈：Python 3.11 · Django 4.2.16 · PostgreSQL 15 · Gunicorn 23

## 一句话选题

多门店预约 SaaS（ShopDeploy）容器化生产上线中的 **6 类真实部署排障**（迁移并发竞态与 `CREATE INDEX CONCURRENTLY` 快照死锁、存活/就绪探针误判、跨时区与 DST 营业日边界、日志与异常 DSN/Token 凭证泄漏、并发幂等与员工档期超订、事务型 Outbox 与同步慢 webhook 耦合）+ **Round 2 客户追加退款净额日结、取消接口与历史 Outbox 对账回填**（要求完整保留 Round 1 全部修复）。

## 交付包结构与四项必含内容映射

```
20428-django-postgres-deploy/
├── README.md                          # 本文件：总览、一键运行与验收指南
├── LICENSE                            # MIT 许可证全文（适用于代码）
├── LICENSE_AND_SOURCES.md             # 授权（MIT 代码 / CC0 文档数据，明确允许 AI 训练与改写）与来源可追溯说明
├── package_manifest.json              # 全包逐文件 SHA-256 与字节数防篡改清单
├── 01_task_spec/                      # 【必含 1】任务说明
│   ├── TASK_SPEC_zh-CN.md             # 完整任务说明、外部 HTTP/CLI 契约、硬约束与防作弊底线
│   ├── ROUNDS_zh-CN.md                # 两轮演进说明（Round 1 排障 → Round 2 业务变更与回归）
│   ├── acceptance_criteria.md         # 平台 5 条 AC 对照 + 16 项测试与故障映射表
│   └── user_trajectory.md             # 多轮反馈用户/运维排障轨迹（合成脱敏）
├── 02_initial_workspace/              # 【必含 2】初始 workspace（保留 6 类真实故障的完整工程）
│   ├── manage.py / requirements.txt / Dockerfile / docker-compose.yml / .env.example
│   ├── scripts/bootstrap.sh           # 初始有缺陷的多副本启动脚本
│   ├── shopdeploy/                    # settings / urls / middleware / health
│   └── stores/ + bookings/            # 模型、迁移、管理命令（含幂等 seed_demo 合成业务数据）
├── 03_reference_solution_a/           # 【必含 3a】参考解 A：ORM + ExclusionConstraint + 正则脱敏 Filter
│   └── SOLUTION_NOTES.md              # A 方案设计决策说明
├── 03_reference_solution_b/           # 【必含 3b】参考解 B（结构不同）：原生 SQL + PL/pgSQL 触发器 + JSON 日志 Formatter + http.client
│   └── SOLUTION_NOTES.md              # B 方案设计决策与差异说明
├── 04_verifier/                       # 【必含 4】独立黑盒 verifier（不 import 被测源码）
│   ├── verify.py                      # 16 项判分主程序（HTTP + manage.py 子进程 + PostgreSQL SQL 客观对账）
│   ├── verifier_config.json           # 并发规模与延迟阈值配置说明
│   └── README.md                      # 运行方法、判分阈值、反规避设计与独立复核清单
├── tools/                             # 复现辅助工具
│   ├── capture_evidence.py            # 一键跑完整验证矩阵并落盘 JSON/日志/汇总
│   ├── run_mutation_suite.py          # 生成并判分 4 个单点变异体（AC4 负向测试）
│   ├── apply_solution.py              # 将参考解叠加到初始工程副本
│   ├── render_report.py               # 根据真实 JSON 生成 HTML 与 SVG 可视化报告
│   └── build_manifest.py              # 生成 / 校验 package_manifest.json
└── evidence/                          # 真实运行证据（非「预期输出」，全部为实跑原始结果）
    ├── environment.txt                # 实测 OS / Python / PostgreSQL 版本
    ├── summary_matrix.md              # A/B/初始工程/4 变异体验证矩阵汇总
    ├── evidence_summary.json          # 总体验证布尔结论汇总
    ├── verifier_solution_a.json/.log  # 参考解 A 原始判分 JSON 与控制台日志
    ├── verifier_solution_b.json/.log  # 参考解 B 原始判分 JSON 与控制台日志
    ├── initial_workspace_fails.json/.log # 初始未修复工程被拦截的原始结果
    ├── mutations/                     # 4 个变异体各自的原始 JSON/日志与 mutations_results.json
    ├── evidence_report.html           # 可视化证据报告（含真实数值、耗时与失败原因摘录）
    └── evidence_summary.svg           # 矢量图（GitHub 页面可直接预览验证矩阵）
```

## 快速开始（一键复现判分）

### 方式一：本地 Python 3.11 + 已有 PostgreSQL 15（本次交付证据实际使用的运行方式）

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r 02_initial_workspace/requirements.txt

# 准备一个具备建库权限的 PostgreSQL 账号（判分器每次新建独立库，跑完自动 DROP 清理，绝不碰你现有业务库）
export VERIFIER_PG_DSN="postgresql://bench_admin:你的本地密码@127.0.0.1:5432/postgres"

# 单独判分一套参考解（退出码 0 = 16 项全过；判分约 30–40 秒）
python 04_verifier/verify.py \
  --workspace 03_reference_solution_a \
  --report /tmp/sol_a_report.json \
  --python "$(pwd)/.venv/bin/python"

python 04_verifier/verify.py \
  --workspace 03_reference_solution_b \
  --report /tmp/sol_b_report.json \
  --python "$(pwd)/.venv/bin/python"

# 一键复现全部矩阵（A 过、B 过、初始工程挂、4 变异体全部挂且命中各自目标项；总计约 4 分钟）
python tools/capture_evidence.py

# 生成哈希清单并做防篡改校验
python tools/build_manifest.py
python tools/build_manifest.py --check
```

### 方式二：Docker Compose 启动初始故障工程

```bash
cd 02_initial_workspace
docker compose up --build
# 另开终端验证初始工程已被服务启动且探针暴露故障（容器内映射到本机 8000 与 5432）
curl -s http://127.0.0.1:8000/healthz/live
curl -s "http://127.0.0.1:8000/api/stores/SH01/daily-summary/?date=2026-06-15"
```
（注：`docker compose up` 启动的是 `02_initial_workspace` 初始故障工程本身。若要用 Docker Postgres 跑黑盒判分器，可用 `docker run --name pg15 -e POSTGRES_PASSWORD=devpass -p 5432:5432 postgres:15` 起一个干净 PG，再用方式一在宿主机虚拟环境里运行 `verify.py`。）

## 验证结论摘要

详见 `evidence/summary_matrix.md` 与 `evidence_summary.json`（均由 `tools/capture_evidence.py` 真实运行生成）：
- 参考解 A：16/16 通过，退出码 0；
- 参考解 B：16/16 通过，退出码 0；
- 初始未修复工程：退出码 1，被拦截（命中迁移、探针、时区、脱敏、幂等、超订、慢 webhook、Round 2 等多项失败）；
- 4 个单点变异体 M1–M4：全部被非零退出码拦截，且精确命中 `T03`、`T07`、`T09`、`T11` 对应目标测试项。
