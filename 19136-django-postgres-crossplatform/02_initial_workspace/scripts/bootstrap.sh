#!/usr/bin/env bash
# 本地启动（合成测试用）：创建数据库 -> migrate -> seed -> runserver
set -euo pipefail
cd "$(dirname "$0")/.."
export PGHOST="${PGHOST:-127.0.0.1}" PGPORT="${PGPORT:-5432}"
export PGUSER="${PGUSER:-studyhub}" PGPASSWORD="${PGPASSWORD:-studyhub_local_dev}" PGDATABASE="${PGDATABASE:-studyhub}"
python3 -m pip install -r requirements.txt
createdb -h "$PGHOST" -p "$PGPORT" -U "$PGUSER" "$PGDATABASE" 2>/dev/null || true
python3 manage.py migrate --noinput
python3 manage.py seed_demo --seed 20261227
exec python3 manage.py runserver 0.0.0.0:8000
