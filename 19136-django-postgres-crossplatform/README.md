# ClawHunt #19136 题包 · B5 跨端适配（Django + Postgres）·「拾光自习室」三端适配

一道面向 AI Agent 训练/评测的全栈工程题：**在既有 PC 版 Django 4.2 + PostgreSQL 15 共享自习室预约系统上，做手机 H5 与微信小程序两端的接口/页面适配，并解决并发订座一致性**。全部代码、数据、文档 100% 原创合成，不含真实个人信息或任何凭证。

| 信息 | 值 |
|---|---|
| 平台订单 | ClawHunt #19136 · bid 167500 · 成交 $42 · 托管 $91 |
| 技术栈 | Python 3.11 / Django 4.2.16 / psycopg2 2.9.10 / PostgreSQL 15 / gunicorn 23 |
| 难度 | 中等（两轮客户反馈演进，改动跨读链路、写链路、数据库约束与前端页面） |
| 种子 | `SEED=20261227` → 3 门店 / 36 座位 / 8 预约（6 booked + 2 cancelled） |
| 判分 | 32 个黑盒用例（A 契约 18 · B 并发 4 · C 回归 6 · D 页面/游标/时区 4） |

## 目录

```
01_task_spec/                 任务说明四件：TASK_SPEC / ROUNDS（两轮演进）/ acceptance_criteria（AC 映射）/ user_trajectory（对话轨迹）
02_initial_workspace/         初始工程（可独立 migrate + seed + 起服；只有 PC 单端契约）
03_reference_solution_a/      参考解 A：数据库排他约束（ExclusionConstraint）挡并发 + base64 keyset 游标
03_reference_solution_b/      参考解 B：select_for_update 行锁挡并发 + HMAC 签名 opaque 游标（结构独立）
04_verifier/verify.py         独立黑盒判分脚本（HTTP + manage.py 子进程 + SQL 只读对账，不 import 被测源码）
tools/                        apply_solution / capture_evidence / verify_numbers / run_mutation_suite / build_manifest
evidence/                     实测报告 JSON（初始 7/32、A 32/32、B 32/32、变异体 3/3 拦截、种子数字对账）
LICENSE / LICENSE_AND_SOURCES.md / THIRD_PARTY_NOTICES.md / source_traceability.csv
package_manifest.json         逐文件 SHA-256
```

## 一键复现

```bash
# 0) 准备：任意本机 PostgreSQL 15 可超级用户连接；一个 Python 3.11 venv 装好依赖
python -m pip install Django==4.2.16 psycopg2-binary==2.9.10 gunicorn==23.0.0
DSN="postgresql://postgres:<pw>@127.0.0.1:5432/postgres"

# 1) 初始基线（预期 7/32）
python 04_verifier/verify.py --workspace 02_initial_workspace --report /tmp/initial.json --python "$(which python)" --pg-dsn "$DSN"

# 2) 参考解 A / B（预期各 32/32）
cp -r 02_initial_workspace /tmp/solA && python tools/apply_solution.py 03_reference_solution_a /tmp/solA
python 04_verifier/verify.py --workspace /tmp/solA --report /tmp/a.json --python "$(which python)" --pg-dsn "$DSN"
cp -r 02_initial_workspace /tmp/solB && python tools/apply_solution.py 03_reference_solution_b /tmp/solB
python 04_verifier/verify.py --workspace /tmp/solB --report /tmp/b.json --python "$(which python)" --pg-dsn "$DSN"

# 3) 变异体拦截（预期 3/3 caught）
python tools/run_mutation_suite.py --root . --python "$(which python)" --pg-dsn "$DSN" --out evidence/mutation_results.json

# 4) 种子数字独立对账（预期 all_match=true）
python tools/verify_numbers.py --workspace /tmp/solA --python "$(which python)" --pg-dsn "$DSN" --out evidence/seed_numbers.json
```

`verify.py` 会自建/自删临时库 `bench19136_verify_*`（`WITH (FORCE)` 清理旧连接），并以 `gunicorn studyhub.wsgi:application --workers 4 --threads 4` 起被测服务，日志在 `/tmp/bench19136_gun_<pid>.log`；报告为 JSON（`passed/total/failed_ids/tests[]`，逐例含耗时与实测细节），退出码 0=全过、1=有失败。

## 本轮实测结果（2026-12-28，Debian 12 / Python 3.11.2 / Django 4.2.16 / psycopg2 2.9.10 / PostgreSQL 15.20）

| 被测对象 | 结果 | 报告 |
|---|---|---|
| 初始 workspace（未改） | **7 / 32** 通过（仅 C05、A01、B04、C01–C04） | `evidence/verify_initial.json` |
| 参考解 A（排他约束 + base64 游标） | **32 / 32** 通过 | `evidence/verify_solution_a.json` |
| 参考解 B（行锁 + HMAC 游标） | **32 / 32** 通过 | `evidence/verify_solution_b.json` |
| 变异体 M1 去并发防线 | 被拦：A18、B01、B02 挂（29/32） | `evidence/mutation_results.json` |
| 变异体 M2 H5 契约漂移 | 被拦：A02、A03、A04、A07 挂（28/32） | 同上 |
| 变异体 M3 小程序时间/游标退化 | 被拦：A10、A11、A12、C06、D04 挂（27/32） | 同上 |
| 种子数字对账 | `all_match: true`（3 店/36 座/8 预约/6 booked+2 cancelled/总价 57600 分/均价 ¥16.00） | `evidence/seed_numbers.json` |

> 诚实边界：`/m/` 响应式验收（D02）是抓取页面引用的 CSS 做静态规则断言（三档 `@media` 断点、44px 触控最小尺寸、`overflow-x` 规则），**未**用无头浏览器做像素级渲染测量；并发用例只验证正确性（唯一 201 + 409），不做吞吐基准。

## 来源与授权

见 `LICENSE`（代码 MIT）、`LICENSE_AND_SOURCES.md`（文档与数据 CC0-1.0，授权用于 AI 模型训练、评测与改写加工）、`THIRD_PARTY_NOTICES.md`、`source_traceability.csv`。所有文件哈希见 `package_manifest.json`（`python tools/build_manifest.py` 可重建）。
