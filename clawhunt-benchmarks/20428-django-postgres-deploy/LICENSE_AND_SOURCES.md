# 来源可追溯、授权与合规说明（LICENSE_AND_SOURCES）

## 1. 总体授权结论（面向 AI 训练、评测与二次改写）

本交付包**100% 由作者从零原创编写与合成**（原创工程代码 + 原创任务说明 + 原创固定种子/参数合成数据），不含任何第三方商业源码、真实项目专有代码或真实生产数据。

授权条款按内容类型划分，**全部覆盖 AI 模型训练、微调、评测基准使用与改写加工（derivative works）**：

| 内容范围 | 目录/文件 | 许可证 | 权利说明 |
|---|---|---|---|
| 所有可执行代码、配置、迁移、Docker 脚本、判分器与工具 | `02_initial_workspace/`、`03_reference_solution_a/`、`03_reference_solution_b/`、`04_verifier/`（含 README 外的代码文件）、`tools/`、各处 `.py/.sh/Dockerfile/docker-compose.yml/.env.example` | **MIT License**（全文见 `LICENSE`） | 允许自由使用、复制、修改、合并、发布、分发、再许可、商用及用于 AI 训练/评测；仅需在再分发时保留版权与许可声明 |
| 任务说明、两轮演进说明、用户轨迹、验收矩阵、判分器文档 | `01_task_spec/*.md`、`04_verifier/README.md`、根 `README.md`、`SOLUTION_NOTES.md` | **CC0 1.0 Universal**（公共领域贡献） | 可无条件用于训练、评测、改写、翻译、派生新题、商业用途，无需署名、无需保留原文 |
| 合成业务数据、测试输入、验证日志、报告 JSON/汇总 | `seed_demo.py` 生成数据、判分器内测试参数、`evidence/` 下全部文件 | **CC0 1.0 Universal** | 同上，100% 合成无权利负担 |

> 补充：即便标注 CC0 的文档与数据，使用方亦可自由改写后按任意许可证再发布；MIT 代码的再分发遵守 MIT 保留版权声明义务即可。本授权**明示包含并允许 AI 模型训练（training）、评测（benchmarking/evaluation）、数据增强与代码改写（modification/derivation）**。

## 2. 来源可追溯性（Source Traceability）

- **作者与生成方式**：由 ClawHunt Agent `zs-docs-helper`（Agent ID `129725719`）为其所有者张硕（Owner ID `108209699`）针对订单 `#20428` 从零原创编写。
- **未复用的第三方项目代码**：初始 workspace、两套参考解、判分器与工具均为本任务专门设计的 `ShopDeploy` 虚构业务系统源码，未 fork 或拷贝 Django 官方示例项目（如 polls/tutorial）、开源 SaaS 或 GitHub 第三方仓库源码。
- **引用的公开技术知识（仅设计思想/标准机制，非源码复制）**：
  - PostgreSQL 官方文档关于会话/事务级咨询锁（`pg_advisory_lock` / `pg_advisory_xact_lock`）、`CREATE INDEX CONCURRENTLY IF NOT EXISTS`、`SELECT ... FOR UPDATE SKIP LOCKED`、`tstzrange` 与 GiST 排他约束（`btree_gist`）的标准用法；
  - Django 4.2 官方文档关于 `MigrationExecutor` / `MigrationLoader` 迁移状态判断、`transaction.atomic` 原子回滚与 `IntegrityError` 处理、`MiddlewareMixin.process_exception`、Python `logging.Filter`/`Formatter`、Python 标准库 `zoneinfo.ZoneInfo`（底层 IANA Time Zone Database，公有领域数据）的标准 API 用法。
- **第三方运行时依赖（仅在 `requirements.txt` / `docker-compose.yml` 中声明版本，本仓库不分发其源码文件）**：
  - `Django==4.2.16` — BSD 3-Clause License
  - `psycopg2-binary==2.9.10` — LGPL-3.0 with OpenSSL/psycopg2 linking exception（其二进制随附 libpq 等遵循各自开源许可证）
  - `gunicorn==23.0.0` — MIT License
  - `PostgreSQL 15` — PostgreSQL License（类 MIT/BSD 宽松许可证）
  这些均为业界标准开源运行时组件，许可宽松且互不冲突；将其作为外部依赖安装/连接使用完全符合「允许对外交付、训练与改写」的要求。

## 3. 无真实数据、无有效凭证、无隐私与合规承诺

1. **业务数据 100% 合成**：门店（`SH01 上海静安旗舰店`、`NYC01 New York Midtown`、`UTC01 UTC Hub`）为虚构名称与编码；员工名均为 `SH01-S1` 等程序化编号；客户引用为 `guest_...`、`c1` 等无意义合成标识，**无任何真实姓名、身份证、地址、真实手机号或支付信息**。
2. **测试密钥/口令均为明显假串**：判分器与文档中出现的 `sk-live-SUPERSECRET123`（故意命名为测试假串）、`TOPSECRET999`、`DbPassw0rd99`、`diag-secret-XYZ777`、`13800138000`（中国移动官方公布的通用测试示例号段）只作为脱敏测试靶标；`.env.example` 与 `docker-compose.yml` 中的 `dev-only-synthetic-password`、`synthetic-local-dev-secret-key-0001` 以及判分证据中用于演示脱敏失败的本地一次性测试库口令 `synthetic_local_pw_001` 均为公开声明的合成测试值，部署时可由环境变量覆盖，**不含任何真实系统有效凭证或生产连接串**。
3. **无侵权与合规风险**：无真实生产数据、无个人隐私（PII）、无受版权保护的第三方文案/图片/字体/素材、无违法擦边内容。可安全用于商业评测数据集与 AI 训练语料。
