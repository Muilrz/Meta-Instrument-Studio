# 文档地图

所有文档都在 `docs/` 下。根目录只有项目入口 `README.md` 和 AI 会话入口 `CLAUDE.md` / `AGENTS.md`。整个工作区的目录说明见 [platform_overview.md 第 2 节](platform_overview.md#2-工作区目录)。

## 按用途查找

| 想知道 | 看哪份 | 状态 |
|---|---|---|
| 平台最终要做成什么样 | [architecture.md](architecture.md) | 目标架构，V4.0；已同步 DeerFlow / MIS 职责与独立部署 |
| 现在做到哪了：目录、各层实现状态、A12 之后的计划、接下来做什么 | [platform_overview.md](platform_overview.md)，图形版 [platform_overview.html](platform_overview.html) | 介绍文档，2026-12-25 更新，不新增决定；冲突时以需求清单、ADR、开发计划为准 |
| 分几个阶段做、每阶段做什么、怎样算完成 | [plans/development_plan.md](plans/development_plan.md) | v0.4.0，待评审；按 A13 在 P4/P5 加入知识库沉淀和文献追踪；按 A12 调整 P4/P5/P7：外部资料入库，C2 评分推迟启用，新增效果改进主线 |
| 当前阶段（P2）具体怎么做 | [plans/P2_deerflow_integration.md](plans/P2_deerflow_integration.md) | 任务说明：逐项进度、下一步和设备分工；完整 P2 尚未验收 |
| Agent 架构要满足哪些要求、已经做了哪些决定 | [design/agent_architecture_requirements.md](design/agent_architecture_requirements.md) | 持续更新；A1–A13、C1、C2 已确认（A13：三个专家分工与知识沉淀；A12：知识以精选外部资料为主，C2 评分推迟启用）；B1、B2 的实现绑定在 P2 验证定稿 |
| Agent 内部模块、接口、数据流和执行机制 | [design/agent_architecture.md](design/agent_architecture.md) | 八章 V1 基线：Context Builder 轻量化，候选经验由 MIS 轻量实现并经审核隔离，P4/P5 继续治理细化 |
| 三个专家各管什么、知识库怎么沉淀、文献怎么追踪 | [design/specialists_and_knowledge.md](design/specialists_and_knowledge.md) | 方向已定（A13），未实现；P3 落实分工，P4 建库和追踪，P5 做页面 |
| 评测集怎么构建、谁出题、怎么判分 | [design/evaluation_set_guide.md](design/evaluation_set_guide.md) | 草案，待负责人评审；三层评测、AI 辅助出题与人工审核、开发集与留出集；M1 试点题目在 `fixtures/eval_l1/`，第二个任务包草案在 `fixtures/raman_532_teaching/` |
| 技术栈、目录、数据库布局、部署 | [adr/0001-repo-structure-and-stack.md](adr/0001-repo-structure-and-stack.md) | 提议中，整体仍待评审；数据库与开发部署（Neon）、C1 Trace 存储与保留策略、C2 经验评分与生命周期存储规划已确认（V1 实施范围按 A12） |
| Runtime 选什么、哪些复用和自研、何时重新评估 | [adr/0002-agent-runtime-and-integration.md](adr/0002-agent-runtime-and-integration.md) | 已接受 DeerFlow + MIS 分层集成；DeerMem 不接入（2026-12-25）；已复核并否决直接启用或复刻原生记忆 |
| P1 的单位和业务存储怎么定的 | [adr/0003-p1-units-and-storage.md](adr/0003-p1-units-and-storage.md) | 已接受 |
| 业务对象的字段定义 | [schemas/](schemas/) | 由 Pydantic 导出，CI 检查与代码一致；不要手改 |
| 以前的阶段完成得怎样 | [reviews/P0_report.md](reviews/P0_report.md)、[reviews/P1_report.md](reviews/P1_report.md) | P0 已完成；P1 T1–T8 已实现，本地和 CI 均 126 passed，已合并 `main`，最终人工评审记录尚待核对 |
| 为什么选这些开源组件 | [research/MIS_Open_Source_Baseline_Research_2026-11-01.md](research/MIS_Open_Source_Baseline_Research_2026-11-01.md) | 2026-11-01 调研存档，只读；最终 Runtime 与集成决策以 ADR-0002 为准 |

## P2 验证记录

主报告是 [spike/P2_deerflow_integration.md](spike/P2_deerflow_integration.md)，第 24 节为最近一次真实运行，第 25 节汇总剩余门槛，第 26、27 节是公司电脑上完成、未接真实 Runtime 的部分；完整 P2 尚未验收。各专项报告：

| 批次 | 报告 | 要点 |
|---|---|---|
| P2-0C | [Agent 集成](spike/P2_agent_integration.md)、[Checkpoint 恢复](spike/P2_checkpoint_recovery.md)、[Memory 隔离](spike/P2_memory_isolation.md)、[Adapter 后续契约](spike/P2_adapter_contracts.md) | 原生 Agent 装配、Checkpoint 恢复、关闭原生记忆后的内容隔离 |
| P2-0D | [Provider 诊断与有界编排](spike/P2_provider_diagnostics.md)、[持久映射](spike/P2_mapping_storage.md)、[Gateway A4 恢复](spike/P2_gateway_a4.md) | 模型调用诊断、ID 映射持久化、跨 Gateway 重启的 A4 恢复 |
| P2-0E | [执行完整性与候选业务接收](spike/P2_completion_and_artifacts.md) | 原生有界补派、部分结果、幂等 draft 写入；第 23 节保留当时的 Sandbox 授权阻塞 |
| P2-0F | [容器 Sandbox 与真实 Multi-Agent](spike/P2_sandbox_multi_agent.md) | 2026-11-22 解除 Sandbox 阻塞，真实闭环和 3 个 draft 接收通过；模型预算、身份认证、容器隔离仍保留 |
| 公司电脑 | [依赖许可证登记](spike/P2_license_inventory.md)、[DeerMem 复用或回退](spike/P2_deermem_reuse.md) | 247 个锁定的 Python 依赖已登记，镜像系统包未覆盖；DeerMem 已决定不接入，走轻量回退 |

`spike/` 下的 `.py` / `.sql` 是这些报告引用的验证脚本，P2 验收后统一整理。

## 目录约定

| 目录 | 放什么 | 命名 |
|---|---|---|
| `plans/` | 开发计划、各阶段任务说明 | `development_plan.md`、`Px_<主题>.md` |
| `design/` | 设计文档、需求清单 | 按主题命名 |
| `adr/` | 架构决策记录 | `NNNN-<主题>.md`，模板见 `0000-template.md` |
| `reviews/` | 阶段报告、审查记录 | `Px_report.md` |
| `spike/` | 集成预检与验证报告及其脚本 | `Px_<主题>.md` |
| `schemas/` | 由代码导出的 JSON Schema | 对象名，自动生成 |
| `research/` | 调研资料和证据，只读存档 | 带日期 |

## 维护规则

- 文件名不带版本号，版本和修订记录写在文件开头。
- 新增或移动文档时，同步更新本页和文档之间的链接。
- 已确认的决定写进需求清单或 ADR，不只留在聊天记录里。
