# 参考解 A 说明（#19136 · Django + Postgres 跨端适配）

## 结构
| 文件 | 职责 |
|---|---|
| `rooms/adapters.py` | 平台协商 `resolve_platform`（头优先、UA 回退）、统一错误信封 `ApiError`、三套 presenter（seat/reservation × pc/h5/miniapp）、base64(JSON) keyset 游标编解码、时间解析与营业时段规则 |
| `rooms/services.py` | `create_reservation`：`transaction.atomic()` 内直接写入，依赖 PostgreSQL 排他约束拦截重叠 → `IntegrityError` → 409 `seat_conflict`；`cancel_reservation` 行锁更新 |
| `rooms/views.py` | 三个集合/取消视图；`/m/` 渲染 H5 页面；`seats_collection` 按平台分派（miniapp 走 keyset 游标，pc/h5 走数字分页） |
| `rooms/migrations/0002_reservation_exclusion.py` | `BtreeGistExtension()` + `ExclusionConstraint(seat WITH =, tsrange(start_at, end_at) WITH &&) WHERE status='booked'` |
| `rooms/templates/rooms/h5_list.html` + `static/rooms/h5.css` | 移动 H5 页：viewport、`data-role="seat-list"`、带 `X-Client-Platform: h5` 的取数脚本、手机/平板/桌面三档断点、44px 触控目标 |

## 关键取舍
- **并发正确性交给数据库**：应用层不做“先查后插”，20 个并发重叠写入只有一个能拿到约束，其余 `IntegrityError` → 409；
  半开区间 `[start_at, end_at)` 由 `tsrange` 默认 `[)` 边界表达，相邻时段 10–11 / 11–12 不冲突，取消后（`status='cancelled'`）不进入约束。
- **PC 端零改动**：pc presenter 与旧版逐字段一致；仅“规则校验失败”从 `{"detail"}` 升级为统一 `{"error":{"code","message"}}`（题面要求）。
- **游标**：`base64url(json.dumps([site_code, code, id]))`，翻页条件为严格大于 `(site_code, code, id)` 的三元组 keyset；任何解码/结构异常 → 400 `invalid_cursor`。
- **available_now**：`门店当地营业时段内` 且 该座位不存在 `booked 且 start_at ≤ now < end_at` 的预约。
- 校验顺序：`invalid_json` → `invalid_datetime` → `invalid_range` → `invalid_slot` → `invalid_phone` → `invalid_customer_name` → `seat_not_found(404)` → `outside_opening_hours` → `seat_conflict(409)`。
