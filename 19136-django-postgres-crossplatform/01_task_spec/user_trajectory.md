# 用户轨迹（user_trajectory）· 三轮对话与期望改动

> 角色：**运营负责人（林店主）**、**小程序外包 小周**、**工程 Agent（做题方）**。
> 场景为原创合成的真实工单口吻；三轮 = Round 0 交代现状 → Round 1（evo1）→ Round 2（evo2）。每轮末尾标注“期望落点”与“常见坑”。

---

## Turn 1 · 交底（Round 0 → 准备）

**林店主**：我们「拾光自习室」现在这套预约系统是外包两年前写的 Django + PostgreSQL，代码我放你 workspace 里了。三家店：上海人民广场店 8–22 点、杭州西湖文化广场店 9–23 点、深圳科技园店 0–24 小时营业，每家 12 个座位（静音区/讨论区/窗边区三种，有的带插座），价格按分区 12–20 元/小时不等。你先把环境跑起来看看：`python manage.py migrate`，再 `python manage.py seed_demo --seed 20261227`，能出 3 家店 36 个座 8 条历史预约就对了。PC 看板 `/dashboard/` 和 `/healthz` 现在都在用，别弄坏。

**工程 Agent（期望动作）**：读 `README_START_HERE.md` → 建库 → `migrate` → `seed_demo` 两次确认幂等 → `runserver`/`gunicorn` 冒烟 `/healthz`、`/dashboard/`、`/api/v1/seats/`。不改任何代码。

**常见坑**：把 `hourly_price_cents` 当元直接输出；误改 `TIME_ZONE`；跳过 seed 幂等验证。

---

## Turn 2 · Round 1（evo1）「手机 H5 先放出去」

**林店主**：学生到店都是扫桌上二维码用手机订，PC 那套字段手机端太丑也太浪费流量。请让同一个 `/api/v1/seats/` 认出手机来的请求——
① 加一个请求头 `X-Client-Platform`，取 `pc`、`h5`、`miniapp` 三种；头带大写或前后空格也算同一个端；要是有人传了别的值（比如 `tv`、`wechat`），别猜，直接 400，错误码叫 `unsupported_platform`。要是这个头压根没带，就按浏览器 UA 兜底：UA 里带 `Mobile` 就当 h5，不然当 pc；空白的头也算没带。
② H5 拿到的座位只要这几样：`id、code、site_name、zone_label、price_yuan、available_now`。分区别给英文了，`quiet→静音区、discussion→讨论区、window→窗边区`；价格给 `"18.00"` 这种两位小数的元；`available_now` 要的是**此刻**能不能订——门店现在得在营业时间里，而且这个座位眼下没有被一个 book 着的预约占住（取消的不算）。外层 `{items, page:{number,size,total,has_next}}`，手机首屏默认 10 条、最多 50 条，超了或者乱填就 400 `invalid_page_size`，页码乱填 400 `invalid_page`；页码翻过头了就给我空列表别报错。
③ **所有端**的错误都统一成 `{"error":{"code":"…","message":"…"}}`，PC 也一样——但 PC 成功时返回的东西一个字段、一个格式都不许动，老前端还在用。
④ 再给个手机页面 `GET /m/`：要能在手机、平板（横屏 768 以上）、桌面（1024 以上）三档宽度下分别是 1 列、2 列、3 列，不许出现左右拖动；按钮这些能点的地方最小 44 像素见方，学生手小。页面自己去调 `/api/v1/seats/` 拿 H5 的数据，记得带上 `X-Client-Platform: h5`。

**小程序外包 小周**：顺便说一句，我这边小程序还没上线，你别急着给我加东西，我下周再提。

**工程 Agent（期望动作）**：`adapters.resolve_platform` 头归一 + UA 回退；H5 presenter；默认 10/上限 50；统一错误信封（pc 成功响应零改动）；`/m/` 页面 + 三档 `@media` + 44px。**不要**顺手改 pc 字段，**不要**提前加 miniapp 分支。

**期望落点（verifier）**：A01/A02/A03/A05/A06/A07/A08/A18、C01–C04、D01、D02 转绿；A04/A09–A12/D03/D04 等仍红（等 Round 2）。

**常见坑**：把 pc 的 `{"detail"}` 留着；`has_next` 写成 `page*size <= total`；`available_now` 用 UTC 时间判营业时段；`available_now` 把 cancelled 单也算占用；给 H5 多塞 `has_power` 或把 `price_yuan` 写成数字；只写内联 style，没有 `@media` 断点。

---

## Turn 3 · Round 2（evo2）「小程序要上，写入要接住并发」

