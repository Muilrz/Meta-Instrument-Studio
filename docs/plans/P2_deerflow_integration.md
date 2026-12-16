# P2 任务说明：DeerFlow 集成验证

- 状态：P2 集成验证进行中，完整 P2 尚未验收；逐项进度见下文“任务进度”，下一步见“下一步”
- 日期：2026-11-08
- 更新：2026-11-08，增加 DeerFlow 原生 Context 验证、DeerMem 无正式库写入的候选抽取/去重 Spike 与回退决策
- 更新：2026-12-16，按 P2-0F 后的实际证据补逐项状态、剩余工作和执行顺序；评测集 M1 列为 P2 期间的并行任务（A12、开发计划 0.5）；记录负责人决定将进行中的分支同步到 `main`
- 依据：[ADR-0002](../adr/0002-agent-runtime-and-integration.md)、[开发计划](development_plan.md)
- 本文用于 P2 任务安排和阶段交接；每项结论的原始证据以 [Spike 报告](../spike/P2_deerflow_integration.md) 及其专项报告为准。

## 启动前准备

P1 的 T1–T8 已完成实现和自动验收，代码已合并 `main`；负责人最终人工评审记录仍需核对。启动条件的闭合情况：

| 条件 | 当前状态 |
|---|---|
| Spike 时间盒 | 未登记；Spike 报告第 6 节的两日时间盒只是提议，未批准 |
| 可运行 Docker 的环境 | 已有：负责人个人电脑 Docker Desktop / WSL2（P2-0F）与 GitHub Actions Docker CI；公司电脑不能安装 Docker |
| 上游版本 | DeerFlow v2.2.0，commit `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`；AIO Sandbox 1.11.0 镜像 digest 已固定；根许可证 MIT，依赖与镜像系统包的逐项许可证 / SBOM 审计未做 |
| 模型与预算 | OpenAI `gpt-6-luna`（Responses API）；P2 真实调用累计预算 10 USD，用量记录见 Spike 报告第 24.4 节 |
| 独立 runtime 数据库 | Neon 独立分支、受限 runtime 身份与 `runtime` schema 已建立，不改写 MIS 业务主数据 |

## 任务进度

状态：✅ 已通过、🟡 部分通过、⬜ 未开始。

| # | 任务 | 状态 | 证据 / 剩余 |
|---|---|---|---|
| 1 | 固定 DeerFlow Backend 版本，验证不依赖上游前端即可独立调用 | 🟡 | 独立调用、版本与镜像固定已通过（Spike 第 19、24 节）；剩依赖与镜像的许可证 / SBOM 登记 |
| 2 | MIS Adapter 的 ID 映射、状态和事件契约；配置 Copilot 与三个 Specialist | 🟡 | 四 Agent 配置、ID 映射持久化已通过（第 20–22 节）；事件重连契约并入第 8 项 |
| 3 | 原生子 Agent 隔离、Summarization、文件卸载；MIS Context Builder 只组装业务 Brief；压缩后硬约束 / Evidence ID 保真 | ⬜ | Brief 角色隔离在 P2-0F 中有 CANARY 证据；`build_context` 未实现，Summarization 在 Spike 中关闭，压缩保真未验证 |
| 4 | 默认 MemoryMiddleware 隔离；DeerMem 抽取、去重、可选整合的候选复用 | 🟡 | 隔离已通过（[Memory 专项](../spike/P2_memory_isolation.md)）；DeerMem 候选复用未做，可选，P3 候选生成前必须定复用或回退 |
| 5 | Artifact 经 P1 模型、Evidence、规则校验后幂等写入；重放、部分失败与预算 | ✅ | 第 23.3、24.3 节；预算为 Spike 级 Guard，不是正式多进程预算治理 |
| 6 | PostgreSQL runtime Checkpoint、A4 提问、回答 Evidence、重启恢复与重复恢复防护 | ✅ | 第 20.2、21.4、22 节及 [Checkpoint 专项](../spike/P2_checkpoint_recovery.md) |
| 7 | Docker Sandbox 文件、网络、资源隔离及取消清理 | 🟡 | 容器 Sandbox 可运行并按生命周期回收（第 24 节）；剩不同 Specialist 之间的隔离实测、网络 / 资源负例、取消清理，以及火绒告警复核 |
| 8 | 最小 MIS REST / SSE 与 React 验证页；断流、重连及业务状态一致性 | ⬜ | 只有 Adapter 事件信封函数 |
| 9 | C1 适配路径、run_id / trace_id 关联和过程导出；补齐架构设计及 ADR-0002 验证记录 | ⬜ | 未开始；正式 `trace` schema、保留策略与 Viewer 属于 P3 |

