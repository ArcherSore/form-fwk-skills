# 日志簇、源码清单与事实义务

## 1. SOURCE_INVENTORY

动作分析前先建立逐条清单：

| INV_ID | SCOPE | LOCATION | HILOG | MEMBERSHIP | LOG_ID | REASON |
| --- | --- | --- | --- | --- | --- | --- |

约束：

- `SCOPE` 只使用 `TARGET_FUNCTION / DIRECT_RETURN_HELPER / DIRECT_CALLER / IPC_ACTUAL_PATH / OTHER_REQUIRED`。同一日志只指定一个主 scope，避免重复计数。
- `LOCATION` 必须指向单个 HILOG 宏的当前行号；不得写行号范围或在一行合并多个宏。
- `MEMBERSHIP` 只使用 `MUST_INCLUDE / EVIDENCE_ONLY / EXCLUDE`。
- `MUST_INCLUDE` 必须分配唯一且连续的 `LOG-n`；其他分类的 `LOG_ID` 写 `-`。
- 命中下面的成员规则后，不得再因 DEBUG、互斥或“只证明控制流”降为 `EVIDENCE_ONLY`。

### 必须纳入

满足条件时列为 `MUST_INCLUDE`：

1. 用户入口。
2. 当前函数内同一操作的入口、出口、成功、失败、互斥结果、循环前/内/后和状态变化日志。
3. 目标直接使用 helper 返回值时，helper 在相关成功和全部返回到目标分支的失败路径上的日志，包括 DEBUG。
4. 直接 caller 在同一次调用前后记录的相同错误/结果、互补业务对象或最终业务结果。无语义转发层可继续到第 2 条普通调用边。
5. 任何拟用作当前/修改后覆盖、字段来源、合并对象或最终生产者的日志。
6. `ipc-boundaries.md` 要求纳入的边界实际打印链。

互斥不等于无关：分支不互相覆盖，但可能共同决定公共字段归属。“生产关闭 DEBUG”也不等于 DEBUG 可以不审；它只是不能提供生产覆盖。

### 证据与排除

- `EVIDENCE_ONLY`：只证明条件、返回映射、实现绑定、可达性或非日志结果通道的非 HILOG 位置；或不提供覆盖、不参与动作的边界 HILOG。边界 HILOG 若出现在实际打印链或被用作覆盖，必须改为 `MUST_INCLUDE`。
- `EXCLUDE`：仅文本相似的其他功能、目标调用之前已返回的互斥前置失败、不参与归属的 sibling，以及测试/fuzz 频率。

## 2. INVENTORY_RECONCILIATION

按主 scope 对账：

| SCOPE | FOUND | CLASSIFIED | GATE |
| --- | --- | --- | --- |

- `FOUND` 是 inventory 中该 scope 的实际 HILOG 行数；`CLASSIFIED` 是已填有效 `MEMBERSHIP` 的行数。
- 当前函数始终适用；其他 scope 只在已打开该范围时适用。不适用写 `N/A`，不得写虚构的 `0/0 PASS`。
- 适用 scope 只有 `FOUND == CLASSIFIED` 时 `GATE=PASS`。任一为 `FAIL` 时继续取证，不建立动作。

## 3. 有限扩展

| 问题 | 下一步 | 停止条件 |
| --- | --- | --- |
| helper 返回决定目标分支 | 闭合 helper 的全部相关 return 和 HILOG | 到达目标分支的路径均已分类 |
| caller 重打返回或持有互补字段 | 检查直接 caller；无语义转发时再一边 | 稳定业务归属已闭合 |
| 共享 helper | 只在拟删除其必要生产者或用它覆盖时查关联 caller | 能保留 helper 并局部去重时停止 |
| 父层拟成为统一生产者 | 检查同一实际路径的相关 sibling | 字段与结果已闭合 |
| IPC/异步信号 | 执行顶层四项探针，命中后读 `ipc-boundaries.md` | wire/回调映射闭合或保留 UNKNOWN |

同一未决问题连续读取两个非日志证据位置仍未闭合或缩小候选时，停止该方向并标记 `ANALYSIS_BOUND_REACHED`。

## 4. FACT_CARDS

对每个 `LOG-n` 输出：

| LOG_ID | EVENT_ROLE | OBSERVED_FACT | OBLIGATION | OBLIGATION_BASIS | BASIS_EVIDENCE | ABSENCE_CONSEQUENCE | DEBUG_VALUE | CURRENT_COVERAGE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

### OBLIGATION_BASIS 硬门槛

`PRODUCTION_REQUIRED` 的 `OBLIGATION_BASIS` 只允许：

- `FIRST_FAILURE_STAGE`
- `RAW_ERROR`
- `FAILURE_KEY_OBJECT`
- `IMPORTANT_STATE_CHANGE`
- `SECURITY_AUDIT`
- `IRREVERSIBLE_ACTION`
- `USER_VISIBLE_FAILURE`
- `DATA_INTEGRITY`
- `RECOVERY_OR_RETRY_OUTCOME`
- `BOUNDARY_RESULT`

并且 `BASIS_EVIDENCE` 必须指向支持该义务的源码，`ABSENCE_CONSEQUENCE` 必须说明移除生产 HILOG 后具体丢失什么诊断能力。任一项缺失时不得判为 `PRODUCTION_REQUIRED`。

下列只是字段或位置属性，不是独立 basis：字段唯一、INFO/WARN/ERROR 等级、成功分支、请求输入、容器数量、函数最终返回成功。请求对象只有关联到已成立的失败、状态迁移、边界结果或审计事实时，才继承生产义务。

### DEBUG_VALUE 与其他义务

- `DEBUG_ONLY`：`OBLIGATION_BASIS=NONE`，`DEBUG_VALUE` 只允许 `CONTROL_INPUT / INTERNAL_STAGE / STATE_MACHINE_CONTEXT / CORRELATION_CONTEXT`。还需说明与已有 DEBUG/生产日志不重复。
- `NO_LOG_REQUIRED`：`OBLIGATION_BASIS=NONE`且 `DEBUG_VALUE=NONE`。
- `UNKNOWN`：`OBLIGATION_BASIS=UNKNOWN`；继续取证或让首选保守保留，不得用 `KEEP` 隐藏未知。

日志无动态字段时仍可能生产“首次失败发生在此阶段”。反之，字段多也不自动提升义务。

## 5. 动作前交接

Gate 1 和 Gate 2 通过前禁止填写 `DELETE/KEEP/MERGE/MOVE_OR_ADD`。完成后转入顶层 `FAST_PATH_CHECK` 或 Gate 3；最终动作只能由 `FACT_OWNERSHIP` 和 `ACTION_TABLE` 生成。
