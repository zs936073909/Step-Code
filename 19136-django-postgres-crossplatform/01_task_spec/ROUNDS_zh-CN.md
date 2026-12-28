# 两轮演进（ROUNDS）· 客户反馈如何把题面推到最终形态

> 形式：甲方（自习室运营负责人 + 小程序外包同学）在三轮对话里逐步提要求；每一轮都要求 **保留上一轮已经做对的东西**（回归）。
> 对应轨迹见 `user_trajectory.md`，逐条验收见 `acceptance_criteria.md`。

## Round 0 · 初始状态（`02_initial_workspace/`）

只有 PC 桌面版：Django 4.2 + PostgreSQL 15，三个模型（Site / Seat / Reservation）与固定种子 3 店 36 座 8 预约；接口只有 PC 一套字段、数字分页、先查后插的创建逻辑、`{"detail"}` 错误、UTC 切天的 date 过滤；无 `/m/` 页面。

初始基线：verifier **7 / 32 通过**（仅 C05 种子幂等 + A01 PC 默认信封 + B04 取消释放 + C01–C04 PC 回归；C06/D01–D04、A02–A18、B01–B03 全红）。

## Round 1（evo1）·「先把手机 H5 放出去」

**客户原话（节选）**：「学生到店都是扫桌子上码用手机订，PC 那套字段手机端太丑也太浪费流量。请让同一个座位接口能认出手机来的请求：H5 只给手机要的字段，价格显示成 ¥xx.xx 的元，分区显示中文名，再告诉前端这个座位‘现在能不能订’；手机首屏默认给 10 条，最多 50 条。手机第一次打开不许横向拖动，按钮要 44px 以上方便点。另外，以后不管什么端、什么错，错误都按 `{"error":{"code","message"}}` 返回，我们要按 code 弹提示。PC 端现在的东西一个字段都不能变。」

**本轮交付要求**
1. `X-Client-Platform` 协商：头优先（trim + 小写），非空且非三端取值 → 400 `unsupported_platform`；头缺失/空白 → UA 含 `Mobile` 判 `h5`，否则 `pc`。
2. H5 座位投影：`{items, page:{number,size,total,has_next}}`，默认 `page_size=10`、上限 50，字段仅 `id, code, site_name, zone_label, price_yuan, available_now`；`zone_label` 中文映射；`available_now` = 营业时段内 且 此刻无 booked 预约覆盖。
3. H5 分页错误码 `invalid_page` / `invalid_page_size`；越界页 200 + 空列表。
4. 所有端（含 pc）错误统一为 `{"error":{"code","message"}}`；pc 成功响应字段与格式**零改动**。
5. 新增 `GET /m/` 移动页面：viewport、`data-role="seat-list"`、脚本带 `X-Client-Platform: h5` 取数；CSS 三档断点（≤767 / 768–1023 / ≥1024）、无横向溢出、控件 ≥44px。

**本轮故意不做的**：小程序契约、写入链路、并发与游标分页（留给 Round 2）。

## Round 2（evo2）·「小程序要上，写入要接得住并发」

**客户原话（节选）**：「小程序外包已经按自己的规范写死请求了：字段全是小驼峰，金额用分，时间要带 +08:00，外面包一层 `{code:0,data:{...}}`；翻页不要页码，要游标，游标翻到一半有人新订了座也不能重复或漏掉，乱填游标要报 `invalid_cursor`。另外上次开放预约，同一个座 10 分钟里被 20 多个人同时订上，现场吵架——这次必须让数据库只认一个人成功，其余返回 409 `seat_conflict`；相邻时段（10–11 和 11–12）是两个人，不许误杀；取消掉的时间要能重新订。H5 创建和列表也一起按 H5 口径出，H5 列表别把顾客手机号发出去。还有 `date=2026-12-31` 过滤请按北京时间的自然日来，别再用 UTC 切了。」

**本轮交付要求**
1. miniapp 读契约：`{code:0,data:{list,nextCursor,total}}`，camelCase、`priceCents` 整数分、`+08:00` ISO 时间、`zoneLabel`；`/api/v1/reservations/` 单条附 `reference`。
2. keyset 游标分页：默认 `limit=20`、上限 50；`nextCursor` 可无状态恢复；恶意/畸形游标 → 400 `invalid_cursor`（不是首页）。
3. 三端创建：pc/h5 snake_case、miniapp camelCase；miniapp 无偏移时间 → 400 `invalid_datetime`；成功 201 按端出信封，`source` 记实际平台。
4. 业务规则与错误码优先级：`invalid_json → invalid_datetime → invalid_range → invalid_slot → invalid_phone → invalid_customer_name → seat_not_found(404) → outside_opening_hours → seat_conflict(409)`；失败不落库。
5. 并发一致性：20 并发同单 / 12 并发交叠区间只成功 1 个；相邻时段并发双双 201；`cancelled` 释放时段；真实 gunicorn 4×4 下成立。
6. `date` 过滤按 Asia/Shanghai 自然日切分（`+08:00`）。
7. H5 列表投影去掉 `phone`；H5 创建响应为 `{id, reference, seat_id, start_at, end_at, status}`。
8. 回归：PC 列表/创建/取消、`/healthz`、`/dashboard/` 全部保持。

## 演进总览

| 维度 | Round 0 | Round 1（evo1） | Round 2（evo2） |
|---|---|---|---|
| 平台识别 | 无 | 头协商 + UA 回退 + `unsupported_platform` | 沿用；创建/列表全链路生效 |
| 座位读 | pc 一套 | + h5 精简投影、`available_now`、默认 10/上限 50 | + miniapp camelCase/分/游标 |
| 预约读 | pc 一套 | pc 不变 | + h5（无 phone）、miniapp（camelCase + reference）、+08:00 自然日 date |
| 预约写 | 仅 pc，无并发保护 | pc 不变 | 三端入参/校验/错误码；并发 409；`source` 记录 |
| 错误信封 | `{"detail"}`/500 | 全端统一 `{"error":{"code","message"}}` | 补齐 9 类业务错误码与优先级 |
| 页面 | 仅 `/dashboard/` | + `/m/` 三档响应式 | 页面脚本接 h5 契约 |
| 回归风险 | — | pc 字段/时间格式/信封 | pc 创建 8 键、不含 `reference`；PC 看板仍三栏 |

## 为什么“不同正确实现均能通过”

- verifier 只走 HTTP + `manage.py` 子进程 + 数据库只读对账，不 import 被测源码、不检查函数名/文件名/是否用了某个 Django 特性。
- 参考解 A 用 **数据库排他约束**（`ExclusionConstraint` + `tstzrange` + `btree_gist`）挡并发；参考解 B 用 **`select_for_update()` 行锁 + 锁内冲突查询**，不建约束。两者游标编码也不同（base64 JSON vs HMAC 签名 opaque token），均 **32/32**。
- 反面：去掉并发防线（M1）、H5 契约漂移（M2）、小程序时间/游标退化（M3）三组变异体全部被对应用例判 FAIL（详见 `evidence/mutation_results.json`）。
