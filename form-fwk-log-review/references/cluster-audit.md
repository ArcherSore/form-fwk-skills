# 日志发现、候选筛查与事实义务

## 1. SOURCE_INVENTORY：先发现，不分类

动作分析前逐条建立源码清单：

| INV_ID | SCOPE | LOCATION | HILOG | LEVEL | EVENT_ROLE | DISCOVERY_REASON |
| --- | --- | --- | --- | --- | --- | --- |

约束：

- `SCOPE` 只使用 `TARGET_FUNCTION / DIRECT_RETURN_HELPER / DIRECT_CALLER / IPC_ACTUAL_PATH / OTHER_REQUIRED`。同一日志只指定一个主 scope。
- `LOCATION` 指向单个 HILOG 宏的当前行号；不得写范围或合并多个宏。
- `LEVEL` 只使用 `DEBUG / INFO / WARN / ERROR / FATAL / OTHER`。
- `EVENT_ROLE` 只使用 `ENTRY / PRECONDITION / FAILURE / SUCCESS_OR_ACCEPTED / COMPLETION / ITERATION / HELPER_RESULT / CALLER_RESULT / BOUNDARY / OTHER`。
- 当前目标函数的全部 HILOG 必须进入清单。helper、caller、IPC 和异步路径只列与未决事实、字段、覆盖或边界映射直接相关的 HILOG。
- 本阶段不得填写候选分类、`LOG-n` 或动作。

## 2. CANDIDATE_SCREEN：逐条筛查后再分类

每个 `INV-n` 恰好一行：

| INV_ID | SELF_SIGNAL | RELATION_SIGNAL | RELATED_INV_IDS | STABLE_OBJECT_KEY | DEBUG_DEDUP | SCREEN_RESULT | LOG_ID | EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

### 受限枚举

`SELF_SIGNAL` 只使用：

- `USER_TARGET`：用户指定入口，仅允许一条。
- `GENERIC_TRACE`：通用 entry/call/end/success，不区分诊断结果。
- `PRE_COMPLETION_RESULT`：正文或等级表达结果，但位置只观察开始、受理、发送、调度、循环前输入或中间返回。
- `UNKEYED_REPETITION`：循环、重试、回调或重复投递日志缺少稳定对象键。
- `REPETITION_RISK`：存在重复放大信号，需要继续判断聚合或保留。
- `LEVEL_MISMATCH`：当前等级可能高于或低于已观察事实的义务。
- `NONE`。

`RELATION_SIGNAL` 只使用：

- `SAME_FACT`：与其他清单日志重复同一阶段、错误或结果。
- `FIELD_CONTEXT_OVERLAP`：多条日志持有可合并的公共上下文；真正字段来源仍是参数或局部变量。
- `COMPETING_PRODUCER`：多条日志可能竞争同一事实的最终生产者。
- `ROLE_PAIR`：入口/结果、成功/失败或父/子阶段需要联合分配字段与等级，但不互相提供覆盖。
- `NONE`。

其他列：

- `RELATED_INV_IDS`：关系信号非 `NONE` 时列出相关 `INV-n`；否则写 `NONE`。
- `STABLE_OBJECT_KEY`：`EVENT_ROLE=ITERATION` 时写 `YES/NO`，其他角色写 `N/A`。
- `DEBUG_DEDUP`：DEBUG 必须写 `REPEATS_PRODUCTION / REPEATS_DEBUG / INDEPENDENT`；非 DEBUG 写 `N/A`。
- `SCREEN_RESULT` 只使用 `ACTION_CANDIDATE / CONTROL_EVIDENCE / EXCLUDE`。
- `ACTION_CANDIDATE` 获得唯一连续 `LOG-n`，用户目标固定为 `LOG-1`；其他结果的 `LOG_ID` 写 `-`。

### 分类硬规则

1. `SELF_SIGNAL` 或 `RELATION_SIGNAL` 任一非 `NONE`，必须为 `ACTION_CANDIDATE`；信号只触发深入审查，不预选动作。
2. 两个信号均为 `NONE` 时才允许 `CONTROL_EVIDENCE`。确属其他操作、不可达 sibling 或测试/fuzz 的位置可为 `EXCLUDE`，但必须给源码理由。
3. `DEBUG_DEDUP` 为重复时，`RELATION_SIGNAL` 必须为 `SAME_FACT`，并列出被重复的 `INV-n`；不得因生产关闭 DEBUG 将其排除在动作审查之外。
4. `ITERATION + STABLE_OBJECT_KEY=NO` 必须使用 `UNKEYED_REPETITION`；有稳定键也不自动保留，仍需判断是否有 `REPETITION_RISK`。
5. `PRE_COMPLETION_RESULT` 只说明生产完成义务可疑；最终是 DELETE、DEMOTE 还是改正文必须由事实卡决定。
6. `FIELD_CONTEXT_OVERLAP` 只说明日志之间需要比较 MERGE；不得把另一条日志误当作字段源。

`CONTROL_EVIDENCE` 只有完成本表并且两个信号均为 `NONE` 后才是终态。它只证明调用、返回、字段可得性、IPC 或路径，不进入事实卡和动作表。