## 下一步

公司电脑没有 Docker，测试库在个人电脑上。公司电脑上的工作只依赖 Adapter 规整后的事件、Neon 开发库和离线测试，推送后以 CI 结果为准；涉及真实 Runtime 的结论统一标注“未接真实 Runtime 验证”，回个人电脑补真实联调。

**公司电脑（不需要 Docker），按顺序：**

1. **最小 BFF REST / SSE**（任务 8 后端部分）：项目与运行查询、启动 / 取消、A4 回答提交；MIS 自有事件格式、ID 映射查询、断线重连与快照、错误归一化。前端契约不使用上游 ID 或事件。
2. **`build_context` 与压缩保真离线测试**（任务 3）：按[内部架构设计 3.1 节](../design/agent_architecture.md#31-context-builder-契约)实现 `build_context(project_id, agent_profile, brief, token_budget)`，验证跨项目 / 角色隔离、预算分配，以及指定参数、单位、硬约束、未知标记和 Evidence ID 在 Brief 中保留。
3. **C1 适配路径**（任务 9）：在 Adapter / Middleware 层采集 LLM、Tool、Rule、Human 等关键 Span，关联 MIS run_id 与 OpenTelemetry trace_id，验证层级与内容可导出。只做到 Spike 级证据，正式 Collector 与存储留 P3。
4. **React 最小验证页**（任务 8 前端部分）：只调用 BFF，展示运行进度、Artifact 与 A4 提问回答，验证断线重连。

**并行：评测集 M1**（A12 主线，不阻塞 P2 门槛）：按[评测集构建指南](../design/evaluation_set_guide.md)从 `raman_baseline` 拆出约 50 道单步题，新出 1 个任务包，实现格式校验和判分脚本，记录各环节耗时和问题。M2（开发集 / 留出集划分并冻结）须在 P3 开始改 Prompt / Skill 之前完成。

**个人电脑（需要 Docker）：**

- 任务 7 剩余项：同一次规划中不同 Specialist 的 Sandbox 隔离、网络与资源负例、取消清理。
- 任务 3：开启原生 Summarization / 文件卸载后的真实压缩保真验证。
- 任务 8：BFF SSE 与真实 Gateway 联调。

**P2 收尾：**

- 依赖与镜像许可证 / SBOM 登记（任务 1）；DeerMem 复用或回退结论（任务 4）。
- 非开发事项：P1 负责人最终人工评审记录；火绒告警独立复核。
- 八章 Agent 架构设计按验证结果定稿；补 ADR-0002 验证记录；写 `docs/reviews/P2_report.md`，届时把 Spike 报告合并进阶段报告并整理 `docs/spike/` 脚本。

## 分支

开发在 `feat/p2-office` 上进行。2026-12-16 负责人决定把该分支同步合并到 `main`，以便各设备从 `main` 取得最新文档和已完成的 Spike 实现；**这次合并不代表 P2 验收通过**，P2 仍按本文和开发计划的门槛验收，之后继续在功能分支开发。

## 验收与交付

- 门槛与复现项以开发计划 P2 和 ADR-0002 为准，不将选型当作验收。DeerMem 可选能力不满足低侵入复用条件时输出回退方案，不直接等同于 Runtime 选型失败。
- 交付 `docs/spike/P2_deerflow_integration.md`：版本、环境、接口映射、测试、结果、缺口。
- PostgreSQL 持久化、暂停恢复、结构化产物或 Sandbox 隔离失败时记录证据，按 ADR-0002 重新评估；不静默更换 Runtime。
- 正式 Trace 存储与 Viewer 留 P3，真实数据源留 P4，C2 评分设施按 A12 推迟启用，正式 UI 与经验审核留 P5。
- P1 的业务对象、版本、证据、备份与规则始终独立于 Runtime。
