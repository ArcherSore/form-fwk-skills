---
name: form-fwk-log-review
description: 根据文件路径和行号，以单个 form_fwk HILOG 日志点为入口进行只读源码审计；在内部建立有限日志清单、事实义务、IPC/路径证据和联合动作并机械校验，默认只向用户交付简体中文修改方案。当用户要求高频日志减量、入口/出口合并、循环汇总、父子层级归属、同步错误传播去重、IPC/异步边界审查或替代覆盖验证时使用。
---

# form_fwk 日志联合审查

## 固定边界

- 只以 `REVIEW_ONLY` 工作：不修改业务源码、生成补丁、提交代码或创建 PR。
- 接受 `<repo-relative-path>:<line>`；函数名可选但提供后必须校验。位置不是 HILOG 或不在指定函数时，输出 `NO_DECISION_INSUFFICIENT_EVIDENCE`。
- 开始前读取目标路径适用的 `AGENTS.md` 和 `CLAUDE.md`。
- 固定环境约束：`form_fwk` 生产关闭 DEBUG。DEBUG 仍参与去重，但不提供生产覆盖。
- 不索要线上次数；未知频率、扇出和故障次数标为 `RUNTIME_DEPENDENT`。

## 按 Gate 执行

严格按下列顺序。每个 Gate 的交付物未完成时，不得进入下一个 Gate，也不得预选动作。

### Gate 1：DISCOVERY_AND_SCREEN

1. 完整读取 [cluster-audit.md](references/cluster-audit.md)。
2. `SOURCE_INVENTORY` 只发现日志并指定等级与事件角色：逐条列出目标函数全部 HILOG，以及与未决问题直接相关的 helper、caller、IPC/异步 HILOG；此时不得分类或选动作。
3. 为每个 `INV-n` 填写 `CANDIDATE_SCREEN`。自身或联合信号任一非 `NONE` 时必须成为 `ACTION_CANDIDATE`；两个信号均为 `NONE` 后才允许成为 `CONTROL_EVIDENCE`。
4. DEBUG 必须填写去重结果；循环必须填写稳定对象键。生产不可见不是跳过候选筛查的理由。
5. 输出 `INVENTORY_RECONCILIATION`。任一适用 scope 的 `FOUND != SCREENED` 时停止，不得进入事实卡。

### Gate 2：FACT_BASIS

1. 只对 screen 产生的 `ACTION_CANDIDATE` 建立事实卡，但不选动作。
2. 事实义务只允许 `PRODUCTION_REQUIRED / DEBUG_ONLY / NO_LOG_REQUIRED / UNKNOWN`。
3. `PRODUCTION_REQUIRED` 必须同时提供受限枚举的 `OBLIGATION_BASIS`、源码证据和缺失后果；对象字段不是独立义务，`IMPORTANT_STATE_CHANGE` 必须通过四项完成观察闸门。
4. `DEBUG_ONLY` 必须提供受限枚举的 `DEBUG_VALUE` 和对应格式的 `DEBUG_PROOF`；值为 `NONE`、通用 entry/call/success、无对象键循环或紧邻完整 ERROR 的重复 helper DEBUG 均不通过。
5. 字段唯一、当前是 INFO、处于成功分支、只含请求输入/容器数量或函数返回成功，均不能单独支撑 `PRODUCTION_REQUIRED`。

### 简单日志快速路径

Gate 2 完成后填写 `FAST_PATH_CHECK`。以下全部为 `PASS` 才可设置 `EXECUTION_MODE: FAST_PATH`：

1. 目标完整函数的 inventory 已对账，同一操作的入口、出口、互斥结果和函数内 DEBUG 均已完成 candidate screen。
2. 没有操作失败、原始错误、重要状态变化、安全/审计、不可逆动作、数据完整性、用户可感知失败或 `UNKNOWN`。
3. 没有 helper/caller 重打错误、字段互补、最终生产者竞争、循环/重试/回调/IPC/异步信号，也不依赖函数外覆盖。
4. 全部事实为 `NO_LOG_REQUIRED`，或有明确 `DEBUG_VALUE` 的 `DEBUG_ONLY`；不需要 `MERGE/MOVE_OR_ADD/RATE_LIMIT_OR_AGGREGATE`。

