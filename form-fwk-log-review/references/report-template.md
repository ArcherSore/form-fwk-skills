# 审查报告固定格式

使用下列固定标题和列名。可在表后增加简短说明，但不得用散文替代强制表格。

报告开头必须包含：

```text
EXECUTION_MODE: FAST_PATH | FULL
IPC_TRIGGERED: YES | NO
```

## FAST_PATH_CHECK

| GATE | RESULT | EVIDENCE |
| --- | --- | --- |
| TARGET_FUNCTION_RECONCILED | PASS/FAIL | <evidence> |
| NO_HIGH_RISK_FACT_OR_UNKNOWN | PASS/FAIL | <evidence> |
| NO_CROSS_FUNCTION_OR_BOUNDARY_DEPENDENCY | PASS/FAIL | <evidence> |
| ONLY_NO_LOG_OR_DEBUG_FACTS | PASS/FAIL | <evidence> |

`FAST_PATH` 要求四项全部 `PASS`。`FULL` 仍填该表，用失败项说明为什么进入完整流程。

## SOURCE_INVENTORY

| INV_ID | SCOPE | LOCATION | HILOG | MEMBERSHIP | LOG_ID | REASON |
| --- | --- | --- | --- | --- | --- | --- |
| <INV-n> | <allowed scope> | [<file>:<line>](<absolute-path>:<line>) | <one HILOG macro/text> | <allowed membership> | <LOG-n or -> | <source-based reason> |

## INVENTORY_RECONCILIATION

| SCOPE | FOUND | CLASSIFIED | GATE |
| --- | --- | --- | --- |
| TARGET_FUNCTION | <n> | <n> | PASS/FAIL |
| DIRECT_RETURN_HELPER | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |
| DIRECT_CALLER | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |
| IPC_ACTUAL_PATH | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |
| OTHER_REQUIRED | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |

## FACT_CARDS

| LOG_ID | EVENT_ROLE | OBSERVED_FACT | OBLIGATION | OBLIGATION_BASIS | BASIS_EVIDENCE | ABSENCE_CONSEQUENCE | DEBUG_VALUE | CURRENT_COVERAGE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <role> | <what this point actually observes> | <allowed obligation> | <allowed basis> | <source link or -> | <specific loss or -> | <allowed debug value> | <allowed coverage> |

## SCOPE_LEDGER

| QUESTION | LOCATION | CLASSIFICATION | EVIDENCE | EFFECT |
| --- | --- | --- | --- | --- |
| <why scope was opened> | <source location> | MUST_INCLUDE/EVIDENCE_ONLY/EXCLUDE | <fact> | <effect on fact/ownership/action/coverage/confidence> |

- `ANALYSIS_BOUND`: `NOT_REACHED` 或 `ANALYSIS_BOUND_REACHED: <截断关系>`

`FAST_PATH` 在 inventory 已包含所有检查位置时可省略 `SCOPE_LEDGER`。

## IPC_MATRIX

`IPC_TRIGGERED: YES` 时必须输出；否则省略整节。

| SAMPLE_ID | CONDITION | REPLY_DATA | WIRE_BRANCH | HANDLER_RETURN | RAW_TRANSACTION_RETURN | WRAPPER_RETURN | PROXY_READS_REPLY | PROXY_FINAL_RESULT | ACTUAL_HILOG | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <sample> | <actual condition> | <value/EMPTY/UNKNOWN> | <DATA/STATUS/OTHER/UNKNOWN> | <value/UNKNOWN> | <value/UNKNOWN> | <value/N/A/UNKNOWN> | <YES/NO/N/A/UNKNOWN> | <value/UNKNOWN> | <LOG-n list/NONE/UNKNOWN> | <source links> |

## PATH_REACHABILITY

覆盖依赖 wrapper/caller，或 IPC 路径存在多个非 OK return 时必须输出；否则省略整节。

| PATH_ID | FUNCTION | CONDITION | RETURN_VALUE | REACHED_LOGS | BYPASSES_CANDIDATE | CALLER_OBSERVES | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <path> | <function> | <branch condition> | <value> | <LOG-n list/NONE> | <YES/NO + candidate> | <value/UNKNOWN> | <source links> |

## FACT_OWNERSHIP

