# 平台架构与进度总览

- 状态：介绍文档，2026-12-16 按现有代码和文档整理，2026-12-17、2026-12-25 按公司电脑上的开发结果更新状态。本文只做汇总，不新增决定；与需求清单、ADR、开发计划冲突时以它们为准。
- 依据：`feat/p2-office` 分支 `2c833de`；P2 代码停在 `b450811`（2026-11-22）。门槛状态是根据 [P2 验证报告](spike/P2_deerflow_integration.md) 做的判断，不是正式验收结论。
- 图形版：[platform_overview.html](platform_overview.html)，下载后用浏览器打开。
- 相关：[总体架构](architecture.md)、[开发计划](plans/development_plan.md)、[需求清单](design/agent_architecture_requirements.md)、[ADR-0002](adr/0002-agent-runtime-and-integration.md)、[Agent 内部设计](design/agent_architecture.md)

## 1. 一句话

**DeerFlow 负责执行，MIS 负责业务事实。** 浏览器只和 MIS 交互；Agent 运行在独立部署的 DeerFlow 里，它的产出经 MIS 校验后才写成业务记录。知识以人工精选的外部资料和实验室文档为主；Agent 效果主要靠评测驱动的离线 harness 改进（A12）。

## 2. 工作区目录

按 2026-12-25 的实际文件整理；本地另有 `.env`、`.venv`、`.pytest_cache`、`.ruff_cache`，都不提交。正式的目录约定见 [ADR-0001“目录结构”](adr/0001-repo-structure-and-stack.md#目录结构)。

```text
MIS/
├─ README.md / AGENTS.md / CLAUDE.md   项目入口；AI 会话规则（CLAUDE.md 只引用 AGENTS.md）
├─ pyproject.toml / uv.lock / .python-version   Python 3.12 依赖与 ruff、pytest 配置
├─ .env.example                        环境变量模板（.env 只在本地，不提交）
├─ compose.yaml                        本地 Docker PostgreSQL（个人电脑用）
├─ alembic.ini + migrations/           数据库迁移：0001 业务记录、0002 提问约束
├─ db/init.sql                         初始化 schema 和 mis_admin / mis_app / mis_runtime 角色
├─ .github/workflows/ci.yml            CI：任何分支 push 和 PR 都触发；Python 用 Docker pgvector，另有前端任务
│
├─ src/mis/                            平台代码
│  ├─ schemas/          P1 业务对象（Pydantic），export.py 导出到 docs/schemas
│  ├─ project_service/  业务记录读写、决策、影响分析、备份导出（P1）
│  ├─ rules/            确定性规则校验（P1）
│  ├─ units/            单位换算（Raman）
│  ├─ importers/        基准任务包导入
│  ├─ adapters/         DeerFlow Adapter：HTTP 客户端、任务关联、命令账本、A4 恢复、Artifact 接收（P2，运行在 MIS 后端）
│  ├─ agents/           装进 DeerFlow 进程的 MIS 扩展：角色配置、完整性与 Trace 中间件、模型客户端（P2）
│  ├─ bff/              FastAPI BFF：REST / SSE、事件契约、事件日志、运行服务、演示模式（P2）
│  ├─ context/          build_context：按角色组装业务上下文、随任务提交、保真检查（P2）
│  ├─ trace/            C1 适配路径：OpenTelemetry Span、内容脱敏、Gateway 记录汇入与导出（P2 Spike）
│  ├─ evals/            评测集 Schema、自动校验、判分（M1）
│  └─ ids.py / fixtures.py
│
├─ frontend/                           React + TypeScript 验证页（Vite），只调 BFF
├─ tests/                              自动化测试 + tests/data
├─ fixtures/raman_baseline/            基准任务包 v0.1.0（合成资料）：需求、检查点、器件页、厂商响应、实验室文档、论文
├─ fixtures/eval_l1/raman_baseline/    评测集 M1 单步题 v0.1.0（54 题，开发集，auto_checked）
├─ fixtures/raman_532_teaching/        第二个任务包 v0.1.0（草案，合成资料）：资料矛盾与激光安全
├─ fixtures/eval_l1/raman_532_teaching/ 对应单步题 v0.1.0（19 题，开发集，auto_checked）
│
└─ docs/
   ├─ README.md            文档地图
   ├─ architecture.md      目标架构
   ├─ platform_overview.md / .html   本文与图形版
   ├─ plans/               开发计划、P1 / P2 任务说明
   ├─ design/              需求清单、Agent 内部设计、评测集指南
   ├─ adr/                 ADR-0000 模板、0001～0003
   ├─ reviews/             P0、P1 阶段报告
   ├─ schemas/             由代码导出的 JSON Schema，CI 检查与代码一致
   ├─ spike/               P2 验证报告 + 验证脚本（P2 验收后整理）
   └─ research/            2026-11-01 选型调研存档：报告 + 证据 JSON
```

## 3. 分层与实现状态

图例：✅ 已实现并验证　🟡 部分实现　⬜ 未开始　⏸ 按 A12 推迟启用　✖ 有意关闭

```text
MIS 前端（React + TypeScript）                      🟡 验证页 frontend/，未接真实 Runtime
   │ REST / SSE
MIS 后端（进程 1，Python）
 ├─ BFF：REST / SSE 入口                            🟡 src/mis/bff，演示模式走通，未接真实 Gateway
 ├─ Project Service + 规则引擎 + 单位换算           ✅ P1
 ├─ DeerFlow Adapter                                🟡 P2 主体
 │   ├─ deerflow.py         HTTP 客户端             ✅
 │   ├─ task_bridge         任务关联、事件信封       ✅
 │   ├─ task_store / task_submission  命令账本      ✅
 │   ├─ a4_resume           A4 暂停与恢复            ✅
 │   └─ artifact_receiver   Artifact → draft        ✅
 ├─ Context Builder                                 🟡 build_context 已接入提交路径，真实压缩未验证
 ├─ Memory Service                                  ⬜ P3～P5
 │   ├─ 知识库：课题组论文 + 外部资料 + Wiki 词条   ⬜ P4（A13）
 │   ├─ 定期文献追踪、候选区                       ⬜ P4（A13）
 │   ├─ 经验：晋升池 + 人工审核 + 有效性            ⬜ P3～P5
 │   └─ 经验评分、自动生命周期                      ⏸ A12
 ├─ Evolution Service：离线 harness 改进            ⬜ 依赖评测集和 Trace（评测集 M1 工具已有）
 └─ Tool Gateway                                    ⬜ Specialist 暂无工具
   │ HTTP（固定 DeerFlow 58fc5bd · v2.2.0）
DeerFlow Gateway（进程 2，独立部署）
 ├─ Lead Agent = Project Copilot                    ✅
 ├─ Lab / Research / Procurement SubAgent           ✅ 固定最小场景，tools=[]
 ├─ MIS 扩展 src/mis/agents（角色、完整性中间件、模型客户端） ✅
 ├─ PostgreSQL Checkpoint                           ✅
 ├─ Docker Sandbox（AIO 1.11.0）                    🟡 能运行，隔离未验收
 └─ 原生记忆、摘要                                  ✖ 关闭；原生记忆不作正式记忆（A12）
   │
PostgreSQL + pgvector（开发 Neon，CI Docker）
 ├─ mis        业务记录                             ✅
 ├─ runtime    DeerFlow Checkpoint                  ✅
 ├─ trace      C1                                   ⬜ P3（MIS 和 Gateway 两侧的 Span 适配路径已有，内存存储）
 ├─ knowledge  知识、外部资料、经验、使用事件       ⬜ P4
 └─ cache      外部调用缓存                         ⬜ P4

模型：gpt-6-luna，OpenAI Responses API（外部 API，按 A5）
```

| 层 | 负责什么 | 代码位置 | 状态 |
|---|---|---|---|
| 前端 | 项目工作区、运行状态、证据查看、经验审核 | `frontend/` | 🟡 P2 验证页；P3 只读页，P5 正式界面 |
| BFF | 对前端提供 REST / SSE，隔离上游 ID 和事件 | `src/mis/bff` | 🟡 待接真实 Gateway |
| Project Service | 需求、证据、产物、方案的权威记录与规则校验 | `src/mis/project_service`、`rules`、`units`、`schemas` | ✅ P1 |
| DeerFlow Adapter | 提交任务、对账、暂停恢复、接收 Artifact | `src/mis/adapters` | 🟡 事件转换在 BFF，已按上游源码核对，未实际联调 |
| Context Builder | 按项目和角色组装 Brief、需求、Evidence、已审核经验 | `src/mis/context` | 🟡 已接入提交路径，真实压缩未验证；经验待 P4 |
| Memory Service | 知识与经验的检索、晋升、有效性管理 | 无 | ⬜ P3～P5 |
| Evolution Service | 错误整理、改进草案、回归与发布 | 无 | ⬜ |
| Tool Gateway | 领域工具、预算、缓存、Evidence 登记 | 无 | ⬜ P3 模拟，P4 真实 |
| DeerFlow | Agent 执行、分派、Checkpoint、Sandbox | 上游 v2.2.0 + `src/mis/agents` | ✅ / 🟡 Sandbox |

## 4. MIS 代码分在两个进程里

- `src/mis/adapters`、`project_service` 等运行在 MIS 后端。
- `src/mis/agents` 通过官方扩展接口装进 DeerFlow Gateway 进程。

这符合 ADR-0002“只用官方扩展、不改核心”，但部署和版本要按两部分管理；改 `agents/` 下的代码需要重启 Gateway。

## 5. 一次规划运行：目标流程与已跑通部分

| 步骤 | 目标流程 | 现状（P2-0F） |
|---|---|---|
| 1 | 用户确认需求基线 | 🟡 BFF / 页面可查看基线，确认操作未做 |
| 2 | BFF 分配 run_id | 🟡 已实现，未接真实 Gateway |
| 3 | 生成 Brief | 🟡 MIS 侧序列化 Brief，命令账本先记下提交意图 |
| 4 | Context Builder 按角色组装输入 | 🟡 `build_context` 已接入提交路径，未在真实运行中验证 |
| 5 | Adapter 提交给 DeerFlow | ✅ 持久提交、对账、不自动重发 |
| 6 | Lead 分派三个 Specialist | ✅ 完整性中间件补派漏掉的角色 |
| 7 | Specialist 通过 Tool Gateway 取资料、登记 Evidence | ⬜ tools=[]，只读 Brief |
| 8 | 返回 Artifact，MIS 校验后写成 draft | ✅ 3 个未审核 draft，重复接收幂等 |
| 9 | Copilot 汇总 Plan，SSE 推送，人工采纳 | 🟡 SSE 推送已实现（演示模式）；Plan 汇总与采纳未做 |

## 6. 专家分工、记忆与知识（A12、A13 之后）

| 专家 | 负责 |
|---|---|
| Lab | 对内管库：查课题组论文和已入库资料，整理 Wiki 词条，提供库存和内部规定 |
| Research | 对外找新：查外部文献和标准，定期追踪并推荐入库 |
| Procurement | 找器件：参数、价格、库存、交期和替代品 |

默认先由 Lab 查库、列出缺口，再由 Research 和 Procurement 并行补充。目前三个专家都没有工具，以上分工从 P3 起落实，细则见 [三个专家的分工与知识库沉淀](design/specialists_and_knowledge.md)。

| 层 | 内容 | 存储 | 管理方式 |
|---|---|---|---|
| 项目记忆 | 需求版本、结论、证据、方案、测试结果 | `mis` | 业务记录，版本化 |
| 跨项目知识 | 课题组论文与文档 + **已确认的外部资料**（标准、期刊、厂商资料、技术博客）+ Wiki 词条 + 经验 | `knowledge` + pgvector | 资料：人确认入库、版本管理；词条：Lab 起草、人审核；经验：A2 晋升审核 |
| 工作记忆 | 单次运行的中间状态 | `runtime` | 随运行，用完可清 |

- **外部资料**：只存元数据（标题、标准号或 DOI、版本、链接、选入人和日期）、要点摘录和链接；全文仅限开放许可或已获授权。可作为 Evidence 来源，结论要对应到条款、段落或图表。
- **Wiki 词条（A13）**：借鉴 LLM Wiki，按主题整理已入库资料，每句带出处；用于定位，不能单独作 Evidence。
- **文献追踪（A13）**：默认每周按人设定的主题查询，自动进候选区并推送，人确认后入库。
- **经验 V1**：触发事件 → 候选 → 晋升池去重 → 人工审核 → 经验库；只做有效性（valid / contested / invalid）、人工修改和归档，使用事件只记录不计分。
- **推迟启用**：C2 综合评分、评分成熟度、月度生命周期、Pin、分类有效期、评分历史。正式经验达到 50 条或 P7 评估时，由负责人决定是否启用。
- **原生记忆**：DeerFlow 原生 MemoryMiddleware 关闭，不作正式记忆，也不复刻；它附带的抽取和去重模块 DeerMem 也不接入（[评估与决定](spike/P2_deermem_reuse.md)）。候选经验由 MIS 轻量实现（P3 提取，P4 判断关系），结果写入 `knowledge`，由 Context Builder 显式注入并记入 Trace。

## 7. Agent 效果怎么改进（A12 主线）

```text
评测集 + 基准任务包 → 运行 → 按 Trace 定位错误 → 修改 Prompt / Skill / 配置
      ↑                                                     ↓
   新考题（A8，人决定）← 确认的错误        回归对比 → 人工批准 → 发布新版本
```

- 运行中不允许 Agent 修改自己（A6）；所有改进离线完成。
- 从 P3 起，每次修改 Prompt、Skill、模型或配置都要跑基准任务包和评测集开发集，退步项说明原因并经人工批准（开发计划 0.5 节）。
- 现状：基准任务包 `raman_baseline` v0.1.0 已有；[评测集构建指南](design/evaluation_set_guide.md)仍是草案；M1 试点已有第二个任务包草案和共 73 道单步题（`fixtures/eval_l1/`，未经交叉重做和人工审核）及校验、判分脚本。经验记忆只是辅助线索。

## 8. 开发计划（A12、A13 之后）

| 阶段 | 回答的问题 | 状态 | A12、A13 带来的变化 |
|---|---|---|---|
| P0 工程基础与基准任务包 | 怎么协作、怎么验收 | ✅ 完成 | — |
| P1 核心数据契约与 Project Service | 平台记录什么 | ✅ 实现并合并 `main`，人工评审记录待核对 | — |
| P2 DeerFlow 集成验证 | DeerFlow 能否满足集成要求 | 🟡 进行中，11 项门槛 5 项通过、5 项部分通过 | 不实现评分与生命周期引擎；评测集 M1 在本阶段并行 |
| P3 Stage 1 最小闭环 + 只读页 | 能否端到端跑通 | ⬜ | 完成评测集 M2 并跑出回归基线，之后执行评测回归门槛；经验只记录触发事件和候选；**三个专家按新分工落实** |
| P4 真实数据源接入 | 能否用真实资料工作 | ⬜ | **新增课题组论文导入、Wiki 知识库、定期文献追踪**；经验只做存储、有效性和使用事件，不做评分 |
| P5 正式产品界面 | 用户怎么用 | ⬜ | 经验页面只做审核和人工管理；**新增文献动态、入库确认、词条审核和分开的查询入口** |
| P6 Stage 2 衔接 | 方案怎么交给工程 | ⬜ | — |
| P7 测试验证与 Re-plan | 测试失败怎么办 | ⬜ | 测试结果关联经验并触发复核；**评估是否启用 C2 评分** |
| P8+ 后续扩展 | — | 暂不细化 | — |

和 A12 之前相比，P4、P5 的经验工作量明显减少（评分引擎、成熟度、生命周期、评分历史、评分页面都不做），增加的是知识库沉淀和文献追踪（P4 因此更重，按建库、Wiki、追踪的顺序做），以及贯穿各阶段的评测回归。

## 9. P2 门槛进展

| 门槛 | 状态 | 依据 |
|---|---|---|
| Backend 独立调用、版本锁定 | 🟡 | commit 与镜像 digest 已固定，根许可证 MIT；锁定依赖的许可证已登记；镜像系统包未登记 |
| Copilot + 三个 Specialist 最小场景、并行 | ✅ | P2-0F 真实闭环；并行只证明约 3.9 秒模型调用重叠 |
| 原生 Context 隔离、摘要与硬约束保真 | 🟡 | `build_context` 已接入提交路径并离线测试；真实压缩未验证（摘要功能目前关闭） |
| 默认记忆隔离 / DeerMem 复用 | ✅ | 隔离已做；DeerMem 已决定不接入，P3 由 MIS 轻量实现 |
| Artifact 写入、幂等、部分失败 | ✅ | P2-0E、0F |
| SSE + React 最小接入 | 🟡 | BFF、SSE 续传和 React 页已实现，演示模式走通，事件已按上游源码修正；未接真实 Gateway |
| A4 暂停与恢复、重启 | ✅ | P2-0D 补验 |
| PostgreSQL Checkpoint | ✅ | Checkpoint 恢复报告 |
| Sandbox 隔离与清理 | 🟡 | 能运行；不同 Specialist 隔离、网络 / 资源负例、取消清理、火绒复核未做 |
| C1 Span / trace_id 关联 | 🟡 | MIS 侧 Span 和导出、Gateway 内 LLM / Tool 记录汇入均已实现；未在真实 Gateway 中运行 |
| 架构设计定稿、ADR-0002 验证记录 | ⬜ | 等前面各项有结论 |

## 10. 接下来做什么

完整安排以 [P2 任务说明“下一步”](plans/P2_deerflow_integration.md#下一步) 为准，这里是摘要。

**公司电脑上已完成**（每阶段单独提交，证据见 Spike 报告[第 26 节](spike/P2_deerflow_integration.md#26-公司电脑预开发2026-12-17)和[第 27 节](spike/P2_deerflow_integration.md#27-公司电脑补充工作2026-12-25)；都未接真实 Runtime 验证）：

- 2026-12-17：最小 BFF REST / SSE、事件日志、`build_context`、C1 适配路径、React 验证页、评测集 M1 工具与 54 道草稿题。
- 2026-12-25：按上游源码修正事件处理，`build_context` 接入提交路径，Gateway 侧 Trace，锁定依赖许可证登记，DeerMem 定为不接入，第二个任务包草案与 19 道题，合并回答片段，BFF 重启后恢复角色和 A4 恢复段。

本地试用演示模式（不连 DeerFlow，不调模型）：

```powershell
$env:MIS_BFF_MODE = "demo"; uv run uvicorn mis.bff.main:app --port 8000
```

```powershell
npm --prefix frontend install; npm --prefix frontend run dev
```

然后打开 http://127.0.0.1:5173 。

| 顺序 | 内容 | 对应 P2 门槛 | 是否需要 Docker |
|---|---|---|---|
| 1 | BFF 接真实 Gateway：安装 `task_run_mapping.sql` / `run_events.sql`，核对上游事件形状，验证重连、A4 恢复、取消 | SSE + React | 需要 |
| 2 | 开启原生摘要，触发压缩后验证硬约束和 Evidence ID 不丢 | Context | 需要 |
| 3 | 启用 Gateway 侧 Trace 中间件，确认四个 Agent 的调用进入同一 trace | C1 | 需要 |
| 4 | Sandbox 隔离细项、网络 / 资源负例、取消清理 | Sandbox | 需要 |
| 5 | 镜像系统包的 SBOM | 版本锁定 | 需要 |
| 并行 | 评测集 M1：73 道题和新任务包由另一家模型交叉重做 + 人工审核；核对激光安全标准原文 | 不是门槛（A12 主线） | 不需要 |
| 收尾 | 负责人决定许可证留意项、P1 人工评审记录、火绒复核、架构定稿、ADR-0002 验证记录、P2 报告 | 全部 | 不需要 |

## 11. 待处理事项

- **评测集构建指南**仍是草案，E1–E5 待负责人决定；M1 试点题目进入审核前最好先过一遍。
- **公司电脑跑不了全部测试**：`MIS_TEST_DATABASE_URL` 指向个人电脑的 Docker；可在 Neon 建一个测试分支自行配置，或以 CI 为准。
- **P2 时间盒**一直没登记；Spike 报告里只有提议。
- 2026-12-16 已更新的过时状态：P2 任务说明补了逐项状态和下一步；开发计划勾选了有证据的 P2 项、D2 / D4 更新、P3 加入评测集验收；Spike 报告补了第 25 节剩余门槛；ADR-0002 和总体架构的状态描述已更正。
