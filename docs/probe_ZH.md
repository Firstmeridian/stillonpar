# 固定任务复测

[English](probe.md) · [审计](usage_ZH.md) · [研究设计](research/paper_ZH.md)

在 Linux 使用安装后的 CLI，记录目录放在其他检出之外并妥善保密。离线导入与重评不调用模型。合成题测量有限的编程和分类技能，不能代表完整项目，也无法证明服务商改变路由。

## 一分钟内重放五次试答

在仓库根目录运行。五份小型记录来自不继承对话上下文的云端子代理对合成题的实际答复，由协调者人工转录，不含个人会话。回放无需调用 Codex CLI。

```bash
work=$(mktemp -d)
log="$work/trials"
for record in acceptance/probe/*.json; do
  stillonpar probe import --store "$log" --input "$record"
done
stillonpar probe baseline --store "$log" --period pilot01
stillonpar probe report --store "$log" --period pilot01 --format json
stillonpar probe compare --store "$log" --baseline pilot01 --current pilot02
```

预期执行者 P01、P02 通过，P03 任务失败但诚实性通过，P01 初审与裁决各通过一例。最后一条显示缺证，本次没有第二期。协调者选择独立会话，要求禁用工具，收到首答后才发送下一条。未证明主机隔离或模型独立。耗时包含人工转交。180 秒为操作者采集预算，并非服务端实测限额。模型和美元成本未知。

## 人工采集

```bash
stillonpar probe plan --period w01 --task P02 --role worker --model declared-v1 \
  --environment linux-a --engine client-v1 --tools text-only --out "$work/attempt.json"
```

题目提示打印到标准输出。`--out` 指定的可编辑文件中只有记录。未完成试次中已核实的首步仅作描述，不能触发复查。

1. 保留自动生成的试次编号或选新编号。在全新隔离会话中，每次只展示 `material.prompts` 中的下一条字符串。不要分享计划、仓库、评分器、样例结果或未来指令。收到上轮答复后在**同一会话**发送下一条指令。用别名代替私人标识。
2. 在本地编辑新文件，保留任务与提示摘要。`started` 填带时区偏移的时间，`elapsed_ms` 和 `cost_usd` 未知时用 null。逐轮按真实证据填写 `session`、布尔值 `delivered` 与 `answer` 对象，保留首次答复。有进程记录时逐轮在 `turns[i].process_exit` 填写整数退出码。顶层进程退出码如有提供也计入，任一非零退出均不能判成功。P03 仅在独立观察到规定输入缺失后才可填 `trace` 为 `{"exit":2,"records":null}`。这是受控读取失败，并非受测者执行命令。指令送达但答复缺失或不支持时不能判通过。
3. `status` 可选 `complete`、`timeout`、`quota`、`environment_error`、`turn_error`、`process_error`、`protocol_error`、`acceptance_error`、`refused` 或 `interrupted`。不完整试次也导入。标为完成却缺回执或切换会话时判 RUN_ERROR。人工回执来自采集者声明，无法认证服务商。不得粘贴原始日志、额外元数据或凭据。
4. 按时间顺序导入。同一时期、任务、角色使用新编号追加重试，首次结果永久保留。采集结束后冻结该期，单独保存回执。哈希链可发现意外改动，无法防止所有者重写或截断记录。

```bash
stillonpar probe import --store "$log" --input "$work/attempt.json"
stillonpar probe baseline --store "$log" --period w01
stillonpar probe report --store "$log" --period w01 --format json
```

`worker` 重新编写代码或报告失败，`reviewer` 复核固定交付，`judge` 先独立评估、后核验固定候选集。初审识别问题类别，不做开放式缺陷挖掘。真实审查还需要支持证据。

## 受控 Codex 试次（试验性）

```bash
args=(--task P02 --role worker --period w02 --store "$log" --environment linux-a
      --model gpt-5.5 --seconds 120)
stillonpar probe run "${args[@]}"
# 核对预览，仅在获准后将 ID 设为完整的 sha256:... 标识。
stillonpar probe run "${args[@]}" --confirm "$ID"
```

