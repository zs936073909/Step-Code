# 两轮演进说明（Round 1 基线修复 → Round 2 客户变更反馈）

本题专门考察「多轮反馈下持续修改并保留已有功能」，要求最终交付代码同时满足 Round 1 和 Round 2 的全部契约。判分器对最终工作区一次性运行全部 16 项测试（含 T15 Round 1 回归专测）。

## Round 1：生产上线前部署排障（基线工单）

**触发背景**：ShopDeploy 首次容器化灰度上线失败，运维给出 6 张事故工单（INC-01~06，见 `user_trajectory.md`）。

**要求交付**：
1. 安全迁移入口 `manage.py deploy_migrate`（advisory 锁或等价互斥 + 幂等索引迁移 + 合理的迁移超时）并更新 `scripts/bootstrap.sh` 使用它；标准 `manage.py migrate` 仍可用。
2. 存活/就绪探针解耦与迁移状态实时感知（`/healthz/live`、`/healthz/ready`）。
3. 按门店本地时区（`ZoneInfo`）计算 `daily-summary` 营业日边界，返回字段 `store_code/date/booking_count/gross_revenue_cents/day_start_utc/day_end_utc`。
4. 日志统一选择性脱敏 + 500 异常统一 JSON 封装（`{"error": "internal_error"}`，HTTP 500，无 Traceback/口令），保留 `/api/_diag/error` 用于故障演练。
5. `POST /api/bookings/` 支持 `Idempotency-Key` 幂等、半开区间防重叠（409 冲突不 500）、数据库层并发约束兜底；Outbox 事件同事务落库，不在请求链路同步调 webhook。
6. `dispatch_outbox` 跳过已发布事件、支持多进程并发领取不重复投递、stdout 末行输出 JSON 统计。
7. `seed_demo` 幂等写入 3 店 / 12 员工 / 种子预约。

## Round 2：客户追加变更（在已修复 Round 1 的基础上演进）

**客户反馈原话（模拟脱敏）**：
> 「日结报表上线后，门店反馈客户退款没法体现：我们要能看到当天退款了多少、净收入是多少。另外客服需要在后台取消预约并登记退款金额；还有一批历史老预约是在 Outbox 功能上线前建的，缺通知事件，你们给个能对账补齐的工具，但千万别碰已经发过的事件，也别破坏你们上次刚修好的探针和防超订！」

**追加变更要求**：
1. **模型与迁移**：为 `Booking` 增加 `refund_cents`（非负整数，默认 0），提供可通过 `manage.py migrate` 应用的迁移文件（Django 自动迁移或 `SeparateDatabaseAndState` SQL 迁移均可）。新增迁移后 `/healthz/ready` 的迁移一致性检查必须自动覆盖它（迁移未执行时应 503）。
2. **取消接口**：新增 `POST /api/bookings/<int:pk>/cancel`（规则见 `TASK_SPEC_zh-CN.md` 3.3），注意并发取消用行锁防重入、退款上限校验、重复取消幂等。
3. **日结净额扩展**：`daily-summary` 保留原有 `booking_count`、`gross_revenue_cents`、`day_start_utc`、`day_end_utc` 字段及语义**完全不变**（Round 1 回归），新增 `refund_cents` 与 `net_revenue_cents` 字段。取消单不计入 `booking_count`/`gross_revenue_cents`，但计入 `refund_cents`。
4. **档期释放一致性**：预约被取消后，其原时段必须释放，可被新幂等键预约成功（验证排他约束/触发器只作用于 `confirmed`/`completed` 活跃状态）。
5. **历史 Outbox 对账**：新增 `manage.py reconcile_outbox` 与 `--dry-run`（规则见 `TASK_SPEC_zh-CN.md` 3.4）。

**判分方式**：最终候选工作区必须同时通过全部 16 项测试（T01–T12 覆盖 Round 1 排障与回归，T13–T14 专测 Round 2 新特性，T15 专测 Round 1 在 Round 2 改动后是否被保留，T16 验证性能不退化）。
