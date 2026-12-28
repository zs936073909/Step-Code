# 第三方依赖声明（THIRD_PARTY_NOTICES）

本包**不分发**下列软件的源码或二进制，仅在 `02_initial_workspace/requirements.txt` 中声明运行所需版本，由使用者自行从其官方发行渠道安装。

| 依赖 | 版本 | 许可 | 用途 |
|---|---|---|---|
| Django | 4.2.16 | BSD-3-Clause | Web 框架（ORM、迁移、模板、视图） |
| psycopg2-binary | 2.9.10 | LGPL-3.0（psycopg2） | PostgreSQL 驱动 |
| gunicorn | 23.0.0 | MIT | WSGI 服务器（判分时 4 workers × 4 threads 起服） |
| PostgreSQL | 15.x（系统软件） | PostgreSQL License | 数据库；判分用到内置 `btree_gist` 扩展（参考解 A 的排他约束需要，属 PostgreSQL contrib） |

`tools/*.py` 仅用 Python 标准库；`tools/verify_numbers.py` 额外 `import psycopg2`（同上述许可）。

无前端 CDN、无 Web 字体、无付费 SDK、无追踪脚本；`/m/` 页面为纯手写 HTML/CSS/ES5 脚本，不依赖任何 JS 库。