**小周（小程序外包）**：我这边请求层写死了，麻烦后端按我的规范来：
① 座位列表外面包 `{code:0, data:{list, nextCursor, total}}`，字段小驼峰：`id, code, siteName, siteCode, zone, zoneLabel, hasPower, priceCents, active`，价格用**整数分**；`nextCursor` 没下一页就给 `null`。翻页不要页码，要游标，每页 `limit` 默认 20 最多 50。我这边做不到“游标翻到一半，有新座位插进来不重复不漏”，你后端得保证——我们店新店开业一天能加几百个座位，我测过 400 多个座位翻 9 页必须不重不漏。还有，我线上遇到过一次游标被截断，你后端居然把第一页当结果返给我，我也不知道；这次乱填、伪造、被改过的游标一律 400 `invalid_cursor`。
② 预约列表我也要小驼峰：`id, seatId, seatCode, customerName, status, startAt, endAt, reference`，时间必须 `"2026-12-28T09:00:00+08:00"` 这种带偏移的。创建预约我传 `seatId、customerName、phone、startAt、endAt`——**我的时间是带偏移的，谁要是不带偏移我这边是 bug，请直接 400 `invalid_datetime`**。成功了给我 `{code:0,data:{reservation:{…}}}`，201。

**林店主**：那 H5 这边也别落队：H5 也能下单，入参跟 PC 一样 snake_case，成功回 `{id, reference, seat_id, start_at, end_at, status}`；H5 的预约列表精简成 `{items, total}`，**顾客手机号千万别发给 H5 列表**。PC 创建返回还是原来那 8 个字段，别加 `reference`，老前端认死了。

**林店主（续）**：还有件大事。上次开放预约，同一个座位 10 分钟里被二十多个人同时点中，都显示成功，到店吵架。这次必须保证**同一座位同一时段同时来 20 个请求，只有 1 个成功，其余全 409 `seat_conflict`**；时间段互相叠着的（比如 8–12 里各订一段）也只能中 1 个。但**相邻时段不算冲突**：10–11 和 11–12 是两个学生，得都能订上。取消掉（cancelled）的时间要能重新订。我们线上是 gunicorn 多进程多线程跑的，你单进程里加个内存锁没用。

**林店主（续）**：规则也给我把关，按这个顺序报错，前面的先判：
- 请求体不是个 JSON 对象 → `invalid_json`
- 时间缺了、读不懂，或者小程序端没带时区 → `invalid_datetime`
- 结束不晚于开始 → `invalid_range`
- 不是整点起止，或者一次不是 1–4 个整小时 → `invalid_slot`
- 手机号不像 `1[3-9]` 开头的 11 位 → `invalid_phone`
- 姓名空的或超过 40 字 → `invalid_customer_name`
- 座位找不到/下架了 → 404 `seat_not_found`
- 不在营业时间里 → `outside_opening_hours`。注意：按**开始那一刻所在的自然日**算当天的营业时间，深圳那家是 0–24 小时，23:00–24:00 这种订到半夜 12 点的得算合法；但 21:00 订到第二天凌晨 1 点就不行，上海店 21–23 点也不行。
- 撞了已订时段 → 409 `seat_conflict`
规则没过，一条都不能写进数据库。成功的话数据库里 `source` 要记清楚是从哪个端下的单。另外 PC 端的校验失败也用新的 `{"error":{"code","message"}}`。
最后，`date=2026-12-31` 这种过滤按北京时间自然日切——之前凌晨 0 点的单被算到前一天去了。

**工程 Agent（期望动作）**：miniapp 读/写契约 + keyset 游标（不透明、非法 400）+ 三端创建与规则优先级 + 数据库层并发保护（排他约束或行锁）+ 半开区间 + cancelled 释放 + 冲突再订 + `date` 改 `Asia/Shanghai` 自然日 + h5 列表去 phone + pc 8 键不变。

**期望落点（verifier）**：全部 32 例转绿；A/B 两参考解均 32/32。

**常见坑**：用 `OFFSET` 假装游标（D03 中途插入即重复）；非法游标 `except: pass` 回首页（M3）；时间 `.strftime("%Y-%m-%dT%H:%M:%SZ")` 丢 +08:00（M3）；只给“完全相同的 start/end”做唯一约束（B02 交叠区间仍双写）；闭区间判重叠（B03 相邻被误杀）；约束没写 `WHERE status='booked'`（B04 取消后不能再订）；把 `date` 用 `start_at__date=` 在 UTC 下取日期（D04）；给 pc 创建响应多加 `reference`（C03）；把 `zone_label` 写错别字（M2）。

---

## 轨迹对照表（轮次 → 文件改动 → 用例）

| 轮次 | 主要改动文件 | 新增/转绿用例 |
|---|---|---|
| Round 0 | 无（仅跑通） | C05（先行）、A01、B04、C01–C04 = 7/32 |
| Round 1 evo1 | `rooms/adapters.py`（协商/呈现/错误）、`rooms/views.py`（h5 读 + 统一错误）、`/m/` 模板与 `h5.css` | A02 A03 A05 A06 A07 A08 A18 D01 D02 |
| Round 2 evo2 | `rooms/adapters.py`（游标/时间解析/校验）、`rooms/services.py`（原子写入）、`rooms/views.py`（miniapp 读/写、三端创建、date 过滤）、`rooms/models.py`+迁移 `0002`（排他约束）或 `rooms/gateway.py`（B 解行锁） | A04 A09 A10 A11 A12 A13 A14 A15 A16 A17 B01 B02 B03 C06 D03 D04 = 32/32 |

（表中“改动文件”为参考解 A 的落点；参考解 B 以 `rooms/gateway.py` + 类视图实现同一契约，无 0002 迁移。）
