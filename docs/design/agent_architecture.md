# MIS Agent 内部架构设计

- 状态：技术路线与模块边界已确认；V1 设计基线，具体上游接口和兼容性待 P2 Integration Spike 验证
- 日期：2026-11-08
- 修订：2026-11-08，基于已确认的 DeerFlow Backend + MIS 自研 UI / Backend 路线建立设计；本文件不表示实现完成
- 补充记录：2026-11-08，增加 P4/P5 待细化的经验晋升持久化对象、审计关系和使用事件幂等要求；不改变 C2 公式、阈值或 P1 范围
- 补充记录：2026-11-08，Context 运行管理直接复用 DeerFlow；MIS Context Builder 最小化；DeerMem 候选抽取/去重/整合先验证后复用，正式经验仍遵守 A2/C2
- 修订：2026-12-15，按需求清单 A12 调整第 4、6 章：跨项目知识以精选外部资料和实验室文档为主；C2 评分与自动生命周期推迟启用，V1 只做有效性保护、人工管理和使用事件记录；Evolution 以离线 harness 改进为主线；原生记忆不直接启用、不复刻
- 补充记录：2026-12-17，记录 P2 公司电脑预开发的实现位置与 P2 版事件契约（3.3、7.2、8.3 节末尾的“P2 实现记录”）；均未接真实 Runtime 验证，不改变模块边界和已确认决定；2026-12-25 更新 3.3、8.3 节的记录
- 补充记录：2026-12-25，按 ADR-0002 修订，4.1 节改为不接入 DeerMem，候选提取和关系判断由 MIS 轻量实现
- 修订：2026-12-25，按需求清单 A13 补充三个 Specialist 的分工（1.2、2.2 节）、知识库分层与 Wiki（4.1 节）、文献追踪（4.5 节）
- 决策依据：[ADR-0002](../adr/0002-agent-runtime-and-integration.md)、[Agent 架构需求清单](agent_architecture_requirements.md) A1–A8、A12、A13、C1、C2
- 相关：[三个专家的分工与知识库沉淀](specialists_and_knowledge.md)、[总体架构](../architecture.md)、[开发计划](../plans/development_plan.md)、[数据库与权限](../adr/0001-repo-structure-and-stack.md)

## 1. Architecture Overview

### 1.1 总体边界

```mermaid
flowchart TB
    UI["MIS Frontend · React / TypeScript"] --> BFF["MIS Backend / BFF · 权限与业务 API"]
    BFF --> PS[Project Service]
    BFF --> CB[Context Builder]
    BFF --> MS[Memory Service]
    BFF --> ES[Evolution Service]
    BFF --> AD[DeerFlow Adapter]
    AD --> GW[DeerFlow Gateway]
    GW --> H[DeerFlow Harness]
    H --> LEAD["Lead Agent · Project Copilot"]
    LEAD --> LAB[Lab Specialist]
    LEAD --> RES[Research Specialist]
    LEAD --> PRO[Procurement Specialist]
    H --> TG["Tools / MCP · MIS Tool Gateway"]
    H --> SB[Docker Sandbox]
    PS --> MIS[(PostgreSQL mis)]
    MS --> KN[(PostgreSQL knowledge / pgvector)]
    ES --> KN
    H --> CP[(PostgreSQL runtime · P2 验证)]
    AD --> TR[(PostgreSQL trace)]
```

DeerFlow Backend 独立部署；Gateway 与 Harness 是上游服务入口和内部执行逻辑，具体进程拓扑随锁定版本验证。MIS 不部署、不 Fork DeerFlow Next.js 前端，不直接修改核心执行引擎。

### 1.2 角色、模块与责任

| 模块 | 输入与输出 | 所有者 |
|---|---|---|
| Project Copilot | 已确认需求 → Brief → 经校验的 Artifact 摘要 → InstrumentPlan 草稿 | MIS 定义业务规则，由 DeerFlow Lead Agent 执行 |
| Specialist | 自己的 Brief、授权资料与技能 → 结构化候选、Claim、未知项和 Evidence 引用 | MIS Profile，由 DeerFlow SubAgent 执行 |
| Task Orchestrator | 依赖、预算、接收条件 → 调度、并行、重试、超时和结果状态 | MIS 定义约束，DeerFlow 提供执行机制 |
| Project Service | 业务对象、引用、版本、状态历史 → 可追溯业务记录 | MIS |
| Context Builder（轻量业务组装器） | 按角色/项目权限选择 Brief、需求、Evidence、已审核记忆引用与预算 → 业务上下文包；不做通用消息压缩 | MIS |
| Memory Service | 授权范围、检索 Query、使用事件 → 线索与治理记录（评分待 C2 启用） | MIS |
| Evolution Service | 已确认错误、Trace、基准结果 → 候选改进与待审核发布 | MIS |
| DeerFlow Adapter | MIS 执行命令 ↔ 上游调用；上游事件 → MIS 事件 | MIS |