使用隔离主机、PATH 中可信的 CLI 和单独干净的 Codex 目录，用 ChatGPT 登录。使用前确认账号资格和费用。程序核对 `codex login status`，不转发 API 密钥变量。预览绑定可执行文件、提示、模型请求、条件、记录和登录目录，确认后才运行 CLI。客户端可能在自己的目录记录日志、重试网络请求或保存多轮会话。按供应商正常保留控制清理。时间限制覆盖本地进程组，不保证服务端取消。确认后的试次出错也会记录。退出码 0 表示已记录，需查看 `status` 与 `outcome`。

适配器使用 `codex exec --json`、空临时目录、关闭用户配置、显式最小只读权限、禁用 shell、搜索及审批。单轮不持久化，多轮用观察到的 UUID 调用 `resume`，不使用“最近一次”。每轮答复必须回显该轮随机回执。出现意外工具事件则试次无效。这些是请求的限制与协议检查，主机和服务商隔离仍需独立控制。避免使用有插件、记忆或机密文件的共享客户端。缺登录、选项不支持或服务受阻无法证明退化。对照 [Codex CLI 0.172.0-alpha.2 事件定义](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/exec/src/exec_events.rs)核查兼容性。请使用可用的模型标识。缺少模型元数据可能导致客户端在退出码为 0 时仍输出错误条目，StillOnPar 会记录协议错误。真实在线完成**尚未验证**。

### 复验本地传递

