# P2 任务说明：DeerFlow 集成验证

- 状态：P2 集成验证进行中，完整 P2 尚未验收；逐项进度见下文“任务进度”，下一步见“下一步”
- 日期：2026-11-08
- 更新：2026-11-08，增加 DeerFlow 原生 Context 验证、DeerMem 无正式库写入的候选抽取/去重 Spike 与回退决策
- 更新：2026-12-16，按 P2-0F 后的实际证据补逐项状态、剩余工作和执行顺序；评测集 M1 列为 P2 期间的并行任务（A12、开发计划 0.5）；记录负责人决定将进行中的分支同步到 `main`
- 更新：2026-12-17，记录公司电脑预开发结果：最小 BFF REST / SSE、事件日志、`build_context`、C1 适配路径、React 验证页和评测集 M1 工具；均未接真实 Runtime 验证，状态相应改为部分通过
- 更新：2026-12-25，更正“公司电脑能做的部分已全部完成”的说法，补记当天完成的 6 项（Spike 第 27 节），并调整个人电脑上的步骤
- 更新：2026-12-25，DeerMem 定为不接入（ADR-0002 修订），任务 4 完成；事件合并和重启恢复两个已知问题已处理（Spike 第 27.5 节）
- 依据：[ADR-0002](../adr/0002-agent-runtime-and-integration.md)、[开发计划](development_plan.md)
- 本文用于 P2 任务安排和阶段交接；每项结论的原始证据以 [Spike 报告](../spike/P2_deerflow_integration.md) 及其专项报告为准。

## 启动前准备

P1 的 T1–T8 已完成实现和自动验收，代码已合并 `main`；负责人最终人工评审记录仍需核对。启动条件的闭合情况：

| 条件 | 当前状态 |
|---|---|
| Spike 时间盒 | 未登记；Spike 报告第 6 节的两日时间盒只是提议，未批准 |
| 可运行 Docker 的环境 | 已有：负责人个人电脑 Docker Desktop / WSL2（P2-0F）与 GitHub Actions Docker CI；公司电脑不能安装 Docker |
| 上游版本 | DeerFlow v2.2.0，commit `58fc5bd5b8e6ea46538e9481ba06ca2a46e14e2a`；AIO Sandbox 1.11.0 镜像 digest 已固定；根许可证 MIT，锁定依赖已逐项登记，镜像系统包的 SBOM 未做 |
| 模型与预算 | OpenAI `gpt-6-luna`（Responses API）；P2 真实调用累计预算 10 USD，用量记录见 Spike 报告第 24.4 节 |
| 独立 runtime 数据库 | Neon 独立分支、受限 runtime 身份与 `runtime` schema 已建立，不改写 MIS 业务主数据 |

## 任务进度

状态：✅ 已通过、🟡 部分通过、⬜ 未开始。

| # | 任务 | 状态 | 证据 / 剩余 |
|---|---|---|---|
| 1 | 固定 DeerFlow Backend 版本，验证不依赖上游前端即可独立调用 | 🟡 | 独立调用、版本与镜像固定已通过（Spike 第 19、24 节）；锁定依赖的[许可证已登记](../spike/P2_license_inventory.md)；剩镜像系统包的 SBOM |
| 2 | MIS Adapter 的 ID 映射、状态和事件契约；配置 Copilot 与三个 Specialist | 🟡 | 四 Agent 配置、ID 映射持久化已通过（第 20–22 节）；MIS 事件契约与重连游标已实现（第 26 节），并按固定版源码修正（第 27.1 节）；真实 Gateway 待联调 |
| 3 | 原生子 Agent 隔离、Summarization、文件卸载；MIS Context Builder 只组装业务 Brief；压缩后硬约束 / Evidence ID 保真 | 🟡 | Brief 角色隔离在 P2-0F 中有 CANARY 证据；`build_context` 与保真检查已实现并离线测试（第 26 节），并已接入提交路径（第 27.2 节）；开启原生 Summarization 的真实压缩保真未验证 |
| 4 | 默认 MemoryMiddleware 隔离；DeerMem 抽取、去重、可选整合的候选复用 | ✅ | 隔离已通过（[Memory 专项](../spike/P2_memory_isolation.md)）；DeerMem [已决定不接入](../spike/P2_deermem_reuse.md)，走轻量回退，P3 实现；依据是源码评估，没有做真实模型实测 |
| 5 | Artifact 经 P1 模型、Evidence、规则校验后幂等写入；重放、部分失败与预算 | ✅ | 第 23.3、24.3 节；预算为 Spike 级 Guard，不是正式多进程预算治理 |
| 6 | PostgreSQL runtime Checkpoint、A4 提问、回答 Evidence、重启恢复与重复恢复防护 | ✅ | 第 20.2、21.4、22 节及 [Checkpoint 专项](../spike/P2_checkpoint_recovery.md) |
| 7 | Docker Sandbox 文件、网络、资源隔离及取消清理 | 🟡 | 容器 Sandbox 可运行并按生命周期回收（第 24 节）；剩不同 Specialist 之间的隔离实测、网络 / 资源负例、取消清理，以及火绒告警复核 |
| 8 | 最小 MIS REST / SSE 与 React 验证页；断流、重连及业务状态一致性 | 🟡 | BFF、事件日志、SSE 续传 / snapshot.required、错误归一化和 React 页已实现，演示模式下浏览器走通全流程（第 26 节）；与真实 Gateway 联调未做 |
| 9 | C1 适配路径、run_id / trace_id 关联和过程导出；补齐架构设计及 ADR-0002 验证记录 | 🟡 | MIS 侧 OpenTelemetry Span、run_id / trace_id 关联、骨架与内容分离、脱敏和导出已实现（第 26 节）；Gateway 内 LLM / Tool 记录与汇入代码已完成（第 27.3 节），未在真实 Gateway 中运行；正式 `trace` schema、保留策略与 Viewer 属于 P3 |