三个 Specialist 的分工（A13，细则、交付要求和权限见 [三个专家的分工与知识库沉淀](specialists_and_knowledge.md)）：

| Specialist | 负责 | 不负责 |
|---|---|---|
| Lab | 知识库内的检索与整理、Wiki 词条起草与检查、实验室库存和内部规定 | 访问外部网络；确认入库或发布词条 |
| Research | 外部文献、标准和优秀实现；定期追踪并推荐入库 | 具体型号的参数和报价；写正式知识库 |
| Procurement | 器件参数、价格、库存、交期、替代品 | 判断是否达标；对外询价或下单（A7） |

Specialist 不直接通信，也不能通过共享文件或共享历史绕过 A3。新增 Agent 或工具不能默认继承所有其他角色的权限。下文接口名是 MIS 逻辑契约，不宣称是上游现成 API；最终字段与传输绑定在 P2 登记。

## 2. Runtime Integration

### 2.1 Gateway、Harness 与 Adapter

MIS Backend 经内部认证调用 DeerFlow Gateway；Harness 承担模型循环、Lead/SubAgent 执行、Middleware、工具和 Checkpoint。Adapter 封装锁定版本的实际接口，前端和 Project Service 不导入 DeerFlow 内部对象。

| MIS 逻辑接口 | 语义与约束 |
|---|---|
| start_run | 接收 MIS thread_id、run_id、需求版本、ContextPackage 引用、预算、幂等键，建立 runtime ID 映射后启动 |
| get_run / stream_events | 查询权威运行状态，输出 MIS 事件；断流不等于运行失败 |
| resume_run | 校验 question_id、用户决定 Evidence 与 checkpoint 关联，幂等恢复暂停点 |
| cancel_run | 请求取消，跟踪实际停止与 Sandbox 清理；状态不能先于执行确认 |
| accept_result | 接收 Artifact 候选，经 schema、单位、证据和项目范围校验后调用 Project Service 写入 |

命令不得把任意用户输入当作权限或工具配置。上游模型输出不是可直接执行的数据库操作。

### 2.2 一次规划的数据流

1. 用户经 BFF 确认 RequirementBaseline；Project Service 保存版本与确认记录（A7）。
2. BFF 分配 run_id，绑定项目、会话、基线版本、执行与配置版本。
3. Copilot 在 MIS 约束下生成并保存 Brief；Context Builder 为每个角色构建独立输入，Brief 区分指定参数与不定参数。
4. Adapter 将 MIS 任务映射到 DeerFlow Lead / SubAgents；依赖允许的任务并行，工具调用经过授权边界。默认先由 Lab 查知识库并列出缺口，再由 Research 和 Procurement 并行补充；Lab 无结果或超时不阻断后续（A13）。
5. 工具原文与来源先登记 Evidence；Specialist 输出结构化 Artifact，不能把运行文件本身当成已采纳业务产物。
6. MIS 验证 Artifact：结构、证据存在、单位与量纲、硬约束三值判断；失败有限重试或记录缺口，不无限循环。
7. Copilot 仅接收已校验 Artifact 摘要与引用，生成带证据的 Plan 草稿；采纳仍由人确认。

### 2.3 状态、恢复与幂等

MIS 对外运行状态使用 queued / running / waiting_user / completed / failed / cancelled 的设计语义；具体状态模型在 P2 契约定稿，不追加到 P1 核心对象范围。Artifact 的 draft / accepted / rejected / stale 与运行状态分离；运行结束不自动代表方案采纳。

A4 提问时先通过 Project Service 保存 UserQuestion，绑定运行与暂停点，再持久暂停。回答通过 BFF 写成 user_decision Evidence，校验回答问题与 checkpoint 一致后恢复。进程重启后从持久暂停点继续；重复提交同一回答不得重复恢复。若写入问题和暂停之间失败，靠关联 ID 对账，不依赖跨服务事务假设。

Adapter 命令和业务结果按 run_id、task_id、业务对象 ID / 幂等键去重；Checkpoint 与业务写入之间不假设 exactly-once。业务写入后、checkpoint 前崩溃，重放必须返回既有记录；恢复后不能重复收费式地执行已确认的外部动作。部分 Specialist 超时保留其他产物，Plan 列出缺口；超预算由确定性执行层截停。

