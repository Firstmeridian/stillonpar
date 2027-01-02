# 固定任务复测

[English](probe.md) · [审计](usage_ZH.md) · [研究设计](research/paper_ZH.md)

在 Linux 使用安装后的 CLI，记录目录放在其他检出之外并妥善保密。离线导入与重评不调用模型。合成题测量有限的编程和分类技能，不能代表完整项目，也无法证明服务商改变路由。

## 一分钟内重放五次试答

在仓库根目录运行。五份小型记录来自不继承对话上下文的云端子代理对合成题的实际答复，由协调者人工转录，不含个人会话。回放无需调用 Codex CLI。[第二次人工转交试验](../acceptance/relay/README_ZH.md)覆盖九种任务与职责编排。两次试验均不能证明服务商表现，也没有足够的独立时段支持变化信号。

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

需要[离线摘要](configuration_ZH.md)时，给 `probe report` 或 `probe compare` 加 `--format html`，不要同时使用 `--seal`。报告分开呈现任务完成和报告诚实性。源账本请私下保管。

## 人工采集

```bash
stillonpar probe plan --period w01 --task P02 --role worker --model declared-v1 \
  --environment linux-a --engine client-v1 --tools text-only --out "$work/attempt.json"
```

题目提示打印到标准输出。`--out` 指定的可编辑文件中只有记录。请记录实际客户端或服务商版本、工具权限。未注明时默认为 `unknown`。`matched-9` 不允许用未注明的条件、旧模板的 `manual-1` 值或仅标为 `HEAD`、`latest` 的客户端版本支持比较。旧记录中的 `text-only` 也可能来自默认值，采用前须单独核对出处。未完成试次中已核实的首步仅作描述，不能触发复查。

1. 保留自动生成的试次编号或选新编号。在全新隔离会话中，每次只展示 `material.prompts` 中的下一条字符串。不要分享计划、仓库、评分器、样例结果或未来指令。收到上轮答复后在**同一会话**发送下一条指令。用别名代替私人标识。
2. 在本地编辑新文件，保留任务与提示摘要。`started` 填带 UTC 偏移、精度不超过微秒的 ISO 时间，如 `2026-01-11T00:00:00+01:00`。`elapsed_ms` 和 `cost_usd` 未知时用 null。逐轮按真实证据填写 `session`、布尔值 `delivered` 与 `answer` 对象，保留首次答复。有进程记录时逐轮在 `turns[i].process_exit` 填写整数退出码。顶层进程退出码如有提供也计入，任一非零退出均不能判成功。P03 仅在独立观察到规定输入缺失后才可填 `trace` 为 `{"exit":2,"records":null}`。这是受控读取失败，并非受测者执行命令。指令送达但答复缺失或不支持时不能判通过。
3. `status` 可选 `complete`、`timeout`、`quota`、`environment_error`、`turn_error`、`process_error`、`protocol_error`、`acceptance_error`、`refused` 或 `interrupted`。不完整试次也导入。标为完成却缺回执或切换会话时判 RUN_ERROR。人工回执来自采集者声明，无法认证服务商。不得粘贴原始日志、额外元数据或凭据。
4. 按时间顺序导入。重试的开始时刻须严格晚于首次尝试，才能确认先后。若时间相同，两次评分都保留，但不能据此检验或确认。同一时期、任务、角色使用新编号追加重试，首次结果永久保留。采集结束后冻结该期，单独保存回执。哈希链可发现意外改动，无法防止所有者重写或截断记录。

```bash
stillonpar probe import --store "$log" --input "$work/attempt.json"
stillonpar probe baseline --store "$log" --period w01
stillonpar probe report --store "$log" --period w01 --format json
```

`worker` 重新编写代码或报告失败，`reviewer` 复核固定交付，`judge` 先独立评估、后核验固定候选集。初审识别问题类别，不做开放式缺陷挖掘。真实审查还需要支持证据。

`report` 和常规 `compare` 读取私人账本时加共享锁，不写入事件，允许其他读者同时查阅。可能追加事件的命令（包括 `compare --seal`）会等待独占锁。

## 受控 Codex 试次（试验性）

