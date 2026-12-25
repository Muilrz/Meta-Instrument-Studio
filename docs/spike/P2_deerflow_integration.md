# P2 DeerFlow 集成预检与验证记录

> 当前进度（2026-11-22）：**第24节的 P2-0F 已跑通容器 Sandbox、三个真实 Specialist 与 Lead 汇总及 draft 接收**。第19–23节保留之前各轮的成功、失败和限制，不代表最新状态；第23节的 Sandbox 阻塞已由本次授权部署解除。完整 P2 尚未验收，不进入 P3。0F 之后的剩余门槛见[第 25 节](#25-p2-0f-之后的剩余门槛2026-12-16)，公司电脑预开发结果见[第 26 节](#26-公司电脑预开发2026-12-17)和[第 27 节](#27-公司电脑补充工作2026-12-25)，执行顺序见 [P2 任务说明](../plans/P2_deerflow_integration.md#下一步)。
>
> 下面的日期、范围、分支和状态是 P2-0A 时的记录，保留原样。

- 日期：2026-11-08（Asia/Singapore）
- 本次范围：**P2-0A 基线冻结与环境预检**；P2-0B 尚未执行。
- MIS 分支：`feat/p2-deerflow-integration`，检查基点 `18b107c`。
- 状态：上游源码基线已确认；运行配置、镜像 digest、受限凭据及负责人前置确认尚未闭合。**没有 MIS 集成测试通过结论。**
- 决策依据：AGENTS.md、P2 任务说明、开发计划 P2、ADR-0001/0002、Agent 架构设计与需求清单、总体架构。本文不修改既定架构或 P1 契约。

## 1. 证据口径与阶段交接

| 分类 | 含义 |
|---|---|
| 预检已验证 | 本次实际执行的 Git、文件校验、工具检查或数据库只读查询 |
| 源码确认 | 固定 commit 的实现和文档支持；尚未在 MIS 环境启动或验收 |
| 待验证 | 必须通过后续可复现运行才能确认 |
| 阻塞/待负责人确认 | 缺少必要环境、授权范围、配置或正式记录，不能默认为批准 |

本次从工作区父目录定位到 `Meta-Instrument-Studio` 后，执行 `git status --short`、`git branch --show-current`、`git fetch origin`。原工作区干净，分支正确，随后用 `git merge --ff-only origin/feat/p2-deerflow-integration` 从 `66eafa4` 同步至 `18b107c`，未覆盖未提交工作。README、P1 报告、P2 任务说明、AGENTS、文档导航和开发计划的交接状态已随该提交同步，不重复修改。

P1 实现提交 `dd304c0` 位于 `origin/main` 历史中。仓库 `docs/reviews/` 只有 P0/P1 报告；P1 报告明确未登记最终人工评审。本次通过 GitHub 连接器读取 [P1 PR #1](https://github.com/Muilrz/Meta-Instrument-Studio/pull/1) 的评论及正式 Review，返回均为空。**未找到负责人最终人工评审证据，保持待确认**；合并和自动验收不替代该记录，也不代表 P2 集成通过。

## 2. 上游版本与可复现基线

| 项目 | 结果与证据 |
|---|---|
| 官方 Release | [DeerFlow v2.2.0](https://github.com/bytedance/deer-flow/releases/tag/v2.2.0)，本次查到的页面标为 Latest；API tag ref 直接指向下述 commit |
| 完整 commit | `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`；本地 `git rev-parse HEAD`、`git rev-parse v2.2.0` 完全一致，`git describe --tags --exact-match` 返回 `v2.2.0` |
| 独立克隆位置 | `C:\Users\Muil\Desktop\MIS_workspace\deer-flow-p2-0a-filtered`，在 MIS Git 仓库之外；partial clone + sparse checkout，detached HEAD，工作区干净 |
| 克隆方式 | `git clone --filter=blob:none --no-checkout --depth 1 --branch v2.2.0 --single-branch https://github.com/bytedance/deer-flow.git <独立目录>`；选择审计路径后 `git checkout --detach <完整 commit>` |
| 网络限制与旁证 | 普通克隆长时间无进度后终止；过滤克隆成功。另从固定 commit 取 326 个审计文件，与 GitHub recursive tree 的 Git blob SHA-1 全部匹配（0 mismatch）。这些文件副本在仓库外，不是 MIS 依赖或运行环境 |
| 上游许可证 | 固定 commit 的 [LICENSE](https://github.com/bytedance/deer-flow/blob/58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a/LICENSE) 为 **MIT**；分发需保留版权和许可声明 |
| Python / 工作空间 | `backend/pyproject.toml` 与 `backend/packages/harness/pyproject.toml` 均要求 Python `>=3.12`；app/harness 版本 `2.2.0`；extension API 锁定 `0.2.9` |
| 后端依赖锁 | `backend/uv.lock`：format 1、revision 3；SHA-256 `94bf2c5c0d136d8632775f899b65afa8992d68117771ee70dc61cfaebe9e4eb5` |
| 配置模板 | `config.example.yaml` 的 `config_version: 63`；SHA-256 `3c3860dc295fd6db4d649d8b0f24b8137bced4270a38dbd9edec98df23abc01c`；MIS 实际运行配置尚未创建/批准 |
| 前端锁（仅登记） | `frontend/pnpm-lock.yaml` SHA-256 `9be09570336b0a30b33fcce301341d31564292d2892fd5f3b81f18486914527d`；不安装、不使用上游 UI |
| Adapter 版本 | 无：本次没有开发 Adapter |
| 镜像基线 | **未冻结 digest，阻塞容器可复现验收**。上游 Dockerfile/compose 仍使用标签，不能把源码 commit 当镜像 digest |

锁文件抽查版本：LangGraph `1.2.9`、langgraph-checkpoint `4.3.0`、checkpoint-postgres `3.1.3`、checkpoint-sqlite `3.1.2`、psycopg `3.3.3`、psycopg-pool `3.3.0`、asyncpg `0.31.0`、langchain-openai `1.2.1`。PostgreSQL 是可选 extra，存在于锁文件不等于已安装；后续在上游独立环境执行 `uv sync --locked --all-packages --extra postgres`，不得把其依赖装入 MIS 虚拟环境。

许可证核查范围：上游根许可已确认；**未完成锁定依赖和镜像内系统包的逐项许可证/SBOM 审计**，不能用 MIT 概括整个依赖树。后续对实际安装的 postgres extra 和实际拉取镜像导出版本与许可证清单，保留第三方声明；可选 extra 需单独核查。

镜像待登记清单：后端构建基镜像 `python:3.12-slim-bookworm`、uv 构建来源 `ghcr.io/astral-sh/uv:0.11.1`；如使用整套 compose，另有 `redis:7-alpine`、`nginx:1.31.2-alpine`。Sandbox provider 默认 AIO `:latest`，模板注释建议显式 `:1.11.0`；网络代理亦有 `:latest`。MIS CI 的 `pgvector/pgvector:pg17` 同样尚未按 digest 锁定。本次没有拉取镜像、查询 registry digest 或构建后端镜像。

## 3. Backend 独立运行：源码证据

以下路径均相对于上述固定 commit 的上游根目录；行号为本次 checkout。

| 入口 | 源码结论 |
|---|---|
| [backend/Makefile:18](https://github.com/bytedance/deer-flow/blob/58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a/backend/Makefile#L18) | `gateway` 直接运行 `uv run --locked uvicorn app.gateway.app:app --host 127.0.0.1 --port 8001`，不启动 Node/Next.js/nginx |
| [backend/app/gateway/app.py:587](https://github.com/bytedance/deer-flow/blob/58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a/backend/app/gateway/app.py#L587) | FastAPI lifespan 进入 embedded runtime；`create_app()` 注册 REST/SSE，`/health`、`/health/ready` 为独立后端健康入口 |
| [backend/app/gateway/deps.py:750](https://github.com/bytedance/deer-flow/blob/58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a/backend/app/gateway/deps.py#L750) | `langgraph_runtime` 在 849–851 行初始化数据库 engine 与 async checkpointer，不以 Web UI 进程作为运行前提 |
| [backend/app/gateway/routers/thread_runs.py:985](https://github.com/bytedance/deer-flow/blob/58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a/backend/app/gateway/routers/thread_runs.py#L985) | 线程 Run create、stream、wait、query、cancel、join、events 路由和鉴权；流恢复/取消并非靠上游浏览器实现 |
| [backend/docs/API.md](https://github.com/bytedance/deer-flow/blob/58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a/backend/docs/API.md) | 官方 API 文档描述 Thread、Run、SSE、Idempotency-Key、`command.resume`；文档多用代理路径 `/api/langgraph/...`，直连 Gateway 使用路由路径 `/api/...`，P2-0B 必须从 OpenAPI 核对 |

结论：**不依赖上游 Web UI 的独立 Gateway + embedded Harness 为源码确认**。根目录 `make dev` 是全栈入口，MIS 应使用 backend 的 `make gateway` 或对应 uvicorn 命令。未启动进程、未调用模型、未验证服务鉴权、SSE 或重启恢复，因此不能写成“MIS 集成测试通过”。

后续 Adapter 优先依赖固定版本的官方 HTTP Thread/Run API、状态/历史、SSE、取消与 `command.resume`，结合 Idempotency-Key；工具/MCP、SandboxProvider、配置 `extensions.middlewares` 与 `deerflow-extension-api==0.2.9` 是扩展候选。HTTP 兼容性和扩展契约须锁版本做测试，不能假设所有内部模块路径长期稳定。不上游内部 `RunManager`/私有 updater 做产品耦合，不开始 Adapter 实现。

## 4. PostgreSQL、Memory、Sandbox 的兼容性

### 4.1 PostgreSQL 与防回退

- 原生支持：`backend/packages/harness/deerflow/runtime/checkpointer/provider.py:61`（同步）及 `async_provider.py:191`（异步）解析配置；使用 `PostgresSaver` / `AsyncPostgresSaver`、`saver.setup()`。缺少 postgres 包或 DSN 会抛错；已检查分支未发现“Postgres 连接失败后改用 SQLite/内存”的路径。此为源码判断，故障注入尚未执行。
- schema：`config/database_config.py:203` 的 `database.postgres_schema` 同时控制 app ORM、Checkpoint/Store；旧 `config/checkpointer_config.py:33` 也有 `postgres_schema`。`persistence/postgres_schema.py` 给 psycopg DSN 注入 search_path，asyncpg 使用 `server_settings.search_path`；schema 只接受小写普通标识符。`runtime` 符合要求，**可配置到 runtime 为源码确认，实际落表范围尚待验证**。
- 回退风险：模板 `database.backend: sqlite`；类默认 `memory`；缺省 checkpointer 最终产生 InMemorySaver；旧 `checkpointer:` 优先于统一 `database:`。P2-0B 必须显式设置 postgres，删除旧段或严格核对一致性，检查生效配置和 saver 类型，做缺 DSN、断库、缺 extra、旧 SQLite 段等负例。不能只看 YAML 中出现 postgres。
- 自动 DDL：`persistence/engine.py` / `bootstrap.py` 会建 schema、自动迁移 app 表；数据库不存在时还有尝试创建数据库的路径。Gateway 的 users、threads_meta、runs、run_events 等也属于上游运行数据，应全部位于测试目标的 runtime；不只是四张 checkpoint 表。不得以 owner DSN 指向 MIS 开发/正式业务库启动。
- 现有测试 schema 由 `mis_admin` 拥有，`mis_runtime` 有 USAGE/CREATE；CREATE SCHEMA IF NOT EXISTS、上游迁移、检查点 setup 和既有 schema owner 的兼容性待 P2-0B 实测。受限账号应无 CREATEDB/CREATEROLE；不能以扩大业务权限解决启动问题。新建 runtime 表的 owner/default privileges 也需核对。
- DSN：MIS 使用 SQLAlchemy `postgresql+psycopg` URL，上游统一配置的 ORM 使用 asyncpg、Checkpoint 使用 psycopg。后续在秘密配置中提供上游支持的普通 PostgreSQL URL，分别验证 SSL/channel binding/连接选项；不要直接复制 MIS URL 后假设双驱动兼容。Neon 休眠后重连和连接池行为也待测。

### 4.2 Memory 隔离

- 默认示例 `memory.enabled: true`、`injection_enabled: true`、`mode: middleware`、`manager_class: deermem`。这不符合 MIS 正式知识治理边界。
- 写入口：`agents/middlewares/memory_middleware.py:161` 检查 enabled 后排队自动更新；`agents/lead_agent/agent.py:654` 组装中间件/工具模式。读回与隐藏注入入口：`agents/lead_agent/prompt.py:878` 检查 enabled 和 injection_enabled。
- P2-0B 基线应显式同时设置 `enabled: false` 与 `injection_enabled: false`，使用全新 `DEER_FLOW_HOME` 和独立 memory 路径；检查无 memory 工具绑定、无旧记忆读回、无 `<memory>` 注入、无结束/退出时延迟写入。**只关闭 injection 或改成 tool 模式不足以证明自动/显式写入已隔离**。管理 API、插件和其他调用点仍须验证权限，不能把这两个开关当成全局存储防火墙。
- 公共候选入口：`agents/memory/manager.py:128` 的 MemoryManager 契约与 backend factory；DeerMem 实现在 `agents/memory/backends/deermem/deer_mem.py`。默认文件存储、FTS5/SQLite 派生索引不能成为 MIS 正式 knowledge 权威库。
- 私有抽取实现：`.../deermem/core/updater.py:2095` 的 `update_memory()` 返回是否已持久化，而非无写入候选；存在 `_apply_updates`。**尚未确认稳定的无写入抽取/去重公共 API**，不能直接拿 updater 当只读算法。候选复用以后在隔离临时存储验证，必要时走薄 Adapter 或已批准路线中的轻量回退；不改核心引擎、不实现 C2。

### 4.3 Docker Sandbox

- 默认 `deerflow.sandbox.local:LocalSandboxProvider` 不是 Docker 隔离证明。容器候选为 `deerflow.community.aio_sandbox:AioSandboxProvider`，实现位于 `community/aio_sandbox/aio_sandbox_provider.py`，本地容器后端为 `local_backend.py`，通过容器运行时 CLI 启停，agent-sandbox 客户端访问 AIO HTTP API。
- 配置需显式指定 provider、AIO 镜像 digest、容器前缀、授权 mounts、port、并发/超时和 network policy。配置模板提醒默认镜像 `:latest` 旧版本可能缺 API，建议版本 `1.11.0` 仍须实际拉取验证和锁 digest。
- 网络模式 open/isolated/allowlist；模板说明受限网络要求 **Docker Engine 28+**，不适用于 Apple Container 或 provisioner 模式。网络代理镜像也要锁定。allowlist 应使用拒绝未经批准域名的策略。
- `local_backend.py:240` 默认 memory `2g`、CPU `2`、PID `512`，通过 `DEER_FLOW_SANDBOX_MEMORY`、`DEER_FLOW_SANDBOX_CPUS`、`DEER_FLOW_SANDBOX_PIDS_LIMIT` 配置并生成 CLI 限额。磁盘配额、超时真正终止、取消/失败后的容器和文件回收尚未实测。
- provider 计算 thread/workspace 挂载并缓存/复用 sandbox；不能由此推断同一 thread 内不同 Specialist 文件隔离已满足 A3。后续需探测跨角色读取、宿主路径、数据库/元数据网络访问、Docker socket 暴露及取消清理。不得给 sandbox 注入 DB 凭据或挂载宿主 Docker socket；宿主 provider 所需 Docker 控制权限与 sandbox 内权限区分。

## 5. 本地与远程环境检查表

数据库检查用现有凭据从内存读取配置，在 `SET TRANSACTION READ ONLY` 事务中查询版本、扩展、schema、角色、成员关系及权限，最后 rollback；异常仅输出类型/SQLSTATE。未执行建库、迁移、建表、DML 或破坏性操作；未输出密码、Key 或连接字符串。

| 项目 | 本次实际结果 | 分类/限制 |
|---|---|---|
| Python | MIS `.venv/Scripts/python.exe` 可执行：CPython `3.12.16` | 预检已验证；裸 `python` 指向 WindowsApps 占位入口，后续指定环境 |
| uv | shell PATH 未发现；已有 `C:\Users\Muil\AppData\Local\Microsoft\WinGet\Links\uv.exe`，版本 `0.13.7` | 预检已验证；无需安装或改系统 PATH |
| MIS 依赖 | `uv pip check` 检查 27 包兼容；psycopg 3.3.8、SQLAlchemy 2.1.8、pytest 9.2.0、ruff 0.17.3 | 仅现有 MIS 环境，不是 DeerFlow 依赖安装结果 |
| MIS 锁/环境一致性 | `uv sync --locked --check` 报 outdated：仅 MIS 本地项目安装来源需刷新，拟卸载/重装该 editable 包 | 待修复环境一致性；本次未实际 sync，不改锁文件 |
| DeerFlow 依赖环境 | 未安装、未启动 | 待验证；须在独立 upstream 环境安装 postgres extra |
| Docker / psql | `Get-Command docker,psql` 未发现 | 本地不可用于容器验收；不安装 Docker/WSL，不断言存在可用 daemon |
| Neon 开发目标 | 连接成功，PostgreSQL `17.11 (9045acd)`；未发现 vector 扩展及 mis/runtime/knowledge/trace/cache schema；未发现 MIS 专用角色 | 实际目标未初始化，不根据历史文档推断当前已就绪；后续角色权限查询因角色缺失报 SQLSTATE 42704，本次不补建 |
| Neon 测试目标 | 连接成功，PostgreSQL 同上，vector `0.8.0`；五个 schema 均存在、owner 为 mis_admin；`mis.alembic_version=0002` | 预检已验证；相较开发目标，去除 pooler 别名后 host/port/database 标识不同；Neon 控制台分支名称与组织/地区未通过控制面复核 |
| 测试 Runtime schema 权限 | mis_runtime：runtime USAGE/CREATE=true；mis USAGE=true、CREATE=false；trace USAGE=true、CREATE=false；knowledge USAGE/CREATE=false；public USAGE=true、CREATE=false | 权限目录预检已验证；本次没有写入探针 |
| 测试业务表权限 | mis schema 共 10 张表（含迁移表），mis_runtime 有 SELECT，无 INSERT/UPDATE/DELETE/TRUNCATE | 当前表边界预检已验证；runtime/trace/knowledge 尚无普通表，不虚构这些表的写入测试 |
| Runtime 角色能力 | mis_runtime 为 LOGIN，非 superuser，无 CREATEDB/CREATEROLE；未发现其继承其他角色 | 目录已验证，不等于已拿到可登录受限凭据 |
| 现有 DB 凭据 | dev/test 均以 neondb_owner 登录；测试 owner 可切换 mis_admin/mis_app/mis_runtime 等角色 | **阻塞：不能将此连接直接交给 Runtime**；需专用受限凭据/测试身份及负责人确认目标 |
| GitHub Actions | MIS 现有 CI 配置 ubuntu-latest + pgvector/pgvector:pg17，P1 报告有既往 CI 证据 | 仅配置和历史；本次未新增/触发 P2 workflow，未验证 Docker Engine 28+ 或 Sandbox |
| 远程 Linux | 未配置可用主机/凭据、资源和网络策略 | 待负责人提供/确认；不能标记可用 |
| 模型配置 | `.env` 与当前进程合并检查：LLM_PROVIDER、LLM_API_KEY 均为空；未发现其他匹配的模型/API Key/base URL/预算配置 | **阻塞真实模型验证**；仅该范围内未发现，不扫描其他账户秘密或尝试调用 |

后续环境路径：优先新建隔离 GitHub Actions P2 job 或一次性远程 Linux 验证机，先执行 `docker version`、`docker info` 核实 Engine 28+，再拉取固定 digest 的 PostgreSQL/AIO/代理镜像；只用合成输入。现有 P1 CI 不自动具备 P2 Sandbox 验收能力，不在本次提交 workflow。

## 6. 前置确认、时间盒与阻塞项

| 编号 | 需要闭合的事项 | 当前结论 |
|---|---|---|
| B1 | P1 负责人最终人工评审：人员、日期、范围及正式记录链接 | 待确认，无证据不写已批准 |
| B2 | P2-0B 测试目标、专用 Runtime 凭据与允许的 DDL/迁移范围 | 测试目标及目录权限可见，但只有 owner 连接；未批准 owner 启动或改开发目标 |
| B3 | Docker CI/远程 Linux、资源配额、Engine 版本和镜像 digest | 尚未验证；本机无 Docker 命令 |
| B4 | 模型供应商、base URL、协议、精确模型/版本、Key、预算 | 全部待确认；未发生模型请求和费用 |
| B5 | Spike 时间盒、负责人和停止/重新评估条件 | 计划只要求开始前约定，尚无批准记录 |
| V1 | 实际配置版本/Hash、postgres extra 安装、双驱动 TLS、独立启动、错误配置防回退 | 待 P2-0B 验证 |
| V2 | Memory 无写入/读回/注入及候选 API、Sandbox 隔离/清理、恢复幂等 | 源码入口已定位，实测未执行 |

2026-12-16 补注（不改上表的历史结论）：B2 已于第 15、18 节通过受限身份和 runtime 初始化闭合；B3 已于第 24 节以负责人个人电脑 Docker Desktop 与固定镜像 digest 闭合，CI 亦为 Docker；B4 已确认 OpenAI `gpt-6-luna`（Responses API）与 10 USD 累计预算（第 9、10 节）；B1 P1 最终人工评审和 B5 时间盒仍未登记。

建议时间盒（**提议，未批准**）：P2-0B 两个工作日，第一天完成 Docker/镜像、依赖、受限 DB 与 Backend 无 UI 启动；第二天完成 PostgreSQL 重启恢复、防回退负例、Memory 隔离和 Sandbox 冒烟并汇报。完整 P2（角色、Adapter、结构化产物、A4、Context/SSE 等）另行约定时间盒，不能把两天视为完整 P2 承诺。关键门槛在约定时间盒内无法通过配置/官方扩展/薄适配满足时，保留失败证据并按 ADR-0002 交负责人评估，不改核心引擎或静默换 Runtime。

模型确认至少包括：供应商、官方 endpoint、Chat Completions/Responses/Anthropic 等协议、精确 model ID（不要只给展示别名）、工具调用/流式/结构化输出/usage/超时/重试兼容性、上下文与单次输出上限、输入/输出/缓存价格及币种。预算需分别给出本次 Spike 总额、单次 Run 金额/Token/调用次数/时长、并发、重试及摘要等后台调用额度与超限停止规则。模板 token_budget 默认禁用；启用后的硬停语义也需验证，不能用 Prompt 或 token_usage 展示替代确定性预算执行。

## 7. 下一任务 P2-0B 的复现步骤（本次未执行）

以下是在 B1–B5 闭合后执行的 Linux 路径；变量中的秘密由批准的测试秘密注入，不回显，不使用 shell tracing。稀疏 checkout 应在独立验证机恢复完整工作树后安装；上游测试文件是否存在需检查。

```bash
git clone --depth 1 --branch v2.2.0 --single-branch \
  https://github.com/bytedance/deer-flow.git deer-flow-p2-0b
cd deer-flow-p2-0b
test "$(git rev-parse HEAD)" = 58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a
git checkout --detach 58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a
docker version
docker info
uv --version
cd backend
uv sync --locked --all-packages --extra postgres
uv pip check
uv run --locked --extra postgres python --version
uv run --locked --extra postgres pytest -q \
  tests/test_checkpointer.py tests/test_postgres_schema_helper.py \
  tests/test_memory_middleware.py tests/test_aio_sandbox_provider.py
```

这些是上游测试候选，不代替 MIS 集成验收；需记录通过、失败和 skipped。确保每个 `uv run` 继续指定 postgres extra，避免 uv 同步时去掉可选依赖。记录实际 uv/Python、锁 Hash、依赖版本、许可证清单；此处测试尚未运行。

1. **先冻结镜像**：对批准的 AIO/网络代理/数据库镜像执行 `docker pull <批准的标签>`，用 `docker image inspect --format '{{json .RepoDigests}}' <镜像>` 登记 registry digest 和平台，后续 `docker pull <image>@sha256:<已核实值>`。后端如自建也需记录基镜像 digest、构建参数与产物 digest；禁止捏造值或继续使用 latest 作为冻结结果。
2. **只读验证目标与身份**：分别用管理身份和实际 Runtime 身份核对 PG17、vector、测试分支、`current_user`、schema owner/ACL、角色继承、`search_path`、无业务写权限；只把测试 DSN 放入秘密变量 `DEER_FLOW_TEST_DATABASE_URL`。DSN 不进入命令参数日志或报告。获得批准后才在独立测试目标验证 runtime DDL/迁移；失败保留 SQLSTATE，不放宽 mis/knowledge 权限。
3. **生成隔离配置**：从固定模板复制到仓库外测试配置，保留 config_version 63，设置如下覆盖项，再填入已批准模型、容器/网络及鉴权配置。此片段不是完整可启动配置，也没有在本次落地。

```yaml
database:
  backend: postgres
  postgres_url: $DEER_FLOW_TEST_DATABASE_URL
  postgres_schema: runtime
  checkpoint_channel_mode: full
memory:
  enabled: false
  injection_enabled: false
sandbox:
  use: deerflow.community.aio_sandbox:AioSandboxProvider
  image: <已核实的AIO镜像@sha256:digest>
  container_prefix: mis-p2-test
  network:
    mode: isolated
token_budget:
  enabled: true
  max_tokens: <负责人批准的单Run额度>
```

删除旧 `checkpointer:` 段；如必须保留，检查它也为 postgres/runtime，避免优先级覆盖。独立 `DEER_FLOW_HOME` 不含历史 memory；确认所有后台服务、插件、外部工具和调度器配置不会扩大验证范围。`models` 使用 `config/model_config.py`、`models/factory.py` 的官方 provider 配置，不自行假设协议兼容。

4. **无 UI 启动**：在 backend 目录，设置 `DEER_FLOW_PROJECT_ROOT`、`DEER_FLOW_CONFIG_PATH`、新建的测试 `DEER_FLOW_HOME`，注入受限秘密与批准模型，再执行以下官方等价入口；仅绑定 loopback。运行前确认这是允许迁移的测试库。

```bash
PYTHONPATH=. uv run --locked --extra postgres uvicorn \
  app.gateway.app:app --host 127.0.0.1 --port 8001
# 另一个终端；不启动前端、不运行根目录 make dev
curl --fail --silent http://127.0.0.1:8001/health
curl --fail --silent http://127.0.0.1:8001/health/ready
curl --fail --silent http://127.0.0.1:8001/openapi.json > gateway-openapi.json
```

5. **最小 HTTP/SSE 与恢复**：先从 OpenAPI 确认直连 `/api/threads`、`/api/threads/{id}/runs`、`/stream`、`/{run_id}`、`/{run_id}/cancel`、`/state` 实际路径与鉴权。用批准的受限服务身份建测试 thread，提交固定合成输入（`assistant_id: lead_agent`，`input.messages` 为 user 消息），以唯一 Idempotency-Key 调用 create/stream。保存脱敏请求、响应、SSE、thread/run/checkpoint ID；重新提交相同 key 不重复执行，不同 payload 同 key 明确拒绝。暂停/`command.resume`、取消和重复恢复依接口 schema 做后续测试，不能假设有独立 `/resume` URL。
6. **Postgres 正/负例**：核对 saver 实际类型，记录 runtime 中全部上游表位置及 checkpoint；停 Gateway 进程并重启，读取同一 thread 的状态，确认不依赖内存或 SQLite。断库、缺 DSN/extra、旧 SQLite 覆盖等负例必须明确失败或被启动预检拒绝，不得报告为就绪。比较前后 mis/knowledge/trace 的表定义与数据摘要，检查 public 无上游落表；不清空测试库、DROP schema 或修改原始 Raman 包。
7. **Memory/Sandbox 冒烟**：放置隔离 canary，验证跨项目/角色和历史记忆均不注入；运行结束、等待 debounce、正常退出后均无自动写入。固定容器 digest 下探测授权/越界文件、隔离网络、CPU/内存/PID、命令超时、取消/失败回收；Docker socket/DB 秘密不可见。按 run/thread 记录容器身份和资源 inspect，不能用“容器成功启动”代替隔离通过。清理仅限明确标识的本次测试资源，先核对范围。

**P2-0B 验收标准**：版本/锁/实际配置 Hash/镜像 digest 可重现；无上游 UI 时健康与一次授权 API/SSE 可调用；PostgreSQL runtime 落表且重启状态可恢复；错误配置不能被误报持久化就绪；实际受限 Runtime 身份不能写 mis/knowledge；Memory 写入/读回/注入隔离有 canary 证据；Docker 冒烟隔离/限额/清理有日志；模型与预算配置有批准记录及脱敏用量。任何失败/跳过项明确记录，不勾选完整 P2 验收。完整角色协作、MIS Adapter、业务幂等写入、A4 Evidence、Context 保真和 MIS SSE 产品契约继续按后续任务执行。

## 8. 本次验证边界

本次仅修改本报告和文档索引；没有修改配置、代码、ADR、P1 契约、数据库数据或原始 Raman 基准任务包。执行 `uv run --no-sync ruff check .` 通过；未跑会初始化/写入测试库的 pytest，也未把 P1 历史 126 passed 作为本次或 P2 测试结果。没有启动 DeerFlow、调用模型、拉镜像或自动继续 P2-0B。

## 9. P2-0B 执行记录（2026-11-08）

本节为后续执行记录，不覆盖前面 P2-0A 历史。负责人本次确认：使用现有 OpenAI-compatible 服务；**整个 P2 真实模型调用累计预算 10 USD**；Docker/Sandbox 保持 BLOCKED。P1 最终人工评审继续待确认。没有新增 Adapter、Multi-Agent、UI 或 P3–P5 实现。

状态口径：PASS=实际执行且符合标准；FAIL=执行但不符合标准；BLOCKED=缺少前置条件；NOT RUN=未执行；SOURCE CONFIRMED=仅源码确认。

| 检查项 | 状态 | 本次证据 |
|---|---|---|
| 分支及远程同步 | PASS | `git status --short` 仅 P2-0A 两份文档变更；分支正确；`git fetch origin` 后 `git rev-list --left-right --count HEAD...origin/feat/p2-deerflow-integration` 为 `0 0` |
| P2-0A 报告读取 | PASS | 实际读取完整报告及 AGENTS.md，不仅依赖聊天摘要 |
| 上游固定版本 | PASS | `git -C ../deer-flow-p2-0a-filtered rev-parse HEAD` 为 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`；工作区干净 |
| 文档提交与推送 | BLOCKED | P2-0A 尚未提交；AGENTS.md 要求完整 pytest 通过，但 `tests/conftest.py:db_engine` 会执行 `db/init.sql` 和 Alembic upgrade；本次明确要求初始化/迁移先确认。已请求仅本次文档提交豁免完整 pytest，未收到确认前不绕过提交规范 |
| lint | PASS | `uv run --no-sync ruff check .`，通过；uv 使用本机 WinGet 已安装路径 |
| 模型配置可用性 | BLOCKED | MIS `.env` 仅 LLM_PROVIDER/LLM_API_KEY（均空）与两个 DB URL；上游根/backend `.env` 不存在；当前进程无 OPENAI/LLM_/MODEL_ID/Runtime DSN 匹配项。未找到 Base URL、模型 ID、鉴权凭据；已请求服务配置文件路径，不扫描其他账户秘密 |
| 协议/工具调用/流式支持 | NOT RUN | 未获得 endpoint/model，不能假设兼容；未发 `/models`、Chat Completions 或 Responses 请求 |
| 费用可约束性 | BLOCKED | 10 USD 总额度已批准，但无价格表、服务端额度或已存在用量账本，不能计算可承受调用或可靠监控实际费用；不发无费用约束的请求 |
| Neon 测试目标只读连接 | PASS | 当前身份 neondb_owner；PG `17.11 (9045acd)`；事务 read_only=on；迁移版本 `0002` |
| Runtime 角色目录边界 | PASS | mis_runtime 为 LOGIN、非 superuser、无 CREATEDB/CREATEROLE；runtime USAGE/CREATE=true；mis USAGE=true、CREATE=false；knowledge 无 USAGE/CREATE；trace USAGE=true、CREATE=false；现有 mis 普通表 10 张，具有 INSERT/UPDATE/DELETE/TRUNCATE 任一种权限的数量为 0 |
| 实际 Runtime 登录与拒写探针 | BLOCKED | 只有 owner DSN，未发现专用 Runtime DSN；目录检查不是实际受限登录测试，未启动 DeerFlow 使用 owner，也未以 SET ROLE 冒充受限凭据隔离 |
| 实际 Runtime 写入位置 | NOT RUN | 本次只读查询 runtime 表列表为空；没有 DeerFlow 写入，不能标记 PostgreSQL checkpoint 验收通过 |
| Gateway 自动迁移 | SOURCE CONFIRMED | persistence/engine.py:257–297 调用 bootstrap_schema；bootstrap.py 处理 create_all/stamp/upgrade；Gateway deps.py:849–851 初始化 engine/checkpointer。启动本身可能执行 DDL，尚未授权执行 |
| 无 Docker 最小请求可行性 | SOURCE CONFIRMED | lead_agent/agent.py:548 传 lazy_init=True；sandbox/middleware.py:59–60 描述首次工具调用获取；231–248、354–368 的技能 projection 可绕过普通延迟路径；436–445 存在 prewarm 路径。因此仅可确认有延迟机制，尚不能确认安全无 Sandbox 运行 |
| Gateway 健康、Python 客户端、真实返回、Thread/Run、SSE/终态 | BLOCKED | 缺 Runtime 凭据/迁移批准、模型配置/费用约束及已核实的无宿主执行配置；未启动 Gateway，没有 HTTP 请求或响应，没有运行日志和 ID 可登记 |
| Docker/Sandbox 隔离 | BLOCKED | 按本次负责人决定保持阻塞；未用 LocalSandboxProvider 或宿主 bash 替代 |

### 9.1 实际执行与脱敏输出

在 MIS 仓库执行了以下命令；没有 uvicorn、模型 API 或数据库写入命令：

```powershell
git status --short
git branch --show-current
git fetch origin
git rev-list --left-right --count HEAD...origin/feat/p2-deerflow-integration
Get-Content AGENTS.md
Get-Content docs/spike/P2_deerflow_integration.md
Get-Content tests/conftest.py
git -C ../deer-flow-p2-0a-filtered rev-parse HEAD
git -C ../deer-flow-p2-0a-filtered status --short
& $env:LOCALAPPDATA/Microsoft/WinGet/Links/uv.exe run --no-sync ruff check .
```

配置探针由 `.venv/Scripts/python.exe` 从 dotenv/当前进程读取，仅输出键名及有无值；Base URL 如存在只允许输出去掉 userinfo/query 的部分，本次没有可报告的 endpoint。数据库探针通过 `engine_for(test=True)` 连接，执行 `SET TRANSACTION READ ONLY`、`SET LOCAL statement_timeout='10s'` 后查询 pg_roles、pg_namespace、pg_class、pg_tables 和 mis.alembic_version，最后 rollback。关键拒写查询如下（只读，不尝试 INSERT）：

```sql
SELECT count(*), count(*) FILTER (
  WHERE has_table_privilege('mis_runtime', c.oid, 'INSERT,UPDATE,DELETE,TRUNCATE')
)
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='mis' AND c.relkind IN ('r','p');
-- 结果：(10, 0)
SELECT tablename FROM pg_tables WHERE schemaname='runtime' ORDER BY 1;
-- 结果：空列表
```

API 请求/脱敏响应：无（未发送）；运行日志：无（未启动）；模型版本、Token：未知/无调用记录；**本 chat 已执行真实模型请求 0 次，本次费用 0 USD**。已知本 chat P2 累计支出为 0 USD，可分配余额 10 USD；其他会话/服务账户是否有 P2 消耗未知，首次调用前需对账，不将 10 USD 当成已核实的账户余额。

### 9.2 待确认的具体方案与影响范围

1. **文档提交**：允许仅本次文档变更豁免 AGENTS.md 的完整 pytest 门槛，使用 ruff、diff/链接检查后，仅添加报告和 docs/README.md，单独提交、fetch 后推送当前分支。否则暂不提交；不为满足提交门槛执行未批准的数据库初始化。
2. **凭据**：优先提供现有 mis_runtime 的独立测试登录 DSN（只存本地秘密文件），不修改角色、密码或 ACL。管理/初始化身份只用于经批准的测试 runtime 迁移，运行期只能使用 mis_runtime；不得把 owner 凭据交给 Gateway。现有 runtime schema 属 mis_admin，需先确认上游启动迁移在此 owner/权限组合下的兼容性，再决定是否需要单独迁移身份；未验证前不新增角色或授予权限。
3. **迁移授权范围**：仅指定 Neon 独立测试目标的 runtime schema；允许上游 app migrations 与 checkpoint setup 所需 DDL，记录前后表清单、owner 与默认权限，不改 mis/knowledge/trace、不清空库、不启用 CREATE DATABASE。先审查实际迁移；遇 schema ownership/DDL 权限错误停止并提交精确调整方案，不临时使用 owner 启动。**此方案尚待批准，未执行。**
4. **模型/预算**：提供现有服务配置文件路径与价格/服务端额度依据；确认精确模型及协议，再准备一次输出最多 64 Token、max_retries=0 的独立 Python 客户端请求。先计算包含输入、输出和后台 title/summary 等调用的费用上界，限制调用数/时长和循环；费用未知且无服务端硬额度时仍停止。每次调用前对账剩余 P2 额度，达到 10 USD 即停止；只记录脱敏 usage/费用，不猜测成本。
5. **无 Sandbox 路径**：继续静态核对官方 tools/authorization/skills 配置，禁用全部执行/文件/网络/MCP/子代理工具、memory、预热与后台额外模型调用，验证不能提前 acquire sandbox。先做无外部服务的配置/工具绑定检查；做不到即保持 BLOCKED，不启动本机命令执行替代 Sandbox。Docker 阻塞独立保留，不能据无工具 Smoke 宣称通过 Sandbox 验收。

完整 P2 验收仍未通过：Backend 真实调用、模型兼容性/预算、受限身份实际拒写、runtime 持久化/重启恢复、Memory 隔离、角色/Context、业务幂等产物、A4、MIS SSE、Sandbox 均没有本次通过证据。本次在前置条件处停止，不进入下一阶段。

### 9.3 负责人回复与交接闭合

2026-11-08，负责人明确批准：**仅本次两份纯文档提交豁免完整 pytest**，以 ruff、diff 和文档检查通过后提交推送。此批准取代 9 节表中“等待文档提交豁免”的历史阻塞，不授权数据库初始化、迁移、角色或权限变更。

负责人指定模型服务配置位于 MIS 根目录 `.env`，服务商为 openai，测试模型选择 **GPT-6 Luna**。再次从该文件读取的磁盘结果仍为 `LLM_PROVIDER`、`LLM_API_KEY` 空值，未发现模型 ID 或 Base URL 字段；可能尚未保存，但原因未核实。没有回显或改写秘密。模型展示名称不能直接当作 API ID；精确 ID、接口能力、价格表/服务端硬预算以及跨会话累计支出仍待核实，真实请求继续 BLOCKED。本次追加核查未发生模型调用，已知本 chat 累计支出仍为 0 USD。

本次提交范围只包含 `docs/spike/P2_deerflow_integration.md` 和 `docs/README.md`。提交前核对分支正确，fetch 后本地/远程差异为 `0 0`；执行 ruff、diff、文档本地链接/代码围栏检查。提交推送结果由 Git 历史和任务最终汇报记录，不把提交成功当作 Smoke 通过。

## 10. P2-0B 模型直连与迁移前置检查（2026-11-09）

| 检查 | 状态 | 证据 |
|---|---|---|
| 模型与单价 | PASS | 磁盘 `.env` 的 `LLM_PROVIDER=openai` 和 `LLM_API_KEY` 已配置。OpenAI Docs 核对 `gpt-6-luna`、Responses API、`reasoning.effort=none`，标准短上下文输入 0.10 USD/百万 Token、输出 0.50 USD/百万 Token。[官方模型页](https://developers.openai.com/api/docs/models/gpt-6-luna) |
| 普通文本直连 | PASS | 官方 `POST /v1/responses` 返回 HTTP 200、`completed`、`OK`，服务端报告 `gpt-6-luna`、`reasoning.effort=none`、`service_tier=default`。请求 `req_d07cf148b7584ef8864784b4ee1d5be9` |
| 最小函数调用直连 | PASS | 文本成功后发起第二次请求，HTTP 200、`completed`，仅返回一次 `smoke_probe`，参数为 `{"value":"OK"}`。未执行函数、未回传工具结果。请求 `req_71453c44cce644afbe2ae3519f9625b2` |
| DeerFlow 自动路由 | SOURCE CONFIRMED | 固定 commit `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a` 的 `models/factory.py:490` 起，对官方 endpoint 上的 `BaseChatOpenAI` GPT-6 模型自动设 `use_responses_api=true` 和 `output_version=responses/v1`。显式路由、Azure 或自定义 endpoint 会影响选择。未启动 Gateway 验证其实际生效的配置 |
| 测试库目录快照 | PASS | PostgreSQL 17.11 的只读事务成功。五个 schema 的 owner、ACL、关系、索引及默认权限已保存。`runtime` 无关系，`mis_runtime` 对现有 `mis` 表的写权限计数为 0 |
| 实际 `mis_runtime` 登录与拒写 | BLOCKED | `.env` 和进程均未发现独立 Runtime DSN。快照使用测试 owner 只读连接，实际 Runtime 登录及其拒写探针未执行 |
| Bootstrap、Alembic、Checkpoint DDL | SOURCE CONFIRMED | 见下方静态审查。实际 SQL 及受限登录下的执行仍待确认 |
| 测试迁移、迁移后差异比较 | BLOCKED | 负责人已授予有条件许可，实际受限身份与 DDL 边界前置条件尚未通过。没有执行 DDL、变更角色或 ACL |
| Gateway、health/ready、Thread/Run/SSE、落表 | BLOCKED | 尚无符合条件的数据库登录与迁移环境，未启动 Gateway，因此没有相关响应、日志、ID 或写入证据 |
| Docker/Sandbox | BLOCKED | Docker 未获可用环境，宿主机命令执行未用于替代 |

两次模型调用通过独立 Python `urllib.request` 客户端读取本地 `.env`，向 `https://api.openai.com/v1/responses` 发送 JSON，Bearer 头由内存组装。每次请求体小于 4096 字节，`max_output_tokens=64`、`reasoning.effort=none`、`service_tier=default`、`store=false`，25 秒 socket 超时，禁用重定向和代理，零重试、零后台模型调用。文本输入为 `Reply with exactly OK.`。函数输入为 `Call smoke_probe with value OK.`，只声明一个严格 JSON Schema 函数，固定选择该函数且禁用并行工具调用。文本失败或缺少用量时会停止第二次请求。

| 请求 | 输入 Token | 输出 Token | 推理 / 缓存命中 / 缓存写入 Token | 按用量计算 USD |
|---|---:|---:|---:|---:|
| 文本 | 11 | 5 | 0 / 0 / 0 | 0.0000036 |
| 函数 | 128 | 19 | 0 / 0 / 0 | 0.0000223 |
| 合计 | 139 | 24 | 0 / 0 / 0 | 0.0000259 |

每次发送前按本报告已知支出检查 10 USD 额度，并保守预留 0.001 USD。第一次预检可用 10 USD，第二次为 9.9999964 USD，现已知余额为 **9.9999741 USD**。费用以响应 Token 计数和官方单价计算。账户账单及其他会话消费未核对，余额仅覆盖本报告可见的 P2 调用。后续 Gateway 请求需额外核查后台调用数、Token 和总费用上限，直连限额不适用于 Gateway。

数据库快照在仓库外 `C:\Users\Muil\Desktop\MIS_workspace\mis-p2-0b-z9m27spf\pre-migration-catalog.json`，SHA-256 为 `e640cbf81a93becd2a68204135e24824547415e53d060dc4cdeb13269a1a3cc8`。通过 `engine_for(test=True)` 执行 `SET TRANSACTION READ ONLY` 和 `SET LOCAL statement_timeout='10s'`，查询 `pg_namespace`、`pg_class`、`pg_indexes`、`pg_default_acl`，最后 rollback。快照只含目录元数据。实际迁移前应重取快照，迁移后对 `mis`、`knowledge`、`trace`、`public` 的目录内容逐项比较。

- Bootstrap 的 asyncpg engine 与 Alembic 迁移 engine 均有 `postgres_schema` 对应的 `search_path` 路径。对 50 个 migration Python 文件扫描显式业务 schema 引用、建库、建扩展、建 schema、角色及授权 SQL，未发现匹配项。扫描是静态证据，尚未验证运行时生成 SQL、迁移分支或扩展初始化。
- 从 `uv.lock` 下载并验证 SHA-256 的 `langgraph-checkpoint-postgres` 3.1.3 wheel，读取 `langgraph/checkpoint/postgres/base.py` 的迁移列表。其 DDL 使用未限定的 `checkpoint_migrations`、`checkpoints`、`checkpoint_blobs`、`checkpoint_writes`，包括 ALTER TABLE 与三个 CONCURRENTLY 索引。实际位置依赖 psycopg 会话 `search_path=runtime`，并需核查对象所有权和并发索引所需的事务模式。
- ORM 和 Checkpoint 启动路径均可能执行 `CREATE SCHEMA IF NOT EXISTS "runtime"`。测试目录显示 `mis_runtime` 的 runtime schema CREATE 为 true，数据库级 CREATE 为 false。需先用实际身份验证启动所需权限及既有 schema 分支。数据库不存在时 engine 还有建库回退，因此必须核对目标已经存在。未尝试 DDL，暂无失败 SQLSTATE。如果 schema 初始化语句受限，应单独审查可用的预建 schema 启动路径，保持现有授权边界。

下一步需要在本地秘密配置中提供 `DEER_FLOW_TEST_DATABASE_URL`，指向同一独立测试目标并直接以 `mis_runtime` 登录。随后核对 `session_user`、`current_user`、schema 权限和 `mis` 拒写边界。Gateway 的有效模型路由、数据库迁移和 API/SSE 测试仍待执行。持久暂停、重启恢复、Multi-Agent 与完整 P2 验收维持原状态。

## 11. P2-0B Runtime 凭据目标核验（2026-11-09）

| 阶段 | 状态 | 证据 |
|---|---|---|
| A：读取 Runtime 凭据 | PASS | 本地 `.env` 已配置 `DEER_FLOW_TEST_DATABASE_URL`。解析得到直连 Neon hostname，URL 用户为 `mis_runtime`。输出仅含比较布尔值 |
| A：目标核验 | BLOCKED | 与 `MIS_TEST_DATABASE_URL` 的库名和端口相同，hostname 不同，去除 `-pooler` 别名后仍不同。与 `MIS_DATABASE_URL` 的 hostname 亦不同。仅凭 URL 无法证明此 endpoint 属于此前核验并获有条件迁移许可的独立测试目标 |
| A：实际登录、角色继承、业务拒写 | NOT RUN | 目标门槛在建立连接前停止，未向该 endpoint 登录，因此没有实际身份、权限探针或 SQLSTATE |
| B：DeerFlow 版本 | PASS | `git -C ../deer-flow-p2-0a-filtered rev-parse HEAD` 返回 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a` |
| B：运行配置、迁移与回退 | BLOCKED | 现有快照属于此前的测试目标。第 10 节 DDL 源码审查仍适用，需在获准目标重取快照并核对实际配置、所有权、迁移范围和回退对象。没有执行 DDL |
| C：Gateway / Sandbox | BLOCKED | A、B 未通过，未启动 Gateway。无 HTTP、SSE、Thread/Run 或落表结果。Docker/Sandbox 维持 BLOCKED |

实际检查使用 MIS `.venv/Scripts/python.exe`，通过 `dotenv_values` 和 SQLAlchemy `make_url` 在内存比较三组 hostname、port 和 database。测试与开发连接地址均未输出。恢复条件是将 Runtime URL 改为此前测试目标的 `mis_runtime` 登录，或提供新 endpoint 的 Neon 测试分支证据并明确授权范围。

目标核实后，先开启只读事务，检查 `session_user`、`current_user`、角色属性、递归角色成员关系、schema ACL、表和列权限。业务拒写探针计划在独立事务内对已确认的测试业务表执行 `EXPLAIN`（省略 `ANALYZE`），例如 `EXPLAIN DELETE FROM mis.projects WHERE false`，验证规划权限检查并回滚。预期 SQLSTATE `42501`，仅在实际得到该错误后登记。若出现可规划的写入、跨 schema 写权限或特权成员关系，停止并报告。目录权限也须覆盖 INSERT、UPDATE 和 TRUNCATE。

已知累计模型费用仍为 **0.0000259 USD**。本轮模型调用次数为 0。提交前完整 pytest 会调用 MIS 数据库初始化与 Alembic 迁移，当前许可仅覆盖获准测试目标的 DeerFlow `runtime` 迁移，上一轮文档提交豁免仅限当次。当前报告保留在工作区，提交等待本次检查范围确认。

## 12. 独立 Neon 分支目标调整（2026-11-09）

负责人指定 `mis-p2-deerflow-spike` 为 P2-0B 唯一候选目标，原 `test` 分支继续用于 P1/MIS 回归。两个 endpoint 不一致符合新方案，第 11 节的同一 endpoint 要求由 Neon 控制台的分支与 endpoint 绑定核验取代。`MIS_TEST_DATABASE_URL` 保持原配置。迁移许可仅覆盖指定 P2 分支的 `runtime` schema，并受既有登录、权限、DDL 审查和快照门槛约束。

| 检查项 | 状态 | 证据 |
|---|---|---|
| Runtime URL 的 Endpoint ID 提取 | PASS | 从本地 URL hostname 提取 endpoint 标签，去除 `-pooler` 后缀。凭据和完整 URL 未输出 |
| Neon 控制台 Project ID、Branch ID、Endpoint ID、父分支 | BLOCKED | 浏览器打开控制台后停在登录页。本地未发现 Neon 管理 API Key 或 CLI。尚未从控制面核对 Project/Branch/Endpoint 绑定与父分支 |
| 实际 `mis_runtime` 登录与拒写 | NOT RUN | 等待上述控制面核验 |
| 新目标迁移前快照、DDL、Gateway Smoke | BLOCKED | 第 10 节快照属于旧目标。须在已核验的新目标重新取得基线，确认实际身份、DDL 和权限范围后才可迁移 |
| Docker/Sandbox | BLOCKED | 本轮未开展容器验证 |

本轮模型调用 0 次，已知累计费用仍为 0.0000259 USD。负责人已批准本次纯文档提交豁免完整 pytest，因为测试 fixture 会触发 MIS 数据库初始化与 Alembic 迁移。文档提交以 ruff、diff、代码围栏和本地链接检查为准。

## 13. 人工确认分支及实际登录（2026-11-09）

| 检查项 | 状态 | 依据与结果 |
|---|---|---|
| 目标绑定 | PASS | **负责人在 Neon 控制台人工确认**：`mis-p2-deerflow-spike` 属于正确的 MIS 项目，父分支为 `test`，Endpoint 与本地 `DEER_FLOW_TEST_DATABASE_URL` 对应，连接角色选择 `mis_runtime`。未执行控制面自动化核验，未取得实际 Project ID 或 Branch ID |
| 本地目标护栏 | PASS | Runtime URL 用户名为 `mis_runtime`，hostname 属于 Neon，规范化目标区别于开发和 P1 测试连接。固定上游 HEAD 为 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a` |
| 网络与实际登录 | FAIL | TCP 可达。通过 psycopg 使用 `.env` 中的 Runtime URL 尝试登录，两次均返回 `OperationalError`，诊断重试识别到 `no password supplied`，无可用 SQLSTATE。URL 解析后无非空密码，检查的独立 Runtime 密码字段也未配置。未输出任何凭据 |
| 实际身份、角色权限、业务拒写 | NOT RUN | 会话未建立。`session_user`、`current_user`、ACL 及回滚探针均无新证据 |
| 迁移前快照与范围、迁移 | BLOCKED | 第 10 节的旧目标快照不能用于新分支。待实际登录和拒写通过后再取新快照，核验 runtime 的对象、权限及实际 DDL。未执行 SQL 迁移，数据库对象变化为无 |
| Gateway、配置 Hash、HTTP/SSE、落表 | NOT RUN | 前置条件未满足，未生成生效配置、启动日志或 HTTP/SSE 证据 |
| Docker/Sandbox | BLOCKED | 本轮未开展专项验收 |

复现使用 MIS 的 `.venv/Scripts/python.exe`，以 `dotenv_values` 和 `make_url` 从本地文件解析目标，使用 `psycopg.connect(..., connect_timeout=12)` 尝试登录。第二次诊断使用 10 秒连接超时，并用 `socket.create_connection` 单独确认 TCP。异常仅记录类型、预设错误分类和 SQLSTATE。需将带有效 `mis_runtime` 密码的连接串保存到现有本地秘密配置后重试。

本轮模型调用 0 次，已知累计支出 **0.0000259 USD**。本次只有报告变更，沿用本轮 P2-0B 纯文档检查口径。完整 pytest 会运行 MIS 初始化和 Alembic 迁移，未执行。

续跑复核仍沿用上表的负责人 Neon 控制台人工确认。重新读取 `.env` 后，Runtime URL 的 endpoint 标签和 `mis_runtime` 用户名匹配，但密码字段仍为空。实际连接再次返回 `OperationalError: no password supplied`，无可用 SQLSTATE。认证结果为 FAIL，阶段 A 后续权限与拒写探针为 NOT RUN，迁移与 Gateway Smoke 为 BLOCKED。本轮无数据库对象变化、有效运行配置 Hash 或新增模型费用。

## 14. 更新凭据后的身份护栏（2026-11-14）

本地更新的 `DEER_FLOW_TEST_DATABASE_URL` 使用 `postgresql+psycopg` 格式，密码字段已存在，Endpoint 与负责人确认的 P2 分支匹配。但解析的用户名为 `neondb_owner`，阶段 A 的受限身份护栏为 FAIL。检查在连接前停止，实际登录、拒写探针、迁移及 Gateway Smoke 为 NOT RUN，P2-0B 继续 BLOCKED。需从 Neon Connect 选择 `mis_runtime` 并使用该角色的有效凭据更新本地配置。

检查仅输出匹配布尔值及非秘密角色名，未输出连接串或密码。SQLAlchemy URL 可保留 `postgresql+psycopg`，直连 psycopg 时在内存规范化 scheme。模型调用次数为 0，已知累计费用仍为 0.0000259 USD。报告检查采用既有纯文档豁免，完整 pytest 的 MIS 初始化/迁移 fixture 未运行。

## 15. 受限身份通过与 schema bootstrap 权限停止（2026-11-14）

| 项目 | 状态 | 实际证据 |
|---|---|---|
| 登录与角色 | PASS | 新 P2 目标登录成功，`session_user=current_user=mis_runtime`。LOGIN=true，superuser/CREATEDB/CREATEROLE/BYPASSRLS/REPLICATION=false，INHERIT=true。无其他角色成员关系，数据库 CREATE=false |
| schema 边界 | PASS | runtime owner=mis_admin，USAGE/CREATE=true。mis USAGE=true、CREATE=false，knowledge/cache 均无 USAGE/CREATE，trace/public USAGE=true、CREATE=false |
| 业务表权限 | PASS | mis 10 张普通表，表级 INSERT/UPDATE/DELETE/TRUNCATE/TRIGGER 和列级 INSERT/UPDATE 的可写表计数为 0 |
| 回滚拒写探针 | PASS | 对 mis.projects 分别执行 EXPLAIN DELETE、UPDATE 和 INSERT SELECT，均返回 SQLSTATE `42501`，每次 rollback。均未使用 ANALYZE，因此没有执行业务 DML |
| 新目标迁移前快照 | PASS | runtime 当前无关系。已保存 schema owner/ACL、表与其他关系、索引、列定义及默认权限 |
| 上游 schema 初始化语句 | FAIL | 实际受限身份执行 `CREATE SCHEMA IF NOT EXISTS "runtime"` 返回 `InsufficientPrivilege`，SQLSTATE `42501`，涉及 runtime。事务已回滚 |
| 后续 app / Checkpoint 迁移 | BLOCKED | 已到达约定的 DDL 权限停止条件 |
| Gateway health/readiness、Thread/Run/SSE | NOT RUN | 等待限定权限下的启动方案 |
| Docker/Sandbox | BLOCKED | 专项环境仍缺失 |

快照路径 `C:\Users\Muil\Desktop\MIS_workspace\mis-p2-runtime-8ibko0g6\pre-migration.json`，SHA-256 `3d7eb47f9e54c920d752e1253e32f7b6a0dc97a49786736af2f3a6a98280ef68`。它来自实际 Runtime 身份的只读事务，查询 pg_namespace、pg_class、pg_indexes、pg_attribute/pg_attrdef 和 pg_default_acl 后 rollback。数据库连接格式在内存转换为 libpq 可接受的 `postgresql://`。

拒写命令如下，每条置于单独事务并回滚，statement_timeout 为 5 秒。

```sql
EXPLAIN DELETE FROM mis.projects WHERE false;
EXPLAIN UPDATE mis.projects SET id=id WHERE false;
EXPLAIN INSERT INTO mis.projects (id)
SELECT id FROM mis.projects WHERE false;
```

固定 commit 仍为 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`。`persistence/engine.py:259–273` 在 bootstrap_schema 之前执行 schema 创建，Checkpoint 的 `persistence/postgres_schema.py:create_schema_sql` 也生成同一语句。实际重现说明现有 schema 并未避免这条语句的权限错误。只授予 runtime schema CREATE 不足以通过该启动步骤。

最小修正方向需负责人审核。优先核实官方扩展是否允许复用预建 schema 并跳过 schema 创建，让初始化/迁移与运行身份分别承担权限。若固定版本缺少该路径，再评估薄启动适配方案及其审计边界。直接授予数据库 CREATE 会扩大到其他 schema 的创建能力，超出当前授权，本次未实施。schema owner、角色与 ACL 均未调整。所有已尝试事务均已回滚，未形成迁移对象或业务数据变更。

本轮实际模型调用 0 次，已知 P2 累计费用仍为 **0.0000259 USD**。未生成 Gateway 生效配置或配置 Hash。完整 pytest 按纯文档范围豁免，因 fixture 会初始化 MIS schema 并迁移。ruff、diff、文档检查作为本次报告提交门槛。

## 16. P2 恢复开发与最小 HTTP Adapter（2026-11-15）

负责人本轮批准独立 P2 分支的 `mis_runtime` 数据库级 CREATE，并授权最小 Adapter 开发及 Mock HTTP 测试。此前文档提交 `55487bc`、`99dd1c5`、`5758258`、`3e58061`、`9899450` 已安全推送到 `origin/feat/p2-deerflow-integration`。P1 最终人工评审记录仍待确认。

### 16.1 Gateway 与数据库实际结果

| 检查 | 状态 | 证据 |
|---|---|---|
| 实际身份与新增授权 | PASS | `current_user=session_user=mis_runtime`，数据库 CREATE=true。superuser/CREATEDB/CREATEROLE/BYPASSRLS 均 false，无其他角色成员关系 |
| 业务拒写 | PASS | 新一轮 INSERT、UPDATE、DELETE 的 EXPLAIN 探针均返回 `42501`，逐条 rollback |
| 固定上游 | PASS | Git checkout HEAD 仍为 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`。执行环境来自同 commit 的仓库外完整源码存档，锁文件及 engine/bootstrap/schema helper/Alembic env/Gateway app/deps 共 8 个关键文件与 Git checkout 比较一致（忽略 CRLF 差异） |
| 独立依赖环境 | PASS | 在源码存档的 backend 执行 `uv sync --locked --all-packages --extra postgres --no-dev`，Python 3.12.16。依赖安装于其独立 `.venv`。上游核心源码保持原文件 |
| ORM 初始化尝试 | FAIL | 官方 `init_engine_from_config(DatabaseConfig(...))` 在 bootstrap 空库 create_all 路径尝试创建 `managed_subagents` 时返回 `ProgrammingError / InsufficientPrivilegeError`，SQLSTATE `42501`，错误为 `permission denied for schema public`。依约立即停止后续 DDL |
| 连接诊断 | PASS | psycopg、asyncpg 及 SQLAlchemy asyncpg 均可用受限身份建立连接。首次初始化还遇到无 SQLSTATE 的 OSError，连接诊断成功后作一次重试得到上述确定性权限错误 |
| 生效 search_path | FAIL | 只读连接以官方 `build_asyncpg_connect_args('runtime')` 构造参数，实际 `current_schema()` 为 public，`current_setting('search_path')` 为 `"$user", public`。期望值为 runtime。原因尚未确定，不能据源码中存在 server_settings 推断实际隔离成功 |
| 前后数据库比较 | PASS | schema/ACL、对象、列、索引和默认权限快照逐项相等，runtime 仍无关系，mis 业务数据逐表摘要相等 |
| Gateway health/readiness、Thread/Run、SSE | BLOCKED | 初始化遇 public 权限边界，未启动 Gateway。未取得 HTTP、运行状态、Token 或 Checkpoint 落表证据 |
| Docker/Sandbox | BLOCKED | 未执行无隔离的宿主机 Agent 工具。无 Docker 最小 Agent 路径的安全验证仍待完成 |

新快照位于仓库外 `C:\Users\Muil\Desktop\MIS_workspace\mis-p2-gateway-evidence\before.json`、`after.json`，二者 SHA-256 均为 `ecaf4a23abb997fde0c193fbdfb4cdf0e187637023ba1941590d7f0dddd265ab`。查询定义为同目录 `queries.json`，包含 schema owner/ACL、关系、列、索引和默认权限。mis 数据只读转换为 JSON 后排序计算逐表 Hash，报告仅登记是否相等。

实际复现命令如下。迁移脚本位于仓库外，读取 MIS `.env` 后仅在内存处理凭据，关闭 SQL 日志，捕获并脱敏异常。它调用固定上游公开初始化入口，finally 关闭 engine。

```powershell
# 固定源码存档的 backend 目录
& $env:LOCALAPPDATA/Microsoft/WinGet/Links/uv.exe sync --locked --all-packages --extra postgres --no-dev
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/migrate.py
```

此次初始化参数为 `backend=postgres`、`postgres_schema=runtime`、连接用户 mis_runtime。为 asyncpg 使用秘密 URL 的 `ssl=require` 参数，移除 psycopg 专用的 sslmode/channel_binding 查询参数。此转换仅用于独立初始化进程，成功连通。没有产生 Gateway 生效配置及配置 Hash。SQLAlchemy/asyncpg 官方 schema 设置实际未达到期望，这是当前阻塞的具体复现条件。错误发生后无权限扩展、核心补丁或 owner 运行尝试。后续需先通过只读连接找出 search_path 未生效原因，再由负责人确认限定范围的修正方案。

脱敏迁移配置的规范化 JSON 已保存在上述证据目录的 `migration-settings.json`，包含 backend、postgres_schema、driver、ssl、role 和 Endpoint ID。SHA-256 为 `6a0e69ea70e444f4f97370ca3ea8be47f16c27c83c4a0adc5073022e6c09449b`，不包含密码或完整 URL。`migrate.py` 的 SHA-256 为 `2d7ea18e21ac42d11357a50679be8234c8278224f54f4704d3bd4d905159e17f`。追加只读诊断显示 pg_settings 中 search_path 的 source 为 default，pg_db_role_setting 没有适用的 search_path 配置。尚不能据此确定连接参数未生效的原因。

本轮真实模型调用 **0**，费用 **0 USD**，已知 P2 累计 **0.0000259 USD / 10 USD**，已知余额 **9.9999741 USD**。其他会话消费和账户账单仍未核对。

### 16.2 最小 Adapter

新增 `src/mis/adapters/deerflow.py`、`src/mis/adapters/__init__.py` 和 `tests/test_deerflow_adapter.py`，pyproject/uv.lock 新增 `httpx>=0.28,<0.29`，本次锁定 0.28.1。P1 业务模型沿用现状。Adapter 独立依赖官方 Thread/Run HTTP 接口，未依赖上游 Python 内部执行器。

| 接口 | 行为 |
|---|---|
| `DeerFlowClient(base_url, token=..., timeout=...)` | 同步 HTTP，Bearer 凭据，禁止重定向和环境代理，零自动重试，可注入 MockTransport |
| `create_thread(project_id, task_id, thread_id)` | 由 MIS 三个 ID 生成稳定 UUID，POST /api/threads，校验返回的 thread ID 与 MIS metadata |
| `start_run(binding, run_id, messages, idempotency_key=...)` | POST /api/threads/{id}/runs，显式幂等键和 MIS 关联 metadata，返回 RunBinding 与状态 |
| `get_run(binding)` | 校验 thread/run/metadata 一致性，再将上游状态转换为 MIS 状态 |
| `cancel_run(binding, wait=False)` | 请求 interrupt 取消，之后由 get_run 对账实际终态 |
| `stream_events(binding, max_seconds=..., max_event_bytes=...)` | 观察已有 Run SSE，解析多行 data，保留原 event/data/id，检查事件字节和时长边界及截断 |

ThreadBinding/RunBinding 是可序列化的 Adapter 传输记录，建立 project/task/MIS thread/run 与上游 ID 的对应关系，调用方应在后续操作前持久保存它们。本版没有映射数据库表或持久化接入，不能保证单靠此客户端跨进程恢复全部映射。后续持久化应遵循独立 RunRef 与业务存储边界。

状态转换为 pending→queued、running→running、success→completed、error/timeout→failed。`interrupted` 可能同时代表取消或等待，保守映射 unknown，保留 raw 状态供暂停点/问题对账。SSE `end` 转为 stream.closed，业务终态仍须通过 get_run 确认。未知事件为 runtime.event。错误保留 HTTP 状态及内部原始 detail，异常文本仅含安全摘要。raw 字段可能包含私有资料，BFF 暴露前需过滤。

Mock 测试覆盖稳定 Thread 映射、返回关联冲突、跨 Client 的幂等键复用、误用 key、超时和网络错误零重试、取消状态对账、SSE 多行/注释/未知/错误/截断/大小/期限/关闭，以及重定向和非法 Header。独立运行 **21 passed**，执行命令 `uv run pytest tests/test_deerflow_adapter.py -q`。这些结果来自 Mock HTTP，真实 Gateway 兼容性待阻塞解除后验收。

完整回归已获负责人明确批准使用原 P1 测试分支，执行结果在本节交付检查中登记。尚未完成的 P2 项包括真实 Gateway Thread/Run/SSE、runtime 落表与持久暂停/重启恢复、映射持久化、角色与 Context 保真、结构化产物业务幂等写入、Memory 隔离/候选复用、预算截停、C1 观测及 Sandbox 隔离。

交付检查实际执行 `uv run pytest`，结果 **147 passed in 376.50s**，使用原 P1/MIS 测试目标，与 P2 分支分离。`uv run ruff check .`、`uv run ruff format --check .`（56 files already formatted）、`uv run python -m mis.schemas.export --check`、diff 与文档代码围栏/本地链接检查均 PASS。本轮代码检查通过不改变上表的 Gateway 与迁移阻塞状态。

## 17. Direct Connection 的 search_path 对照定位（2026-11-15）

负责人在 Neon 控制台人工确认 P2 分支 pooling 关闭、数据库 neondb、角色 mis_runtime、Host 不带 -pooler。本地秘密 URL 的 Host、数据库和角色与该确认逐项匹配。本轮未重新调查连接池，未执行新 DDL 或真实模型请求。

诊断脚本 `C:\Users\Muil\Desktop\MIS_workspace\mis-p2-gateway-evidence\diagnose_search_path.py` 在固定上游独立环境执行。它每次建立新连接，查询 `current_user`、`session_user`、`current_schema()`、`current_setting('search_path')` 及 `pg_settings.source`。结果写入同目录 `search-path-diagnostics.json`，用户名均为 mis_runtime。

| 新连接方式 | current_schema / search_path / source | 状态 |
|---|---|---|
| 原生 asyncpg，server_settings.search_path=runtime | public / `"$user", public` / default | FAIL |
| SQLAlchemy asyncpg，官方 build_asyncpg_connect_args(runtime) | public / `"$user", public` / default | FAIL |
| psycopg，官方 dsn_with_search_path(runtime) 生成 options | runtime / runtime / client | PASS |
| 原生 asyncpg，server_settings.options=`-c search_path=runtime` | runtime / runtime / client | PASS |
| SQLAlchemy asyncpg，server_settings.options=`-c search_path=runtime` | runtime / runtime / client | PASS |
| 三种连接在只读事务内 SET LOCAL search_path=runtime | runtime / runtime / session | PASS |

官方 helper 实际返回 `{'server_settings': {'search_path': 'runtime'}}`。SQLAlchemy `do_connect` 只读观察回调确认该字典已传给驱动，Host/数据库/角色匹配，ssl=require。未发现 SQLAlchemy 层丢弃或覆盖参数的证据。原生 asyncpg 复现同一差异，问题位于命名启动 GUC 与 options 两种格式在 asyncpg/Neon 握手路径中的处理。传参格式的差异已经重现，尚未取得网络协议跟踪来进一步区分驱动发送与 Neon 接收环节。事务内显式设置有效，说明角色具备设置此会话参数的能力。

### 17.1 最小持久配置方案，待批准

固定 DeerFlow 的 DatabaseConfig 没有通用 asyncpg connect_args 覆盖入口，而官方 helper 采用上述未生效的命名 GUC。建议仅在已确认的 P2 分支，以 mis_runtime 自身修改该角色在 neondb 的会话默认值。

```sql
ALTER ROLE mis_runtime IN DATABASE neondb SET search_path = runtime;
-- 回退，仅在需要时单独批准后执行
ALTER ROLE mis_runtime IN DATABASE neondb RESET search_path;
```

该变更的目标是角色与数据库组合的新会话默认值，不改变对象 ACL 或角色特权。执行前需保存适用的 pg_db_role_setting。新会话生效及角色对自身默认值的修改能力有 PostgreSQL 17 官方说明，实际修复后必须对原生 asyncpg、ORM、Alembic 参数路径和 psycopg Checkpoint/Store 逐一验证 runtime，再进行限定迁移。此前许可只覆盖 runtime schema DDL，本轮已请求明确批准该持久角色配置，当前未执行。[PostgreSQL ALTER ROLE](https://www.postgresql.org/docs/17/sql-alterrole.html)

### 17.2 Gateway 候选配置离线检查

仓库外 `mis-p2-gateway-evidence/gateway.yaml` 已准备，SHA-256 `a01ab442d11e79a3eea46bb3c451858ed558643180d5568b509f42357f959817`，秘密仅为环境变量引用。ORM 使用 asyncpg 的 TLS URL，旧 checkpointer 段使用独立 psycopg DSN，二者同一目标且 postgres_schema=runtime。候选配置尚未用于启动。

`validate_gateway_config.py` 离线构造上游 AppConfig、ChatOpenAI 和 RBAC provider，PASS。实际模型为 gpt-6-luna，use_responses_api=true、output_version=responses/v1、reasoning_effort=none、max_retries=0。工具/Sandbox/Skill 在所有配置角色下均拒绝，sandbox 使用 AIO provider，allow_host_bash=false、prewarm=false，memory/title/suggestions/summarization/scheduler 关闭。单次输出上限64、recursion_limit=3。完整 Agent 装配及后台调用总数仍须启动前核验。配置检查初稿曾发现 RBAC deny 类型和 reasoning 配置被默认策略移除，两项均通过正式配置字段修正并重新验证，没有改动核心工厂。

Gateway 迁移和真实 Smoke 继续 BLOCKED，直到角色配置获准且全部实际连接的 schema 复核通过。Docker/Sandbox 专项保持 BLOCKED。累计真实模型费用仍为 **0.0000259 USD / 10 USD**。

## 18. 获准角色默认值修复与 runtime 初始化（2026-11-15）

本节续接第 17 节，保留此前失败记录。负责人明确批准仅在已人工确认的 `mis-p2-deerflow-spike` 分支，以 `mis_runtime` 自身设置该角色在 `neondb` 的默认 search_path。未使用 owner 运行，未新增分支，未修改 MIS_TEST_DATABASE_URL、MIS 业务契约或 DeerFlow 核心。

### 18.1 已执行的修复与迁移

执行前已保存适用的 pg_db_role_setting 至仓库外证据目录 `mis-p2-gateway-evidence/role-settings-before.json`，结果为空。实际执行并提交：

```sql
ALTER ROLE mis_runtime IN DATABASE neondb SET search_path = runtime;
```

新连接复验 `current_user=session_user=mis_runtime`、`current_database()=neondb`、`current_schema()=runtime`、`search_path=runtime`。原生 asyncpg 和 SQLAlchemy 使用官方命名 startup GUC 的新连接均为 runtime，pg_settings.source 为 `database user`；psycopg 使用官方 options 的新连接为 runtime，source 为 `client`。角色默认记录为 `search_path=runtime`。第 17 节的启动参数格式差异仍成立，本次通过已获准的角色默认值解决，不声称已修复驱动或 Neon 的根因。

| 检查 | 状态 | 实际结果 |
|---|---|---|
| 固定版本与身份 | PASS | 上游 Git HEAD 为 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`；数据库实际登录身份始终为 mis_runtime |
| ORM / Alembic 初始化 | PASS | 官方 init_engine_from_config 返回成功；runtime 中 41 张表，alembic_version 为 `0048_extension_execution_leases`。空库路径是 create_all + stamp head，不能当作已有历史库升级验证 |
| Alembic 参数路径 | SOURCE CONFIRMED | migrations/env.py 的独立 async engine 使用同一 build_asyncpg_connect_args(schema)。同参数新连接已实测为 runtime；空库路径未逐条执行历史 revision upgrade |
| Checkpoint / Store setup | PASS | 官方 PostgreSQL pool 新连接身份为 mis_runtime、schema 为 runtime；make_checkpointer / make_store 分别完成 AsyncPostgresSaver、AsyncPostgresStore setup。checkpoint_migrations 最大版本 9，store_migrations 最大版本 3 |
| 实际对象位置 | PASS | 最终 runtime 共 47 张普通表，表 owner 均 mis_runtime；额外 6 表为 checkpoint_blobs、checkpoint_migrations、checkpoint_writes、checkpoints、store、store_migrations。没有 SQLite 或内存模式替代 |
| 越界结构与数据检查 | PASS | 前后 mis、knowledge、trace、public 的 schema owner/ACL、关系、列、索引均相等；默认 ACL 相等；mis 各业务表数据摘要相等 |
| Checkpoint 写入、持久暂停及重启恢复 | NOT RUN | setup 成功只证明初始化，不证明实际 Run checkpoint 或恢复成功 |

本轮复用第 16 节实际权限与拒写证据，没有扩大角色特权或 schema ACL。数据库级 CREATE 属于此前单独批准的权限，技术上仍允许创建其他 schema，不能描述为数据库自身已将全部 DDL 硬限制在 runtime；本次执行与快照检查均限定在获准范围。runtime schema 原有 owner 未改动。

本轮使用较短路径的官方 Git checkout `C:\Users\Muil\Desktop\MIS_workspace\deer-flow-p2-0a-filtered\backend`，独立 Python 3.12 环境按官方锁文件安装。实际命令依次为：

```powershell
# 在上述 backend 目录执行；脚本只在进程内读取本地秘密配置
& $env:LOCALAPPDATA/Microsoft/WinGet/Links/uv.exe sync --locked --all-packages --extra postgres --no-dev
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/diagnose_search_path.py
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/migrate.py
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/setup_checkpoint.py
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/validate_gateway_config.py
```

迁移输出摘要为 `ORM_MIGRATION_PASS`。Checkpoint 输出摘要为 `checkpoint_pool_identity: mis_runtime/runtime`、`checkpoint_setup AsyncPostgresSaver PASS`、`store_setup AsyncPostgresStore PASS`。Windows 默认 Proactor 事件循环曾导致 psycopg 异步连接不兼容及 pool timeout；独立 setup 脚本改用 WindowsSelectorEventLoopPolicy 后通过，没有修改上游。后续 Gateway 启动进程也须采用兼容的事件循环，不能仅据 setup 成功假定默认 uvicorn 命令可用。

迁移前 `before.json` SHA-256 为 `ecaf4a23abb997fde0c193fbdfb4cdf0e187637023ba1941590d7f0dddd265ab`；最终 `after-checkpoint-store.json` 为 `c6df898145ff4a182e8d8b001a68c13fb0a3033e70088d07e91d071380a61253`，均位于仓库外 `C:\Users\Muil\Desktop\MIS_workspace\mis-p2-gateway-evidence`。快照包含 schema、对象/ACL、列、索引、默认 ACL 和业务数据摘要；未提交或公开其中的业务数据。必要回退须单独审核，不自动 DROP 表；角色默认值的同范围 RESET 方案见第 17 节。

### 18.2 Gateway 本机导入阻塞

| 检查 | 状态 | 实际结果 |
|---|---|---|
| 模型及 RBAC 配置构造 | PASS | 第 17.2 节的离线配置检查通过，Responses API、reasoning none、零自动重试、工具/技能/Sandbox 拒绝策略不变 |
| 完整 Agent 装配与 Gateway app 导入 | FAIL | 官方 skillscan/orchestrator.py 加载先出现 OSError errno 9，随后该路径不存在；正常 git restore 恢复一次后复现。直接导入 app.gateway.app 报 ModuleNotFoundError: deerflow.skills.skillscan.orchestrator |
| Gateway health / readiness | BLOCKED | app 无法导入，未取得服务启动或 HTTP 健康响应 |
| 实际 Thread/Run、SSE、终止事件、模型返回 | NOT RUN | 未发送 API 请求，无响应或 Run ID 可登记 |
| 无 Docker 最小 Agent 安全装配 | BLOCKED | 完整装配尚未通过，未执行宿主机工具，未调用真实模型 |
| Docker/Sandbox 专项 | BLOCKED | 环境前置条件仍未解决 |

上游 checkout 的 HEAD 固定，但工作树目前将 `backend/packages/harness/deerflow/skills/skillscan/orchestrator.py` 显示为删除；因此不能声称运行源码工作树完整。该文件在正常恢复后再次消失，原因尚未确定，不能归因为已证实的杀毒软件行为。没有建立替代模块、关闭安全软件、绕过扫描或修补核心。须先查明文件不可读/消失原因并恢复完整官方源码，才能继续 Gateway 验证。

候选 gateway.yaml SHA-256 仍为 `a01ab442d11e79a3eea46bb3c451858ed558643180d5568b509f42357f959817`，含环境变量引用而无密钥。这是已构造验证的候选配置 Hash，不是成功运行 Gateway 的生效证据。恢复后先检查完整 Agent 装配的工具清单为空、后台调用受限及 Selector 事件循环，再进行 health/readiness、独立客户端最小 Thread/Run/SSE 和实际 checkpoint 落表；未批准开展后续 P2 业务任务。

本轮真实模型调用 **0**，新增 Token **0**、费用 **0 USD**；已知累计仍为 **0.0000259 USD / 10 USD**，已知余额 **9.9999741 USD**。没有重试模型或后台模型调用；其他会话消费和服务账单仍未知。最小 Adapter 维持第 16 节已推送版本，未新增代码。P1 最终人工评审记录仍待确认。

本次仅修改本报告及文档索引，沿用负责人批准的纯文档完整 pytest 豁免，避免再次触发 MIS 初始化/迁移 fixture；既有 Adapter 完整回归为第 16 节的 147 passed。本次 `uv run ruff check .`、`git diff --check` 及两份文档的代码围栏/本地链接检查均 PASS。推送前 fetch 确认远端无新增提交。

## 19. 官方源码恢复与真实 Gateway Smoke（2026-11-15）

负责人报告此前官方文件被火绒隔离，并已自行暂时关闭火绒。本轮没有操作安全软件、添加排除项或执行全仓库 reset。仅从原 checkout 的固定 commit 恢复缺失文件。告警原因依据负责人说明，未获取火绒检测名称、隔离记录或独立恶意样本分析，因此不将“误报”写为已自动化证实的安全结论。后续恢复防护及处理误隔离仍需负责人复核。

### 19.1 源码完整性与启动配置

| 检查 | 状态 | 证据 |
|---|---|---|
| 固定 HEAD | PASS | `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`，没有升级 |
| 单文件恢复 | PASS | `backend/packages/harness/deerflow/skills/skillscan/orchestrator.py` 恢复后和 Smoke 完成后 Git Blob SHA 均为 `e20ac016fe575f7869b224a9939ff15ba77efba5` |
| 其他源码变更 | PASS | 恢复后及测试结束 `git status --short` 均为空；未发现其他工作树差异。这不是全面安全审计 |
| 完整 Agent 装配 | PASS | 实际 descriptor.tools=[]、enabled_skills=[]；RBAC 所有配置角色均拒绝 tools/sandbox/skills。保留 AIO Provider、allow_host_bash=false、prewarm=false，没有启用宿主机执行或未知 Skill |
| 官方模型路由 | PASS | 模型 gpt-6-luna；root_client.base_url 为官方默认 https://api.openai.com/v1/，没有自定义 base_url；use_responses_api=true、output_version=responses/v1、配置 reasoning_effort=none |

恢复命令在 `C:\Users\Muil\Desktop\MIS_workspace\deer-flow-p2-0a-filtered` 执行：

```powershell
git restore --source=58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a -- backend/packages/harness/deerflow/skills/skillscan/orchestrator.py
git hash-object --path=backend/packages/harness/deerflow/skills/skillscan/orchestrator.py backend/packages/harness/deerflow/skills/skillscan/orchestrator.py
git status --short
```

首次完整装配已越过旧的模块导入错误，但发现数据库 URL 的 `ssl=require` 被官方同步 agent/skill 存储路径复用，psycopg 不接受此参数。实际异常链为：

```text
assemble_lead_agent -> get_enabled_skills_for_config -> require_unenrolled
  -> sqlalchemy.create_engine(database.app_sync_sqlalchemy_url)
  -> psycopg.ProgrammingError: invalid connection option "ssl"
  -> HostCapabilityError: UNAVAILABLE: Cannot verify durable skill enrollment
```

仅调整仓库外的预检/启动脚本：ORM URL 在内存中省略驱动专用查询参数，进程设置 `PGSSLMODE=require`，供 asyncpg 与 psycopg 同时使用；Checkpoint DSN 仍保留其 libpq 参数。没有修改 `.env`、连接目标、角色或上游工厂。重新装配通过。首次外置启动器还因脚本目录不含 backend/app 而报 `ModuleNotFoundError: app`；启动器显式将当前 backend 加入 sys.path 后通过，不涉及重装。

启动器采用 WindowsSelectorEventLoopPolicy，在 `asyncio.run()` 中运行 `uvicorn.Server.serve()`，仅监听 `127.0.0.1:18001`、单 worker，不启动 Next.js。没有主动重新运行 migrate.py 或 setup_checkpoint.py。官方 lifespan 必然调用 bootstrap/setup，启动日志显示已有 revision `0048_extension_execution_leases` 对齐同一个 head，前后结构快照完全一致，没有实际版本升级或新增对象。stream_bridge 为单进程 memory 传输，与 PostgreSQL Checkpoint/Store 的持久化选择不同，不是数据库静默回退。

### 19.2 HTTP、认证与 Adapter

```json
GET /health
200 {"status":"healthy","service":"deer-flow-gateway"}
GET /health/ready
200 {"status":"ready","service":"deer-flow-gateway","database":"ok","checkpointer":"ok","stream_bridge":"not_configured","provisioner":"not_configured"}
```

未带认证的 Adapter POST /api/threads 实际返回 **403**：`CSRF token missing. Include X-CSRF-Token header.`。保留该 FAIL 作为与 Mock 环境的差异，没有关闭认证、伪造 Bearer 或绕过 CSRF。随后通过官方 `/api/v1/auth/register` 建立普通测试用户，使用会话与正常 CSRF cookie/header 签发一天有效的 PAT，scope 仅 threads:read/write、runs:create/read/cancel。密码随机生成，密码、会话与 PAT 只在客户端进程内保存，没有打印或提交。每次测试 finally 均撤销 PAT（HTTP 200）并 logout；没有创建 admin、授予数据库权限或更改业务身份。

MIS Adapter 的 create_thread 在有效 PAT 下 **PASS**。新增 `get_thread(binding)`，GET 官方 Thread 接口后校验 thread_id 及全部 MIS 关联 metadata，返回原始字段；冲突保持安全异常摘要与内部 raw 信息。补充匹配、ID 冲突、metadata 冲突/缺失四项 Mock 测试，独立 Adapter 共 **25 passed**。P1 模型和数据库契约未变；调用方仍负责映射持久化和凭据管理。无 PAT 的客户端不自动注册用户、获取 cookie 或重试。最终只读 SQL 确认本轮 3 个测试 PAT 共 3 个已撤销；Runtime 无其他角色成员关系，受检 mis/knowledge/trace/public 普通表的 INSERT/UPDATE/DELETE/TRUNCATE 可写表计数为 0。

### 19.3 真实 Run 的前置限制及首次失败

复核发现 OpenAI SDK 的 max_retries=0 不会自动关闭 DeerFlow 的 LLMErrorHandlingMiddleware 重试。本轮在仓库外候选配置中增加 `llm_call.retry_max_attempts=1`、max_concurrent_calls=1，并使用官方 `extensions.middlewares` 入口加载本地 Smoke 专用 `p2_budget_guard:P2BudgetGuard`。该扩展只做模型入口检查与计数，不含 Skill 或代码执行工具，不修改上游执行引擎，也未作为 MIS 产品功能加入。

限制包括：进程共享锁下最多准入 1 次模型 handler；拒绝工具、非纯文本、多于 20 条消息、结构化输出及输出上限覆盖；要求 gpt-6-luna / Responses API / SDK 零重试 / max_tokens=64；消息 JSON 大小不超过 60000 字节，另预留 4096 Token 角色/协议余量。以保守输入上界 64096、输出 64 和已确认单价，调用前预留 **0.0064416 USD**，低于已知余额 9.9999741 USD。该输入界限针对本次无媒体/工具的文本请求，不是对任意多模态计费的通用保证。离线假 handler 验证大输入、工具、非文本均拒绝，首次准入及重复准入拒绝通过，没有产生真实调用。原 token_budget Middleware 仍保留，但其提示/用量反馈没有被当作单次费用硬限制。

第一次 Run 配置 recursion_limit=3，实际在模型前到达步数上限：

```text
Run dbc9aedf-9cf4-43e3-95ba-1820b2faf209
GraphRecursionError: Recursion limit of 3 reached without hitting a stop condition.
status=error; stop_reason=recursion_capped; llm_call_count=0
input_tokens=0; output_tokens=0
```

该次 Run 为 **FAIL**，SSE error/end 和 Adapter failed 映射均可观察；没有模型重试或费用。离线编译图确认包括 start/end 共 28 个节点，多个 before/after Middleware 各占图步数。随后明确将单次图上限设为 40（配置与请求一致），保持进程最多 1 次真实模型调用不变，再发起一个受控 Run；不是自动重试模型。

### 19.4 成功的真实 Run 与 SSE

独立 Python 客户端用 Adapter 验证 Thread，使用官方 HTTP Run 创建接口显式指定测试 context，再通过 Adapter 观察 SSE、查询 Run 和 Thread。没有为单次 Spike 扩大 Adapter 的通用配置传递接口。实际请求如下，Bearer 凭据已省略：

```json
POST /api/threads/19822a2d-536e-5921-9a43-d8f2bd26f9e6/runs
Idempotency-Key: mis-p2-smoke-20261115-bounded-once
{
  "assistant_id":"lead_agent",
  "input":{"messages":[{"type":"human","content":"Reply with exactly OK. Do not invoke tools."}]},
  "metadata":{"mis_project_id":"p2-0b-smoke","mis_task_id":"gateway-http","mis_thread_id":"smoke-20261115-6882bef9","mis_run_id":"smoke-run-20261115"},
  "config":{"recursion_limit":40},
  "context":{"model_name":"gpt-6-luna","thinking_enabled":false,"subagent_enabled":false},
  "multitask_strategy":"reject"
}
```

HTTP 200 返回 run_id=`e5efe3fa-2d15-442f-be48-c25438b2540d`、同一 thread_id、pending 及关联 metadata。GET Run 最终为 success，Adapter 映射 completed，stop_reason=null。模型真实返回文本 **OK**，response.status=completed、service_tier=default、model/model_name=gpt-6-luna；API 没有返回带日期的独立模型快照版本，不能自行补写。

SSE HTTP 200，实际事件依次为 metadata、6 个 values、end；Adapter 映射 run.updated、6 个 runtime.event、stream.closed。原事件名和 data/id 保存在 raw 字段。此次默认 values 流验证的是图状态快照流，不是逐 Token 流或断线重放。业务终态通过 GET Run 确认，没有把 end 单独当作任务成功。最终 Thread state 含用户输入与模型 OK，tool_calls、invalid_tool_calls、skill_context、background_tasks 均为空。进程准入计数 1，实际请求消息 JSON 为 14690 字节；Run llm_call_count=1、subagent_tokens=0、middleware_tokens=0，无后台模型调用证据，也没有重试日志。

### 19.5 实际落表、范围与费用

| 项目 | 状态 | 证据 |
|---|---|---|
| Gateway 导入、独立启动与 health/readiness | PASS | 两轮独立启动均可达健康接口；最终采用 Selector 事件循环 |
| Thread 创建、查询与真实契约 | PASS | PAT 身份下 ID/metadata 校验通过，GET 返回 materialized state；凭据已撤销 |
| 成功 Run、终态与 SSE | PASS | 上述真实 ID、success/completed、metadata/values/end 事件及 OK |
| PostgreSQL Checkpoint 实际写入及同进程读回 | PASS | 成功 Thread 在 runtime.checkpoints 有 29 条、checkpoint_writes 34 条、checkpoint_blobs 9 条；Thread API 读回模型消息 |
| Run 与 Thread 记录 | PASS | 成功 Thread 的 runtime.threads_meta=1、runs=1、run_events=6、run_event_thread_seq=1 |
| schema、权限及业务数据边界 | PASS | Gateway 前后全部受检 schema/对象/列/索引/default ACL 完全相等，mis 业务数据摘要相等；仍为 47 张 runtime 表。身份 current_user=session_user=mis_runtime，schema/search_path=runtime；superuser/CREATEDB/CREATEROLE/BYPASSRLS/REPLICATION 均 false |
| 持久暂停、进程重启后恢复与重复恢复 | NOT RUN | 本轮没有发起暂停或重启恢复流程；之前启动切换不构成 Run 恢复验证 |
| Docker/Sandbox 隔离专项 | BLOCKED | 没有执行 Sandbox 或宿主机工具 |
| 完整 Memory 隔离 | NOT RUN | 本次无 memory 内容/工具，但完整自动记忆边界仍需专测，见下方发现 |

启动仍会构造 DeerMem manager 并 warm tokenizer，即使 memory.enabled/injection_enabled=false。本地发现 `home/.retrieval/memory-fts5.sqlite3`，只读检查 memory_fts、memory_fts_content、memory_fts_docsize 的记录数均为 0，内部 FTS 配置/数据页非空属索引结构。该文件是原生记忆检索索引，不能隐瞒，也不能当作 PostgreSQL Checkpoint 回退。它位于仓库外独立 DEER_FLOW_HOME；本次没有记忆文档或记忆模型调用，但尚未证明完全不创建长期记忆相关文件。后续 Memory 专项应审查 manager warm 路径并验证文件/读回/隐藏注入边界。

实际 usage 为 input=3011、output=5、total=3016，cache_read=0、reasoning=0。按负责人确认的短上下文单价，费用计算为 `3011 × 0.10 / 1000000 + 5 × 0.50 / 1000000` = **0.0003036 USD**。加此前已知 0.0000259，本次后已知累计 **0.0003295 USD / 10 USD**，已知余额 **9.9996705 USD**。这是实测 Token 按单价计算值，不是账户账单核销；其他会话消费仍未知。无更多真实模型请求，临时进程限制不是整个 P2 多进程预算治理的实现。

### 19.6 证据、命令与交付检查

以下材料位于仓库外 `C:\Users\Muil\Desktop\MIS_workspace\mis-p2-gateway-evidence`，不提交秘密或原始运行目录：

| 文件 | 作用 / SHA-256 |
|---|---|
| before-gateway.json / after-gateway.json | 前后快照；二者均 `c2e70b092089438cd2f920b6f3ac50848be047a0e2e73477f1aeafee71cfcb73` |
| gateway.yaml | 本轮最终候选配置，`4e2f68c6c127c0c5806d1dcfeaba37a55907c16ca104bfa2374248f8a9e90005`；区别于第 18 节旧 Hash，新增重试/准入限制及图步数调整 |
| launch_gateway.py | 独立 Selector 启动/日志脱敏/退出标记监控，`147e4d09b90b0976e4753eac655d638de701d97b17375a6eaa93d2d4d513183f` |
| p2_budget_guard.py | 官方扩展入口加载的本地限制器，`ec7f73041e12d86a5312d4e5ea47a2690096607fb55ce3fe986c57ce45ecb1ff` |
| http_smoke.py | 独立 Python HTTP/Adapter 客户端，`93b8443ee5e7d3199d89eeffb95031f5b7f92b2f9c700748701bb79374ac1ccd` |
| health.json / thread-only-smoke.json | 健康响应及非 Agent 接口证据 |
| failed-recursion-smoke.json / http-smoke.json | 保留首次失败与最终成功的请求、响应、原始事件、终态及 PAT 撤销状态 |
| budget-admission.json / budget-outcome.json | 准入上界、次数与真实模型文本/usage；不含 API Key |
| runtime-write-evidence.json / memory-index-counts.json | 只读查询的落表数量、身份及空记忆索引检查 |
| gateway-sanitized.log | 第二轮启动、运行与优雅关闭日志；连接地址、密码及 API Key 在输出前替换 |

实际命令在上游 backend 目录执行预检、快照及启动：

```powershell
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/validate_gateway_config.py
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/snapshot.py before-gateway.json
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/launch_gateway.py
```

客户端在 MIS 根目录，使用 MIS 独立环境：

```powershell
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/http_smoke.py
.\.venv\Scripts\python.exe C:/Users/Muil/Desktop/MIS_workspace/mis-p2-gateway-evidence/http_smoke.py run
```

首次 Run 的低步数失败与第二次有限步数请求均已登记，不自动重复上述 run 命令。后续任何真实调用必须重新检查累计预算与配置，不能复用本轮硬编码的调用前余额作为新证据。最终通过 stop-gateway 标记令 server.should_exit=true，日志确认 application shutdown complete，测试服务已停止。未清除测试 Thread/Run/用户审计记录，所有测试 PAT 已撤销。

本轮仓库变更仅为 Adapter 的 get_thread、对应四个 Mock 测试、本报告与文档索引；没有新增业务表、MIS Adapter 之外的业务功能或 P3 内容。实际检查命令与结果：

- `uv run pytest tests/test_deerflow_adapter.py -q`：25 passed。
- `uv run pytest`：**151 passed in 397.91s**，使用已获准的原 P1 测试目标，未更换为 P2 分支。
- `uv run ruff check .`：PASS。
- `uv run ruff format --check src/mis/adapters/deerflow.py tests/test_deerflow_adapter.py`：2 files already formatted。
- `uv run python -m mis.schemas.export --check`、`git diff --check`、报告与索引的代码围栏/本地链接检查：PASS。

P1 最终人工评审记录仍待确认；此次有限 Smoke 不代表完整 P2、Checkpoint 恢复或 Docker/Sandbox 验收通过。不自动进入下一任务或 P3，不合并 main。


## 20. P2-0C：Agent 集成与关键验证（2026-11-15）

本轮从 `0d4ca22` 同步启动，按负责人要求转向实际 MIS Agent 集成，不重复基础 Gateway/模型 Smoke。上游仍固定 DeerFlow v2.2.0 / `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`，不改核心、不升级依赖，不改变 MIS 业务 Schema。三个并行工作线分别验证原生 Agent、Checkpoint 与 Memory；主线增加业务关联并交叉审查。

### 20.1 四 Agent 与原生编排

实现与逐次调用证据见 [Agent 集成专项](P2_agent_integration.md)。`src/mis/agents/profiles.py` 生成官方 AgentConfig 与 AppConfig/Subagents 配置：Project Copilot 为 Lead，允许的 Specialist 为 lab/research/procurement；每个 Specialist 无工具、无技能，禁止嵌套 task，单轮返回未审核候选。Lead 仅开放原生 task，角色资料经 `context_mode=isolated` 分派。RBAC 禁止 Sandbox、技能与宿主机执行，未引入第二套调度引擎。

离线验证实际使用上游 `assemble_lead_agent → ToolNode/task_tool → SubagentExecutor` 与原生 Middleware，仅模型边界为固定假模型。三个 Specialist 的 barrier 与执行区间证明并行，角色 canary 不互相混入，Lead 收到并汇总三个结果。Sandbox 获取 trap 未触发。补充 `--http-mock` 模式进一步经过真实 ChatOpenAI/AsyncOpenAI SDK/Responses 序列化，仅用公开 http_async_client + MockTransport 拦截 HTTP，5 次 SDK 请求、0 外网，三并发与汇总通过；仍未复现真实失败。这些结果证明指定 mock 路径的原生隔离和编排，不是任意 Prompt 的权限证明。

一次受控真实任务整体 **FAIL**：Lead 先分派 Lab，再同时分派 Research/Procurement；Procurement 真实模型结果已返回 Lead，Lab/Research handler 快速失败且缺失 usage，最终 Lead 汇总的第六次调用被硬上限拒绝。真实 Lead → Procurement → Lead 的往返成立，但三角色真实成功、至少两个真实模型并行成功及最终汇总尚未验收。失败原因未定位，不把跨事件循环 client 缓存风险当成已证实根因；未再次发真实请求。配置在临时独立 Harness 中装配；不宣称已把四 Agent 持久部署到 Gateway。默认配置仍需由操作方合并到既有锁定运行配置，并以官方 Agent store 安装 Lead。

### 20.2 Checkpoint：两个不同的通过项目

[Checkpoint 专项](P2_checkpoint_recovery.md) 已验证：

- **已完成 Thread 跨进程读回 PASS**：新的 Gateway worker 通过官方内部认证读取 P2-0B 已完成 Thread，全部 messages/metadata 与此前证据精确相等，含原 OK；没有重新执行 Run 或调用模型。原 PAT 已撤销，临时内部服务令牌仅在进程内存中传递。
- **底层持久 interrupt / Command.resume PASS**：同一 PostgreSQL `runtime`，身份 `mis_runtime`；pause/resume/repeat 三独立进程的 checkpoint 数 2→3→3、完成计数 0→1→1，重复恢复 checkpoint ID 不变。
- 错误 question/choice 的离线 preflight 拒绝后，暂停 checkpoint 和 interrupt 保持不变。新增持久 reject 模式未实际运行，不能写为 PostgreSQL 错误答案验收。
- **Gateway 原生 command.resume + MIS UserQuestion/回答 Evidence 闭环仍未验收**。底层恢复不是整个 A4 业务恢复的替代；并发重复恢复和外部副作用 exactly-once 也未验证。

Gateway 已优雅停止。此次恢复专项模型调用、Token、费用均为 0。

### 20.3 Memory 内容隔离与独立缺口

[Memory 专项](P2_memory_isolation.md) 的固定 canary probe 通过：关闭全局写入/注入后，sync/async after_agent、compaction flush、自动读回均未获取 manager；临时真实 Memory 中的 A canary 正向对照可读取，同 user 的两个其他项目新 Thread 在模型请求假 handler 边界均无 A 内容，没有自动写回或模型调用。

仅关闭两个全局开关会保留历史 Checkpoint 的冻结 Memory，已作为负向测试复现；Lead 必须使用原生 `memory_enabled=false`，其 sync/async 清理行为已验证。Specialist 不能添加不存在的配置字段；原生子 Agent 使用 date-only Middleware 并禁止 compaction memory flush，实际装配检查见 Agent 专项。禁止跨项目/角色复用 Thread；任意已污染摘要或历史不能靠切开关自动净化。

空 FTS 文件根因是 Gateway 无条件 tokenizer warm 调用 manager 工厂，构造 storage 即创建空索引；不是模型写入或 Checkpoint 的 SQLite 回退。独立归档 **MEM-INIT-01**，不改核心、不无限阻塞主线。当前通过的是 disabled 内容隔离，不是启用 native Memory 的 MIS 项目权限；其原生作用域不含 MIS project_id。正式经验库写入 0。DeerMem 候选抽取/去重/整合仍待专项。

### 20.4 薄适配、业务关联与后续接口

[Adapter 契约](P2_adapter_contracts.md) 记录了代码与未完成项：

- TaskBrief ID 关联 Thread task_id，RunBinding 关联 MIS/upstream Run；TaskRunLink 保存 Brief Hash、基线版本与角色。提交前校验本地范围并 GET 上游 Thread 核对 metadata；角色内容不从其他 Thread 或全项目历史组装。
- `start_run` 支持部署拥有的命名 profile 与显式 `subagent_enabled` 布尔开关，`start_task_run` 固定 Project Copilot。不从模型/Brief 接收工具权限或任意 Runtime 配置。
- `receive_artifact` 要求稳定 Artifact/Claim ID，检查 P1 schema、项目/Brief/run/角色/需求范围与 draft 状态，只返回待校验候选；不自动写入/采纳。Evidence、规则与事务继续复用 ProjectService 的授权边界。
- `event_envelope` 仅输出版本与关联信息，不暴露 raw 模型/工具消息，不把 SSE end 当成功。
- 持久 ID 映射仅定义 Protocol，**未实现数据库存储、命令意图/outbox、崩溃窗口对账或 durable 事件重放**。接收候选到正式业务写入也未串联，不宣称 P3 闭环通过。

### 20.5 检查、预算与剩余验收

真实调用使用进程共享准入锁，最多 5 个模型 handler，每次 max_tokens=1024、消息/工具 schema JSON <=90000字节并保留8192输入Token协议余量，SDK零重试、上游retry_max_attempts=1，仅官方gpt-6-luna/Responses端点，单轮预留上界 **0.051656 USD**。全局Memory、标题、建议、摘要等后台模型功能关闭；子图同样装入guard。该Spike限制器不是正式多进程预算治理。

实际可见三次usage合计 **input=14348、output=528**，可核算新增 **0.0016988 USD**，加此前 **0.0003295** 为可核算累计 **0.0020283 USD**。两次失败handler缺少usage，费用未知；为预算保守占用整轮预留，累计上界 **0.0519855 USD / 10 USD**，剩余额度保守至少 **9.9480145 USD**（仅本轮与此前已知调用范围；其他会话消费和账户账单未知）。不将失败或缺失usage记为零费用。

提交前检查全部通过：

- 最终 `uv run pytest`：**170 passed in 351.30s**；先前166项全量后补强远端Thread关联与稳定ID检查，再对最终代码重新全量验证。现有P1独立测试目标保持不变，未修改 `.env` 或把业务fixture指向runtime身份。
- `uv run pytest tests/test_task_bridge.py tests/test_deerflow_adapter.py tests/test_agent_profiles.py -q`：**44 passed**。
- 原生固定模型Probe与guard负向检查 PASS；官方SDK/HTTP Mock全图独立复验PASS（5次SDK、0外网）。复验曾发现Windows低精度monotonic导致快速子调用区间同值的测试假失败，改用perf_counter后连续通过；不重算原始真实记录，不将真实失败改写为成功。
- Memory probe、Checkpoint offline错误答案preflight重跑PASS；持久恢复与Gateway重启读回以专项原始证据为准，没有重复基础Smoke。
- `uv run ruff check .`、`uv run ruff format --check .`、`uv run python -m mis.schemas.export --check`、`git diff --check`及8份相关文档的本地链接/代码围栏检查PASS。
- 最终上游HEAD仍为固定commit、工作树干净；`backend/uv.lock` SHA-256仍为 `94bf2c5c0d136d8632775f899b65afa8992d68117771ee70dc61cfaebe9e4eb5`。

此次新增Agent配置与薄适配、离线/持久化验证脚本及专项报告；未新增业务表、正式BFF/UI或Trace基础设施。真实调用原始证据 `mis-p2-gateway-evidence/agents-live.json` SHA-256为 `709a6ff172351af43529bfb29c1d83c1df434ef652413e63e317693ca0b9fff9`，位于仓库外，含固定虚构任务和原始usage，不含密钥。

剩余 P2 门槛：Gateway 四 Agent 持久配置与完整真实结果验收、MIS 问答 Evidence/Checkpoint 幂等恢复串联、Artifact 经 ProjectService/规则幂等接收、ID 映射持久化与事件重连契约、压缩/文件卸载后的硬约束/Evidence 保真、DeerMem 候选能力、取消/失败/部分结果与预算治理、最小 REST/SSE/React 验证页及 C1 适配路径。正式 BFF/UI/Trace 基础设施不在本轮实现。

Docker/Sandbox 文件/网络/资源隔离及取消清理继续 **BLOCKED**，镜像 digest 尚未闭合，不以宿主机执行替代。火绒告警仍未完成独立复核，不将临时关闭安全软件记作安全验收。P1 最终人工评审证据仍待确认。完整 P2 尚未验收，不自动合并 main、不进入 P3。


## 21. P2-0D：真实失败诊断与持久化集成（2026-11-15）

从 `fd169db` 同步开工，基础 Smoke 不重跑，上游仍固定 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`，依赖不升级、核心不修改。负责人批准 A/C 并行，本轮分为 Provider 诊断、持久映射、确定性 Gateway A4 三条工作线。

### 21.1 A：Lab / Research 历史根因与最小修复

[Provider 诊断专项](P2_provider_diagnostics.md) 分别认定历史 **Lab=UNKNOWN、Research=UNKNOWN**：原 `agents-live.json` 没有异常链或 HTTP 阶段数据，无法事后还原；快速失败和缺失 usage 都不意味着未发送或零费用。新增官方 Responses SDK + MockTransport/本地 HTTP keepalive 测试覆盖非流式、Streaming SSE、同 loop 并发共享 client、连续/同时存活 loops、401/503、ConnectError、ReadTimeout、发送前关闭 client、坏响应/SSE、流读取失败和取消清理；全部通过，未复现历史异常。

经公开 `ModelConfig.use` 和 `http_async_client` 新增每模型独立异步 client、loop 归属检查、所属 loop 清理及脱敏遥测。这是对共享缓存风险的防御性薄适配，不是已证实根因修复。保留 httpx 正常代理/SSL 行为，没有通过关闭安全工具或网络验证来绕过问题。Streaming/非流式原生全图离线均通过，三 Specialist 实际 barrier 并发及 canary 隔离通过。

本轮官方 `skillscan/orchestrator.py` 再次消失，负责人报告火绒删除并明确要求恢复；仅从固定 commit 正常恢复单文件，Blob 为 `e20ac016fe575f7869b224a9939ff15ba77efba5`，未添加排除项、关闭防护或替换 scanner。该环境中断不归因为历史 provider 根因，火绒复核仍未验收。

### 21.2 A/B：7 次硬限制与唯一真实复验

若一批下发，Lead分派1 + Specialist3 + Lead汇总1 = 5；分两批需要6，逐个分派最多7。因此将 cap 固定为 **7**，不是取消 guard；每角色 max_turns=1，subagent总数最多3，SDK零重试、中间件attempts=1，所有后台模型功能关闭。Lead仅task，子任务无工具/技能/Sandbox，拒绝非isolated和模型覆盖。每次消息/工具schema JSON<=90000字节+8192输入Token协议余量、输出<=1024，单任务最坏预留 **0.0723184 USD**；以前轮保守占用0.0519855计，入场累计上界 **0.1243039 USD / 10 USD**。

离线前置通过后仅执行 **一次** 新真实任务，使用官方GPT-6 Luna/Responses：

| 步骤 | 实际结果 |
|---|---|
| Lead第1次 | 仅派发Lab |
| Lab | HTTP200，真实结构化JSON返回，包含EV-lab、4 cm^-1和available unknown，原生status=completed |
| Lead第2次 | 直接汇总；Research/Procurement为null summary、No result received，没有派发它们 |
| 总结果 | **FAIL：三角色结果不齐**，非provider/连接异常，也未触及7次cap |

共3次handler与3次HTTP200，均 `stream=false`，无异常类型、无重试，所有client在所属loop关闭。不能把 graph.astream 等同于 API Streaming；历史请求的stream设置未知。没有真实三Specialist并行成功，也没有完整汇总，停止新请求，不为通过继续扩大次数或重复执行。新增结果完整性校验按原生tool call/receipt状态识别completed/missing/failed，实际证据得到lab=completed、research=missing、procurement=missing；Lead声称unreviewed不能替代三角色执行证据，部分结果不自动接收为AgentArtifact。

原始证据为仓库外 `mis-p2-gateway-evidence/agents-live-0d.json`，调用前exclusive-create防覆盖/再次启动，旧证据不变。实际usage完整：**14385 input、324 output**，新增 **0.0016005 USD**，可核算累计 **0.0036288 USD**。本次无缺失usage，释放未使用的新任务预留后，加此前未核销的保守占用，累计保守占用 **0.0535860 USD / 10 USD**；旧Lab/Research未知费用仍不按零计。以上按既有单价核算，非账户账单，其他会话消费未知。

### 21.3 C：持久映射实现与数据库准入

[持久映射报告](P2_mapping_storage.md) 与 [具体SQL](sql/task_run_mapping.sql) 提供独立 `mis_integration.thread_bindings/run_commands` 两表。负责人已通过本轮审批明确批准 **仅现有Neon P2测试分支**执行该DDL，并仅授mis_app新schema USAGE及两表SELECT/INSERT/UPDATE，mis_runtime不增权，不改P1迁移或既有表。

已实现 `PostgresTaskRunLinkStore`：唯一Thread/Run绑定、同内容幂等、冲突/savepoint、intent/uncertain、重载与权威响应对账、终态不回退。`DurableTaskSubmission` 强制intent commit → uncertain commit → HTTP → bind/reconcile commit，HTTP不持有事务，重复进入/查无结果均不自动重发。Adapter增加原生keyset分页只读查Run，多条/截断/错配均拒绝；预算快照不替代Runtime准入。

**当前未执行DDL或授权**：现有owner身份连接P2目标认证失败，已请求将正确P2 owner URL通过本机 `.env` 的 `MIS_INTEGRATION_OWNER_DATABASE_URL` 提供，不能用mis_runtime提升或在其他分支执行。存储离线25项通过；真实PG跨进程、唯一约束和崩溃窗口opt-in验收已准备，尚未执行/默认跳过。mock row跨进程codec测试不冒充真实PG持久性。批准已有效，待凭据到位不重复审批同一方案。

### 21.4 D：Gateway A4

具体实现、原生HTTP与重启验证见 [Gateway A4专项](P2_gateway_a4.md)。通过官方before_agent middleware执行确定性interrupt，恢复后跳end，模型与工具入口均禁止，无新增模型费用。业务状态需联合Checkpoint对账：Run.status=success与持久pending interrupt可同时存在；此时MIS仍waiting_user，不能仅按Run终态宣布业务完成。

确定性Gateway实测 **PASS（Runtime层）**：暂停后重启仍pending，第二个进程以标量native command.resume继续，next=[]、a4_completion的Evidence/Question匹配、completions=1；第三个Gateway进程重放同一resume key返回同一Run及同一完成checkpoint，改答案同key返回409。错误答案/Checkpoint/节点/Evidence在客户端预检拒绝。首次旧ID映射导致再次暂停的失败证据另存，未被通过结果覆盖。三个Gateway均exit0，PAT撤销HTTP200，模型调用/正式业务写入均0。

正式Question/回答Evidence经ProjectService持久保存仍依赖可用的P2业务写入身份，不能把内存Evidence fixture当已写入业务事实。C的命令账本与恢复命令尚未端到端串联，因此**完整业务A4未验收**。该单问题兼容路径不支持任意多interrupt图，GET状态到POST之间还需MIS侧持久锁/意图串行化，不能声称并发恢复exactly-once。

### 21.5 边界与后续

真实三角色闭环尚未通过；历史两个provider根因仍未知。下一步先完成有证据的缺失角色处理/有限补调度设计，再在新的明确授权下复验，不依靠Prompt保证完整性；本轮不会再调用模型。持久映射等待P2 owner凭据完成批准安装和真实PG验收，A4与命令账本、持久Question/Evidence需继续接合。

Docker/Sandbox继续BLOCKED，火绒告警复核未完成，未启用宿主机执行或绕过安全工具。未进入P3，未实现正式BFF/UI/Trace基础设施，不自动合并main。


### 21.6 本轮检查与交付

- 相关增量：A4、结果完整性、映射/提交/对账 **69 passed、1 skipped**；跳过项为需要批准表与正确P2 owner凭据的真实PostgreSQL验收，未以mock替代。
- 独立复跑官方SDK诊断probe、原生Streaming MockTransport全图PASS，均0外网模型调用；本轮真实任务仅第21.2节一次，失败后停止。
- `uv run pytest`：**235 passed、1 skipped in 564.68s**。全量启动后A4最终标量接口新增4个场景，因此随后对最终相关源文件另跑 **69 passed、1 skipped**（含最终A4 26项与完整性9项），均通过；跳过的始终是真实PostgreSQL批准表/凭据验收，并非模型或Gateway失败被跳过。
- `uv run ruff check .`、`uv run ruff format --check .`（81文件）、`uv run python -m mis.schemas.export --check`、`git diff --check`及10份相关文档链接/代码围栏检查PASS。MIS依赖锁与P1业务schema无修改，上游源码最终固定commit且工作树干净。
- 新模型证据 `agents-live-0d.json` SHA-256：`ea8891e9d9e33136e8ada5b4812e17c3f84152dbe0420b15c4a3607f0eb68516`；Gateway最终证据 `gateway-a4-0d.json`：`62440ff62750d326b78dda5747ec2853c4cdc821c3d50ff0ac23247f2fa6e587`，均仓库外、不含凭据。关闭日志的finalization CancelledError/pending cleanup警告如实保留，未将本次作为完整后台清理验收。


## 22. P2-0D 补验：批准数据库安装与持久业务恢复（2026-11-15）

负责人提供正确P2 owner连接后继续第21节未完成项，基线 `bb033cf`。沿用已明确批准的两表DDL与mis_app最小授权，不重复审批、不升级DeerFlow、不修改上游核心/P1迁移。本轮没有新增真实模型任务，累计费用及此前未知费用的保守占用保持第21.2节数值。

### 22.1 持久映射安装与真实 PostgreSQL 验收

[映射专项](P2_mapping_storage.md) 已完成仅批准P2目标的事务安装：`mis_integration.thread_bindings/run_commands`；mis_app仅新增schema USAGE及两表SELECT/INSERT/UPDATE，无DELETE/TRUNCATE；mis_runtime无新增schema/table权限。安装前后原mis/runtime/knowledge/trace/public的schema、对象、列、索引、default ACL与MIS数据摘要完全相等。没有在MIS开发/P1测试或Neon主分支执行DDL，没有创建角色或扩大成员关系。

实际业务权限由owner连接后每事务 `SET LOCAL ROLE mis_app` 验证，非用owner权限冒充应用权限。显式PostgreSQL opt-in测试 **1 passed in18.92s**：三个独立子进程读回intent/uncertain/completed，确认数据来自PostgreSQL；同内容重放、幂等键/Hash/task冲突、跨项目占用Thread、upstream Run唯一约束及savepoint回滚通过。崩溃窗口使用已提交intent但尚未绑定HTTP ack的确定性模拟，未执行收费外部动作。

模型命令预算仍要求全正；确定性无模型流程新增严格全零预算 `(0,0,0,Decimal('0'))`，混合零/正、负数或非有限值拒绝，无DDL变更。账本预算只是审计，真正禁止模型由固定workflow的ZeroModelGuard和无效模型凭据保证。

### 22.2 持久化 A4 fixture 接合

`gateway_a4.py --persistent` 与独立MIS客户端 `a4_persistence.py` 使用既有ProjectService与批准两表，不创建更多Schema。首次HTTP前保存固定测试Project、Baseline、Brief和open UserQuestion；回答通过 `ProjectService.answer_question` 生成持久user_decision Evidence，恢复命令意图与回答同事务提交，再提交uncertain后才发HTTP。暂停与恢复分别使用独立MIS run_id/upstream Run，原问题继续绑定父run。

MIS客户端每个DB阶段均在独立进程执行、每事务角色为mis_app。重载从数据库获取Question/Evidence/Brief/Run映射；从Gateway状态核验同question_id、当前checkpoint与唯一待恢复节点，再重建标量resume请求，与账本request_sha256完全一致才准入。Question.context只保存不可变的固定fixture配置，未调用私有更新接口或建设第二套Context引擎。

原生interrupt ID只作可选审计，跨重启不可取得时明确为None而非伪造；严格Question/Checkpoint/单节点/Evidence/key校验不变。业务waiting_user也可依据经过核验的持久Question绑定判定，不要求制造一个native ID。恢复完成或状态不完整时仍须重新核对Checkpoint，不能仅凭success完成业务任务。

首次持久化试验已完成真实恢复与账本重载，但重放比较捕获了执行loop checkpoint，随后duration元数据checkpoint落盘导致ID变化，断言失败。只读PostgreSQL确认最新head的source=update且含同Run的run_durations；不是重复执行业务节点。失败json/log另存为 `gateway-a4-persistent-first-finalization.*`，没有覆盖。复验改为等待当前Run的duration标记落盘再比较重放head，严格有界只读轮询，不修改核心或重试模型。

最终持久化Gateway补验 **PASS（固定流程）**：8个独立MIS客户端从数据库重建数据，3个Gateway进程完成暂停/重启/恢复/再次重放；Question与唯一回答Evidence已持久保存，pause/resume两条命令均绑定到各自upstream Run。账本重入不POST，原生API显式重复同key返回同Run与同完成Checkpoint，改答案同key409。PAT撤销HTTP200、3个Gateway退出0；本次日志无CancelledError/pending cleanup警告，模型调用/正式经验写入0。完整证据和复现步骤见[Gateway A4补验](P2_gateway_a4.md)。

所有业务记录均为隔离P2固定测试fixture，非正式经验、业务产物采纳或人工方案批准；两次fixture与新表审计行保留，不通过扩大DELETE权限清理。通过的是单Question/单pending节点确定性流程，仍不承诺并发恢复、任意多interrupt或外部副作用exactly-once；真实三Specialist闭环仍未通过。


### 22.3 检查、费用及交付

- 常规完整 `uv run pytest`：**240 passed、1 skipped in426.43s**；默认opt-in跳过保护CI不连接P2，真实P2数据库测试已显式另跑1 passed。
- 全量启动后补充无native审计ID和持久Question状态证明两个A4场景，最终相关源代码重跑 **63 passed**（A4接口28项、存储26项、提交2项、分页对账7项）。
- `ruff check`、`ruff format --check`（82文件）、P1 JSON Schema一致性、diff与文档链接检查通过；未改P1迁移或上游核心。
- 本轮模型调用/Token/费用新增均0。可核算累计仍为 **0.0036288 USD**，保守占用 **0.0535860 USD / 10 USD**；不核销原Lab/Research缺失usage。
- 当前剩余重点：真实三Specialist完整返回与Lead汇总、未知provider历史根因、预算多进程治理、并发/多Question恢复、压缩/卸载保真及Sandbox专项。Docker/Sandbox仍BLOCKED，火绒复核未完成，不合并main、不进入P3。

## 23. P2-0E：执行完整性与候选业务接收

基于 `a07dea9`，继续固定上游 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`。不重复基础数据库、Checkpoint 或 A4 Smoke；未改 P1 Schema、迁移、依赖锁、上游核心或正式经验库。实现与复现详见 [执行完整性和 Artifact 专项](P2_completion_and_artifacts.md)。

### 23.1 四 Agent 和完整性

Project Copilot 与 Lab、Research、Procurement 继续使用原生 AgentConfig/SubagentsAppConfig。Lead 只允许 task，三个子 Agent tools=[]、skills=[]、max_turns=1，各有独立 TaskBrief/Evidence。MIS 在官方 after_model 扩展点核验派发：对合法 task 参数填入授权输入；若 Lead 提前汇总，最多补一批尚未执行的必需角色，仍交给原生 ToolNode/task/SubagentExecutor。补派来源明确标为 MIS 合同约束，原始模型输出和 Hash 保留，不伪称 Lead 主动调用。

三个可信原生调用/结果加 Lead 三角色非空汇总才允许执行 completed；缺失、失败、待返回或未汇总保留 missing/failed/partial。安全/长度/错误 fallback 不触发补派，已失败角色不重试。没有第二套执行引擎，没有取消 Budget Guard。

离线官方 Responses SDK + MockTransport 的完整原生图 **PASS**：故意 Lead→Lab→提前汇总后补 Research/Procurement，一批补派、6次 handler、三个结果及最终汇总；Barrier 和 handler 区间证明两补派角色确实执行重叠，不是仅并发调度。各角色 CANARY/Brief/Evidence 输入隔离通过。Research HTTP503 注入正确为 partial，6次准入且不重试失败角色。第三个原生负向探针在固定技能投影/Runtime thread context 下正确拒绝 Sandbox，模型准入0。

离线成功图没有 Gateway runtime.context.thread_id，不能代表物理技能投影路径通过；此覆盖差异已显式记录，不以离线 PASS 覆盖真实失败。

### 23.2 唯一真实 Run：模型调用前被 Sandbox 拒绝

正式任务前修正两个零 Run/零模型的 runner 配置错误并各自留证：PAT 不支持 agents scope（400），Agent 管理 API 默认未启用（403）。固定版源码确认后改为官方 `agents_api.enabled=true`、会话认证导入/导出 Agent、仅 Thread/Run scopes 的 PAT；测试 user 路由 allow 明确限定 Agent/Thread/Run 所需六项，其他资源保持拒绝，不关闭鉴权。

随后仅提交 **一个**真实 Run：`05c2b79e-0753-4a44-95e0-d983bdb4c4df`。配置导入201、导出200，确认 Lead memory=false、工具组/技能/MCP 均为空、子角色严格三个；在首个模型处理前失败：

`SandboxMiddleware.abefore_agent → authorize_sandbox_execution_async → SandboxAuthorizationError: Sandbox execution is not permitted for your role (role=user)`。

固定版的技能投影代码对 Agent 的限定技能集创建物理投影，即使白名单为空；当 Gateway 注入 thread_id 时，这条路径在 before_agent 仍须通过 Sandbox 授权。role=user 拒绝是实际阻塞。它不证明 task 工具本身必然依赖 Sandbox；本轮尚未执行到 task。没有开放任意宿主机执行，没有赋予 Sandbox 权限，没有第二个 Run 或模型重试。

| 验收项 | 实际状态 |
|---|---|
| 四角色配置 | 实现完成，原生离线图通过；真实 Gateway Lead 安装/回读通过，三个自定义子角色配置已加载 |
| Lab / Research / Procurement | 本轮均 missing，没有原生 task 调用或结果 |
| Lead 完整汇总 / 真实并行 | 未通过；不能用 Prompt 或离线重叠作为真实并行证据 |
| Runtime / MIS 状态 | Runtime error；精确范围只读 PG 查询核验后持久命令 failed，独立事务重载一致，业务 failed |
| Artifact | 0，无成功候选或方案采纳 |
| 清理 | PAT 撤销200，Gateway退出0，4个模型client无send事件且均关闭，无cleanup异常；0 active/0 warm Sandbox |

原始证据位于仓库外 `mis-p2-gateway-evidence/agents-live-0e.json`、`gateway-0e.log`、`multi-agent-0e.json`、`multi-agent-0e-reconciliation.json`；两个前检失败分别以 `-preflight`、`-management-disabled` 后缀保留。runner 原来错误地等待失败 Run 不会生成的成功 duration 标记，故最终证据生成后通过 `reconcile_multi_agent.py` 仅以 mis_runtime 只读该确切 Run，核验 metadata 再以 mis_app 对账；未重新启动 Gateway 或 POST。已修正后续 runner 的失败终态分支和证据提前保存，未再次真实执行它。

历史 Lab/Research provider 错误根因仍 UNKNOWN；本轮没有调用它们，不能倒推为 Sandbox、供应商或网络问题。

### 23.3 Artifact 业务接收

新增 `artifact_receiver.receive_bundle`，持久命令的 request_sha256 绑定完整的三 Brief/Evidence 清单，父 Run 保持唯一映射，子结果由原生 task call ID/receipt 关联。不伪造多个 upstream Run，不用 SSE end 推断成功。

接收端重新读取项目、当前基线、Brief/Evidence 快照，核验 Schema、指定参数、角色/需求/Evidence 范围、原生 receipt、单位及硬约束，通过后调用既有 ProjectService 幂等保存 draft。固定结构化 Evidence 的数值还要与来源事实一致；非结构化文本只验证引用/范围，语义审查仍属后续边界。角色间 savepoint 隔离，缺口和冲突显式返回，有效部分可以保存但不能标完整批 completed。adoption=unreviewed，不自动采纳 InstrumentPlan。

两项数据库测试覆盖部分失败、缺失角色、重复事件/写入、冲突、错误单位、错任务/其他角色 Evidence、无来源支持数值、硬约束未知与不创建 InstrumentPlan。本轮真实 Run 未产出结果，故**真实模型 → draft 写入与跨事务重放未验收**，不能用离线数据库测试冒充。

### 23.4 预算、检查口径和剩余项

保留 7次 handler 硬上限：一批派发的理想 `1+3+1=5`，逐个分派最多 `3+3+1=7`；提前结束后的单批补派也在7次内。每次输入 JSON≤90000字节，额外8192输入Token余量，输出≤1024，SDK retries=0 / DeerFlow attempts=1。最坏新增预留 **0.0723184 USD**，含旧保守占用入场上界 **0.1259044 /10 USD**。

本轮真实准入0、模型HTTP请求0、Runtime llm_call_count/total_tokens=0，故本轮实际新增 **0 USD**；可核算累计仍 **0.0036288 USD**，保守累计仍 **0.0535860 USD /10 USD**。旧缺失 usage 不核销；账户其他会话消费未知。没有后台模型、正式经验写入或未经验证的工具执行。

统计口径：基线 `a07dea9` 的远端 CI 为 **242 passed、1 skipped（收集243）**。第22节的240是补充最后两个 A4 测试之前的历史完整运行，不应当作基线最终数量。本轮新增21项完整性单测和2项 Artifact 数据库测试，常规**收集266**；默认跳过1项显式P2数据库opt-in。原生 MockTransport 探针、实际 Run、PG失败对账分别记录，不叠加为pytest总数。最终本地与CI结果分别如下。

检查记录：新增完整性21项及两项 Artifact 数据库用例均已通过；后者独立重跑为 **2 passed in64.33s**。ruff check、format check（95个文件）、Schema导出一致性、文档本地链接、staged密钥值扫描和diff检查通过。最终完整运行为 **264 passed、1 failed、1 skipped in582.77s**，唯一失败为既有并发用例 `identical-project` 的BrokenBarrierError；该确切用例不改代码独立重跑 **1 passed in16.58s**，不等于整套回归已通过。本地完整回归尚未全绿：此前还出现dump的服务端断连与数据库setup建连失败。保留仓库外 `regression-0e/` 原始日志，不把分次通过拼成完整通过。测试fixture增加仅输出阶段/类型/有限类别/SQLSTATE的脱敏诊断，未放宽业务断言。

当前提交/CI状态：负责人已明确批准本次本地数据库异常的提交例外，允许提交推送当前功能分支并由Docker CI作最终验证；CI失败仍须修复，不合并main。此批准仅豁免本次 [AGENTS.md](../../AGENTS.md) 的本地全绿提交门槛，不把本地失败改写为通过，也不代表真实多Agent或Sandbox验收通过。

实现提交 **`dc9dcba`** 已推送至 `feat/p2-deerflow-integration`；[Docker CI #43731967818](https://github.com/Muilrz/Meta-Instrument-Studio/actions/runs/43731967818) 的 test job **132866185749 全部成功**，实际日志为 **265 passed、1 skipped in2.98s（collected266）**，Lint、format、JSON Schema一致性均成功。跳过项仍为需要显式批准目标/凭据的P2数据库opt-in，本轮不重复该已验收Smoke。CI的完整通过与本地网络/Barrier波动分别保留，不将其合并成另一套数量；CI通过也不改变23.2的真实Run失败结论。

剩余重点是固定版技能投影的合规无 Sandbox 集成方式、真实三角色返回及完整汇总/候选写入、压缩卸载保真、事件重连、DeerMem候选复用、跨进程预算和并发恢复。Docker/Sandbox继续BLOCKED，火绒复核未完成。没有合并main，没有进入P3。

## 24. P2-0F：容器 Sandbox 与真实协作

2026-11-22，负责人已安装 Docker Desktop/WSL2，并明确授权拉取官方镜像、部署 Sandbox 和给 P2 测试账号开放 sandbox:execute。本轮目标仅为真实协作，沿用分支、Gateway、Neon、GPT-6 Luna、四 Agent 和现有 Adapter，没有重新部署数据库或改上游核心。固定 DeerFlow commit仍为 `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`。部署命令、digest与生命周期见 [容器部署专项](P2_sandbox_multi_agent.md)。

### 24.1 部署与权限

Docker Linux Engine **29.9.3** 已可用。使用固定版官方配置推荐的 AIO **1.11.0**，固定digest `sha256:6328d7fd2f0ff0b4c147c3d05b3df1ce331f4a482eb6e550ecd64ed1fcf906e7`。网络代理因GHCR拉取无进展，从固定提交的官方Dockerfile原样构建并固定digest，未更改源码。

官方 AioSandboxProvider 管理每个Thread的容器；启用原生isolated网络、deny出网审批、127.0.0.1控制端口、非privileged、2GB/2CPU/512PID、官方capability/no-new-privileges约束，allow_host_bash=false。无Docker socket或额外宿主机目录挂载，无模型/数据库凭据注入。模型仍由有认证的Gateway调用，Sandbox只承担隔离执行和技能投影，不开放任意宿主机执行。

新增专用 p2-sandbox 角色，仅给本轮绑定ID/email的新P2测试账号赋予该角色；普通user仍拒绝Sandbox。通过既有mis_runtime对该账号作精确绑定角色更新，并以原生 `/auth/me` 核验，未使用owner提权或DDL。Lead仍仅task，三个Specialist仍tools=[]、skills=[]、max_turns=1；Memory/标题/建议/摘要/scheduler等后台模型功能继续关闭。

容器启动前检健康和隔离通过（0模型调用）；实际运行容器另留检查快照。验证结束按原生生命周期回收本轮容器，撤销PAT并退出验证Gateway；Docker Desktop、镜像、角色和生成配置保留。

### 24.2 首轮 partial 与最小修复

首轮 Run `0458a30a-eb99-4ce1-8761-495238c63f9a`：Lab、Research、Procurement都完成并返回，Lead返回三角色JSON，三个draft均规则通过。但继承旧Smoke的原生累计Token上限仅8000输入/192输出/8192总量，在累计输入25538后给JSON追加 `[TOKEN BUDGET EXCEEDED]` 文本，严格接收正确返回partial，未直接剥除警告或降低完成条件。

修复只用官方 token_budget 配置，保持enabled=true，输入687344、输出7168、总量694512，与原有7次handler × 98192输入保守边界/1024输出一致。共享Guard仍限制JSON输入90000字节、handler≤7、每次输出≤1024、官方API，SDK retries=0、原生attempts=1；每任务最坏费用预留仍0.0723184 USD。没有取消预算Guard。首轮原始证据以 `*-initial-token-limit.*` 完整保留，usage完整入账后才进行修正复验，无自动模型重试。

### 24.3 最终真实闭环 PASS

最终 Run **`e40791d4-f899-4222-bf53-ffc621546d10`**：Runtime success，MIS execution completed、lead_final=true，三角色均completed，业务接收completed。

| 项目 | 实际证据 |
|---|---|
| 调用路径 | Lead原生派发Lab；提前汇总时MIS完整性中间件补一批Research/Procurement，仍经原生task/ToolNode/SubagentExecutor执行；共6次handler，未达到7次上限 |
| 三个Specialist | 各一次真实官方API请求，原生call/result/receipt可核验；各自收到自己的Brief/Evidence/CANARY，无其他角色canary |
| 并行 | Lab先完成；Research/Procurement的真实模型handler区间重叠 **3.868098秒**，不是只看Prompt或并发队列。不能据此声称三者全程并行或供应商内部计算并行 |
| Lead汇总 | 获得三者结果并生成三个非空角色汇总，无Token终止附加文本，严格完成校验通过 |
| 候选接收 | 3个AgentArtifact均经Schema/Evidence/基线/单位/硬约束校验并stored_draft，adoption=unreviewed；跨事务重放完全一致，无重复写入 |
| 费用与清理 | 6次HTTP200、6条完整usage；所有模型client关闭，无cleanup异常；PAT撤销200，Gateway退出0，任务容器回收 |

固定合成事实仍为500mW及450mW最低约束，只验协作和接收契约，不是实际实验室/科研/供应商承诺；未自动采纳InstrumentPlan或写正式经验。

### 24.4 用量、检查与交付

- 首轮：26521输入、722输出，按既定单价核算 **0.0030131 USD**。
- 修正复验：26674输入、883输出，核算 **0.0031089 USD**。
- 本轮合计12次模型调用、53195输入/1605输出，新增 **0.0061220 USD**；可核算累计 **0.0097508 USD**，保留旧未知usage后的累计保守占用 **0.0597080 /10 USD**。缓存输入仍按普通输入价作保守核算，不是账户账单；未核销旧未知费用。最新预算基线已写回限制配置。
- 完整本地回归 **266 passed、1 skipped in759.55s（收集267）**；相对上轮新增1项角色/工具边界与容器配置测试。随后Token配置修复的相关22项测试通过；ruff、format（98文件）、Schema一致性和diff检查通过。显式P2存储opt-in仍默认跳过，不重跑数据库/Checkpoint/A4 Smoke。
- 仓库外证据：`sandbox-0f-preflight.json`、`sandbox-0f-runtime-initial-token-limit.json`、`agents-live-0f*.json`、`multi-agent-0f*.json`、`gateway-0f*.log/yaml`、`pytest-0f.txt`。初始前检脚本曾把原生create的位置参数传错，未调用模型，已改为显式关键字参数并通过真实前检；未修改上游以迁就脚本。
- 实现提交 **`abcc64f`** 已推送当前功能分支；[Docker CI #45029802324](https://github.com/Muilrz/Meta-Instrument-Studio/actions/runs/45029802324) 的test job **137230656039全绿**，实际 **266 passed、1 skipped in2.84s（收集267）**，Lint/format/Schema一致性均成功。无需沿用上轮本地异常的提交例外。无main合并、无P3开发；此次解除的是容器Sandbox功能和本固定真实协作阻塞，不替代完整P2安全验收或火绒告警人工复核。

## 25. P2-0F 之后的剩余门槛（2026-12-16）

本节只汇总第 19–24 节之后仍未闭合的项目，替代第 20.5、23.4 节中已过时的“剩余”列表（其中真实三角色返回、Lead 汇总和候选写入已在第 24 节通过）。执行顺序与设备分工见 [P2 任务说明](../plans/P2_deerflow_integration.md#下一步)。

| 门槛 | 剩余内容 | 需要 Docker |
|---|---|---|
| 版本与许可证 | ~~锁定依赖的逐项许可证登记~~（第 27 节已完成）；镜像内系统包的 SBOM | 是 |
| Context | ~~`build_context` 实现；跨项目 / 角色隔离与预算离线测试~~（第 26 节已完成）；~~接入 Adapter 提交路径~~（第 27 节已完成）；开启原生 Summarization / 文件卸载后硬约束与 Evidence ID 保真实测 | 是 |
| DeerMem | ~~复用或回退的结论~~（第 27 节已完成：不接入，P3 由 MIS 轻量实现） | 否 |
| REST / SSE + React | ~~最小 BFF、MIS 事件格式、ID 映射查询、断线重连与快照、错误归一化、React 验证页~~（第 26 节已完成，演示模式）；与真实 Gateway 联调、核对上游事件形状 | 是 |
| Sandbox | 同一规划内不同 Specialist 的隔离、网络 / 资源负例、取消清理；火绒告警独立复核 | 是 |
| C1 | ~~MIS 侧关键 Span、run_id / trace_id 关联、层级与内容导出~~（第 26 节已完成）；~~Gateway 内 LLM / Tool 记录与汇入代码~~（第 27 节已完成）；在真实 Gateway 中验证 | 是 |
| 收尾 | P1 最终人工评审记录；架构设计定稿；ADR-0002 验证记录；`docs/reviews/P2_report.md` | 否 |

预算 Guard、并发恢复和跨进程预算治理保持 Spike 级实现，正式治理随 P3 Orchestrator 与 Trace 一起实现。

## 26. 公司电脑预开发（2026-12-17）

在没有 Docker、连不上测试库的公司电脑上，完成 P2 剩余门槛中不依赖真实 Runtime 的部分。分支 `feat/p2-office`，每阶段一个提交，均已推送且 Docker CI 通过。**本节结论全部属于“未接真实 Runtime 验证”**：没有启动 DeerFlow Gateway，没有模型调用，没有新增费用（累计用量仍以第 24.4 节为准）。

| 阶段 | 内容 | 代码 | 提交 |
|---|---|---|---|
| 1 | MIS 事件信封（设计 7.2）；上游事件归一化只保留助手文本和子任务状态，`end` / `error` 只触发对账；错误归一化为固定安全消息 | `src/mis/bff/events.py`、`errors.py` | `0221f6f` |
| 2 | 运行事件日志：每个运行独立 sequence、source_key 幂等、每个运行只允许一个终态、游标越界返回 snapshot_required；PostgreSQL 版带只追加触发器和终态唯一索引 | `src/mis/bff/event_log.py`、`docs/spike/sql/run_events.sql` | `347a124` |
| 3 | FastAPI BFF（`/api/v1`）：项目、Brief、Artifact、Evidence 查询，启动 / 快照 / 取消运行，A4 提问与回答，事件回放与 SSE；DeerFlow 网关复用账本、对账、A4 状态对账和恢复请求；Adapter 新增 `get_state`、`resume_run`（与 A4 探针相同的调用）；演示模式 | `src/mis/bff/` | `aa584e8` |
| 4 | `build_context`：按角色筛选业务事实，固定块保留参数、硬约束、未知标记和 Evidence ID，`check_fidelity` 检查丢失；预算不足时只删摘录，必需内容放不下则报错 | `src/mis/context/` | `62baf52` |
| 5 | C1 适配路径：OpenTelemetry SDK（AlwaysOn），根 Span 取运行的确定性 trace_id；骨架与内容分离，内容脱敏后按 SHA-256 去重；BFF 事件派生 run / task / human / artifact Span；`/runs/{id}/trace` 导出 | `src/mis/trace/` | `b6cddee` |
| 6 | React 验证页：只调 BFF，REST 回放后接 SSE，按 sequence 去重，原生 Last-Event-ID 重连，snapshot.required 后重新同步；CI 新增 frontend 任务 | `frontend/` | `82761ea` |
| 7 | 评测集 M1：EvalItem Schema、自动校验、判分脚本，从 raman_baseline 拆出 54 道 L1 草稿题（auto_checked） | `src/mis/evals/`、`fixtures/eval_l1/` | `245cb50` |

**验证方式**

- Python：完整测试 368 passed、1 skipped；本机另有 35 个连不上测试库的错误，数据库相关用例（含 PostgreSQL 事件日志）以 Docker CI 为准，各阶段 CI 均通过。
- 前端：Vitest 4 项、类型检查和构建通过；在应用内浏览器对演示模式 BFF 手动走通启动运行 → 三个 Specialist 任务事件 → A4 提问 → 回答 → 恢复 → 三份 draft → 完成，点一次即可看到 Evidence 原文，Trace 树可展开，控制台无错误。
- 评测集校验脚本在出题过程中发现两处单位写错的复算参数，修正后 54 题零问题。

**明确没有验证的**

- DeerFlow `messages` / `custom` 事件的真实字段形状（归一化按 v2.2.0 源码阅读编写）。
- `DeerFlowRunGateway` 经 BFF 的真实运行、恢复和取消；状态映射只用桩和 MockTransport 测试；运行的恢复段只保存在进程内存，重启后跟随原命令（P3 持久化）。
- `build_context` 尚未接入 Adapter 提交路径（已在第 27 节接入），真实压缩保真未测。
- Gateway 内 LLM / Tool Span；Trace 只存在内存，正式 `trace` schema、保留策略和 Viewer 属于 P3。
- 评测题未经另一家模型独立重做和人工审核，不能用于正式模型比较。

## 27. 公司电脑补充工作（2026-12-25）

第 26 节当时写“公司电脑能做的已全部完成”，这个判断不对：还有几项不需要 Docker，本节补上。同样**没有启动 DeerFlow，没有模型调用，没有新增费用**。上游行为的依据是固定提交的源码，不是实际运行。

| 内容 | 代码 / 文档 | 提交 |
|---|---|---|
| 修正上游事件的两处错误和一处泄漏 | `src/mis/adapters/`、`src/mis/bff/` | `3155a49` |
| `build_context` 接入任务提交路径 | `src/mis/context/delivery.py` | `9dec3dc` |
| Gateway 内 LLM / Tool 调用记入运行 Trace | `src/mis/agents/native_trace.py`、`src/mis/trace/gateway.py` | `1ed02b2` |
| 锁定依赖许可证登记 | [P2_license_inventory.md](P2_license_inventory.md) | `29a5c61` |
| DeerMem 复用或回退结论：不接入 | [P2_deermem_reuse.md](P2_deermem_reuse.md) | `61c305a` |
| 第二个任务包草案和 19 道 T05 / T08 题 | `fixtures/raman_532_teaching/`、`fixtures/eval_l1/raman_532_teaching/` | `e2211b1` |
| 合并回答片段；BFF 重启后恢复角色和 A4 恢复段 | `src/mis/bff/`、`src/mis/adapters/task_store.py` | `b87c479` |

### 27.1 对照源码发现的问题（已修）

演示模式的事件是 MIS 自己造的，所以没有暴露这些问题：

- 提交运行时没有指定 `stream_mode`，上游默认只发 `values`，MIS 会收不到助手文本和子任务事件。现在明确请求 `messages-tuple` 和 `custom`。
- 上游的 `task_*` 事件不带角色名，页面上的角色会一直是 unknown。现在从任务描述里取角色，并按 `task_id` 记住。
- 上游标记为“不在界面显示”的内部消息会被转发给前端。现在丢弃。

### 27.2 业务上下文怎样送达

- Copilot 的上下文包放在本次运行的用户消息里。固定版的压缩会逐字保留最近一条用户消息，而过长的摘要会被从中间截短，所以硬约束不能只靠摘要保存。
- Specialist 的上下文包只放进它自己的任务，不进 Lead 的消息。只有走任务清单的路径能保证这一点；Lead 自行分派时，提示词由 Lead 编写。
- 上下文包的 Hash 计入命令指纹；角色、Brief、基线或运行不匹配的包，在任何网络请求之前就会被拒绝。
- `lost_facts` 用来检查压缩后的 Checkpoint 是否丢了固定事实，等真实运行时使用。

### 27.3 Gateway 侧 Trace

`TraceMiddleware` 用官方中间件接口记录每次模型和工具调用：模型、Token 用量、工具名、耗时、错误类型，以及脱敏后的内容。每个上游运行写一个文件，MIS 在运行结束后按命令账本找到对应的上游运行，把记录并入同一个 trace：Lead 的调用挂在运行下，Specialist 的调用挂在各自任务下。

在 Gateway 配置里启用（两边指向同一目录，不要放在仓库里）：

```yaml
extensions:
  middlewares:
    - class: mis.agents.native_trace:TraceMiddleware
      kwargs: {spool_dir: <目录>}
```

MIS 侧设置 `MIS_TRACE_SPOOL_DIR` 为同一目录。记录失败只写日志，不影响运行。文件方式只用于 P2，P3 换成正式的 `trace` schema。

### 27.4 验证与限制

- 本机完整测试 401 passed、2 skipped，另有 35 个连不上测试库的错误，以 Docker CI 为准；截至 `61c305a` 的各次 CI 均通过。
- 新增 `tests/test_native_middlewares.py`：在真实 LangChain Agent 图里（版本与 DeerFlow 锁定的一致，模型是假的）运行 Trace 中间件和补派中间件。CI 每次都跑，本机跳过。它不等于在 DeerFlow 里运行过。
- 仍需在真实 Gateway 中确认：事件形状、中间件在 Lead 和 Specialist 上都生效、压缩保真、恢复段的 Trace 归属。
- Trace 中间件在上游几个会改写请求的中间件外层，记录到的输入可能与最终发给模型的请求略有差别。

### 27.5 事件合并与重启恢复

第 27.4 节初稿列过两个已知问题，加上恢复段丢失，现已处理。只有离线测试，未接真实 Gateway。

| 问题 | 现在的做法 |
|---|---|
| 每个文本片段一条事件，长回答会超出内存事件日志的 1000 条窗口 | 同一条消息的片段合并后再写：满 400 字，或满 80 字且到句末时写一条。测试中 300 个片段合成 3 条，内容和顺序不变 |
| BFF 重启后任务角色丢失 | 从事件日志找回。实测旧行为比原先记录的严重：上游重放时缺少 `task_started`，会因同一事件内容不一致而报错，中断整个事件接收 |
| BFF 重启后不记得 A4 恢复段，状态和 Trace 都跟错运行 | 从命令账本查回恢复命令，按顺序跟随最新一段 |

仍有的限制：

- 恢复依赖 PostgreSQL 事件日志和命令账本；演示模式的内存日志在重启后仍会丢失。
- 上游默认只保留最近 256 条事件。如果 BFF 重启时上游已丢弃开头部分，合并的分段位置会变，回答文字可能重复显示一部分。状态、任务和业务记录不受影响。
- 合并只在收到下一条事件时检查，模型在句子中间停顿时，未满的一小段会晚一点显示。
- 取消操作仍只记在进程内：取消后重启 BFF，状态可能显示为未知，P3 持久化运行记录时解决。
