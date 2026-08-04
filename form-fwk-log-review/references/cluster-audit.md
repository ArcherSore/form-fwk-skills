# 日志簇、源码清单与事实义务

## 1. SOURCE_INVENTORY

动作分析前先建立逐条清单：

| INV_ID | SCOPE | LOCATION | HILOG | CLASSIFICATION | CANDIDATE_BASIS | LOG_ID | REASON |
| --- | --- | --- | --- | --- | --- | --- | --- |

约束：

- `SCOPE` 只使用 `TARGET_FUNCTION / DIRECT_RETURN_HELPER / DIRECT_CALLER / IPC_ACTUAL_PATH / OTHER_REQUIRED`。同一日志只指定一个主 scope，避免重复计数。
- `LOCATION` 必须指向单个 HILOG 宏的当前行号；不得写行号范围或在一行合并多个宏。
- `CLASSIFICATION` 只使用 `ACTION_CANDIDATE / CONTROL_EVIDENCE / EXCLUDE`。
- `ACTION_CANDIDATE` 的 `CANDIDATE_BASIS` 只使用 `USER_TARGET / DUPLICATE_FACT / REQUIRED_FIELD_SOURCE / FINAL_PRODUCER / BECOMES_REDUNDANT / USER_REQUESTED_JOINT`；其他分类写 `N/A`。
- `ACTION_CANDIDATE` 必须分配唯一且连续的 `LOG-n`，用户指定目标固定为 `LOG-1`；其他分类的 `LOG_ID` 写 `-`。
- `ACTION_CANDIDATE` 是可能因联合方案而修改的日志；`CONTROL_EVIDENCE` 只证明调用、IPC、返回、字段可得性或可达性，不进入事实卡和动作表。

### ACTION_CANDIDATE 硬门槛

只有满足至少一项时才列为 `ACTION_CANDIDATE`：

1. `USER_TARGET`：用户入口。
2. `DUPLICATE_FACT`：与目标或另一候选日志重复同一事实。
3. `REQUIRED_FIELD_SOURCE`：提供目标必要但缺失的对象、错误、模式或状态字段，且自身也可能修改。
4. `FINAL_PRODUCER`：将成为修改后的日志覆盖生产者或最终事实生产者。
5. `BECOMES_REDUNDANT`：修改目标后会使该日志冗余，或修改该日志会使目标冗余。
6. `USER_REQUESTED_JOINT`：用户明确要求联合修改它。

字段来源日志只有在自身也可能修改时才是候选；否则保留为 `CONTROL_EVIDENCE`，字段归属在 `FACT_OWNERSHIP` 处理。互斥分支不互相覆盖，但若会吸收公共字段或共同替代入口，仍是候选。DEBUG 不能提供生产覆盖，但若与候选重复或拟删除，仍可成为候选。

### 证据与排除

- `CONTROL_EVIDENCE`：当前函数内不满足候选门槛的 HILOG，以及只证明条件、返回映射、实现绑定、可达性、字段来源或实际打印链但不参与修改的 helper/caller/边界 HILOG。它必须进入 inventory，但不得分配 `LOG-n`、事实卡或动作。
- `EXCLUDE`：仅文本相似的其他功能、目标调用之前已返回的互斥前置失败、不参与归属的 sibling，以及测试/fuzz 频率。

扫描当前目标函数时必须逐条列出全部 HILOG，并分类为候选、控制证据或排除。helper、caller、IPC 和异步路径只列与当前未决事实、字段、覆盖或边界映射直接相关的 HILOG；不得因“路径上存在”就升级为候选。

## 2. INVENTORY_RECONCILIATION

按主 scope 对账：

| SCOPE | FOUND | CLASSIFIED | GATE |
| --- | --- | --- | --- |

- `FOUND` 是 inventory 中该 scope 的实际 HILOG 行数；`CLASSIFIED` 是已填有效 `CLASSIFICATION` 的行数。
- 当前函数始终适用；其他 scope 只在已打开该范围时适用。不适用写 `N/A`，不得写虚构的 `0/0 PASS`。
- 适用 scope 只有 `FOUND == CLASSIFIED` 时 `GATE=PASS`。任一为 `FAIL` 时继续取证，不建立动作。

## 3. 有限扩展