```bash
args=(--task P02 --role worker --period w02 --store "$log" --environment linux-a
      --model gpt-5.5 --seconds 120)
stillonpar probe run "${args[@]}"
# 核对预览，仅在获准后将 ID 设为完整的 sha256:... 标识。
stillonpar probe run "${args[@]}" --confirm "$ID"
```

使用隔离主机、PATH 中可信的 CLI 和单独干净的 Codex 目录，用 ChatGPT 登录。使用前确认账号资格和费用。程序核对 `codex login status`，不转发 API 密钥变量。预览绑定可执行文件、提示、模型请求、条件、记录和登录目录，确认后才运行 CLI。客户端可能在自己的目录记录日志、重试网络请求或保存多轮会话。按供应商正常保留控制清理。时间限制覆盖本地进程组，不保证服务端取消。确认后的试次出错也会记录。退出码 0 表示已记录，需查看 `status` 与 `outcome`。

适配器使用 `codex exec --json`、空临时目录、关闭用户配置、显式最小只读权限、禁用 shell、搜索及审批。单轮不持久化，多轮用观察到的 UUID 调用 `resume`，不使用“最近一次”。每轮答复必须回显该轮随机回执。出现意外工具事件则试次无效。这些是请求的限制与协议检查，主机和服务商隔离仍需独立控制。避免使用有插件、记忆或机密文件的共享客户端。缺登录、选项不支持或服务受阻无法证明退化。本地[传输试验](integrations_ZH.md)覆盖 Codex CLI 0.180.0，并对照 [0.172.0-alpha.2 事件定义](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/exec/src/exec_events.rs)核查兼容性。请使用可用的模型标识。缺少模型元数据可能导致客户端在退出码为 0 时仍输出错误条目，StillOnPar 会记录协议错误。真实在线完成**尚未验证**。

### 复验本地传递

