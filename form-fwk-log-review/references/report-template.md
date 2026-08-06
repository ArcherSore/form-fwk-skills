# 内部审计草稿固定格式

本文件只定义模型内部推理与 lint 的产物。将完整草稿写入 `/tmp` 下的独立临时目录；默认不得向用户输出、链接或逐节复述。只有用户明确要求“完整审计证据”时才交付。

内部草稿允许使用英文枚举，但源码解释、`CHANGE`、`RATIONALE` 和公开摘要字段使用简体中文。固定标题和列名不得改变。

报告开头：

```text
ARTIFACT: INTERNAL_AUDIT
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

## SOURCE_INVENTORY

| INV_ID | SCOPE | LOCATION | HILOG | LEVEL | EVENT_ROLE | DISCOVERY_REASON |
| --- | --- | --- | --- | --- | --- | --- |
| <INV-n> | <allowed scope> | [<file>:<line>](<absolute-path>:<line>) | <one HILOG macro/text> | <allowed level> | <allowed role> | <why this HILOG is in the finite inventory> |

当前函数每个 HILOG 一行；跨函数和边界只列与未决问题直接相关的位置。本表不分类。

## CANDIDATE_SCREEN

| INV_ID | SELF_SIGNAL | RELATION_SIGNAL | RELATED_INV_IDS | STABLE_OBJECT_KEY | DEBUG_DEDUP | SCREEN_RESULT | LOG_ID | EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <INV-n> | <allowed self signal> | <allowed relation signal> | <INV-n list or NONE> | YES/NO/N/A | <allowed debug result> | ACTION_CANDIDATE/CONTROL_EVIDENCE/EXCLUDE | <LOG-n or -> | <source-based screening evidence> |

每个 inventory 行恰好筛查一次；`LOG-1` 必须是用户目标。

## INVENTORY_RECONCILIATION

| SCOPE | FOUND | SCREENED | GATE |
| --- | --- | --- | --- |
| TARGET_FUNCTION | <n> | <n> | PASS/FAIL |
| DIRECT_RETURN_HELPER | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |
| DIRECT_CALLER | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |
| IPC_ACTUAL_PATH | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |
| OTHER_REQUIRED | <n or N/A> | <n or N/A> | PASS/FAIL/N/A |

## FACT_CARDS

仅为 `ACTION_CANDIDATE` 建卡：

| LOG_ID | EVENT_ROLE | OBSERVED_FACT | OBLIGATION | OBLIGATION_BASIS | BASIS_EVIDENCE | BASIS_GATES | ABSENCE_CONSEQUENCE | DEBUG_VALUE | DEBUG_PROOF | CURRENT_COVERAGE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <role> | <actual observed fact> | <allowed obligation> | <allowed basis> | <source link or -> | <required gates or N/A> | <specific loss or -> | <allowed debug value> | <required proof or NONE> | <allowed coverage> |

## SCOPE_LEDGER

| QUESTION | LOCATION | CLASSIFICATION | EVIDENCE | EFFECT |
| --- | --- | --- | --- | --- |
| <why scope was opened> | <source location> | ACTION_CANDIDATE/CONTROL_EVIDENCE/EXCLUDE | <fact> | <effect on fact/ownership/action/coverage/confidence> |

- `ANALYSIS_BOUND`: `NOT_REACHED` 或 `ANALYSIS_BOUND_REACHED: <截断关系>`

`FAST_PATH` 在 inventory 已包含所有检查位置时可省略本节。

## IPC_MATRIX

仅在 `IPC_TRIGGERED: YES` 时输出：

| SAMPLE_ID | CONDITION | REPLY_DATA | WIRE_BRANCH | HANDLER_RETURN | RAW_TRANSACTION_RETURN | WRAPPER_RETURN | PROXY_READS_REPLY | PROXY_FINAL_RESULT | ACTUAL_HILOG | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <sample> | <actual condition> | <value/EMPTY/UNKNOWN> | <DATA/STATUS/OTHER/UNKNOWN> | <value/UNKNOWN> | <value/UNKNOWN> | <value/N/A/UNKNOWN> | <YES/NO/N/A/UNKNOWN> | <value/UNKNOWN> | <LOG-n/INV-n list or NONE/UNKNOWN> | <source links> |

## PATH_REACHABILITY

仅当方案依赖 wrapper/caller HILOG 提供覆盖时输出：

| PATH_ID | FUNCTION | CONDITION | RETURN_VALUE | REACHED_HILOGS | BYPASSES_CANDIDATE | CALLER_OBSERVES | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <path> | <function> | <branch condition> | <value> | <LOG-n/INV-n list or NONE> | <YES/NO + candidate> | <value/UNKNOWN> | <source links, including reached HILOG lines> |

## FACT_OWNERSHIP

`FULL` 必须输出；`FAST_PATH` 在不依赖函数外生产者时可省略：

| FACT_ID | FACT | OBLIGATION | CURRENT_PRODUCERS | FIELD_SOURCE | FINAL_PRODUCERS | POST_CHANGE_COVERAGE | ACTION |
| --- | --- | --- | --- | --- | --- | --- | --- |
| <FACT-n> | <fact> | <obligation> | <LOG-n list/NONE> | <source location/NONE> | <LOG-n/new location/NONE> | <allowed coverage> | <joint producer assignment> |

## FIELD_AUDIT

仅在拟使用 `MOVE_OR_ADD/MERGE` 时输出：

| LOG_ID | SYMBOL | AVAILABLE_AT_SITE | DIAGNOSTIC_ROLE | REQUIRED | SENSITIVITY | FORMAT | SOURCE_EVIDENCE | RATIONALE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <identifier or NONE> | YES/NO/N/A | <allowed role> | YES/NO | <allowed sensitivity> | <allowed format> | <source link or -> | <field decision> |

## MESSAGE_AUDIT

对修改后仍打印的日志输出；没有时省略整节：

| LOG_ID | OBSERVED_AT_SITE | CURRENT_CLAIM | OBSERVATION_MATCH | COMPLETION_OBSERVED | CLAIMS_COMPLETION | SPECIFIC_TEXT | REQUIRED_REWRITE | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <actual observation> | <current message claim> | PASS/FAIL | YES/NO/UNKNOWN | YES/NO | PASS/FAIL | YES/NO | <source links> |

## ACTION_TABLE

每个 `ACTION_CANDIDATE` 恰好一行：

| LOG_ID | ACTION | FINAL_LEVEL | FACT_IDS | DEPENDS_ON | DELETE_GATES | PUBLIC | CHANGE | RATIONALE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| <LOG-n> | <allowed action> | <level/NONE> | <FACT-n list/NONE> | <LOG-n/location/NONE> | <five PASS values or N/A> | YES/NO | <简体中文具体修改> | <简体中文源码理由，最多两句> |

`DELETE_GATES` 固定写法：

```text
FACT=PASS;OBLIGATION=PASS;FIELD=PASS;COVERAGE=PASS;JOINT=PASS
```

## POST_CHANGE_CHECK

- `PRODUCTION_FACTS`: <fact → final HILOG → coverage>
- `DEBUG_FACTS`: <fact → debug anchor or intentionally none>
- `NO_LOG_FACTS`: <facts intentionally without logs>
- `NON_LOG_CHANNELS`: <return/event/state/metric/trace; never a HILOG producer>
- `ACTUAL_PRINT_CHAINS`: <representative path → surviving LOG-n/INV-n sequence>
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

`INVALID_REPORT` 项不能以 `FAIL` 交付动作结论。`HIGH` 要求所有适用项 `PASS`。

## FINAL

- `preferred_plan`: `ACTION_TABLE`
- `acceptable_alternatives`: <条件与替代方案；没有则 NONE>
- `confidence`: `HIGH / MEDIUM / LOW`
- `requires_human_confirmation`: <items or false>
- `public_conclusion`: <简体中文一句话结论>
- `public_impact`: <简体中文修改后效果，最多两句>
- `public_risks`: <只写会影响首选方案的风险或待确认项；没有则 NONE>

不得写 `report_lint: PASS`；lint 是否通过只以脚本退出码为准。

## 临时产物与校验

1. 在 `/tmp` 下创建独立临时目录并保存 `internal.md`。
2. 运行：

```bash
python3 <skill-dir>/scripts/lint-audit-report.py <internal.md> \
  --repo-root <repo-root> --generate-public <public.md>
```

3. 脚本失败时只修订内部草稿，不得手写公开报告绕过校验。
4. 脚本成功后默认只交付生成的 `public.md` 内容，不提及 lint，不链接 `/tmp` 草稿。