快速路径仍必须读取 `decision-rules.md`，为每个 `LOG-n` 填一行 `ACTION_TABLE`，并重算函数内覆盖；但可跳过 `IPC_MATRIX`、`PATH_REACHABILITY` 和跨函数 `FACT_OWNERSHIP`，将对应置信度项标为 `N/A`。任一项不是 `PASS` 时设置 `EXECUTION_MODE: FULL`，继续 Gate 3–5；不得用散文解释绕过失败项。

### Gate 3：BOUNDARY_AND_PATHS

对已读路径回答：

1. 动作、覆盖或置信度是否依赖边界另一侧的日志、返回值或实现？
2. 接口、remote endpoint 或实现是否虚拟、可替换、可注入或未静态绑定？
3. 原始事务返回、wire data/status 分支、发送 wrapper、handler return、reply 或回调结果是否可能选择、映射、改写或忽略？
4. 发送、入队、受理与真实执行完成是否分离？

任一答案为“是”或“未知”时，完整读取 [ipc-boundaries.md](references/ipc-boundaries.md)，填写 `IPC_MATRIX`。只有方案依赖 wrapper/caller HILOG 提供覆盖时才填写 `PATH_REACHABILITY`；多个非 OK return 本身不触发该表。一个单元格未知时保留 `UNKNOWN`，不得凭 IPC 常识补齐。

`TF_SYNC` 只证明该次入站事务同步；仍需检查 handler 内两条普通调用边中的 Post/Schedule/Queue/callback/`TF_ASYNC`。

### Gate 4：OWNERSHIP_AND_ACTION

1. 簇和路径固定后，完整读取 [decision-rules.md](references/decision-rules.md)。
2. 先填 `FACT_OWNERSHIP` 并形成动作假设；拟使用 `MOVE_OR_ADD/MERGE` 时填写 `FIELD_AUDIT`，对修改后仍打印的日志填写 `MESSAGE_AUDIT`，失败时修订假设。
3. 最后填 `ACTION_TABLE`。每个 `ACTION_CANDIDATE` 恰好出现一次；`CONTROL_EVIDENCE` 不得进入动作表。
4. `DELETE` 必须通过五项闸门；被删除或降为 DEBUG 的日志不得成为生产事实的最终生产者。
5. 返回码、事件、状态、metric 和 trace 只能证明非日志可观察性；它们不是 HILOG 覆盖生产者。

### Gate 5：POST_CHANGE_AND_CONFIDENCE

1. 同时实施全部动作：删除 `DELETE`，将 DEBUG 视为生产不可见，再逐路径重算覆盖。
2. 只有覆盖依赖 wrapper/caller HILOG 时，枚举相关函数的全部非 OK return。任一 early return 绕过候选日志时，不得写 `GUARANTEED_COVERAGE`。
3. 填写 `CONFIDENCE_GATES`。结构核心项失败时修订报告或输出证据不足；只有所有适用项为 `PASS`，才能给 `HIGH`。
4. 完整读取 [report-template.md](references/report-template.md)，在 `/tmp` 临时目录写内部草稿；默认不向用户输出或链接。
5. 运行 `scripts/lint-audit-report.py <internal.md> --repo-root <repo> --generate-public <public.md>`。脚本成功后完整读取 [public-report-template.md](references/public-report-template.md)，默认只交付生成的简体中文公开报告。用户明确要求“完整审计证据”时才追加内部草稿。

## 范围与校验

- 最多距目标函数 2 条普通调用边。`ACTION_CANDIDATE` 只由 `CANDIDATE_SCREEN` 的可观察信号产生，不得用“修改后会冗余”等未来动作反推候选；IPC matching interface/Proxy/Stub/handler 的最小 wire 映射默认只是控制证据，不得借此扫描完整服务端调用图。
- 到界时标记 `ANALYSIS_BOUND_REACHED`，列出截断关系；未纳入日志不得支持覆盖。
- 不得用跨进程相似文本直接覆盖或合并另一侧日志。
- 不得仅因用户称高频就限频；必须证明重复等价性和安全分组维度。
- 未确认前提不得支撑激进首选；不安全动作只能是带条件替代方案。

脚本退出码是 lint 的唯一真值；内部或公开文本不得自称 `report_lint: PASS`。修复所有 `ERROR` 后才可生成公开报告。脚本只检查结构、引用和自相矛盾，不替代源码语义审查。
