# P2 依赖许可证登记

- 日期：2026-12-25。范围：P2 任务 1 的锁定依赖许可证登记，在公司电脑上完成。
- 结论：**锁定的 Python 和前端依赖已逐项登记；容器镜像内的系统包未覆盖**，要在有 Docker 的电脑上补。
- 本文只做登记和提示，不是法律意见。标“需要留意”的项是否接受，由负责人决定。
- 主报告：[P2 集成 Spike](P2_deerflow_integration.md)。

## 登记了什么

| 部分 | 依据 | 数量 | 清单 |
|---|---|---:|---|
| DeerFlow Backend（含 `postgres` extra，不含开发依赖） | 固定提交 `58fc5bd` 的 `backend/uv.lock` | 214 | [P2_dependency_licenses.csv](P2_dependency_licenses.csv) |
| MIS Backend（不含开发依赖） | 本仓库 `uv.lock` | 33 | 同上 |
| MIS 前端 | `frontend/package-lock.json` 自带的 `license` 字段 | 92 | 不另存，见下文 |

- Python 包的许可证取自 PyPI 对应版本的元数据。5 个包没有声明，改读其仓库的 `LICENSE`，清单的 `source` 列有区分；仓库文件是当前默认分支的，不一定等于该版本发布时的文件。
- 清单按锁文件列出，包含只在特定平台安装的包，不等于某台机器实际安装的集合。
- 前端 92 个包：MIT 55、Apache-2.0 23、MPL-2.0 12、ISC 1、BSD-3-Clause 1。随页面发布的只有 `react`、`react-dom`、`scheduler`（均为 MIT），其余是构建和测试工具；MPL-2.0 的是 `lightningcss`。

## 需要留意的项

“是否加载”来自阅读固定版源码，没有在运行中的 Gateway 里核对。

| 包 | 许可证 | 从哪来 | MIS 当前用法下是否加载 | 建议 |
|---|---|---|---|---|
| `langchain-openviking` 0.1.0 | AGPL-3.0 | `deerflow-harness` 的硬依赖，会随安装进入环境 | 只在选用 OpenViking 记忆后端时于函数内导入；MIS 不用 | 不启用该后端；对外分发或提供网络服务前，考虑从镜像中去掉 |
| `openviking-sdk` 0.1.6 | **未声明** | 上一项的依赖 | 同上 | 按未知处理。同名项目的仓库是 AGPL-3.0，但该包没有指明仓库，不能据此认定 |
| `langgraph-api` 0.10.0、`langgraph-runtime-inmem` 0.30.0 | Elastic-2.0 | `deerflow-harness` 的硬依赖 | 只有 `langgraph.json` 指向的两个文件（LangGraph Studio / Server 方式）用到；MIS 走 Gateway | 不用 `langgraph dev` 方式部署。该许可证限制把软件作为托管服务提供给第三方 |
| `forbiddenfruit` 0.1.4 | GPLv3+ 或 MIT | `langgraph-runtime-inmem` → `blockbuster` | 同上 | 双许可证，按 MIT 使用 |
| `psycopg`、`psycopg-binary`、`psycopg-pool` | LGPL-3.0 | PostgreSQL 驱动，DeerFlow 和 MIS 都用 | 加载 | 作为独立库未修改使用；分发镜像时保留许可证文本 |
| `python-telegram-bot` 22.7 | LGPL-3.0 | DeerFlow 的消息渠道 | MIS 不启用该渠道 | 同上 |

另外，DeerFlow 的可选 extra `pymupdf` 不在本次安装集合里。启用它或其他 extra 之前，要重新登记。

## 未覆盖

- 后端基础镜像、PostgreSQL 镜像、AIO Sandbox 镜像及网络代理镜像里的系统包和预装软件。
- 源码文件级别的许可证头、包内附带的第三方代码。
- 可选 extra、Skill 自带的依赖，以及以后升级的版本。

在个人电脑上补镜像部分时，对**按 digest 固定的**镜像生成 SBOM，把工具版本、镜像 digest 和结果一起登记到本文。

## 复现

命令写在 [license_inventory.py](license_inventory.py) 开头：先用 `uv export --frozen` 导出锁定集合（不安装任何包），再查询 PyPI 公开元数据。DeerFlow `backend/uv.lock` 的 SHA-256 为 `94bf2c5c0d136d8632775f899b65afa8992d68117771ee70dc61cfaebe9e4eb5`（公司电脑的检出文件）。升级依赖后重新运行，并比较清单差异。
