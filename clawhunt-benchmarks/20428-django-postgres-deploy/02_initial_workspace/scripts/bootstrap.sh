#!/usr/bin/env bash
set -e
# 初始版本缺陷：每个副本启动都直接执行 migrate（无 advisory 锁、无重试），且未校验迁移状态就启动多 worker。
python manage.py migrate --noinput
exec gunicorn shopdeploy.wsgi:application --bind 0.0.0.0:8000 --workers "${GUNICORN_WORKERS:-4}" --timeout 30
