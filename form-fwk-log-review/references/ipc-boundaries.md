# IPC、异步与路径边界

只在顶层四项探针任一为“是”或“未知”时读取。触发条件适用于已审调用链，目标日志不必位于 Proxy/Stub。

## 1. 最小边界证据

| 必须检查 | 默认分类 | 停止条件 |
| --- | --- | --- |
| 接口声明、实现注入和 endpoint 绑定 | `CONTROL_EVIDENCE` | 已证明当前实现，或保留未知并限制置信度 |
| matching Proxy/Stub/handler、发送 wrapper、IPC framework wire 分支和 reply 读取 | `CONTROL_EVIDENCE` | `IPC_MATRIX` 对适用样例已闭合 |
| 边界两侧实际 HILOG 打印链 | 默认 `CONTROL_EVIDENCE`；只有命中候选硬门槛时才是 `ACTION_CANDIDATE` | 每个相关路径的实际 HILOG 已确定 |
| 异步受理、调度、执行、回调和状态更新 | 控制流为 `CONTROL_EVIDENCE`，相关 HILOG 按事实归属 | 已确认各阶段谁观察什么 |

不得因找到 matching Stub 就声称实现唯一。虚接口本身是检测信号；只有证明它不会改变当前动作、覆盖或可观察结果，才不限制置信度。

## 2. OpenHarmony wire 分支门槛

handler 的 `return result` 只是服务端输出候选，不等于客户端原始事务返回值。必须继续读取适用 IPC backend/版本的 reply-data/status 选择与客户解析分支。

在当前 OpenHarmony native Binder 实现中，发送 reply 时先检查 `MessageParcel::GetDataSize()`：

- reply data 非空时发送 parcel data，handler status 不通过 `TF_STATUS_CODE` 分支发送；
- reply data 为空且 status 可用时才发送 `TF_STATUS_CODE`；
- 客户收到 `TF_STATUS_CODE` 时，原始事务返回该 status；收到普通 reply data 时，原始事务返回表示事务成功，业务结果必须从 reply 解析。

上述只是框架规则，不是对当前项目路径的预置结论。报告必须证明适用的 backend/版本与实际分支；框架源码不可用或版本可能改变语义时写 `UNKNOWN`。

在 wire 分支已证明前，禁止声称：

- handler result 必然经过客户发送 wrapper；
- handler return 和 reply 必然是两个同时传播的通道；
- wrapper HILOG 必然被远端业务非 OK 触发；
- Proxy 不读 reply 就必然保留、吞掉或转换业务失败。

## 3. IPC_MATRIX

每行只写一个源码中实际存在的结果样例：

| SAMPLE_ID | CONDITION | REPLY_DATA | WIRE_BRANCH | HANDLER_RETURN | RAW_TRANSACTION_RETURN | WRAPPER_RETURN | PROXY_READS_REPLY | PROXY_FINAL_RESULT | ACTUAL_HILOG | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

硬规则：

1. 每个值必须有 `SOURCE_EVIDENCE`；无源码证据则写 `UNKNOWN`。
2. `ACTUAL_HILOG` 只能引用 inventory 中的 `LOG-n`（动作候选）、`INV-n`（控制证据），或写 `NONE/UNKNOWN`。只有该列的日志进入打印链；只有 `LOG-n` 能成为修改方案中的覆盖生产者。
3. 任一会改变 IPC 覆盖或动作的单元格为 `UNKNOWN` 时，IPC 日志不得提供 `GUARANTEED_COVERAGE`，边界相关结论不高于 `MEDIUM`。
4. 不为概念完整虚构样例；两个条件经过同一分支且产生相同结果时可合并，但需列出两个条件。

## 4. PATH_REACHABILITY

只有当修改方案依赖 wrapper/caller HILOG 提供删除、降级或合并覆盖时，才枚举相关函数的全部非 OK return。仅因 IPC 路径存在多个非 OK return，不触发本表。

| PATH_ID | FUNCTION | CONDITION | RETURN_VALUE | REACHED_HILOGS | BYPASSES_CANDIDATE | CALLER_OBSERVES | SOURCE_EVIDENCE |
| --- | --- | --- | --- | --- | --- | --- | --- |

- remote/endpoint 缺失、序列化失败、原始事务失败、reply 解析失败和业务失败只在源码实际存在时列入；不固定预设样例。
- 任一非 OK return 不经过候选覆盖日志，该候选对整个函数的覆盖就不是 `GUARANTEED_COVERAGE`。
- `REACHED_HILOGS` 只能引用 inventory 中的 `LOG-n/INV-n` 或写 `NONE`。路径源码证据指向 HILOG 行时，该位置必须已在 inventory，且对应 ID 必须出现在 `REACHED_HILOGS`；不得用一个位置范围代表多条日志。

## 5. 异步阶段

- 入站 `TF_SYNC` 不等于整个业务操作同步。继续检查 handler 内两条普通调用边内的 Post/Schedule/Queue/callback/`TF_ASYNC`。
- 入队成功只证明受理；发送成功不证明远端执行；回调注册成功不证明交付；回调到达不证明本地状态更新成功。
- 出站异步通知之前的日志不得写为业务完成。父层看不到真实结果时，不得用父层 success/finish 替代子层失败。

## 6. 覆盖与置信度

以下不提供 `GUARANTEED_COVERAGE`：未闭合的 wire/reply/wrapper 映射、不在 `ACTUAL_HILOG` 的日志、绕过候选日志的 early return、发送当作执行、可能丢失的回调、只覆盖一个可替换实现、跨进程相似文本，以及被调用方忽略的非日志返回值。

返回码从不可见变为调用方可见，只改变非日志可观察性。只有重新证明该事实不再需要生产 HILOG，或找到稳定生产 HILOG 最终生产者，才能降级/删除旧生产者。
