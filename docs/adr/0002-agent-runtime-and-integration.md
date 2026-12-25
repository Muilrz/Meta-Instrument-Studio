# ADR-0002 Agent Runtime 与 MIS 集成边界

- 状态：已接受（技术路线已确认；P2 集成验证进行中，完整 P2 尚未验收，不代表能力验收通过）
- 日期：2026-11-08
- 决策人：项目负责人
- 修订：2026-11-08，正式采用 DeerFlow Backend + MIS 自研 Web UI + MIS 自有业务后端，替代原 P2 多框架完整对比策略
- 修订：2026-11-08，明确原生 Context 复用及 DeerMem 候选抽取/去重/整合的受控复用路线；保留 MIS 权威数据、A2 人工晋升和 C2 经验治理
- 修订：2026-12-15，负责人确认需求清单 A12：复核并否决“直接启用原生记忆”和“复刻原生记忆”两种替代方案，维持 DeerMem 受控复用；C2 评分与自动生命周期推迟启用，V1 只做有效性保护和人工管理；自进化以离线 harness 改进为主线
- 修订：2026-12-16，只更新状态描述：P2 集成验证已开始、Spike 报告已生成；决策内容不变
- 修订：2026-12-25，负责人委托按源码评估处理：**不接入 DeerMem 的抽取、去重和整合，改用 MIS 自己的轻量实现**；依据见 [P2 DeerMem 评估](../spike/P2_deermem_reuse.md)。其他边界不变
- 相关：[总体架构](../architecture.md)、[Agent 内部架构设计](../design/agent_architecture.md)、[需求清单](../design/agent_architecture_requirements.md)、[开发计划](../plans/development_plan.md)、[ADR-0001](0001-repo-structure-and-stack.md)

验证记录（2026-11-15）：P2-0B 真实 Gateway Smoke、P2-0C 集成与 P2-0D 诊断/恢复证据见 [P2 Spike 报告第 19–21 节](../spike/P2_deerflow_integration.md)。选型决定不变，完整 P2 验收仍待关键缺口闭合；历史正文的“尚未执行”描述保留为决策当时状态。