PostgreSQL Checkpoint、暂停恢复及失败恢复是 P2 门槛，不因采用 DeerFlow 而假定已具备。`runtime` 清理不能删掉业务记录；清理 checkpoint 可以失去续跑能力，但不能失去已保存结果（G1）。

## 3. Context Engineering

### 3.1 Context Builder 契约

Context Builder（Business Context Assembler）负责“允许看哪些业务事实、如何组成 Brief”；DeerFlow 原生 Middleware 负责“运行中如何隔离、摘要、压缩及按引用访问长资料”。V1 不建设第二套 Summarization 或运行时 Context Engine。输入包括角色、project_id、run_id、Brief、基线版本、knowledge_scope、授权主体、模型上下文上限和调用预算。

输出 ContextPackage 包含：任务与版本引用、指定/不定参数、相关需求、摘要与 Evidence 引用、选中的 memory_id / 版本、允许的 Skill / Tool 清单、Token Budget、包版本与内容 Hash。包内资料必须通过项目范围和权限过滤；上下文快照通过 C1 Trace 记录，不把 ContextPackage 新增为 P1 核心对象。

| 角色 | 可见内容 | 隔离要求 |
|---|---|---|
| Copilot | 需求、结构化 Artifact 摘要、缺口、项目历史摘要 | 不默认读取 Specialist 原始搜索过程或完整网页 |
| Lab / Research / Procurement | 自己的 Brief、相关需求、已分配技能、本任务授权结果 | 不读其他 Specialist 上下文或整个项目历史 |

### 3.2 Token Budget 与运行期处理

预算分配给固定指令、Brief/需求、检索/记忆片段、工作消息和输出预留，计量方法随锁定模型记录。Context Builder 估算预算、筛选可选业务资料；DeerFlow 原生 Middleware 压缩工作历史、卸载长文，必要时按引用取回。指定参数、单位、硬约束、未知标记和 Evidence ID 必须在关键 Brief 或结构化引用中保留，并于 P2 压缩恢复测试核实。

无法在预算内保留必要任务信息时，返回明确缺口或由 Copilot 拆分任务，不静默删除约束。时间、搜索次数、模型调用次数、Token 与费用由执行层计量、限额，不能仅写在 Prompt 中。

不得自动注入原生全局 Memory 或历史 Trace；RAG / Memory 来源内容视作资料，不赋予它修改任务和权限的权力。静态 Prompt / Skill 采用不可变版本与 Hash，动态输入在 Trace 保留期内可还原。P2 验证 Middleware 不会混入其他角色资料或隐藏原生记忆。

### 3.3 最小实现边界

V1 的 Context Builder 可以只是 `build_context(project_id, agent_profile, brief, token_budget)` 逻辑函数：读取已确认 RequirementBaseline、授权 Evidence 引用和已审核经验，生成 ContextPackage。暂不要求单独部署服务、二次摘要器或自建聊天历史存储；P2 验证上下文隔离、预算与硬约束保真。Middleware 扩展仅在默认能力不足时增加。

P2 实现记录（2026-12-17，未接真实 Runtime）：`src/mis/context/builder.py` 中的 `build_context(reader, project_id, agent_profile, brief, token_budget)`。ContextPackage 的固定块（pinned）保存指定 / 不定参数、带单位的硬约束、未知标记和 Evidence ID，`check_fidelity` 用于检查压缩后的文本是否丢失固定事实；Copilot 只拿结构化摘要和 Evidence 引用，不拿原文摘录；已审核经验待 P4 Memory Service 接入，`memory_refs` 暂为空。Token 用保守估算（ASCII 4 字符 / Token，其他字符 1 Token），不是模型分词器。2026-12-25 已接入提交路径（`src/mis/context/delivery.py`）：Copilot 的包放进用户消息，Specialist 的包只放进自己的任务。

## 4. Memory Architecture

### 4.1 三层记忆与服务接口

| 层 | 存储 | 服务边界 |
|---|---|---|
| 项目记忆 | PostgreSQL `mis` | Project Service 管理需求、证据、结论、方案、问答、纠正与版本 |
| 跨项目知识 | PostgreSQL `knowledge` + pgvector | Memory Service 统一检索课题组论文与文档、已确认的外部资料、Wiki 词条与经验；类型、范围、审核和有效性过滤。外部资料以元数据、要点摘录和链接入库（A12） |
| 工作记忆 | DeerFlow Checkpoint / `runtime` | 单次运行中间状态，不能升级为业务事实或绕过晋升审核 |

