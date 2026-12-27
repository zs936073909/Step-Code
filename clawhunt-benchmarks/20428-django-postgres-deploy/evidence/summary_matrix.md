# ClawHunt #20428 真实验证矩阵汇总

环境（摘自 environment.txt）：
```
OS: Linux-5.10.134-013.10.1.kangaroo.al8.x86_64-x86_64-with-glibc2.36
Machine: x86_64
Python (harness): 3.11.2 (/tmp/benchvenv/bin/python)
PostgreSQL: PostgreSQL 15.20 (Debian 15.20-0+deb12u1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 12.2.0-14+deb12u1) 12.2.0, 64-bit
Verifier PG DSN (without credentials): 127.0.0.1:5432/postgres
Note: local disposable synthetic test password is 'synthetic_local_pw_001' (non-secret, intentionally leaked by unfixed initial app in T09 evidence).
```

| 被测对象 | 预期 | 通过/总数 | 全部通过 | 失败测试项 |
|---|---|---|---|---|
| 参考解 A（ORM + ExclusionConstraint） | PASS | 16/16 | True | [] |
| 参考解 B（原生 SQL + PL/pgSQL 触发器） | PASS | 16/16 | True | [] |
| 初始未修复工程（6 类故障未修） | FAIL（拦截） | 4/16 | False | ['T02', 'T03', 'T05', 'T07', 'T08', 'T09', 'T10', 'T11', 'T12', 'T13', 'T14', 'T15'] |
| 变异体 `M1_cached_readiness`（就绪探针引入 60s 模块级缓存且只查 SELECT 1（不核对迁移状态）） | FAIL 且命中 ['T03'] | 见各 JSON（exit=1） | False | ['T03'] |
| 变异体 `M2_utc_day_bounds`（日结报表用 UTC 零点替代门店本地时区零点（跨时区与 DST 全错）） | FAIL 且命中 ['T07'] | 见各 JSON（exit=1） | False | ['T07', 'T08'] |
| 变异体 `M3_partial_redaction`（日志只脱敏 Bearer Token，遗漏 URL 密码、password/token 键值与手机号） | FAIL 且命中 ['T09'] | 见各 JSON（exit=1） | False | ['T09'] |
| 变异体 `M4_no_overlap_constraint`（迁移中去掉员工档期排他约束（仅靠非原子应用层检查防超订）） | FAIL 且命中 ['T11'] | 见各 JSON（exit=1） | False | ['T11'] |

- **A 16/16 通过、B 16/16 通过、初始工程非零拦截（失败 12 项）、变异体负向拦截且精确命中目标测试 `4/4`**。
- A 性能实测（T16）：p50=85.3ms、p95=153.07ms、200 请求非 200 数=0；B：p50=68.08ms、p95=127.01ms。
- 所有原始控制台输出见同名 `.log`，结构化逐项明细见同名 `.json`，全部真实运行得出，非预期值占位。
