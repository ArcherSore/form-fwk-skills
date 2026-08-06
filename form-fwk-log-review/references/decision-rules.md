# 最终生产者与动作判定

只在 `SOURCE_INVENTORY`、`CANDIDATE_SCREEN`、`INVENTORY_RECONCILIATION` 和 `FACT_CARDS` 通过后读取。不存在“单点局部动作”；动作只能来自本文件的生产者分配。

## 1. FACT_OWNERSHIP

`EXECUTION_MODE: FULL` 时必须填写；`FAST_PATH` 在不依赖函数外生产者时可省略。

| FACT_ID | FACT | OBLIGATION | CURRENT_PRODUCERS | FIELD_SOURCE | FINAL_PRODUCERS | POST_CHANGE_COVERAGE | ACTION |
| --- | --- | --- | --- | --- | --- | --- | --- |

按以下顺序填：

1. 先列操作、对象、错误/结果、首次失败阶段、状态变化、恢复/重试结果和必要边界。
2. 再列全部当前生产者，明确生产或 DEBUG 可见性。
3. 只使用已证明安全可得的函数参数、局部变量或已纳入直接链路作为 `FIELD_SOURCE`。
4. 每项 `PRODUCTION_REQUIRED` 必须至少有一个生产可见的 `FINAL_PRODUCERS`；`DEBUG_ONLY` 最多保留一个主导调试锚点，多个时逐个证明独立价值；`NO_LOG_REQUIRED` 可以没有生产者。
5. 返回值、事件、状态、metric 和 trace 只记在非日志通道中，不得写入 `CURRENT_PRODUCERS/FINAL_PRODUCERS`。

## 2. ACTION_TABLE

每个 `LOG-n` 恰好一行：

| LOG_ID | ACTION | FINAL_LEVEL | FACT_IDS | DEPENDS_ON | DELETE_GATES | PUBLIC | CHANGE | RATIONALE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

`ACTION` 只允许：

- 单日志：`DELETE / SHORTEN / DEMOTE_TO_DEBUG / RATE_LIMIT_OR_AGGREGATE / KEEP / NO_DECISION_INSUFFICIENT_EVIDENCE`
- 联合：`MERGE / MOVE_OR_ADD`

任何修改正文、字段、等级、频率或归属的方案都不是 `KEEP`。合并/移动必须在 `DEPENDS_ON` 列出被替代的 `LOG-n` 或新位置；`DELETE/DEMOTE_TO_DEBUG` 依赖替代生产者时也必须列出该 `LOG-n`。`PUBLIC` 对所有非 `KEEP` 和 `LOG-1` 写 `YES`；其他 `KEEP` 默认写 `NO`，只有“不修改”本身是关键结论时最多允许一条写 `YES`。`CHANGE` 用简体中文写可直接执行的修改；`RATIONALE` 用简体中文写最多两句话的源码理由。二者将直接生成公开报告，不得在生成后自由改写。

`CONTROL_EVIDENCE` 不进入 `ACTION_TABLE`。动作表的 `LOG_ID` 集合必须与 inventory 的全部 `ACTION_CANDIDATE` 完全相等；不能用“已检查”代替动作，也不能给控制证据补虚构动作。

## 3. 动作选择顺序

对事实而不是对日志按顺序判断：

1. 义务和 basis 是什么？
2. 哪个已纳入位置最准确地观察该事实，且持有或可安全取得对象、错误/结果和阶段？
3. 存在多个生产者或字段分散时，先比较 `MERGE/MOVE_OR_ADD`。
4. 指定最终生产者后，再处理其余日志。
5. 同时实施全部动作并重算覆盖；覆盖失败时回到第 2 步重新分配。

在写入最终 `ACTION_TABLE` 前，可在工作草稿中形成动作假设，但不得跳过下列字段与正文审计。审计失败时必须修改动作假设。

## 4. FIELD_AUDIT

拟使用 `MOVE_OR_ADD` 或 `MERGE` 时必须填写；纯文本合并没有字段转移时，使用一行 `SYMBOL=NONE` 明示：

| LOG_ID | SYMBOL | AVAILABLE_AT_SITE | DIAGNOSTIC_ROLE | REQUIRED | SENSITIVITY | FORMAT | SOURCE_EVIDENCE | RATIONALE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

- `DIAGNOSTIC_ROLE` 只使用 `OBJECT_ID / OWNER_OR_TENANT / OPERATION_MODE / RAW_ERROR / STATE / STAGE / IRRELEVANT`。
- `AVAILABLE_AT_SITE`、`REQUIRED` 只使用 `YES/NO`；`SYMBOL=NONE` 时前者可为 `N/A`。
- `SENSITIVITY` 只使用 `PUBLIC / PRIVATE / SECRET / UNKNOWN / N/A`；`FORMAT` 只使用 `PUBLIC / PRIVATE / HASHED / OMIT`。
- 枚举日志点可安全取得的函数参数和相关局部变量，不枚举与事实无关的全部局部状态。
- `REQUIRED=YES` 必须同时满足：现场可得、诊断角色非 `IRRELEVANT`、缺失会造成具体定位损失、敏感性已确认，并出现在最终 `CHANGE` 中。
- `SECRET/UNKNOWN` 不得直接加入日志；日志字段来自变量或返回值，不来自另一条日志正文。
- `MOVE_OR_ADD` 至少有一个 `REQUIRED=YES`；`MERGE` 若无字段转移，只允许 `SYMBOL=NONE;REQUIRED=NO;FORMAT=OMIT`。

## 5. MESSAGE_AUDIT

对修改后仍打印的每个 `LOG-n` 填一行；`DELETE`、最终等级为 `NONE` 和证据不足不需要：

