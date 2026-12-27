#!/usr/bin/env bash
set -e
# 使用带 PostgreSQL advisory lock 与重试的安全迁移入口，避免多副本并发建表/建索引冲突。
python manage.py deploy_migrate
exec gunicorn shopdeploy.wsgi:application --bind 0.0.0.0:8000 --workers "${GUNICORN_WORKERS:-4}" --timeout 30 --graceful-timeout 20