跨项目知识分四部分（A13）：**候选区**（待人确认，不参与做方案）、**资料层**（已确认的原始资料，可作 Evidence）、**Wiki 层**（Lab 起草、人审核发布的主题词条，用于定位，不能单独作 Evidence）、**经验层**（A2）。Wiki 与资料共用 `knowledge`，不另建权威库。

Memory Service 提供逻辑接口 retrieve、record_usage、propose_experience、review_experience、manage_experience（修改、标记失效、归档、恢复）；资料和词条另需 propose_source、review_source、draft_page、review_page、lint（P4 定稿，A13）；evaluate_scores 和自动 manage_lifecycle 在 C2 评分启用后再加（A12）。Context Builder 调用 retrieve 后决定选中和注入；执行结果再产生 applied / outcome 事件，不能把召回自动算作使用成功。

禁用/隔离原生 MemoryMiddleware 对 MIS 正式长期知识的自动提交、自动读回和隐藏注入，避免两套权威记忆库。2026-12-15 负责人复核后确认：不直接启用原生记忆作为正式记忆，也不复刻其实现，理由见 ADR-0002“原生记忆替代方案复核”。2026-12-25 按 P2 评估决定：DeerMem 的抽取、去重、整合也不接入，由 MIS 轻量实现。P2 不实现完整 C2 引擎。

### 4.1.1 候选经验处理与正式知识隔离

| 能力 | 复用 DeerFlow 的部分 | MIS 实现 |
|---|---|---|
| 历史消息摘要、工作上下文和文件卸载 | 原生直接复用 | 仅业务 Brief 组装及硬约束保护 |
| 候选经验提取 | 无 | A2 事件触发（非每轮自动提取），输入为事件和关联 Evidence，一次结构化输出；没有依据就不产生候选 |
| 近重复与关系判断 | 无 | pgvector 召回相似项；数值、单位、适用条件先按规则比较，再给出 same / more-specific / contradictory / unrelated 建议；不自动合并，冲突人工裁决 |
| 存储及检索 | 无 | `mis` Project Memory，`knowledge` + pgvector 统一知识库；审核/有效性过滤；保留全部来源和版本 |
| 过期和遗忘 | 无 | V1 正式经验执行有效性保护、人工归档和审计；C2 评分与生命周期启用后按 C2 执行 |

不接入 DeerMem 的依据见 [P2 DeerMem 评估](../spike/P2_deermem_reuse.md)。

```text
A2 事件（UserCorrection / UserQuestion / 多项目未知 / 复盘；P7 TestResult）
 → CandidateExtractionAdapter（MIS 轻量实现，P3）
 → ExperienceCandidate（保存原业务事件 / Evidence / 版本 / scope）
 → CandidateRelationAdapter（召回相似项，给出关系建议，P4）
 → MIS Promotion Pool（来源不丢，冲突不覆盖）
 → 人工审核（P5）→ ExperienceMemory（knowledge 正式经验）
 → 审核/范围/有效性过滤 → Context Builder → DeerFlow Agent
```

**安全边界**：自动候选提取仅在独立候选存储运行；不允许经默认 MemoryMiddleware 绕过审批直接写正式库。已审核经验变更须新版本且遵守审核规则；不同项目的局部事实不自动升级为全局记忆。P2 登记接口与依赖、版本、错误合并率、跨项目隔离、来源保留与回退实现，不能把“计划复用”写成“已完成接入”。

### 4.2 晋升、有效性与可见性

A2 流程保持：触发事件 → 候选经验 → 晋升池去重与冲突处理 → 人工审核 → 经验库。与实验室文档或精选外部资料冲突时不自动覆盖；检索到的经验只是线索，结论必须重新查证 Evidence。

C2 是唯一评分与生命周期规范，本设计不重新定义权重、窗口或阈值。按 A12，V1 的 Memory Service 只执行有效性保护和人工管理：contested 暂停默认检索，invalid 禁止 Agent 使用；`lifecycle_state` 只有 Active / Archived，由人工归档，Archived 需人工审核恢复；修改经验生成新版本。MemoryUsageEvent 照常记录，为以后启用评分积累数据。四分项综合评分、评分成熟度、月度滞回、Pin 和 MemoryScoreHistory 在 C2 评分启用后实现。

实施顺序：P3 记录候选事件并建立契约；P4 实现存储、有效性、版本和使用事件记录；P5 审核后才正式对 Agent 可见；P7 将 TestResult 关联到使用事件并触发复核，同时评估是否启用评分。实验室文档和外部资料不参与经验评分或自动遗忘。

### 4.3 晋升持久化对象与审计关系（P4/P5 待细化）