验证记录（2026-12-16）：P2-0E Artifact 接收与 P2-0F 容器 Sandbox、三个真实 Specialist + Lead 汇总已通过，见 Spike 报告第 23–24 节；剩余门槛见[第 25 节](../spike/P2_deerflow_integration.md#25-p2-0f-之后的剩余门槛2026-12-16)。选型决定不变。

验证记录（2026-12-17）：公司电脑预开发完成 MIS 侧 BFF REST / SSE、事件日志、React 验证页、`build_context` 与 C1 Span 适配路径，均为离线 / 演示模式证据，未接真实 Gateway，见 Spike 报告[第 26 节](../spike/P2_deerflow_integration.md#26-公司电脑预开发2026-12-17)。选型决定不变。

## 背景

MIS 需要 Supervisor–Specialist 执行能力，同时必须独立管理需求版本、证据、产物、方案、经验记忆和 Trace。用户确认的路线是独立部署 DeerFlow Backend，MIS 自研 React 前端和业务后端；框架不能成为业务事实或跨项目记忆的唯一存储。

A1–A8、A12、C1、C2 和 G1–G6 继续生效（C2 的 V1 实施范围按 A12）。运行底座的默认行为必须适配 MIS 要求，不能反向改变业务数据契约、人工确认点或记忆治理规则。

## 候选与取舍

| 方案 | 取舍 |
|---|---|
| DeerFlow Backend + MIS UI / Backend | 采用；复用执行能力，通过 Adapter 隔离上游接口，业务资产和产品交互由 MIS 控制 |
| DeerFlow 全栈或 Fork 前端 | 不采用；仪器项目、证据链、版本、经验审核和管理页面由 MIS 统一设计，避免维护两套产品语义与前端升级分支 |
| LangGraph + Deep Agents 自建上层 | 保留为失败后的替代评估方向，本次不要求实现同等规模原型 |
| AgentScope | 保留为替代评估候选，本次不要求完整对比 |

以上是架构取舍，不是已完成的性能或兼容性评测。[历史调研](../research/MIS_Open_Source_Baseline_Research_2026-11-01.md) 保留原样；其中 Fork 应用、多方案比较等建议，由本 ADR 的当前决策覆盖。

## 决定

| 项目 | 决策 |
|---|---|
| Agent Runtime | DeerFlow |
| 集成方式 | 独立部署 DeerFlow Backend，由 MIS Backend 调用 |
| DeerFlow UI | 不使用，不 Fork DeerFlow Next.js 前端 |
| MIS Frontend | 完全自研 React + TypeScript |
| MIS Backend | 自建 BFF / Business API，负责权限和业务边界 |
| Agent 调度 | DeerFlow Lead Agent + SubAgents；分别承载 Project Copilot 与三个 Specialist |
| Context | DeerFlow 原生 SubAgent 隔离、Summarization、文件卸载和 Middleware；MIS Context Builder 仅轻量组装业务 Brief、权限、Evidence 和预算 |
| Memory | DeerFlow Checkpoint 负责工作记忆；DeerMem 的抽取、去重、整合**不接入**，由 MIS 轻量实现（2026-12-25）；MIS 负责 Project Memory、跨项目知识（以精选外部资料和实验室文档为主）、人工晋升及有效性管理；C2 评分推迟启用（A12）。不直接启用原生 MemoryMiddleware 作为正式记忆，也不复刻其实现 |
| 自进化 | MIS Evolution Service，以评测驱动的离线 harness 改进为主线：回归和人工批准后发布 |
| Tools | DeerFlow Tools / MCP + MIS Tool Gateway |
| Sandbox | DeerFlow Docker Sandbox，P2 验证文件、网络、资源隔离 |
| 业务存储 | MIS 独立管理 PostgreSQL + pgvector，沿用既有 schema 边界 |
| Runtime Checkpoint | 优先 PostgreSQL 独立 `runtime` schema，P2 验证兼容性；不能降级为生产 SQLite 或仅内存存储 |

### 复用与自研职责

- **DeerFlow**：Agent Runtime、Supervisor/SubAgent、通用 Context 能力、Skills、Tools、MCP、Sandbox、Checkpoint。通过配置、官方扩展接口和适配层使用这些能力。
- **MIS Backend**：Business API / BFF、Project Service、DeerFlow Adapter、Context Builder、Memory Service、Evolution Service、确定性规则与权限管理；负责业务写入、版本和证据引用校验。
- **MIS Frontend**：项目与会话工作空间、运行状态、人工提问、证据与产物查看、经验治理；只依赖 MIS API 与事件契约。
- **MIS Data Layer**：`mis` 保存业务记录，`knowledge` 保存知识与经验治理，`trace` 保存 C1 Skeleton / Payload，`runtime` 保存执行状态，`cache` 保存外部缓存。原始文件仍按 ADR-0001 由 MIS 管理文件和哈希引用。

Project Copilot 拥有需求拆解和方案汇总的业务责任，DeerFlow Lead Agent 提供执行载体。Task Orchestrator 是逻辑职责：MIS 提交依赖、预算、约束和接收条件，DeerFlow 执行并行、重试、暂停和恢复；不再建设一套并行的通用 Agent 调度引擎。

Specialist 不直接通信，返回结构化结果给 Copilot。运行层不能直接改写 `mis` / `knowledge` 业务主数据；调用 MIS 授权服务写入，数据库权限遵循 ADR-0001。

### Context 和 DeerMem 复用决策（2026-11-08，DeerMem 部分于 2026-12-25 修订）

> **2026-12-25 修订**：P2 源码评估表明，DeerMem 的抽取会按固定规则丢弃项目级内容，去重会把矛盾的结论合并掉，合并后只留一个来源，不满足下面的要求。因此采用下文“无法低侵入复用时”的回退路线：候选提取（P3）和关系判断（P4）由 MIS 实现，不接入 DeerMem 代码，也不再做固定样本实测。依据和回退方案见 [P2 DeerMem 评估](../spike/P2_deermem_reuse.md)。下面保留 2026-11-08 的原文；其中阻断自动写入、来源保留、人工审核等要求继续有效。

- **Context 不重造通用引擎**：DeerFlow 负责子 Agent 隔离、运行历史摘要/压缩、文件卸载和 Checkpoint；MIS Context Builder 收敛为 Business Context Assembler，按 `project_id`、Agent 角色、已确认基线、Evidence、Brief 与预算选择业务片段。P2 验证摘要不丢硬约束和 Evidence ID。
- **三层 Memory 边界不变**：Working Memory 属于 Runtime；Project Memory 以 Project Service/`mis` 为事实权威；Lab Knowledge 和 Experience Memory 共同落在 MIS `knowledge`，经作用域和审核状态过滤。DeerMem 的默认文件/SQLite 索引不成为正式项目事实或经验的第二份权威数据。
- **复用算法、控制写入**：优先研究 DeerMem 已有事实提取、摘要、候选近重复检测、可选整合及相关检索能力，通过公开接口或薄 Adapter 输出 **ExperienceCandidate**；P2 必须核实具体版本中是否可脱离其自动持久化独立调用，不能假定组件直接提供稳定公共 API。无法低侵入复用时使用轻量候选提取/关系判定实现，不为追求复用侵入核心 Runtime。
- **阻断未经审核的自动长期记忆**：DeerFlow 原生 MemoryMiddleware 对正式长期知识的自动写入、默认读回和隐藏上下文注入必须禁用/隔离；这不等于弃用其提取/去重算法。MIS 只允许 A2 业务事件产生候选，候选进入 Promotion Pool；去重/整合均保留来源、证据、项目作用域和候选版本，冲突不自动覆盖；人工审核通过后才能成为正式 ExperienceMemory。
- **不替换 C2**：DeerMem 内置的 staleness、自动合并、事实删除不能覆盖 MIS 的有效性保护和人工管理，C2 评分启用后也不能覆盖评分和生命周期；正式经验变更仍需版本化和必要的重新审核。
- **验证与分阶段实施**：P2 在临时存储中用固定样本做抽取/去重/可选整合 Spike（含误合并、跨项目泄漏、来源丢失与回退成本）；P3 用 A2 前四类事件触发候选提取，P4 落地关系判断和持久化，P5 人工审核并开放经验检索。DeerMem 的可选功能复用不成功需记载回退，并不自动意味着 DeerFlow Agent Runtime 验收失败。

### 原生记忆替代方案复核（2026-12-15）

负责人复核了两种替代方案，均不采用，维持上一节路线：

| 方案 | 不采用的原因 |
|---|---|
| 直接启用原生 MemoryMiddleware 作为正式记忆 | P2-0C 发现原生作用域没有 MIS `project_id`，会串项目；默认存储为 DeerFlow 目录下的文件和 FTS5 SQLite，不在 PostgreSQL，形成第二份权威数据；隐藏注入使同一考题前后输入不同，回归结果不可比较；Specialist 在固定版本中不写也不读原生记忆 |
| 复刻原生记忆再自行扩展 | 等于长期维护一份 fork，DeerFlow 升级时要同步；与 A9“不改核心、优先官方扩展”相悖，收益不比直接调用高 |

同时确认（A12）：跨项目知识以精选外部资料和实验室文档为主；经验记忆保留 A2 人工审核，C2 评分与自动生命周期推迟启用；Agent 效果改进主要通过 A6/A8 的评测驱动离线 harness 改进。

### 集成与版本策略

1. 前端只调用 MIS Backend / BFF，不能直连 DeerFlow Gateway 或使用上游 Thread / Run / SSE 格式作为产品契约。
2. DeerFlow Adapter 封装 Gateway 调用、ID 映射、事件转换、暂停恢复、错误归一化与结构化产物接收；Gateway 到 Harness 是 DeerFlow Backend 内部逻辑，不要求拆成两个独立部署服务。
3. MIS Context Builder 仅选择授权业务片段、Brief、审核后记忆引用和预算约束；DeerFlow Middleware 处理运行期隔离、摘要和文件卸载。不另建通用 Context Engine，不得绕过 MIS 的隔离与来源规则。
4. 不直接修改 DeerFlow 核心执行引擎，优先官方扩展接口。无法满足关键要求时先启动重新评估，不默认通过侵入式补丁或长期 Fork 解决。
5. 必须锁定上游 release 对应的完整 commit；没有 release 时锁定完整 commit。P2 开始前登记 commit、依赖锁、镜像 digest、配置与适配器版本及许可证核查结果；禁止使用浮动 main / latest 作为可复现基线。
6. 本次没有指定已验收版本，不虚构 commit 或兼容性结论。P2 报告必须补齐上述版本信息和复现命令；升级必须重跑集成契约与 Raman 回归并保留回滚版本。

## 理由与证据边界

DeerFlow 官方资料描述了 Lead Agent、Subagent、Middleware、Tools / MCP、Skills、Sandbox 和 Gateway 能力，适合作为复用执行层的起点。MIS 自研 UI 与 Backend 则保持仪器业务契约、记忆治理和运行底座解耦。

参考：[官方仓库与许可证](https://github.com/bytedance/deer-flow)、[官方 Backend 架构说明](https://github.com/bytedance/deer-flow/blob/main/backend/README.md)（查阅日期：2026-11-08；链接为上游可变分支，仅用于能力背景，P2 必须改用被锁定 commit 的证据）。官方能力说明不等于 MIS 的 PostgreSQL、隔离、暂停恢复或结构化产物要求已通过验证。

## P2 集成验证与采用门槛

P2 改为 DeerFlow Integration Spike，不再要求至少两个框架完成全量比较。以固定 Raman 材料与模拟工具验证：

- Backend 无需 DeerFlow 前端即可独立被 MIS 调用；Lead Agent + 三个 Specialist 可配置并执行。
- 轻量 Context Builder 与 Specialist 隔离；默认 MemoryMiddleware 对正式库的自动写入/读回和隐藏注入隔离；DeerMem 提取、去重、整合的复用已于 2026-12-25 定为不接入，走轻量回退。
- 结构化 AgentArtifact 经 MIS 校验后幂等写入 Project Service；异常、重复回调和部分失败不会丢失或重复业务记录。
- MIS REST / SSE 契约和 React 最小接入；A4 提问、持久暂停、进程重启后的回答与恢复。
- PostgreSQL Checkpoint 在独立 schema 中恢复运行，不将运行状态变成业务主数据。
- Docker Sandbox 文件、网络、资源隔离和失败清理；隔离需求以实测为准。
- C1 关键 Span、MIS run_id / OpenTelemetry trace_id 关联和导出能力，可通过适配器实现；正式 Trace 存储与 Viewer 在 P3 实现。

产出计划中的 `docs/spike/P2_deerflow_integration.md`，逐项记录版本、配置、测试、结果和缺口，并更新本 ADR 的验证记录。该报告已生成并持续更新（见文件开头的验证记录）；报告存在本身不代表门槛通过，以其中逐项结论为准。

## 后果与重新评估条件

采用独立运行服务会增加部署、版本协调、事件映射和故障恢复工作；MIS 同时承担自研产品 UI、业务后端、Context、Memory 和 Evolution 的维护成本。

以下任一关键要求不能在约定时间盒内通过配置、官方扩展或 Adapter 满足，即触发 Runtime 重新评估：PostgreSQL 持久化、暂停恢复、结构化产物、Sandbox 隔离。上下文隔离、阻断未经审核的自动长期记忆写入/隐藏注入或必要观测边界无法满足时，同样不得带缺陷进入 P3；DeerMem 候选抽取/去重无法安全复用时采用已记录的轻量回退方案，不单独触发 Runtime 重新选型。

验证失败时记录证据和失败原因，再按相同业务契约评估 LangGraph + Deep Agents、AgentScope 等替代方案。替代 Runtime 的采纳须负责人确认并修订本 ADR，不静默切换。路线已确认与实现验收通过是两件事；进入 P3 必须有验证通过记录。

本 ADR 明确前端采用 React + TypeScript，覆盖 ADR-0001 中“前端框架尚待后续 ADR 决定”的未决部分；不改变 ADR-0001 整体待评审状态，也不提前决定 monorepo 工具。
