# 来源与授权说明（LICENSE_AND_SOURCES）

## 1. 授权划分

| 范围 | 许可 | 说明 |
|---|---|---|
| 全部代码：`02_initial_workspace/**.py`、`03_reference_solution_*/**.py|.html|.css`、`04_verifier/verify.py`、`tools/*.py` | **MIT**（见 `LICENSE`） | 允许使用、修改、分发、商用、用于 AI 模型训练与评测 |
| 文档与合成数据：`01_task_spec/*.md`、`README.md`、`evidence/*.json`、`source_traceability.csv`、种子数据（门店/座位/预约/姓名/手机号） | **CC0-1.0** | 放弃著作权，允许 AI 训练、评测、改写加工与再分发；数据为 100% 程序生成的合成数据 |
| 第三方运行依赖 | 各自原许可（见 `THIRD_PARTY_NOTICES.md`） | Django BSD-3-Clause、psycopg2 LGPL-3.0（binary wheel）、gunicorn MIT；**未把其源码内嵌进本包**，仅以 `requirements.txt` 锁定版本号引用 |

## 2. 原创性声明

- 全部代码、文档、页面模板、CSS、种子数据由交付方在 2026-12-28 原创编写，**未复制**任何开源仓库、课程、题库或第三方题包。
- 业务实体「拾光自习室」、门店名、座位编号规则、人名（王同学…冯同学）、手机号（`1380000xxxx`）均为虚构合成；`12345678901`、`10.0.0.1`、`bench_local_pw_2026` 等测试凭证只存在于本地测试说明，**不是任何真实服务的有效凭证**，也不指向真实系统。
- 不含任何真实生产数据、真实用户隐私、商业模板、付费素材、字体文件或图片二进制。
- 无外部网络调用：判分全程只连本机 PostgreSQL 与 `127.0.0.1` 上 gunicorn 起的临时端口。

## 3. 可追溯性

`source_traceability.csv` 逐文件列出：路径、类别、来源、作者、许可、备注。`package_manifest.json` 给出每个文件的字节数与 SHA-256，二者由 `tools/build_manifest.py` 一并重建。

## 4. 若验收方需要额外声明

可直接引用：
> “ClawHunt order #19136 benchmark package — code MIT, docs & synthetic data CC0-1.0, third-party runtime deps referenced only via requirements.txt. 100% original synthetic content, no real personal data or credentials.”