| 问题 | 下一步 | 停止条件 |
| --- | --- | --- |
| helper 返回决定目标分支 | 闭合相关 return；HILOG 默认作控制证据，命中候选门槛才分配 `LOG-n` | 到达目标分支的路径均已分类 |
| caller 重打返回或持有互补字段 | 检查直接 caller；HILOG 默认作控制证据，命中候选门槛才分配 `LOG-n` | 稳定业务归属已闭合 |
| 共享 helper | 只在拟删除其必要生产者或用它覆盖时查关联 caller | 能保留 helper 并局部去重时停止 |
| 父层拟成为统一生产者 | 检查同一实际路径的相关 sibling | 字段与结果已闭合 |
| IPC/异步信号 | 执行顶层四项探针，命中后读 `ipc-boundaries.md` | wire/回调映射闭合或保留 UNKNOWN |

同一未决问题连续读取两个非日志证据位置仍未闭合或缩小候选时，停止该方向并标记 `ANALYSIS_BOUND_REACHED`。

## 4. FACT_CARDS

对每个 `LOG-n` 输出：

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

并且 `BASIS_EVIDENCE` 必须指向支持该义务的源码，`ABSENCE_CONSEQUENCE` 必须说明移除生产 HILOG 后具体丢失什么诊断能力。任一项缺失时不得判为 `PRODUCTION_REQUIRED`。

`FAILURE_KEY_OBJECT` 不是独立义务。请求对象、bundle、formId、userId 等只能作为已成立的失败、状态、边界或审计事实的必要字段，在 `FIELD_SOURCE` 中合并到最终生产者；不得据此单独保留入口日志。

`IMPORTANT_STATE_CHANGE` 必须在 `BASIS_GATES` 精确写出：

```text
EXTERNAL=PASS;COMPLETION=PASS;GAP=PASS;NOT_INPUT_OR_RETURN=PASS
```

- `EXTERNAL`：变化对外可见、持久化、安全敏感或不可逆。
- `COMPLETION`：日志位置真实观察到变化完成，而非开始、调度、循环前输入或一次调用返回。
- `GAP`：没有这条生产日志会造成具体生产诊断缺口。
- `NOT_INPUT_OR_RETURN`：义务不只来自“函数修改状态”“循环执行了”或“函数成功返回”。

任一项不能证明时不得以 `IMPORTANT_STATE_CHANGE` 新增、移动或保留生产 INFO；默认回到 `NO_LOG_REQUIRED`，确有调试价值时才判 `DEBUG_ONLY`。其他 basis 的 `BASIS_GATES` 写 `N/A`。

下列只是字段或位置属性，不是独立 basis：字段唯一、INFO/WARN/ERROR 等级、成功分支、请求输入、容器数量、函数最终返回成功。请求对象只有关联到已成立的失败、状态迁移、边界结果或审计事实时，才继承生产义务。

### DEBUG_VALUE 与其他义务

- `DEBUG_ONLY`：`OBLIGATION_BASIS=NONE`、`BASIS_GATES=N/A`，`DEBUG_VALUE` 只允许 `CONTROL_INPUT / INTERNAL_STAGE / STATE_MACHINE_CONTEXT / CORRELATION_CONTEXT`，并按下列格式填写 `DEBUG_PROOF`：
  - `CONTROL_INPUT`：`BRANCH=<实际使用该字段的分支源码位置>`。
  - `INTERNAL_STAGE`：`DISTINGUISHES=<能改变定位结论的具体阶段>`；通用 call、entry、success、code/flags 不成立。
  - `STATE_MACHINE_CONTEXT`：`TRANSITION=<from->to>;OBJECT_ID=<稳定对象字段>`。
  - `CORRELATION_CONTEXT`：`KEY=<稳定关联键>;PEERS=<至少两个候选 LOG-n>`；只有 bundle、函数名或 IPC code 不成立。
- `NO_LOG_REQUIRED`：`OBLIGATION_BASIS=NONE`、`BASIS_GATES=N/A`、`DEBUG_VALUE=NONE`且 `DEBUG_PROOF=NONE`。
- `UNKNOWN`：`OBLIGATION_BASIS=UNKNOWN`；继续取证或让首选保守保留，不得用 `KEEP` 隐藏未知。

循环 DEBUG 若没有 `formId` 等稳定对象键，默认 `NO_LOG_REQUIRED`。同一失败已由紧邻生产 ERROR 完整记录时，helper DEBUG 默认 `NO_LOG_REQUIRED`；只有证明独立阶段或关联价值时才可例外。

日志无动态字段时仍可能生产“首次失败发生在此阶段”。反之，字段多也不自动提升义务。

## 5. 动作前交接

Gate 1 和 Gate 2 通过前禁止填写 `DELETE/KEEP/MERGE/MOVE_OR_ADD`。完成后转入顶层 `FAST_PATH_CHECK` 或 Gate 3；最终动作只能由 `FACT_OWNERSHIP` 和 `ACTION_TABLE` 生成。
