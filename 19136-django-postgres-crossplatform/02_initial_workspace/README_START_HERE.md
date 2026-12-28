# 拾光自习室 · 预约平台（初始 workspace）

这是线上正在运行的 PC Web 版：Django 4.2 + PostgreSQL 15，单端（桌面浏览器）契约。
本目录就是你要在其上继续开发的起点，请勿破坏现有 PC 端行为（见 `01_task_spec/`）。

## 环境变量（全部为本地合成测试值，非真实凭证）
| 变量 | 默认值 | 说明 |
|---|---|---|
| `PGHOST` / `PGPORT` | `127.0.0.1` / `5432` | PostgreSQL 地址 |
| `PGUSER` / `PGPASSWORD` / `PGDATABASE` | `studyhub` / `studyhub_local_dev` / `studyhub` | 数据库账号与库名（判分时会用环境变量覆盖为隔离测试库） |
| `DJANGO_DEBUG` | `0` | 调试开关 |

## 启动步骤
```bash
python3 -m pip install -r requirements.txt      # Django 4.2.16 / psycopg2-binary 2.9.10 / gunicorn 23.0.0
python3 manage.py migrate --noinput
python3 manage.py seed_demo --seed 20261227      # 末行输出 SEED OK: 20261227 sites=3 seats=36 reservations=8
python3 manage.py runserver 0.0.0.0:8000         # 或 gunicorn studyhub.wsgi:application --workers 4 --threads 4
```
也可直接运行 `scripts/bootstrap.sh`。

## 现有路由
| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/healthz` | 存活检查（含 DB `SELECT 1`） |
| GET | `/dashboard/` | PC 端门店座位看板（固定 1200px 三栏表格） |
| GET | `/api/v1/seats/` | 座位列表，数字分页 `page` / `page_size`（默认 20，最大 100） |
| GET | `/api/v1/reservations/?seat_id=&date=YYYY-MM-DD` | 预约列表（本地时间 `YYYY-MM-DD HH:MM`） |
| POST | `/api/v1/reservations/` | 新建预约（snake_case JSON，成功 201） |
| POST | `/api/v1/reservations/<id>/cancel/` | 取消预约（状态改 `cancelled`） |