## 3. INVENTORY_RECONCILIATION

按主 scope 对账：

| SCOPE | FOUND | SCREENED | GATE |
| --- | --- | --- | --- |

- `FOUND` 是 inventory 中该 scope 的 HILOG 行数；`SCREENED` 是已有且唯一 `CANDIDATE_SCREEN` 行的数量。
- 当前函数始终适用；其他 scope 仅在打开后适用。不适用写 `N/A`。
- 适用 scope 只有 `FOUND == SCREENED` 时 `GATE=PASS`；否则继续筛查，不建立事实卡。

## 4. 有限扩展

| 问题 | 下一步 | 停止条件 |
| --- | --- | --- |
| helper 返回决定目标分支 | 闭合相关 return 和直接相关 HILOG，再逐条筛查 | 到达目标分支的路径均已分类 |
| caller 重打结果或持有互补上下文 | 检查直接 caller；无语义转发时再一边 | 事实竞争和字段可得性已闭合 |
| 共享 helper | 仅在拟删除必要生产者或用它覆盖时查关联 caller | 可局部去重时停止 |
| 父层拟成为统一生产者 | 检查同一实际路径的相关 sibling | 字段与结果已闭合 |
| IPC/异步信号 | 执行顶层四项探针，命中后读 `ipc-boundaries.md` | wire/回调映射闭合或保留 UNKNOWN |

同一未决问题连续读取两个非日志证据位置仍未闭合或缩小候选时，停止该方向并标记 `ANALYSIS_BOUND_REACHED`。

## 5. FACT_CARDS

只对 `ACTION_CANDIDATE` 的每个 `LOG-n` 输出：

| LOG_ID | EVENT_ROLE | OBSERVED_FACT | OBLIGATION | OBLIGATION_BASIS | BASIS_EVIDENCE | BASIS_GATES | ABSENCE_CONSEQUENCE | DEBUG_VALUE | DEBUG_PROOF | CURRENT_COVERAGE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

### OBLIGATION_BASIS 硬门槛

`PRODUCTION_REQUIRED` 的 `OBLIGATION_BASIS` 只允许：

- `FIRST_FAILURE_STAGE`
- `RAW_ERROR`
- `IMPORTANT_STATE_CHANGE`
- `SECURITY_AUDIT`
- `IRREVERSIBLE_ACTION`
- `USER_VISIBLE_FAILURE`
- `DATA_INTEGRITY`
- `RECOVERY_OR_RETRY_OUTCOME`
- `BOUNDARY_RESULT`

`BASIS_EVIDENCE` 必须指向源码，`ABSENCE_CONSEQUENCE` 必须说明移除生产 HILOG 后具体丢失的诊断能力。

对象、所有者、操作模式等字段不是独立义务，只能附着在已成立的失败、状态、边界或审计事实中，最终字段来源由 `FIELD_AUDIT` 证明。

`IMPORTANT_STATE_CHANGE` 的 `BASIS_GATES` 必须精确为：

```text
EXTERNAL=PASS;COMPLETION=PASS;GAP=PASS;NOT_INPUT_OR_RETURN=PASS
```

- `EXTERNAL`：变化对外可见、持久化、安全敏感或不可逆。
- `COMPLETION`：当前位置真实观察到变化完成。
- `GAP`：没有该生产日志会造成具体诊断缺口。
- `NOT_INPUT_OR_RETURN`：义务不只来自输入、循环执行或函数成功返回。

任一项不能证明时不得以状态变化新增、移动或保留生产 INFO。其他 production basis 的 `BASIS_GATES` 写 `N/A`。

### DEBUG_VALUE

- `DEBUG_ONLY`：basis 为 `NONE`、`BASIS_GATES=N/A`，并提供：
  - `CONTROL_INPUT`：`BRANCH=<实际使用字段的源码链接>`。
  - `INTERNAL_STAGE`：`DISTINGUISHES=<能改变定位结论的具体阶段>`。
  - `STATE_MACHINE_CONTEXT`：`TRANSITION=<from->to>;OBJECT_ID=<稳定对象字段>`。
  - `CORRELATION_CONTEXT`：`KEY=<字段>;KEY_KIND=<OBJECT_ID/REQUEST_ID/TRACE_ID>;PEERS=<至少两个候选 LOG-n>`。
- `NO_LOG_REQUIRED`：basis、debug value 和 proof 均为 `NONE`，`BASIS_GATES=N/A`。
- `UNKNOWN`：basis 为 `UNKNOWN`；继续取证或保守处理，不得用 KEEP 隐藏未知。

通用 entry/call/success、无稳定对象键的重复日志、紧邻完整生产 ERROR 的重复 helper DEBUG，默认没有独立 DEBUG 价值；例外必须通过上述 proof。

## 6. 动作前交接

Gate 1 的 inventory、screen 和 reconciliation 以及 Gate 2 的事实卡通过前，禁止填写动作。之后进入 FAST_PATH 或完整边界、归属和动作流程。
