# 参考解 B 说明（#19136 · Django + Postgres 跨端适配）

与参考解 A **同题不同实现**，用于验证判分器不绑定某一种写法：

| 维度 | 参考解 A | 参考解 B（本目录） |
|---|---|---|
| 代码组织 | 函数视图 + `adapters.py` 模块函数 + `services.py` | 类视图 `GatewayView` 子类 + `gateway.py` 面向对象网关（协商器/呈现器/校验器/订座器） |
| 平台协商 | `resolve_platform()` 过程式函数 + 装饰器 `api_view` | `PlatformNegotiator.negotiate()` + 基类 `dispatch` 捕获 `ClientError` |
| 序列化 | 单函数 `seat_view(s, platform)` 分支 | `PcPresenter / H5Presenter / MiniPresenter` 三个类多态 |
| 游标 | base64(JSON `[site, code, id]`)，无签名 | `base64url("site|code|id") + "." + HMAC-SHA256` 签名 opaque token |
| 并发防线 | **数据库排他约束** `EXCLUDE USING gist (seat WITH =, tstzrange(start_at,end_at) WITH &&) WHERE status='booked'` + `IntegrityError → 409` | **不建约束**：`Seat.objects.select_for_update()` 锁座位行 + 锁内冲突查询 → 409 |
| 校验 | `adapters.parse_client_dt / validate_slot` 函数 | `ReservationValidator` 类，`check()` 一次返回规范值 |
| 迁移 | 新增 `0002_…excl_resv_seat_booked_overlap`（含 `BtreeGistExtension`） | 不新增迁移（复用初始 `0001_initial`） |

两解在 32 个黑盒用例上均 32/32 通过；对同一组变异体（M1 去并发保护 / M2 H5 分页与 zone_label 漂移 / M3 小程序时间与游标校验退化）也都能被拦截。