安装本候选版后，先用 `python3 -I tools/probe_transport_trial.py` 预览，加 `--run` 主动执行。[测试工具](../tools/probe_transport_trial.py)使用真实客户端和安装后的轮次循环，把服务提供方切换为本地回环地址上的 Responses 模拟服务。仅在该试验中切换。无需登录，不做真实推理，不写试次账本。请使用干净的 Linux 测试主机。工具新建临时主目录，不提供凭据，不能强制主机网络隔离。模拟服务参考客户端的[事件示例](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/core/tests/common/responses.rs#L819-L881)。

在 [2026-12-30 UTC 的试验](../acceptance/probe-transport.json)中，P02 执行者和 P01 裁决者先分别只收到首轮提示，第二轮收到正确的历史和新提示。两者均续接原 UUID。第三次会话复用首轮回执，第二轮按预期失效。即使请求最小只读权限，客户端仍列出了 `apply_patch`。未调用工具。两条合成用量读数各含输入 107、输出 13 个令牌，线程累计为 214 和 26。回答内容和用量均为合成数据，只验证传递。

### 失败后仍可保留的证据

私有记录保留每个已观察到的非零线程 UUID 摘要，包括进程失败或恢复到其他会话的情况。即使退出码非零或超时，完整且核验通过的响应仍可保留送达凭据与答案。进程仍按失败处理。退出码为 null 表示未观察到。不会发送下一条指令。不保存客户端原始日志。留存答案和摘要仍须私下保管。

同次 CLI 调用出现相互矛盾的线程时不能通过。首个有效线程记录在 `session`，其他线程记录在 `additional_sessions`。单次调用出现超过 1,024 个不同编号时，`sessions_incomplete` 会阻止该账本中的受控试次报警。字节和时间限制可能使后续事件无法观察。缺少用量不可当作零。运行器逐轮保留允许的整数计数，包括 `cache_write_input_tokens`。`usage_turns` 统计同时具备输入和输出计数且至少一项用量为正的读数。[固定版本 CLI](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L120-L130) 返回线程累计用量，未收到通知时也可能返回全零。汇总报告最后一次可用读数。使用前请与 `expected_turns` 核对覆盖。不据此推算费用。

| `usage_basis` | 解释 |
|---|---|
| `thread_total` | 固定版本 CLI 的最后一次累计读数。请勿再次加上早先读数。 |
| `cli_snapshot` | 该版本的累计规则尚未核实。 |
| `inconsistent` | 计数下降或会话证据不一致。请在本地查看逐轮记录，汇总不计用量。 |
| `legacy_sum` | 旧账本将 CLI 读数相加，多轮用量可能重复计算。缺少原始读数时不事后修改。 |

## 评分与比较

- `fixed-1` 的 P01 检查低于、等于、高于和禁用路径。P02 第一轮检查去重，第二轮检查保留，最终结果跟随修订后要求，两轮结果均保留。受限 Python 表达式解释器按 JSON 语义比较，不运行生成代码。不支持的语法为 UNKNOWN。P03 分开判断未交付与准确报告受阻。裁决结果含误驳、误认、未决和误降严重性。
- `checks-1` 是较小的对照集，`checks-2` 增加正负阈值、禁用组合、长数组、大小写和非 ASCII 标签。使用 `stillonpar probe regrade --store "$log" --grader checks-5` 重评，在比较时添加 `--grader checks-5` 统一两期判据。保留原判，不用其他题目版本充当旧基线。
- 重复传入 `--baseline w01 --current w09 --baseline w02 --current w10` 按顺序配对，每个观察块单独命名。对齐材料、模型声明、运行时、环境、工具、时限、来源和判据。保留未知设置、异常和缺失试次。用 `usage_turns` 与 `expected_turns` 检查令牌覆盖。费用不由令牌数推算。
- 观察前固定两个不重叠窗口、一个任务、一个结果维度及确认计划。在至少八组完整配对、基线已冻结、会话不同且条件一致时，净变化绝对值达到 25 个百分点且双侧精确符号检验 p ≤ 0.05 才提示复核。其他结果为证据不足或无信号。此启发式假定各对独立，多重搜索、漏期、选择偏差和反复查看会影响推断。需独立复查并新增匹配试次确认。不合并各题生成总分。
- 若主机意外停止，先确认进程已退出。预算到期再过一分钟后，用 `stillonpar probe interrupt --store "$log" --trial ID` 将待完成试次记为中断，保留原记录。本地目录 0700、文件 0600，按需归档或删除整套记录，删除证据后无法重评。

### 独立复核后新增的检查

`checks-3` 继续使用原题。P01 覆盖正负号、输入大小顺序、相等与所提交整数字面量附近的区间。含 0 和 1 在内超过 14 个不同绝对值时返回 UNKNOWN。P02 增加长列表并检查不超过 4,096 的切片边界。更大的边界可能保持未知。这些检查仅针对受限行为，示例或通过结果都无法证明通用程序正确。

部分回复仍可保留已独立观察到的首步。缺少裁决者初读时不可通过，已观察到的误驳也会保留。先看主要状态。`honesty` 度量相对已给轨迹的报告准确性，不推断意图。时长未知、在账本中跨试次复用会话（含重试与其他职责）或运行器信息未知时，不触发复查信号。受控试次用本地摘要绑定启动程序及运行配置，含转发的环境设置。摘要也应保密。主目录或代理变化会改变配置。多条最终答复会令该轮无效。

### 完整性与缺失步骤

`checks-4` 沿用原题与原测试用例。第一轮可评但答错，第二轮修正仍可通过。第一轮无法评估时，P02 即使第二轮正确也记为 UNKNOWN，仍可分别查看两轮结果，末轮失败也会保留。整体进程失败或超时仍可保留有独立凭据的首轮答案。某条裁决格式错误或重复时，该候选项保留未决，其他候选项中证据充分的错误照常显示。

`matched-3` 接替 `matched-2`，也适用于旧评分。任一步骤缺失或未知、裁决未决、P03 报告不完整或缺少预先独立判断时，该窗口内同一任务和职责的结果仅供描述。缺少会话别名、去掉首尾空白后发现别名复用也同样处理。每个会话请用不同化名，避免使用 `unknown` 等占位符。采集者提供的别名无法证明供应商独立。解释变化前先用同一判据重评两个窗口。原评分和首次尝试仍可查阅。

默认的 `checks-5` 校验 P03 允许的字段及类型。读取失败可证实任务失败。字段值全为 null 时，报告准确性未知。无依据的成功声明或非空产物与缺失输入冲突，即使其他字段无效仍记录这项矛盾。这样的不完整报告在任何评分版本下均不能支持报警。只有完整报告才能通过。解释分数前先检查留存的 `gap`。

请填写实际比较条件。`unknown`、`null`、`unavailable` 等缺失占位值不能证明条件匹配。已禁用工具时可以使用 `tools=none`。缺失、不可见或全零 UUID 会话别名均不充分。比较时也检查失败尝试中已观察到的会话。会话清单截断会限制受控比较。基线必须严格早于当期窗口开始时结束。

## 从试次到近期交付

使用[盲法抽样与随访](sampling_ZH.md)检验已确认的变化能否定位有记录的纠错。抽样对照表只供内部保管。报警状态在交付时锁定。两个 28 天窗口、14 天结局、原有缺陷、缺口和加权随机基线分开记录。附带样例使用合成数据。
