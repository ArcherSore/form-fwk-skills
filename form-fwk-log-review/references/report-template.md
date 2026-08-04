# 审查报告模板

默认使用 compact。结论竞争、`MEDIUM/LOW`、安全/审计/IPC/不可逆清理、分析边界或用户要求详细时使用 verbose。

## 输出前硬检查

- 所有符合初始簇条件的日志都已归入 `MUST_INCLUDE` 并获得 `LOG-n`，包括相关 DEBUG 和互斥结果。
- 报告没有“局部候选动作”；动作只来自事实归属表。
- 每项 `PRODUCTION_REQUIRED` 都有修改后稳定生产者；`UNKNOWN` 采用保守首选或明确证据不足。
- 每个 `DELETE` 都通过事实、义务、字段、覆盖和联合五项闸门。
- 每个最终动作指向 `LOG-n` 和源码位置；`MERGE/MOVE_OR_ADD` 写明位置、等级、触发条件、字段和被替代日志。
- `CURRENT_COVERAGE` 与 `POST_CHANGE_COVERAGE` 分开；覆盖提供者是已纳入的实际 HILOG 点，不是返回值、事件、状态、metric 或 trace。
- IPC/异步信号已有四项最小探针结果；触发时已读取 `ipc-boundaries.md`，并用源码闭合了原始事务返回、中间 wrapper、Stub return、reply 和客户端返回；未闭合边界没有 `HIGH`。
- 范围账本列出 `MUST_INCLUDE/EVIDENCE_ONLY/EXCLUDE` 和排除理由；无账本支持时不写“全部”或“完整”。
- 首选在未知前提取保守值时仍安全；激进动作只作为带条件替代方案。

任一不满足时回到对应规则源修订，不用 `KEEP` 掩盖证据不足。

## 源码链接

```markdown
[<文件名> (line <当前行号>)](<仓库内绝对路径>:<当前行号>)
```

每个重要事实至少有一个当前行号链接。

## Compact

```markdown
## 日志簇事实卡

| LOG | 位置 | 等级 | 事件/角色 | 当前事实 | 事实义务 | CURRENT_COVERAGE |
| --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <源码位置> | <当前等级> | <事件类型/角色> | <该点实际观察的事实> | <按规则判定> | <按现有源码判定> |

## 范围与边界账本

| 问题/位置 | 分类 | 证据 | 对事实、归属、动作、覆盖或置信度的影响 |
| --- | --- | --- | --- |
| ... | MUST_INCLUDE / EVIDENCE_ONLY / EXCLUDE | ... | ... |

- IPC/异步最小探针：<四项答案及是否加载 ipc-boundaries.md>
- 分析边界：<未到界，或 ANALYSIS_BOUND_REACHED + 截断关系>

## 事实归属与联合动作

| 必要事实 | 义务 | 当前生产者 | 可用字段位置 | 最终生产者 | 联合动作 |
| --- | --- | --- | --- | --- | --- |
| <从事实卡提取> | <按规则判定> | <LOG-n 或无> | <已证明可安全取得的位置> | <LOG-n/新位置/无> | <由生产者分配推导> |

## 联合优化方案

1. `<动作>`：`LOG-n` `<位置>` → `<位置/等级/触发条件/字段>` — <为什么该位置是更好的事实生产者>
2. ...

## 修改后覆盖检查

- 保留的生产事实：<事实 → 最终 HILOG → POST_CHANGE_COVERAGE>
- DEBUG_ONLY 事实：<事实 → 调试锚点或有意删除>
- NO_LOG_REQUIRED：<有意无日志保留的普通轨迹>
- 非日志结果通道：<返回值/事件/状态/metric/trace，只说明可观察性或分类>
- IPC 返回映射：<原始事务/wrapper/Stub/reply/客户端结果，仅触发时；每段引用源码>
- 同步失败打印链：<代表性失败 → 修改后客户端生产日志；同源错误不超过 2>
- 已失效覆盖与删除循环：<无，或具体风险及修订>
- 运行时依赖：<频率、扇出、故障次数；不列 DEBUG 配置>

## 最终结论

- preferred_plan: `<一句话联合方案>`
- acceptable_alternatives:
  - `<条件 → 替代方案>`  <!-- 没有则省略 -->
- confidence: `<HIGH|MEDIUM|LOW>`
- requires_human_confirmation: `<事项或 false>`
```

只输出实际存在的动作和风险，不输出空类别。普通 `NO_COVERAGE` 不要求逐条展开，但必须在事实归属表中说明为何 `NO_LOG_REQUIRED`。

## Verbose

沿用相同结构，按需增加：

- 每条日志的动态字段、放大标签、结果可观察性和分支路径；
- 竞争最终生产者及取舍；
- IPC/异步事实通道和代表性失败模拟；
- 循环聚合的计数、样本和提前返回；
- `NO_DECISION_INSUFFICIENT_EVIDENCE` 的未决问题；
- `ANALYSIS_BOUND_REACHED` 的点数、深度和截断关系。

Verbose 也不得逐行复述函数、罗列无关调用图或把未知项写成事实。