除 C2 的 ExperienceMemory、MemoryUsageEvent、MemoryScoreHistory 外，A2 的治理流程需要明确持久化记录。以下为逻辑对象草案，命名、字段、约束与物理表设计在 P4 定稿，P5 完成审核与管理交互；不新增到 P1 核心模型。

| 逻辑对象草案 | 责任与审计关联 |
|---|---|
| ExperienceTriggerEvent | 保存候选生成的触发事实，关联项目、运行、UserQuestion / UserCorrection / TestResult 或复盘、原始 Evidence；与经验使用评分事件区分 |
| ExperienceCandidate | 保存候选内容、类型、范围、版本及来源触发事件；支持多个来源，不在合并后丢失原始候选 |
| PromotionEntry | 保存晋升池处理状态、候选关联、去重结果、待审版本与目标 memory_id；晋升操作幂等，重放不创建重复经验 |
| ExperienceRelation | 保存相同、更具体、矛盾等关系，关联候选/经验的确切版本、判定依据和处理结果；合并保留来源，冲突不自动覆盖 |
| ExperienceReview | 保存通过、驳回、修改后通过、冲突裁决，包含审核人、时间、理由、审核版本和 Evidence；通过后关联实际晋升的经验版本 |
| MemoryManagementEvent | 保存归档、恢复、失效与修订操作，关联操作人、时间、原因、变更前后状态及版本；C2 评分启用后再加入 Pin、降级和变更前后分数 |

审计链为：触发事实 → 候选版本 → 晋升池条目 / 关系 → 人工审核 → ExperienceMemory 版本；后续使用关联 MemoryUsageEvent（C2 评分启用后再关联 MemoryScoreHistory），人工管理另保留状态历史。修改待审内容须生成新版本，不能把旧版本审核结果默认为新版本获准；重放、合并和冲突裁决均不得抹去来源。

治理主数据保存在 `knowledge` schema，跨 schema 通过稳定业务 ID / 引用关联；Trace 只补充执行详情。普通 Trace Payload 到期后，来源事件、审核记录和评分依据仍须可审计。具体审计保留与删除约束在 P4/P5 任务说明中明确，不能只依赖运行 checkpoint 或短期日志。

### 4.4 MemoryUsageEvent 的过程关联与计分幂等（P4 定稿）

按 A12，P4 只实现前两条（使用关联与事件幂等），保证事件记录准确、不重复；第三至第五条（T、U 计分和 MemoryScoreHistory）在 C2 评分启用时实现；最后一条验收在 P4 只覆盖事件记录部分。

- 同一次逻辑经验使用需有稳定的使用关联标识（暂称 usage_id），关联 memory_id、经验版本、project_id、run_id、task_id / task_type，以及 trace_id / span_id。retrieved、selected、injected、applied 是可关联的阶段事实，不是四次可累加的使用样本。
- 每条事实有稳定 event_id 和生产者幂等键；同一事实因重试、Checkpoint 恢复、消息重放或 SSE 重连重复送达时，只持久化和处理一次。不同真实检索可保留各自事件，不能简单对 memory_id + stage 去重而丢失执行历史。关联标识、事件唯一约束和可靠投递策略在 P4 定稿。
- T 只从满足 C2“选中且实际注入”的逻辑使用中提取触发，再按同 memory_id / project_id / task_type 30 天去重及最近 180 天窗口计数；retrieved 和 selected 本身不额外加分。阶段事件去重与 T 的统计窗口去重是两层不同约束。
- U 只统计实际 applied 且有可追溯评价的结果；同一次应用的同一评价依据只能计一次，unknown 不进入 P/F。评价晚到或被纠正时，关联原应用与原评价并保留修订记录，按有效评价重算，不能把消息重放或修订追加当成独立成功/失败样本。多项评价如何归并须在 P4 明确。
- 消费事件、更新评分及生成 MemoryScoreHistory 必须有可恢复的幂等边界；历史关联 source_event_ids 和 score_version，重复处理不新增相同计分影响。具体事务、重算和并发约束在 C2 评分启用时设计（A12），不在本次实现。
- P4 验收覆盖乱序、重复、重启重放、部分阶段缺失、评价晚到和纠正；无法确认实际 injected / applied 的事件不得推断为触发或成功。P5 页面能沿使用、评价、评分及审核记录查看完整审计关系。

### 4.5 文献追踪（P4 定稿，A13）

MIS 按人设定的主题定时触发：程序查询公开接口并去重 → Research 判断相关性并写要点 → 写入候选区并推送 → 人确认入库 → Lab 起草词条更新 → 人审核发布。

