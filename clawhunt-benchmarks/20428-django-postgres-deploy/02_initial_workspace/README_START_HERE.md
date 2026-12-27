# ShopDeploy 多门店预约 SaaS — 初始工程（含线上部署故障）

本工程是某多门店预约 SaaS 上线前的当前代码基线（Django 4.2 + PostgreSQL 15）。
当前已知生产告警（详见 `../01_task_spec/TASK_SPEC_zh-CN.md` 与 `ROUNDS_zh-CN.md`）：

- 多副本同时启动时迁移偶发报错（`DuplicateTable` / 索引重复 / 建索引锁表）；
- 数据库抖动导致存活探针误杀重启；未应用迁移时就绪探针依然返回 200；
- 跨时区门店（上海 / 纽约）的日结报表把北京时间 0 点后的预约算到了前一天；
- 请求日志与 500 响应泄露 `Authorization`、URL 密码、手机号与数据库口令；
- 重试与并发下单产生重复预约、超订；外部 webhook 慢导致下单接口超时 500；
- Outbox 补偿任务重复推送已发布事件。

请先阅读任务说明再修改代码。快速本地运行：

```bash
python -m pip install -r requirements.txt
export PGHOST=127.0.0.1 PGPORT=5432 PGUSER=... PGPASSWORD=... PGDATABASE=...
python manage.py migrate --noinput
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```
