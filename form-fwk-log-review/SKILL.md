---
name: form-fwk-log-review
description: 根据文件路径和行号，以单个 form_fwk HILOG 日志点为入口进行只读源码审计；建立当前函数及有限直接调用链的关联日志簇，区分生产事实、调试事实和非日志结果通道，再联合生成 DELETE、DEMOTE_TO_DEBUG、SHORTEN、RATE_LIMIT_OR_AGGREGATE、MERGE、MOVE_OR_ADD 或 KEEP 方案并重算修改后覆盖。当用户要求高频日志减量、入口/出口合并、循环汇总、父子层级归属、同步错误传播去重、IPC/异步边界审查或替代覆盖验证时使用。
---

# form_fwk 日志联合审查

## 固定边界

- 只以 `REVIEW_ONLY` 工作：检查并报告证据，不修改业务源码、生成补丁、提交代码或创建 PR。
- 接受 `<repo-relative-path>:<line>`；函数名可选但提供后必须校验。位置不是日志宏或不在指定函数时，立即输出 `NO_DECISION_INSUFFICIENT_EVIDENCE`，不得改审别处。
- 开始前读取目标路径适用的 `AGENTS.md` 和 `CLAUDE.md`。
- 固定环境约束：`form_fwk` 生产关闭 DEBUG。DEBUG 仍须参与簇内去重和维护价值判断，但不能提供生产覆盖。
- 不要求线上次数、字符贡献或其他运行时数据；未知频率、扇出和故障次数标为 `RUNTIME_DEPENDENT`。

## 按顺序加载，不得提前选动作

1. **先完整读取** [cluster-audit.md](references/cluster-audit.md)，建立 `MUST_INCLUDE / EVIDENCE_ONLY / EXCLUDE` 账本并为全部 `MUST_INCLUDE` 日志分配 `LOG-n`。此时只写事实卡，**禁止选择 DELETE、KEEP 或其他动作**。
2. 对已读控制路径执行下面的 IPC/异步最小探针。任一答案为“是”或“未知”时，**必须完整读取** [ipc-boundaries.md](references/ipc-boundaries.md)；全部为“否”时记录理由并跳过。
3. 簇固定后，**完整读取** [decision-rules.md](references/decision-rules.md)，建立“必要事实 → 当前生产者 → 最终生产者 → 联合动作”表，再选择动作。
4. 联合方案稳定后，**完整读取** [report-template.md](references/report-template.md) 并输出；取证阶段不要预载报告模板。

### IPC/异步最小探针

看到 Proxy、Stub、IPC handler、`SendRequest`、`IRemoteProxy`、虚接口、Schedule、worker、callback、任务队列或 `TF_ASYNC` 时，必须回答：

1. 最终动作、覆盖或置信度是否依赖边界另一侧的日志、返回值或具体实现？
2. 接口、remote endpoint 或实现是否虚拟、可替换、可注入或尚未静态绑定？
3. 事务返回、中间发送 wrapper、Stub return、reply 或回调结果是否可能重叠、映射、改写或被忽略？
4. 发送、入队、受理与实际执行完成是否分离？

检测信号的含义是“先做最小探针”，不是“可以忽略”。任一项未闭合时，联合方案不得为 `HIGH`；该限制适用于整个调用链，不只适用于目标日志本身。

## 执行四个检查点

### 检查点一：固定初始簇

按 `cluster-audit.md` 完成当前函数和必要直接链路。互斥成功/失败分支、生产/DEBUG 同阶段日志、入口/facade 与失败点即使不在同一实际分支，也可能共同决定字段和最终归属；不得仅因“互斥”“DEBUG”或“文本不同”排除。

### 检查点二：只记录事实义务

每个 `LOG-n` 记录事件、角色、等级、字段、首次失败位置、放大机制和结果可观察性。每项事实只标为：

- `PRODUCTION_REQUIRED`：修改后仍需至少一个生产日志提供者；
- `DEBUG_ONLY`：仅需调试可见；
- `NO_LOG_REQUIRED`：无需日志保留；
- `UNKNOWN`：必须继续取证或采用保守方案。

**无动态字段不等于无诊断事实。** 首次失败位置、失败阶段、状态变化或边界本身都可能是必要事实。

### 检查点三：联合分配最终生产者

先逐项指定最终生产者，再选择动作。对每条日志强制重审：

- 倾向 `DELETE`：它是否是 `PRODUCTION_REQUIRED` 的唯一生产者？现有参数或局部变量能否补入关键对象/错误字段？若是，优先 `MOVE_OR_ADD`、`MERGE` 或改写保留。
- 倾向 `KEEP`：字段是否可由更合适的同函数、父层或 facade 日志吸收，从而删除重复生产者？
- 当前为 DEBUG：是否与生产日志重复、位于高频循环或只增加调试噪声？DEBUG 也可以 `DELETE`。
- 存在互斥结果：共同比较成功和失败分支的操作、对象、结果和阶段，不能逐分支独立定型。

阶段一没有动作可复制；联合表是唯一动作来源。

### 检查点四：同时实施并模拟

删除计划删除的日志，将降为 DEBUG 的日志视为生产不可见，再验证每项 `PRODUCTION_REQUIRED` 的最终生产者、必经分支和真实可观察结果。检查删除循环、字段丢失、伪完成、跨进程伪覆盖，以及同一客户端同步错误是否仍有 helper、wrapper、API 三层重复。

## 正向行动与停止边界

| 必须做 | 做完后何时停止 |
| --- | --- |
| 纳入当前函数同一操作的入口、出口、成功、失败、互斥状态和同阶段 DEBUG | 它们均已分类且不会改变字段或归属后停止 |
| 检查直接 helper 是否先记录同一失败；检查直接调用方是否重打同一返回码或持有互补业务字段 | 闭合一个最精确技术生产者和一个稳定业务生产者后停止，不扫描全部调用图 |
| 对 IPC/异步信号执行四项最小探针；返回值经过 wrapper 时读其实现，不根据名称猜“传输” | 四项全部为“否”才跳过边界 reference；否则闭合值的来源和映射后停止 |
| 为每个必要事实指定最终生产者 | 全部 `PRODUCTION_REQUIRED` 均有稳定生产者后才允许删除 |

硬上限为 16 个日志点、距目标函数 2 条普通调用边。IPC matching interface/Proxy/Stub/handler 的最小映射按 `ipc-boundaries.md` 处理，不借机扫描服务端业务调用图。到界时标记 `ANALYSIS_BOUND_REACHED`，列出截断关系，置信度不高于 `MEDIUM`。

## 不可违反的结果约束

- 不得把将删除或降为 DEBUG 的日志用于 `POST_CHANGE_COVERAGE`。
- 不得把发送、入队、`void` 返回或 IPC 控制返回写成业务完成。
- 不得用跨进程相似文本直接覆盖或合并另一侧日志。
- 不得仅因用户称高频就全局限频；必须证明重复等价性和安全分组维度。
- 不得让未确认前提支撑激进首选；不安全的动作只能作为带条件的替代方案。
- 每个重要源码事实使用当前行号的可点击链接。真实故障风暴适用限频时说明：日志限频只能降低放大，不能修复业务根因。