| LOG_ID | OBSERVED_AT_SITE | CURRENT_CLAIM | OBSERVATION_MATCH | COMPLETION_OBSERVED | CLAIMS_COMPLETION | SPECIFIC_TEXT | REQUIRED_REWRITE | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |

- `OBSERVATION_MATCH`、`SPECIFIC_TEXT` 只使用 `PASS/FAIL`。
- `COMPLETION_OBSERVED` 只使用 `YES/NO/UNKNOWN`；`CLAIMS_COMPLETION`、`REQUIRED_REWRITE` 只使用 `YES/NO`。
- 正文只能描述当前位置实际观察到的事实。调用、发送、入队、调度、void 返回或局部 setter 之后，不得暗示下游业务已经完成。
- 函数名加通用 error/success 不自动满足 `SPECIFIC_TEXT`；正文应区分实际失败阶段或结果。
- `OBSERVATION_MATCH=FAIL`、`SPECIFIC_TEXT=FAIL`，或“声称完成但未观察完成”时，`REQUIRED_REWRITE` 必须为 `YES`，最终动作不得为 `KEEP/DEMOTE_TO_DEBUG`。
- `REQUIRED_REWRITE=YES` 时使用 `MOVE_OR_ADD` 或 `MERGE`；只删除宏自带前缀和冗余自然语言且语义原本准确时才使用 `SHORTEN`。

## 6. MERGE 与 MOVE_OR_ADD

### MOVE_OR_ADD

优先比较，当：

- 当前位置真实观察 `PRODUCTION_REQUIRED` 或有独立价值的 `DEBUG_ONLY`，但缺对象、错误、模式或状态；
- `FIELD_AUDIT` 已证明必要字段可在该位置安全取得并符合敏感性要求；
- 不把受理/发送/入队/未观察的 `void` 调用改写成业务完成；
- 补全后可替代更弱的入口、helper 或 wrapper 日志。

### MERGE

优先比较，当：

- 多条日志描述同一操作的公共输入与不同结果，或重复同一对象/错误；
- 结果日志能在真实分支上吸收公共字段；
- 合并不会让成功覆盖失败，也不会跨越不可观察边界。

互斥结果不互相覆盖；它们只能分别吸收公共输入后一起替代弱入口。

## 7. DELETE 五项闸门

`DELETE_GATES` 必须按固定顺序写为 `FACT/OBLIGATION/FIELD/COVERAGE/JOINT`，每项只允许 `PASS/FAIL`：

1. `FACT`：已列出该日志的全部事实，包括无字段的首次失败位置。
2. `OBLIGATION`：这些事实全部为 `NO_LOG_REQUIRED`，或每项必要事实已有稳定最终生产者。
3. `FIELD`：若它是唯一生产失败位置，已检查现有字段并比较 `MOVE_OR_ADD`；不得因正文无字段直接删除。
4. `COVERAGE`：若依赖替代者，替代日志已获得 `LOG-n`，在所有适用路径必经，且联合方案中仍生产可见。
5. `JOINT`：没有删除循环、最后生产者消失、字段丢失、异步/IPC 伪覆盖或候选日志的 early-return 漏口。

五项任一 `FAIL` 时 `ACTION` 不得为 `DELETE`。只有已证明 `NO_LOG_REQUIRED` 的普通入口/出口/成功/无结果内部步骤，才可在 `NO_COVERAGE` 下删除。

## 8. 其他动作门槛

- `SHORTEN`：事件、等级、字段和归属均正确，只删除宏已提供的函数/类/模块前缀、冗余 begin/end/successfully 或自然语言。改字段/归属时改用 `MERGE/MOVE_OR_ADD`。
- `DEMOTE_TO_DEBUG`：只适用于 `DEBUG_ONLY` 且 `DEBUG_PROOF` 通过对应硬门槛。“可能有用”、带参数、成对入口出口或“比删除安全”均不够；重复 DEBUG、通用 call/success、无稳定对象键的循环日志，以及紧邻完整生产 ERROR 的重复 helper DEBUG 应删除。
- `RATE_LIMIT_OR_AGGREGATE`：必须同时证明循环/重试/回调重入/定时/重复投递会放大同一根因，且存在可区分独立故障的安全分组维度。不得编造时间窗。
- `KEEP`：只当事实确需当前等级/频率生产，正文已紧凑，且合并、补字段、缩短、降级和限频均不更好。
- `NO_DECISION_INSUFFICIENT_EVIDENCE`：明确会改变动作/生产者的未决问题，并证明已在范围内取证仍无法回答。`ANALYSIS_BOUND_REACHED` 不自动等于无结论；可给边界内保守方案，但不高于 `MEDIUM`。

## 9. 修改后覆盖

`CURRENT_COVERAGE` 只回答“移除当前日志后，其他现有 HILOG 是否保留必要事实”；目标不能自覆盖。`POST_CHANGE_COVERAGE` 同时实施全部动作，只使用 `GUARANTEED_COVERAGE / CONDITIONAL_COVERAGE / NO_COVERAGE / UNKNOWN_COVERAGE`。

强制模拟：

1. 删除 `DELETE` 生产者，将 DEBUG 标为生产不可见。
2. 用合并/新增日志的真实触发分支和字段替换旧生产者。
3. 验证每项 `PRODUCTION_REQUIRED` 在所有已知路径仍有必经生产者。
4. 核对 `PATH_REACHABILITY`、替代日志也被删除/降级、部分调用路径、删除循环和最后生产者消失。
5. 对同步错误列出修改后实际 HILOG 打印链；只使用 inventory 中的 `LOG-n`。

多个安全方案并存时，给一个无条件 `preferred_plan`；依赖未确认前提的竞争方案只放入 `acceptable_alternatives`。