`FULL` 必须输出；`FAST_PATH` 在不依赖函数外生产者时可省略。

| FACT_ID | FACT | OBLIGATION | CURRENT_PRODUCERS | FIELD_SOURCE | FINAL_PRODUCERS | POST_CHANGE_COVERAGE | ACTION |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <FACT-n> | <fact> | <obligation> | <LOG-n list/NONE> | <source location/NONE> | <LOG-n/new location/NONE> | <allowed coverage> | <joint producer assignment> |

## ACTION_TABLE

| LOG_ID | ACTION | FINAL_LEVEL | FACT_IDS | DEPENDS_ON | DELETE_GATES | RATIONALE |
| --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <allowed action> | <level/NONE> | <FACT-n list/NONE> | <LOG-n/location/NONE> | <five PASS values or N/A> | <source-based reason> |

`DELETE_GATES` 的固定写法：

```text
FACT=PASS;OBLIGATION=PASS;FIELD=PASS;COVERAGE=PASS;JOINT=PASS
```

## POST_CHANGE_CHECK

- `PRODUCTION_FACTS`: <fact → final HILOG → coverage>
- `DEBUG_FACTS`: <fact → debug anchor or intentionally none>
- `NO_LOG_FACTS`: <facts intentionally without logs>
- `NON_LOG_CHANNELS`: <return/event/state/metric/trace; never a HILOG producer>
- `ACTUAL_PRINT_CHAINS`: <representative path → surviving LOG-n sequence>
- `INVALIDATED_COVERAGE_OR_DELETE_CYCLE`: `NONE` 或 <specific issue and revision>
- `RUNTIME_DEPENDENCIES`: <frequency/fan-out/failure count>

## CONFIDENCE_GATES

| GATE | RESULT | EVIDENCE | FAILURE_EFFECT |
| --- | --- | --- | --- |
| INVENTORY_RECONCILED | PASS/FAIL | <evidence> | INVALID_REPORT |
| FACT_BASIS_VALID | PASS/FAIL | <evidence> | INVALID_REPORT |
| ACTION_TABLE_COMPLETE | PASS/FAIL | <evidence> | INVALID_REPORT |
| DELETE_GATES_PASS | PASS/FAIL/N/A | <evidence> | INVALID_REPORT |
| POST_CHANGE_PATHS_CLOSED | PASS/FAIL | <evidence> | INVALID_REPORT |
| IPC_MATRIX_COMPLETE | PASS/FAIL/N/A | <evidence> | MEDIUM cap or NO_DECISION |
| WIRE_BRANCH_PROVEN | PASS/FAIL/N/A | <evidence> | MEDIUM cap or NO_DECISION |
| ENDPOINT_BINDING_CLOSED | PASS/FAIL/N/A | <evidence> | MEDIUM cap or NO_DECISION |
| ASYNC_RESULT_CLOSED | PASS/FAIL/N/A | <evidence> | MEDIUM cap or NO_DECISION |
| ANALYSIS_BOUND_NOT_REACHED | PASS/FAIL | <evidence> | MEDIUM cap or NO_DECISION |

规则：

- `INVALID_REPORT` 项为 `FAIL` 时不得交付动作结论；先修订，无法修订时输出 `NO_DECISION_INSUFFICIENT_EVIDENCE`。
- `IPC_TRIGGERED: YES` 时，`IPC_MATRIX_COMPLETE/WIRE_BRANCH_PROVEN` 不得为 `N/A`。
- `HIGH` 要求所有适用项为 `PASS`；任一适用项 `FAIL` 时不得用散文解释恢复 `HIGH`。

## FINAL

- `preferred_plan`: <无条件联合方案>
- `acceptable_alternatives`: <条件 → 替代方案；没有则 NONE>
- `confidence`: `HIGH / MEDIUM / LOW`
- `requires_human_confirmation`: <items or false>
- `report_lint`: `PASS` 或 `NOT_RUN: <reason>`

## 输出前校验

如果环境允许创建临时草稿，运行：

```bash
python3 <skill-dir>/scripts/lint-audit-report.py <draft-report.md> --repo-root <repo-root>
```

修复所有 `ERROR` 后将 `report_lint` 写为 `PASS`。无法运行脚本时手工执行同样的结构门槛，并如实写 `NOT_RUN`；不得伪造 PASS。