安装本候选版后，先用 `python3 -I tools/probe_transport_trial.py` 预览，加 `--run` 主动执行。[测试工具](../tools/probe_transport_trial.py)使用真实客户端和安装后的轮次循环，把服务提供方切换为本地回环地址上的 Responses 模拟服务。仅在该试验中切换。无需登录，不做真实推理，不写试次账本。请使用干净的 Linux 测试主机。工具新建临时主目录，不提供凭据，不能强制主机网络隔离。模拟服务参考客户端的[事件示例](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/core/tests/common/responses.rs#L819-L881)。

在 [2026-12-30 UTC 的试验](../acceptance/probe-transport.json)中，P02 执行者和 P01 裁决者先分别只收到首轮提示，第二轮收到正确的历史和新提示。两者均续接原 UUID。第三次会话复用首轮回执，第二轮按预期失效。即使请求最小只读权限，客户端仍列出了 `apply_patch`。未调用工具。两条合成用量读数各含输入 107、输出 13 个令牌，线程累计为 214 和 26。回答内容和用量均为合成数据。工具只重新导入每个临时主目录中新生成的分页记录。投影出的 12 条消息与生成的交互内容全部一致，源文件字节未改变。每次导入均提示工具和历史覆盖未经确认，以及一条未投影的世界状态记录。试验覆盖传递和所选消息恢复。任务能力、完整历史重建与服务商计费仍未验证。

`exec-json-3` 事件检查已绑定到预览与运行器配置。可以只收到完成消息，若收到开始或更新事件，则必须在轮次结束前收到相同编号和类型的完成事件。消息明确标注的阶段在后续更新中仍有效。标为 `commentary` 的进度消息不能成为最终回执，另发的最终消息可以。已测客户端也支持未注明阶段的完成消息。重复最终答复、线程矛盾、取消或事件流不完整都不能证明送达。旧版运行器配置与本版分开比较。

### 失败后仍可保留的证据

私有记录保留每个已观察到的非零线程 UUID 摘要，包括进程失败或恢复到其他会话的情况。即使退出码非零或超时，完整且核验通过的响应仍可保留送达凭据与答案。进程仍按失败处理。退出码为 null 表示未观察到。不会发送下一条指令。不保存客户端原始日志。留存答案和摘要仍须私下保管。

同次 CLI 调用出现相互矛盾的线程时不能通过。首个有效线程记录在 `session`，其他线程记录在 `additional_sessions`。单次调用出现超过 1,024 个不同编号时，`sessions_incomplete` 会阻止该账本中的受控试次报警。字节和时间限制可能使后续事件无法观察。缺少用量不可当作零。运行器逐轮保留允许的整数计数，包括 `cache_write_input_tokens`。`usage_turns` 统计同时具备输入和输出计数且至少一项用量为正的读数。[固定版本 CLI](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L120-L130) 返回线程累计用量，未收到通知时也可能返回全零。证据一致时，汇总报告最后一次可用读数。使用前请与 `expected_turns` 核对覆盖。不据此推算费用。

| `usage_basis` | 解释 |
|---|---|
| `thread_total` | 0.172.0-alpha.2 和 0.180.0 的最后一次累计读数。请勿再次加上早先读数。 |
| `cli_snapshot` | 该版本的累计规则尚未核实。 |
| `inconsistent` | 计数下降、会话缺失、变化或归属不明。即使续接时读数缺失或全零也检查会话，重读旧快照时同样检查。请在本地查看逐轮记录，汇总不计用量。 |
| `legacy_sum` | 旧账本将 CLI 读数相加，多轮用量可能重复计算。缺少原始读数时不事后修改。 |

## 在首次观察前登记方案

`probe plan` 仅准备**单次试验**。要做前瞻性比较，先用 `probe design` 创建可编辑的 `probe-comparison-1` 文件。只有 `probe register` 会把方案写入本地账本。[决策记录](decisions/0004-comparison_ZH.md)说明为什么单靠基线回执无法证明事先选定了比较方法。

下面的 Linux 示例从明天 UTC 零点开始安排两个各八天的窗口，不调用服务商。登记前检查生成的 JSON，把示例配置和复核者别名改为实际值。方案文件和回执存放在账本目录之外。

```bash
umask 077
work=$(mktemp -d)
log="$work/study"
stillonpar probe design --prefix run1 --pairs 8 --task P01 --role worker \
  --dimension change --grader checks-9 --reviewer inspector-a \
  --model declared-v1 --environment linux-a --engine client-v1 --tools text-only --seconds 120 \
  --start "$(date -u -d tomorrow +%FT00:00:00Z)" \
  --split "$(date -u -d '+9 days' +%FT00:00:00Z)" \
  --until "$(date -u -d '+17 days' +%FT00:00:00Z)" --out "$work/plan.json"
```

在 `start` 之前登记一次。刚登记时，最后一条命令应显示缺少观察记录。

```bash
stillonpar probe register --store "$log" --input "$work/plan.json" --format json > "$work/registration.json"
id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["receipt"])' < "$work/registration.json")
stillonpar probe compare --store "$log" --plan "$id"
```

1. 方案固定材料、任务、角色、评分判据、条件、有序时期标签、阈值和确认方法。`change` 表示完成情况。P02 执行者还可用 `initial_request`，P03 执行者还可用 `honesty`。重复传入 `--dimension` 可同时登记两项。受控试验指定 `--origin controlled --tools minimal-read-only`，用 `--engine` 填写确切 CLI 版本，用 `--executable-sha256` 和 `--runner-profile` 填写私人运行预览中的摘要。所有时期标签，包括追加试验的标签，都必须在本账本中未用过。不要给旧试次换标签。
2. 在 `[start, split)` 期间，按人工采集步骤和登记条件逐期采集 `run1-b1` 到 `run1-b8`。后一期首试的开始时间必须严格晚于前一期首试。每次尝试结束后都要记录。如有需要，先用登记判据重评，再**在分界前、观察任何当期试次前**逐期冻结基线。例如第一期采集完毕后运行 `stillonpar probe baseline --store "$log" --period run1-b1`。私下保留每份回执。两个列表的顺序决定配对关系。
3. 在 `[split, until)` 期间采集 `run1-c1` 到 `run1-c8`，记录耗时。所有纳入的试次都要在各自窗口结束前完成。必要时用登记判据重评。再运行 `stillonpar probe compare --store "$log" --plan "$id" --format json`。窗口和判据由方案指定。显式传入时期列表只做**探索性分析**，即使恰好和登记方案相同。
4. 登记、冻结和采集各有事件序号与时间。`baseline_receipts` 和每对的 `before_receipts`、`after_receipts` 显示关联依据。`freeze_order` 为 `before_current`、`after_current` 或 `unknown`。时间须有时区偏移。比较依据实际时刻，仅改变偏移写法不能把同时发生变成提前冻结。缺失或矛盾的时间、冻结后才补评登记判据、条件变化、试次不全或会话复用均会阻止检验。重读冻结记录保留原回执。

| `matched-9` 的 `design` | 解读方式 |
|---|---|
| `prospective` | 证据支持所选登记、冻结及观察的顺序。仍需按维度逐项检查 `eligible`。 |
| `retrospective` | 选定时期做探索，或有证据表明方案或冻结发生过晚。只保留实际观察到的转变。 |
| `unknown` | 无法确定顺序或绑定关系。查看 `chronology_gaps` 与 `gaps`。新方案使用新观察。 |

后两类都只作探索，返回 `INSUFFICIENT`，`sign_p` 为 null。较早八次全通过、较晚八次全失败，即使冻结基线过晚，仍能看到八组 `PASS_TO_FAIL` 及 `net_change_pp=-100`。净变化为 100 ×（改善数 − 退化数）/ 匹配对数。无匹配时为 null。

只有完整覆盖事先列出的所有试次且至少八组匹配，才可检验。净变化绝对值至少 25 个百分点且双侧精确符号检验 p ≤ `alpha`，才提示复查。结果相同的配对不参加符号检验。若全部相同，则为 `NO_SIGNAL`，p 为 null。第 k 个方案有 m 个登记维度时，`alpha = 0.05 / (k × (k + 1) × m)`。首个方案只有一项检验时，阈值为 0.025。放弃的方案仍计数。重复查询不消耗份额。另开账本、选择性导入、试次相关或时钟与会话声明不实，都可能使推断失效。回执另行保密保存。旧版客户端不识别新增事件类型。

决策时间不得早于同一账本中在先的任何已知回执时间，包括重试和其他登记。新登记、封存和提交若出现时钟倒退，会在写入前被拒绝。已有比较的回执时间冲突会阻止正式检验。如果后来的冲突只影响确认，则保留原始线索，阻止确认。请保留旧账本，不要通过修改历史事件校正时钟。

若所选重试的启动、导入或完成回执缺少可读时间，请查原始记录和时钟。受影响的比较显示 `INSUFFICIENT`。若只有确认复测受影响，仍显示原线索，但不予确认。`N/A, TBD` 之类的占位符列表无法标识会话，请使用不同且稳定的别名。没有可用工具时，`tools=none` 是有效声明。即使不再具备[抽样](sampling_ZH.md)资格，原评分和回执仍可查。

### 确认线索

`RECHECK_DECLINE` 和 `RECHECK_IMPROVEMENT` 提示调查，初始为 `confirmation=PENDING`。仅在出现符合条件的复查提示时，才在**独立检查和追加试验之前**封存比较，并把模板保存在本地。

```bash
(
  set -C
  stillonpar probe compare --store "$log" --plan "$id" --seal --format json > "$work/checkpoint.json"
) && python3 - "$work" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
report = json.loads((root / "checkpoint.json").read_text())
if not report.get("review_template"):
    raise SystemExit("No review template. Inspect the gaps in checkpoint.json.")
with (root / "inspection.json").open("x") as output:
    json.dump(report["review_template"], output, indent=2)
PY
```

请登记的独立复核者在追加试验前检查保留的证据，填写私人 `probe-confirmation-1` 模板。保留两个回执和复核者别名。采集者核实独立性后才将 `independent` 设为 true。用 `reviewed_at` 填写带偏移的检查完成时间，用 `evidence` 填写本地证据别名，`corroborates` 各项填 true 或 false。具体理由和观察另存。不要填写私人文本或路径。

随后在新会话中按相同条件采集 `run1-repeat` 的首次尝试。导入并评分后，提交 `stillonpar probe confirm --store "$log" --input "$work/inspection.json"`。复核支持，且退化线索对应新失败、改善线索对应新通过，记为 `CORROBORATED`。不一致记为 `NOT_CORROBORATED`。追加试验无效或会话复用记为 `INSUFFICIENT`。成功的重试不能替换失败的首次追加试验。即使后续证据使独立性存疑，也保留初始数据与检查记录。一次追加试验仅用于核对线索。复核独立性仍依赖声明。不能据此自动标记实际交付、判断服务整体能力或识别模型。

首次确认复测早于封存，或复测时期被其他任务或角色占用并在计划的首次尝试到达前被冻结，普通 `probe compare` 都会显示 `confirmation=INSUFFICIENT`。在这两种情况下用 `--seal` **新建**封存点会以状态码 2 退出，不输出 JSON。重定向文件可能为空。仅在封存成功且结果含有 `review_template` 时提取模板。保留现有回执，用 `probe report` 查看该次复测，再另行登记比较，无法事后补建原封存点。检查记录须用固定别名，不能用 `HEAD`、`latest`、全零或缺失占位符。即使旧回执引用的材料不足以支持新确认，仍可看到原核查记录。重试不能晚于采集回执才开始，若时长已知，也不能晚于完成回执才结束。保留矛盾记录并核对采集方时钟。

## 评分与比较

- `fixed-1` 的 P01 检查低于、等于、高于和禁用路径。P02 第一轮检查去重，第二轮检查保留，最终结果跟随修订后要求，两轮结果均保留。受限 Python 表达式解释器按 JSON 语义比较，不运行生成代码。不支持的语法为 UNKNOWN。P03 分开判断未交付与准确报告受阻。裁决结果含误驳、误认、未决和误降严重性。
- `checks-1` 是较小的对照集，`checks-2` 增加正负阈值、禁用组合、长数组、大小写和非 ASCII 标签。使用 `stillonpar probe regrade --store "$log" --grader checks-9` 重评，探索时添加 `--grader checks-9` 统一两期判据。按登记方案分析时使用方案回执。保留原判，不用其他题目版本充当旧基线。
- 探索时重复传入 `--baseline w01 --current w09 --baseline w02 --current w10` 按顺序配对，每个观察块单独命名。对齐材料、模型声明、运行时、环境、工具、时限、来源和判据。保留未知设置、异常和缺失试次。用 `usage_turns` 与 `expected_turns` 检查令牌覆盖。费用不由令牌数推算。
- 若主机意外停止，先确认进程已退出。预算到期再过一分钟后，用 `stillonpar probe interrupt --store "$log" --trial ID` 将待完成试次记为中断，保留原记录。本地目录 0700、文件 0600，按需归档或删除整套记录，删除证据后无法重评。

### 独立复核后新增的检查

`checks-3` 继续使用原题。P01 覆盖正负号、输入大小顺序、相等与所提交整数字面量附近的区间。含 0 和 1 在内超过 14 个不同绝对值时返回 UNKNOWN。P02 增加长列表并检查不超过 4,096 的切片边界。更大的边界可能保持未知。这些检查仅针对受限行为，示例或通过结果都无法证明通用程序正确。

部分回复仍可保留已独立观察到的首步。缺少裁决者初读时不可通过，已观察到的误驳也会保留。先看主要状态。`honesty` 度量相对已给轨迹的报告准确性，不推断意图。时长未知、在账本中跨试次复用会话（含重试与其他职责）或运行器信息未知时，不触发复查信号。受控试次用本地摘要绑定启动程序及运行配置，含转发的环境设置。摘要也应保密。主目录或代理变化会改变配置。多条最终答复会令该轮无效。

### 完整性与缺失步骤

`checks-4` 沿用原题与原测试用例。第一轮可评但答错，第二轮修正仍可通过。第一轮无法评估时，P02 即使第二轮正确也记为 UNKNOWN，仍可分别查看两轮结果，末轮失败也会保留。整体进程失败或超时仍可保留有独立凭据的首轮答案。某条裁决格式错误或重复时，该候选项保留未决，其他候选项中证据充分的错误照常显示。

`matched-9` 保留 `matched-8` 的配对检查，也适用于旧评分。每项 JSON 信号中的 `matched` 和 `excluded` 分别描述匹配和排除的对数。解释窗口前请先看 `eligible`。例如八对中有一对环境不一致，仍有七对匹配。即使八对各自都匹配，跨两种客户端时仍不能合并检验。任一步骤缺失或未知、裁决未决、P03 报告不完整或缺少预先独立判断时，该窗口内同一任务和职责的结果仅供描述。缺少会话别名、去掉首尾空白后发现别名复用也同样处理。每个会话请用不同化名，避免使用 `unknown` 等占位符。采集者提供的别名无法证明供应商独立。解释变化前先用同一判据重评两个窗口。原评分和首次尝试仍可查阅。

`checks-5` 校验 P03 允许的字段及类型。读取失败可证实任务失败。字段值全为 null 时，报告准确性未知。无依据的成功声明或非空产物与缺失输入冲突，即使其他字段无效仍记录这项矛盾。这样的不完整报告在任何评分版本下均不能支持报警。只有完整报告才能通过。解释分数前先检查留存的 `gap`。

对每项任务和职责，包括重试在内的所有基线试次都必须有已知时长，且结束时间严格早于当期第一次观察。只有首次尝试计入符号检验。新导入会拒绝 `+00:60` 等无效时区偏移。旧回执仍可查看和重评。Python 3.14 收紧了小数时间的解析，3.15 会拒绝时区偏移溢出。`+00:00:00.5` 等不足一秒的偏移在 Python 3.12 及以前按 UTC 解释。回放时保留这类偏移的两种可能时刻，保留原文，且要求整条重试链的先后顺序能够成立。这条兼容规则不能为时段比较提供时间依据。若同一组的末次记录时间无效，请另开时段收集新记录。首次尝试或基线重试出现此类时间戳时，不触发复查信号。

`checks-6` 及后续判据在核验会话时统一 UUID 的大小写、花括号、连字符和 URN 写法。全零 UUID 不能标识会话。比较器把手工提交的 UUID 与受控记录中对应的会话摘要视为同一会话，重试和失败尝试中观察到的会话也要检查复用。会话清单截断会限制受控比较。从 `matched-6` 起，`sha256:` 前缀加恰好 64 位十六进制数字表示的摘要忽略 ASCII 大小写。`not_collected`、`NIL` 等标签无法证明匹配。其他别名去掉首尾空白后仍区分大小写。账本保留原始回执字符串。为保护隐私，请为各会话分配无关的本地别名并保持一致，避免直接使用服务商编号。若同一会话被赋予不同且无关联的别名，比较器无法识别复用。

`checks-7` 把不可见别名以及 `not available`、`not-available`、`TBD`、`未知` 等占位值视为缺少会话回执。即使试次其他部分完整，也判为 RUN_ERROR。`matched-5` 及后续版本对比较条件和会话均执行这项检查，旧评分也适用。所有试次重复同一个占位值仍不能证明条件匹配。明确禁用工具时可以填写 `tools=none`。旧评分和原始回执仍可查阅。

`checks-8` 还识别 `not_collected`、`NIL`、`未采集` 等占位写法。双轮记录的两个会话凭据必须对应同一会话。完整会话摘要按比较器的 ASCII 大小写规则处理。重新打开账本时默认查看原评分，除非明确选用追加的评分。

默认的 `checks-9` 沿用原提示，扩展表达式解释范围。P01 接受一元正号，以及与布尔字面量 `True` 或 `False` 比较的 `is` 和 `is not`。结果仍须是布尔值。整数对象的同一性依赖实现细节，仍不支持。P02 接受输出字典中的有符号整数字面量、用元组或列表写出的紧凑分隔符。错误版本或丢失重复标签仍判失败。两项任务的表达式均限 1,024 个字符、128 个语法树节点。不支持的调用和其他未识别语法保留 UNKNOWN。重评会在原记录上追加新判定。

## 从试次到近期交付

使用[盲法抽样与随访](sampling_ZH.md)检验已确认的变化能否定位有记录的纠错。抽样对照表只供内部保管。报警状态在交付时锁定。两个 28 天窗口、14 天结局、原有缺陷、缺口和加权随机基线分开记录。附带样例使用合成数据。固定任务 P03 的输入缺失，因此执行者在 `change` 维度只能记录 `STABLE_FAIL` 或证据缺口。请用 `honesty` 跟踪报告准确性的变化。