## 下一步

### 公司电脑上已完成（2026-12-17、2026-12-25）

每一阶段单独提交，细节见 Spike 报告[第 26 节](../spike/P2_deerflow_integration.md#26-公司电脑预开发2026-12-17)和[第 27 节](../spike/P2_deerflow_integration.md#27-公司电脑补充工作2026-12-25)：

| 内容 | 对应任务 | 提交 |
|---|---|---|
| MIS 事件契约与错误归一化 | 2、8 | `0221f6f` |
| 运行事件日志与续传游标（内存版 + PostgreSQL 版） | 8 | `347a124` |
| FastAPI BFF：REST / SSE、真实 DeerFlow 网关、演示模式 | 8 | `aa584e8` |
| `build_context` 与保真检查 | 3 | `62baf52` |
| C1 适配路径：OpenTelemetry Span 与导出 | 9 | `b6cddee` |
| React 验证页 + CI 前端任务 | 8 | `82761ea` |
| 评测集 M1：Schema、校验、判分、54 道 L1 草稿题 | 并行（A12） | `245cb50` |
| 按上游源码修正事件请求、角色识别和内部消息过滤 | 2、8 | `3155a49` |
| `build_context` 接入提交路径 | 3 | `9dec3dc` |
| Gateway 侧 LLM / Tool 记录并入运行 Trace | 9 | `1ed02b2` |
| 锁定依赖许可证登记 | 1 | `29a5c61` |
| DeerMem 复用或回退结论 | 4 | `61c305a`，决定见 ADR-0002 |
| 第二个任务包草案、19 道 T05 / T08 题 | 并行（A12） | `e2211b1` |
| 合并回答片段；BFF 重启后恢复角色和 A4 恢复段 | 2、8、9 | `b87c479` |

以上结论都属于“未接真实 Runtime 验证”。演示模式（`MIS_BFF_MODE=demo`）只证明 MIS 侧契约和页面，不是 Runtime 证据。

### 个人电脑（需要 Docker），按顺序

1. **BFF 接真实 Gateway**：在目标库安装 `docs/spike/sql/task_run_mapping.sql` 和 `run_events.sql`（需负责人批准），用 `MIS_BFF_MODE=deerflow` 跑固定场景；核对 DeerFlow `messages` / `custom` 事件的真实形状与 `normalize_runtime_event` 是否一致，并按 Spike 第 27.5 节核对回答片段合并和 BFF 重启后的恢复，验证断线重连、A4 回答恢复和取消。
2. **真实压缩保真**：开启原生 Summarization / 文件卸载，跑到触发压缩，用 `lost_facts` 检查 Checkpoint 是否保留全部固定事实。
3. **Gateway 侧 C1**：按 Spike 第 27.3 节启用 `TraceMiddleware`，确认 Lead 和三个 Specialist 的调用都进入同一 `trace_id`，且内容已脱敏。
4. **任务 7 剩余项**：同一规划中不同 Specialist 的 Sandbox 隔离、网络与资源负例、取消清理。
5. **镜像 SBOM**：对按 digest 固定的镜像生成系统包清单，补进[许可证登记](../spike/P2_license_inventory.md)。

### 评测集 M1 剩余

- 两个题集共 73 道题（54 + 19），目前都是 `auto_checked`：还需另一家模型独立重做（第 7 节第 4 步）和人工审核，才能进入 `reviewed` / `approved`。
- 新任务包 `raman_532_teaching` 是草案，同样需要交叉重做和人工审核；其中激光安全的两个功率上限取自二手说明，要用 IEC 60825-1 现行版原文核对。
- 评测集指南本身仍是草案，E1–E5 待负责人决定。

### P2 收尾

- 负责人决定：许可证登记中“需要留意”的项是否接受（任务 1）。
- 非开发事项：P1 负责人最终人工评审记录；火绒告警独立复核。
- 八章 Agent 架构设计按验证结果定稿；补 ADR-0002 验证记录；写 `docs/reviews/P2_report.md`，届时把 Spike 报告合并进阶段报告并整理 `docs/spike/` 脚本。

## 分支

开发在 `feat/p2-office` 上进行。2026-12-16 负责人决定把该分支同步合并到 `main`，以便各设备从 `main` 取得最新文档和已完成的 Spike 实现；**这次合并不代表 P2 验收通过**，P2 仍按本文和开发计划的门槛验收，之后继续在功能分支开发。

## 验收与交付

- 门槛与复现项以开发计划 P2 和 ADR-0002 为准，不将选型当作验收。DeerMem 不接入不等同于 Runtime 选型失败。
- 交付 `docs/spike/P2_deerflow_integration.md`：版本、环境、接口映射、测试、结果、缺口。
- PostgreSQL 持久化、暂停恢复、结构化产物或 Sandbox 隔离失败时记录证据，按 ADR-0002 重新评估；不静默更换 Runtime。
- 正式 Trace 存储与 Viewer 留 P3，真实数据源留 P4，C2 评分设施按 A12 推迟启用，正式 UI 与经验审核留 P5。
- P1 的业务对象、版本、证据、备份与规则始终独立于 Runtime。