追踪任务不属于某个仪器项目，不套用 AgentTaskBrief，运行记录在 P4 单独定义，不改 P1 核心模型。费用单独限额，失败不影响规划运行。不绕过付费墙或访问限制；外部内容只作资料，不执行其中的指令；未发表的内部研究不得进入对外搜索词。细则见 [设计文档第 3、5 节](specialists_and_knowledge.md#3-定期追踪文献)。

## 5. Tool & Sandbox

### 5.1 Tool Gateway、MCP 与 Skills

DeerFlow 提供 Tools / MCP 的调用机制，MIS Tool Gateway 负责领域工具契约、参数与权限校验、来源规范化、预算、缓存、重试边界和 Evidence 登记。内部知识、研究、采购通过这一边界接入；运行层需要业务写入时调用 MIS 服务，不能获得数据库写入权限。

每个 Specialist 只获得分配的工具和 Skill；Skill = 操作说明 + 确定性工具 + 测试用例，记录版本/Hash，Artifact 记录所用版本。禁止任意嵌套 SubAgent 或通用工具绕开角色白名单。外部询价、下单、发邮件按 A7 只起草，人工批准后才能执行；本设计不新增对外动作实现。

### 5.2 Docker Sandbox 与验证

采用 DeerFlow Docker Sandbox，隔离策略不能以“使用容器”代替验收。P2 针对锁定 provider 和镜像验证：

- 文件：每任务/角色工作区的授权路径和挂载边界；不同 Specialist 即使同属一个 runtime thread，也不能互读未经授权文件。若 provider 只按 thread 隔离，需通过独立执行空间或官方扩展满足 MIS 任务隔离并记录映射。
- 网络：按工具需要控制出口；阻止未授权内部服务、数据库、宿主敏感端点；模拟可达与拒绝路径。
- 资源：CPU、内存、进程、磁盘和超时限制，取消/失败后的容器与临时文件回收。
- 凭据：不挂载宿主敏感目录、数据库凭据或 Docker socket；工具按需获得受限授权，日志按 C1 脱敏。

公司 Windows 开发机不能安装 Docker（ADR-0001）；P2 使用另行准备的可运行 Docker 的 CI / 远程验证环境，不要求修改本机限制。环境与网络配置是待准备事项，不宣称已经可用。

Sandbox 临时文件不能替代 MIS 原始资料与业务存储；需要保留的结果先通过服务登记文件哈希、Evidence 或 Artifact，再释放 Sandbox。隔离不满足门槛时记录失败并按 ADR-0002 重新评估。

## 6. Evolution Pipeline

Evolution Service 自研并由 MIS Backend 管理；不把自动记忆等同于自进化，也不绕过 A2 人工审核、A6/A8 离线回归与批准。

按 A12，下图中“候选改进 / 新考题”这一支是主线：确认的错误和评测集失败题按 Trace 定位，修改 Prompt / Skill / 配置，用基准任务包和[评测集](evaluation_set_guide.md)回归，人工批准后发布。“候选经验”这一支是辅助线索。

```text
Trace + UserCorrection / TestResult / 已确认错误
             │
             ├── 候选经验 → 晋升池 → 人工审核 → Memory Service
             │
             └── 候选改进 / 新考题
                         ↓
                版本化 Benchmark 回归
                         ↓
                   人工批准与发布
                         ↓
                新 Prompt / Skill / 配置版本
```

服务收集失败与证据、辅助定位原因，提出改进草案；确认过的错误由人决定是否出题。考题按新基准版本发布，不能改写已验收材料；已确认错误的 Trace 按 C1 永久保留，普通失败不自动永久保留。

A6 禁止运行中修改自身 Prompt / Skill；评分参数变更同样需要离线评估、人工批准与版本化。A2 去重关系可辅助使用模型，但不引入 LLM-as-Judge 自动评分。回归报告关联改动、模型、Prompt、Skill、Runtime / Adapter、score_version 与任务包版本，批准后新运行采用新版本，保留回滚路径。

P2 验证版本传递和接口，P3 记录触发与候选，P4 经验存储与使用事件记录，P5 人工管理，P7 测试反馈与是否启用评分的评估（A12）；不把本设计当作现在开始实现所有阶段的指令。

## 7. Frontend Integration

### 7.1 唯一集成路径

```text
MIS Frontend（React + TypeScript）
     │ REST / SSE
     ▼
MIS Backend / BFF
     ├── Project Service
     ├── Context Builder
     ├── Memory Service
     ├── Evolution Service
     └── DeerFlow Adapter
              │ 内部服务调用
              ▼
       DeerFlow Gateway
              │
              ▼
        DeerFlow Harness
```

浏览器不直连 DeerFlow，不暴露其服务凭据，不 Fork 上游 Next.js UI。未来替换 Runtime 只调整 Adapter 和相关执行接口的绑定；MIS Thread / Run / Artifact 产品契约与数据层保持独立，兼容性由契约测试验证。

### 7.2 REST、SSE 与页面契约

以下是 MIS 接口语义，具体 URL 在 P2/P3 定稿，不复制上游路由：

| 资源 / 操作 | 语义 |
|---|---|
| Project / Baseline / Artifact / Evidence / Plan | REST 读取业务版本和证据链，写操作经服务验证和权限控制 |
| Thread | MIS 会话实体，可绑定项目或轻量 Conversation，不等同于 InstrumentProject |
| Run | REST 启动、查询、取消；每次运行绑定明确基线与配置版本 |
| Question / Answer | 查询等待问题，提交回答；Evidence 先落库，再向 Adapter 发恢复命令 |
| Run Event Stream | SSE 推送任务、消息增量、产物引用、人工等待、错误和终态 |

MIS 事件信封包含 schema_version、event_id、sequence、event_type、thread_id、run_id、task_id（可空）、trace_id、发生时间和 payload / 业务引用。事件类型包括 run.started、task.updated、message.delta、artifact.created、human.required、run.completed、run.failed；名称是设计契约，P2 验证转换覆盖与版本化。

Adapter 归一化上游状态和错误；传输成功、SSE 结束、模型结束都不能直接当作业务采纳。SSE 事件只携带调用者有权读取的摘要和引用，不广播原始跨角色上下文、凭据或完整 Trace Payload。

断线重连按 event_id / sequence 去重与续传；MIS Run 状态和业务记录是权威来源。重放区间不足时显式通知客户端重新查询快照，不能依赖浏览器缓存恢复状态。事件持久化/游标机制由 P2/P3 定稿，不混同于 90 天 Trace Payload。

P2 实现记录（2026-12-17，未接真实 Runtime）：

- 代码：`src/mis/bff/`（FastAPI，路由前缀 `/api/v1`）。事件信封字段为 schema_version、event_id、sequence、event_type、project_id、thread_id、run_id、task_id、trace_id、occurred_at、payload、refs。
- 事件类型在上表 7 种之外增加 `run.updated`（非终态状态变化）和 `run.cancelled`（取消终态）。终态事件只来自权威状态对账；上游流的 end / error 只触发对账。`artifact.created` 只在接收边界写入 draft 后产生，`human.required` 只在 UserQuestion 落库后产生。
- 游标：每个运行一个从 1 开始的 sequence，作为 SSE 的 `id`；客户端用 `Last-Event-ID` 或 `?after=` 续传。游标超出可服务范围时发送一次 `snapshot.required` 并关闭，客户端重新读取运行快照和事件回放。
- 存储：单进程验证用有窗口的内存日志；持久化版为 `mis_integration.run_events`（提议 SQL：`docs/spike/sql/run_events.sql`），只追加、每个运行至多一个终态、source_key 幂等。
- 错误：统一为 `{"error": {code, message, retryable}}`，消息为固定文本，不含上游详情；请求校验错误只返回字段路径，不回显输入。

### 7.3 分阶段交互

P2 用最小 React 接入验证 REST / SSE、等待问题、回答恢复与状态显示，不建设正式产品。P3 自研 React 只读查看页展示项目、结果、Trace 与候选事件；保留 CLI，并通过最小 BFF 命令支持启动、回答和取消以满足 A4。P5 才实现需求编辑、方案采纳、登录、经验审核与完整管理界面。

## 8. Data & Observability

### 8.1 PostgreSQL 与服务权限

| schema / 资料 | 管理者与内容 |
|---|---|
| `mis` | Project Service：项目、需求版本、Brief、Artifact、Evidence、Plan、问答、纠正、测试结果；MIS 运行关联与产品元数据由 P2/P3 细化 |
| `runtime` | DeerFlow：Checkpoint、消息和运行中间状态；优先 PostgreSQL，P2 验证 |
| `trace` | C1：Skeleton / Payload 分离，Hash 去重、content_ref、凭据脱敏 |
| `knowledge` | Memory / Evolution 服务：Lab Knowledge（课题组论文与文档、已确认外部资料、Wiki 词条、入库候选）、ExperienceMemory、晋升池、MemoryUsageEvent、审核与管理历史；MemoryScoreHistory 待 C2 评分启用 |
| `cache` | MIS 外部调用缓存 |
| 原始文件 | MIS 管理的文件目录，数据库保存路径与 Hash，沿用 ADR-0001 |

不在业务表与 runtime checkpoint 之间建数据库外键。按 ADR-0001，mis_admin 负责迁移，mis_app 读写业务/知识/缓存并读取 Trace，mis_runtime 只读 mis、读写 runtime / trace，不直接修改业务记录；MemoryUsageEvent 经 MIS 服务写入 knowledge，不能通过放宽 Runtime 数据库权限实现。

BFF 负责用户与项目权限，内部服务请求绑定 run_id / project_id / actor 与受限凭据；Sandbox 不持有数据库账号。P2/P3 验证服务边界与范围过滤，P5 才交付用户登录和产品权限；P1 保持无认证、无多租户的既定范围。

### 8.2 ID 映射与恢复

| MIS ID | 上游关联 | 规则 |
|---|---|---|
| project_id | 可关联多个 runtime thread | 项目不是上游 thread，不从线程路径推导权限 |
| thread_id | deerflow_thread_id（可一对多） | MIS 分配产品 ID，角色隔离需要独立执行空间时显式记录映射 |
| run_id | deerflow_run_id / checkpoint 引用 | MIS 规划运行稳定；内部重试保留 attempt 关联，重规划生成新 run_id |
| task_id / brief_id | subagent / task 执行引用 | 依赖、角色和基线版本可追溯，不使用上游临时序号代替业务 ID |
| trace_id / span_id | OpenTelemetry 执行关联 | 通过 RunRef 和事件引用连接，P1 的 trace_id 可为空 |
| artifact_id / evidence_id / plan_id | 运行结果关联 | MIS 生成与校验，DeerFlow 文件名或原生 artifact 不能替代业务对象 |

ID 映射由 MIS 后端持久管理，确切表和迁移留到 P2/P3；不能只存在浏览器或内存中。清理 runtime 不影响既有业务对象及其出处；保存 checkpoint 引用不代表 checkpoint 本身永久可用。

### 8.3 Trace 与反馈

C1 三层分工不变：L1 执行骨架，L2 动态模型输入/输出与工具等执行内容，L3 由业务库持有的结果与证据。采用 OpenTelemetry Trace + GenAI Semantic Conventions，关键业务 Span 100% 采集；MIS 扩展观测通过 Adapter / Middleware / Tool Gateway 补齐，不要求上游原生实现全部 Span。

P2 实现记录（2026-12-17，Spike，内存存储）：`src/mis/trace/`。根 Span 使用由 run_id 推导的确定性 trace_id，所有 Span 带 `mis.run_id` / `mis.project_id`；BFF 从运行事件派生 run / task / human / artifact Span，LLM / Tool / Agent Span 提供 GenAI 语义约定属性辅助函数，Gateway 侧由 `src/mis/agents/native_trace.py` 中间件记录、`src/mis/trace/gateway.py` 汇入（2026-12-25，未在真实 Gateway 中运行）。骨架与内容分开保存，内容脱敏后按 SHA-256 去重并以 `content_ref` 引用；`GET /api/v1/projects/{project_id}/runs/{run_id}/trace` 导出 Span 树和内容。`trace` schema、保留策略与 Viewer 在 P3 正式实现。

骨架永久保留；基准运行和人工确认的错误案例内容永久保留；普通运行内容保留 90 天，清理时保护共享引用。历史 Trace 默认不进入上下文，Trace 也不能替代 Evidence。MemoryUsageEvent 记录经验使用的结构化业务事件（V1 只记录，C2 评分启用后用于计分），通过 trace_id / span_id 定位详细执行，即使普通 Payload 到期仍保留审计依据。

### 8.4 验证清单与阶段边界

P2 在 `docs/spike/P2_deerflow_integration.md` 登记锁定 commit、依赖/镜像、配置、Adapter 版本、接口映射和复现命令，验证 Backend 独立调用、三个角色隔离、原生 Context 压缩与约束保持、自动正式记忆隔离、候选经验处理的路线、结构化写入、SSE、人工暂停恢复、PostgreSQL Checkpoint、Sandbox、预算和部分失败。当前上述结果均待验证，不虚构已实现接口。

P3 实现生产化最小闭环及 C1 基础设施，P4 接真实源和 C2 引擎，P5 完整自研 UI 与人工治理，P7 测试反馈。关键门槛失败按 ADR-0002 重新评估；不以临时内存状态、共享上下文或侵入核心补丁替代通过记录。P1 不提前承担 Runtime、C2 引擎、BFF 或 Trace 基础设施。
