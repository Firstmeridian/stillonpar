# 为历史交付准备证据

[English](prepare.md) · [审计约定](usage_ZH.md) · [证据规则](evidence_ZH.md) · [安装](../README_ZH.md)

在本仓库根目录执行 `python3 -I tools/wsl_trial.py`，即可用合成样例离线验证。准备实际审计时，使用已安装的 `stillonpar prepare`，明确选择本地文件。无需账号或预先安装记录器。工具不会请求服务商、沿会话正文中的路径查找文件或运行被审项目的程序。已保存的分页索引可引用同一目录下的分页文件。

## 1. 选择材料

在被审仓库外使用私有 Linux 目录。草稿、输出和原始材料均留在本地。尽可能使用脱敏副本。只提供获准文件，切勿传入会话目录。请省略不用的选项。为避免意外改变范围，工具会拒绝空白的日期、搜索词、会话、轮次和任务标识。每个 `--index` 接受以下一种输入。

* 带 `session_meta` 文件头、以 `.jsonl` 结尾且未压缩的 Codex rollout。仅有输入历史的文件（如 `history.jsonl`）不足以审计交付。
* StillOnPar 索引与已保存的 `thread/turns/list` 结果体。参照[索引样例](../acceptance/synthetic/codex/index.json)，把 `fixture` 替换为 `"format":"stillonpar-codex-pages-1"`。将 `source` 设为实际 CLI 版本，保留原始线程 ID、排序方向、请求的 `itemsView`、游标和响应的 `nextCursor`。不同线程或分支分别建索引。仍支持原有的合成样例格式。

```bash
stillonpar prepare list --index selected.jsonl --index other/index.json --repo repo
stillonpar prepare list --index selected.jsonl --since 2026-12-29 --until 2026-12-30 \
  --timezone Asia/Taipei --contains export --format json
```

列表使用简短的会话标识和绑定修订的轮次标识。用 `--session HANDLE` 聚焦某个线程和分支，可重复指定以保留多组。日期和 `--contains` 在这些会话中筛选匹配项。加 `--context` 可一并查看这些会话里的其他轮次，例如另一所选会话中的早期指令。只有匹配项会显示正文预览，并作为 Git 排序的时间依据。上下文行不能证明关联。工具拒绝不存在的会话标识。轮次修订改变时对应轮次标识失效，请重新列出。

仅在材料已脱敏时用 `--include-text` 预览正文。文本筛选在本地执行，对可显示消息不区分大小写。`candidate_at` 为 UTC 候选结束时刻，`candidate_local` 显示指定时区的偏移。日期区间包含 `--since`，不含 `--until`。审计窗口只依据声明的交付时刻。完整分页必须来自绑定的版本，其他版本的完整副本无法补齐当前版本的部分记录。

选择范围时请纳入较早的指令。按开始时间顺序重复使用 `--turn TOKEN` 选择提供佐证的轮次，最后指定交付来源。如果会话 A 的轮次进行期间，会话 B 补充了说明，最终由 A 交付，请用对应的轮次标识按 `--turn "$B" --turn "$A"` 排列。别名按选择顺序分配，因此 B 为 `U1`，A 为 `U2`。只有在所有输入轮次均属于同一范围时，才使用 `--all-turns`。如果其他会话可能与候选交付来源同时或更晚结束，包括结束时间缺失的情况，请显式选择各轮次。仅设置 `--at` 无法确定交付来源。

合并同一会话中有重叠的导出时，时间边界相同的共同轮次连接两段游标顺序。重复副本各自保留位置，内容不同的修订分别保留。分页或时间矛盾时记录顺序缺口。批量选取多轮时，需要有无冲突的游标链通向来源轮次，链外轮次的结束时间必须严格更早。发生冲突时请核查选中的导出并重复使用 `--turn` 显式指定。仅凭展示顺序无法确定哪条指令更晚。

提供 `--repo` 时，按提交时间与匹配项中最晚的结束时间或拟议交付时间之间的绝对距离排序，最多列出五条候选。搜索范围为从所选仓库 HEAD 可达的最多 5,000 个提交。时间差为负表示较早。其他分支、时钟偏差和未提交修改都可能使这一方法失效。候选不会自动绑定版本或证明作者身份。用 `--map B=...`、`--map T=...`、`--map D=...` 和 `--map N=...` 提供已核实的完整 ID。缺少证据的阶段请省略。`START..END` 区间仍属不确定。选择快照时，使用其 `sha256:...` 标识，并在每个需要解析版本的阶段重复提供 `--snapshot FILE`。

## 2. 起草、检查和核准

以下 Bash 练习需要已安装的候选版、支持私有权限与硬链接的临时目录和包含 `acceptance/demo.py` 的检出。只有演示脚本会运行自身固定的合成程序。短小的 Python 代码用于提取样例已采集的原始检查结果和版本号。实际使用时，请改用独立检查得到的文件和版本号。敏感值请勿放在命令行参数里，终端历史和进程列表可能保留这些内容。

```bash
umask 077
work="$(mktemp -d)"
python3 acceptance/demo.py "$work/demo"
cd "$work"
repo=demo/repo
index=demo/codex/index.json
stillonpar prepare list --index "$index" --repo "$repo" --include-text \
  --since 2026-12-29 --until 2026-12-30 --timezone Asia/Taipei --context
stillonpar prepare list --index "$index" --include-text
python3 - <<'PY' > sample-values
import json
from pathlib import Path
entries = json.loads(Path("demo/review.json").read_text())["entries"]
entry = next(row for row in entries if row["id"] == "archive")
print(entry["versions"]["D"]["id"])
for stage in "DN":
    evidence = entry["observations"][stage]
    print(evidence["version"])
    Path(stage + ".json").write_bytes(evidence["output_json"].encode("utf-8"))
print(evidence["checker"])
print(evidence["environment"])
PY
mapfile -t sample < sample-values
provisional="${sample[0]}"
d="${sample[1]}"
n="${sample[2]}"
stillonpar prepare draft --index "$index" --repo "$repo" --all-turns --id handoff \
  --expect U1 version 1 --manual U1..U2 tags --expect U2 tags '["a","a","B"]' \
  --map "D=$provisional" --map "N=$n" --test U2:2 --assertion version_equals_1 \
  --out initial.json
stillonpar prepare correct --repo "$repo" --input initial.json --map "D=$d" \
  --reason "The handoff named the later export commit." --at 2026-12-29T01:00:00+08:00 \
  --out draft.json
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json --include-text
```

首轮位于当地午夜之前，作为上下文。第二轮是交接。示例最初误把 T 作为交付版本，更正命令在新文件中追加真实 D 映射和理由。请核查来源轮次标识、仍有效的两项要求、撤回去重的指令和两个确切版本。确认摘要涵盖来源修订、更正、计算出的检查等评审信息。核准同时声明交付并确认**所有**转录条款。对照完整原始消息检查私有草稿后再输入显示的确认标识。

```bash
read -r -p "Confirmation ID: " confirmation
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json \
  --confirm "$confirmation" --out approved.json
stillonpar prepare template --input approved.json --repo "$repo" --out checks.json
```

### 用于选定副本

* 用 `--turn` 和明确的轮次标识选择子集。`--all-turns` 会使用所给索引中的全部轮次，包括上次列表筛选范围外的内容。请对照交付事实检查拟议的 `at`，必要时用 `--at` 给出有记录支撑的带偏移时间戳。返工沿用相同的 `--task`，每次交付使用新的 `--id`。可选的 `--test U2:2` 表示 U2 的第二个条目是待核命令，条目从 1 起算。`--assertion` 描述自测的有限范围。T 仍需独立映射。
* 重复使用 `--expect U1 ready true` 录入有类型的顶层字段等值要求。按原样提供 JSON，字符串要保留引号，例如 `--expect U1 label '"Blue"'`。整数和有序数组采用专用检查，其他值包括 `null` 使用 `json_equals`。要求为 null 时字段必须存在。可用 `--manual U1 external` 保留不支持自动检查的有效要求，结论维持未知。`U1..U2` 分别指定指令和撤回的来源，是否生效取决于实际条目顺序与交付声明。这一写法不选取中间轮次。
* 也可选用 `--suggest`，建议暂定整数、数组、布尔值和空值条款，例如 `size=1`、`tags=["a","a"]` 或 `ready=true`。建议保留数组中的 Unicode。含义不清、否定语句、遮蔽文本、带连字符的字段及遗漏条款都需人工核查。消息开头独立的 `withdraw size` 或 `撤回 size` 可建议结束一条较早的要求，语句须在该处结束或以句号分隔。`withdraw size-extra`、疑问和条件表达须人工判定。过滤无法保证移除所有敏感值。
* 私有值可以在转录数组中提供，例如 `--rules original.json --rules changes.json`。工具按顺序合并文件，每条要求的 ID 必须唯一。每份草稿只选用一种方式，可用命令行转录、自动建议或文件。未选择时需要填写手工占位条款。核准前请处理所有空占位。`id`、`from`、`until`、`field`、`check` 和 `value` 详见[条款约定](usage_ZH.md)。
* 映射未知时可省略，或使用 `--missing D 'lost workspace edits'`。之后如需更正单个候选草稿，使用上例的 `prepare correct`。若指定 `--map D=unknown`，则将更正理由保留为缺口。时间戳默认为当前 UTC，记录已有更正时请用 `--at` 依次追加。保留原件和旧核准记录。变更轮次选择或条款时另建候选草稿。每次修改后都要重新预览和核准。核准时重复指定 `--input` 可合并不同候选草稿。

## 3. 导入独立观察值

模板为每个尚未检查且可精确定位的 D 和 N 各列出一条请求。请对照实际检查版本核对列表中的版本。使用 `--result ENTRY STAGE VERSION FILE` 时请保持原模板不变。以下合成样例的两个文件共用同一检查器和环境。每份文件必须是对应独立检查实际输出的 UTF-8 JSON 对象原文。

```bash
stillonpar prepare observe --input approved.json --repo "$repo" --observations checks.json \
  --result handoff D "$d" D.json --result handoff N "$n" N.json \
  --checker "${sample[3]}" --environment "${sample[4]}" --out ready.json
stillonpar audit --input ready.json --repo "$repo" --index "$index"
```

应看到 `NOT_REPRODUCED`，D 失败、N 通过。B 和 T 仍未映射。缺失版本时得到 `UNKNOWN`。版本已知但缺少检查时可能出现 `UNCHECKED`。模板请求为零时，直接审计核准文件。已导入部分结果时，用新模板补入其余观察值。若继续[关联评审示例](panel_ZH.md)，请保留此终端。

直接导入在读取结果前验证模板绑定、阶段、条目与填写的实际版本。工具保留原始空白字符，拒绝符号链接、同一批重复使用的文件、无效对象和过期模板。已核准清单、空白模板和所有 `--snapshot` 指定的快照都是输入。原文件及其硬链接不能兼作结果。两种导入方式都需要实际的检查器和环境，未执行的检查留空。检查器或环境不同时，分批导入，每批使用新模板。版本号相同也不能照搬通过结果。校验摘要能发现一般改动，无法证明作者身份、标注准确性或实际执行过独立检查。

也可继续手工填写模板中的 `checker`、`environment` 和原始 `output_json` 字符串，或以结构化 `output` 对象替代 `output_json`。结构化输入会标为重新编码。两种导入方式均要求每份结果恰有一个 JSON 对象。嵌套重复键、有损数值、格式错误或顶层数组都会让整批导入失败。保留原核准文件以便重试。若旧回执含有无效观察值，保留原件，另从原核准文件创建新的带观察值副本。未做检查的行保留三个空值。用 `prepare observe --observations delivery.json --observations current.json` 和上例的已核准输入、仓库及输出选项导入。请保留请求字段与绑定，分开的模板必须来自同一核准。每份文件中每条请求只能出现一次，整批同一请求最多填写一份结果。证据无效或重复时整批停止导入。旧的无绑定 `review-1` 文件继续沿用原有检查。

## 4. 本地试用

在检出根目录使用 [WSL 验证脚本](../tools/wsl_trial.py)，需要 Python 3.11+ 和 Git。前两条命令预览并用生成的数据测试检出源码。执行后两条时，先激活[干净的 wheel 环境](implementation/wsl_ZH.md)，选择经授权的副本并在 WSL 主机上运行。预览不会打开证据。无需 Codex、凭据或服务商访问权限。

```bash
python3 -I tools/wsl_trial.py --preview
python3 -I tools/wsl_trial.py
python3 -I tools/wsl_trial.py --installed --require-wsl --index "$SELECTED_COPY" --preview
python3 -I tools/wsl_trial.py --installed --require-wsl --index "$SELECTED_COPY"
```

`--installed` 要求使用隔离启动的虚拟环境解释器，并按本地 wheel 的 `RECORD` 校验已安装的 Python 源码。可编辑安装或已修改的源码将被拒绝。本地记录无法证明包的真实性。`--require-wsl` 在缺少 Microsoft Linux 内核标记时停止运行。仅凭内核标记无法证明历史来源。`mode=selected` 只代表选定了文件，即使选用演示分页也会得到这一模式。

若添加审计，请设置以下本地环境变量。可重复指定 `--index` 和 `--snapshot`。不用的日期选项请整项省略。工具会拒绝空白参数，包括未设置的目标路径。请将来源和结果保存在被审检出之外。

```bash
umask 077
trial=(--installed --require-wsl --index "$SELECTED_COPY" --repo "$TARGET" --input "$REVIEW"
       --since "$FIRST_DATE" --until "$END_DATE" --timezone "$ZONE")
python3 -I tools/wsl_trial.py "${trial[@]}" --preview
```

去掉 `--preview` 即可运行。测量成本时，在开始选择材料前计时。统计有意执行的准备操作，包括重试和更正，核准时停止准备计时。更正耗时包含在准备耗时内。另行统计辅助复核时间，直到完成独立检查并核实建议。若要对照，请安排同案例、同预算、独立且不复用答案的人工审查，纳入未完成案例和正常对照。用独立证据复核两组结果。每组每案例只计一次，将未决案例与有用建议和误报分开。

只有实际取得人工观测时才按以下可选形式填写。各变量均用实测整数，未测的选项请省略。`--operator` 也接受 `agent` 或 `script`。仅在三项时间齐全且完成上述独立对照时使用 `--independent-control`。

```bash
return_dir="$(mktemp -d)"
python3 -I tools/wsl_trial.py "${trial[@]}" --operator human --independent-control \
  --preparation-seconds "$PREP" --manual-steps "$STEPS" --corrections "$EDITS" \
  --correction-seconds "$CORRECTION" --review-seconds "$REVIEW_TIME" \
  --manual-total-seconds "$CONTROL_TIME" --reviewed-actions "$CHECKED" \
  --useful-actions "$USEFUL" --false-alarms "$FALSE" \
  --manual-reviewed-actions "$CONTROL_CHECKED" --manual-useful-actions "$CONTROL_USEFUL" \
  --manual-false-alarms "$CONTROL_FALSE" > "$return_dir/aggregate.json" &&
python3 -I tools/wsl_trial.py --check "$return_dir/aggregate.json"
```

请在本机私下核查实际的 `aggregate.json`，只有明确获准时才回传这份汇总。`--check` 用固定字段清单、类型、计算关系及成对判定的必要约束校验 `stillonpar-field-2` 与旧版 `stillonpar-field-1`，显示 `validation=schema_only`。旧报告缺失的来源信息保留为空。小样本计数也可能暴露个案。所有路径、标识、会话、原始检查结果、快照、令牌和终端日志均留在本地。脚本没有上传功能。

| 字段 | 范围 |
|---|---|
| `turns`、`sessions`、`incomplete_turns`、`history_gaps` | 所选全部历史，包括上下文。条目列表或条目不完整的轮次只计一次。 |
| `deliveries`、`available_actions` | 只计审计窗口，行动数包含未完成案例。仅检查历史时，审计计数为空。 |
| `missing_version_fraction`、`missing_reasons` | 缺少精确版本的 D、N 数除以交付数的两倍。按未映射、明确声明缺失、仅知区间、无法解析统计原因，不复制解释原文。 |
| `missing_observation_fraction` | 缺失、格式错误或无法归属的观察数除以 D、N 中有确切版本的位置数。分母为空时比率留空。另查未确认交付、待核条款、未知和未检查结论。 |
| `processing_ms`、`seconds_saved` | 处理耗时不含样例生成和人工用时。带符号的时间差为人工总时间减去辅助准备和复核时间。 |
| `measurement_basis`、`useful_action_difference` | 填写的测量值均为自报。仅在声明完成独立对照且两组均核查全部可用案例时，显示辅助组与人工组有用案例数之差。两项差值均无法证明普遍收益。 |

一次交付中，若 D 版本缺失而 N 为 `UNCHECKED`，则 D 必为 `UNKNOWN`。若两端版本均缺失，共同条款冲突可使两端都为 `CONFLICT`，但不可能恰好一端未知。汇总多项交付时，缺失的 D 和未检查的 N 可来自不同交付。校验允许不同缺口重叠，只使用对应格式实际具有的计数。`schema_only` 不能验证逐项历史、操作者、平台或耗时的真实性。采信之前请在本地与逐项交付结果对照。

## 5. 兼容性与实测边界

[Codex App Server](https://developers.openai.com/codex/app-server/) 可用 `thread/read` 读取元数据，用 `thread/turns/list` 按游标分页。本地从 `codex-cli 0.172.0-alpha.2` 生成的协议和 [0.180.0 协议](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/app-server-protocol/schema/json/v2/ThreadTurnsListParams.json#L54-L75)均默认降序并仅返回摘要。[0.180.0 服务端](https://github.com/openai/codex/blob/cc8ab2ea5654c15673ca3095fee461c88429a0c3/codex-rs/app-server/src/request_processors/thread_processor.rs#L3626-L3707)区分分页存储和旧版历史。请显式请求 `itemsView: "full"`，逐页跟随 `nextCursor` 至 null。[请求处理代码](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/src/request_processors/thread_processor.rs) 将完整加载描述为过渡兼容路径。[官方协议说明](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/README.md) 详述了条目锚点、可选的毫秒时间戳与延迟返回的输出。在支持的情况下，`thread/items/list` 默认升序，可能还需单独分页。StillOnPar 会标记延迟或不完整记录，不会主动补取、自动发现线程。默认列表可能遗漏归档或 exec 线程，也可能更新索引。旧服务端可能忽略 ID 筛选。只读工作优先采用明确选定的文件。

实验性的 rollout 导入器依据[记录器](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/recorder.rs)、[持久化策略](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/policy.rs)和[类型化条目](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/protocol/src/items.rs)实现。它从 `event_msg` 提取明确的轮次边界、消息、命令完成记录及文件变更，支持 `item_completed`。`response_item` 中重复的模型上下文不可作为用户核准证据。起始记录截断或指向其他线程时，该轮次视为不完整。记录器在写入每行时标记时间。事件缺少明确的完成时间时，导入器会使用所在行的时间戳（若有）。参考版本的记录器精确到毫秒，导入器也会保留所选副本中的微秒。微秒之后仍有非零数字时会标记缺口。延迟写入导致时间与轮次边界矛盾时，也需要复核。

草稿默认采用 `prepare list` 显示的轮次结束时间。请对照实际交付时刻核查。恰好在交付时刻完成的完整条目可用。更晚的条目保留在历史中，不能作为此次交付的依据。只有 `startedAtMs` 或没有时间戳的条目使用列出的轮次结束时间，包括最后一秒内已知的小数部分。缺少或相互矛盾的结束时间无法证明该条目在交付时已可用。精确的轮次开始时间可以排除更早的条目。核准前请检查缺口。

早期导出可能有完整回合，却没有单独的答复时刻。即使审计中不再显示部分后续条目，也要核对原始回合列出的结束时间是否不晚于交付。若核准预览或审计提示条款 `relies on the turn end`，请在核准或据此处理前核对原始会话。此时由操作者选定的交付界定范围，没有独立答复时间能证明先后。时间互相矛盾、导出不完整或明确指定的来源无法解析时，均不能沿用这项约定。

对照答复核查新增要求，对照声明的交付时刻核查撤回。较晚或无法确定先后的新增要求，不能追溯判定本次交付失败。证实早于交付的撤回，即使发生在答复之后，也可以终止条款，但无法据此推断代理看到了什么。证实晚于交付的撤回不影响条款在交付时的效力。撤回与交付同刻时，只有能证实它在同轮已可用答复之前才可采纳，否则待核。不得跨轮借用显示顺序。答复时间冲突时，不能用回合结束证明新增要求在先。若截止时间改变了原核准和依赖观察值的解释，请重新核准并采集。若同一轮内有多条最终答复，优先看完成时间。同刻或时间区间重叠时，轮内按条目顺序判断。如果按这些规则不能确定哪条答复晚于其余所有答复，D 保持未知。可能跨越交付时点的更新不能把早先的答复推迟到新增要求之后。见[两条答复的示例](decisions/0003-cutoff_ZH.md)。内容截断的回复不能证实 D，但可信的回复时间仍限定适用要求。缺少可用的回复时间时，可依据来源轮次最晚可能结束的时刻，排除之后的变更。跨会话的时刻相同或区间重叠不能证明澄清更晚。指定自测若在回复后才完成，将保留并提示，不能用来支撑此前的声明。核准失败时，根据错误信息中从 1 起算的条目、轮次或条款位置检查私有草稿。核查完整用户消息、来源选择、时间和修订。更晚的变更请放在同一任务的另一次交付中处理。解析失败时，结构化审计可在 `supplied` 中保留格式可识别的原分支、修订和来源版本。已解析的修订仍为 null 时，缺口依旧存在。

毫秒时间可单独使用。同时提供秒数时，该秒必须包含对应的时刻。rollout 的载荷省略秒数时，可以使用所在行的时间戳约束轮次。比较事件先后时，将整秒与更精确的起止边界求交。若条目记录了完成时间，其最晚可行时刻也不得晚于交付。例如，回复在 `10.500` 开始，完成时间记作第 `10` 秒，若没有更精确的上界，就不能支持 `10.600` 的交付。精确到 `10.550` 的回合结束时间可以提供这个上界。若答复的完成区间跨越交付时点，D 保持未知，来自其他回合且与答复区间重叠的新要求在 N 也待核。为兼容既有输入，完全没有时间记录的条目仍采用列出的候选结束时间。请对照实际交付核实该候选时间，尤其是发生在同一秒内的事件。若澄清轮次开始前交付轮次已确定结束，即使显式指定该交付来源，也不能把这项澄清列在它之前。

事件缺失、文件不完整、版本不明和不支持的工具都会限制覆盖。导入器不能回放经过压缩、继承或回退的历史，不能补出缺失工具记录，也不能从文件名推断归档状态。遇到这些情况，请提供已还原的分页导出。本地试验中，复制带连续序号的分页 rollout 后，在没有预先生成的历史数据库时，可获取元数据，但轮次和条目均为零。空结果意味着覆盖未知。参见[历史投影实现](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/thread-store/src/local/thread_history_materialization.rs)。

[可选的本地 API 试验](../tools/codex_trial.py)仅用合成的旧格式 rollout。先运行 `python3 -I tools/codex_trial.py` 预览，再加 `--run`，使用临时主目录和最小环境启动可信的 `codex app-server --stdio`。需要 Linux 的 libseccomp.so.2。若无法启用套接字限制，工具会拒绝启动。该限制只适用于本试验，不能证明一般性的进程隔离。

在集成修订 `7abbc3e` 上，以 `python -I -B tools/codex_trial.py --installed --run` 分别搭配本地客户端 `0.172.0-alpha.2` 和 `0.180.0`，使用指定隔离解释器中的 wheel。每个真实服务端均对两轮旧格式合成记录返回两页完整内容。分页缺口为零，直接导入 rollout 有一项覆盖缺口，旧格式 `thread/items/list` 返回 `-32601`。两次均有四个 Git 候选、三条拟议要求和一条撤回，B 与 T 缺失，D 失败、N 通过。其他来源版本会被标记。这些试验均未使用私人历史或在线推理。

在 2026-12-29 UTC 的一次 Linux 试验中，Codex 0.172.0-alpha.2 真实本地服务对两轮虚构内容返回了元数据和两页完整记录。旧格式下的 `thread/items/list` 返回 `-32601`。已保存分页未检测到缺口，直接导入 rollout 则记录了一项工具覆盖缺口。共找到四个 Git 候选和三条拟议要求，其中一条已撤回。D 失败，N 通过。四个版本中按设计缺少两个映射（B 和 T）。样例生成及 API 处理耗时 617 毫秒，八次脚本化 CLI 调用共耗时 704 毫秒。另一次合成试用在八个 D/N 位置中缺少一个版本。以上试验未测量人工成本、实际收益、私人历史覆盖、WSL 环境或在线模型行为。

人工编写的条款也可使用 `json_equals`，须提供显式 `value`。暂定建议也覆盖布尔和空值字面量。见[判据说明](usage_ZH.md)。

所选会话重叠时，轮次起点顺序不能确定命令、编辑或撤回顺序。时间线比较事件时间与不重叠的边界，仅在同一轮中时间无法区分时使用条目位置。编辑标记为空并有顺序缺口表示关系未决。在 `review-1` 中，如果用户消息能证明撤回发生得更晚，来自 `U2` 的条款可以由 `U1` 撤回。指令时间矛盾或重叠时需要复核，不能无声移除条款。手工转录的 `example-1` 文件仍要求撤回指令在所列轮次中排在原条款之后。

如果 `prepare template` 显示零项请求，直接用同一份已批准的文件配合原索引和仓库运行 `stillonpar audit`。可能缺少版本映射，也可能已经收齐全部观察值。导入空模板会报错。若找回缺失证据，请另建草稿并保留原记录。

## 6. 独立首次使用练习

[操作计时](../acceptance/field.json)来自代理在隔离的 Linux 检出 `c1de61b` 上使用已安装的 RC2 wheel、合成输入和 Git 样例。准备从列出记录到确认批准，复核包括生成观察请求、收集数据、导入和检查结果。CLI 时间已包含在前两项中。不含生成样例和安装软件。

| 场景 | CLI 调用 | 准备 / 复核 / CLI（毫秒） | 缺失 D/N | 校正 | 观测 D → N |
|---|---:|---|---|---|---|
| 最初的 RC2 归档操作 | 7 | 7,619 / 314 / 628 | 0/2 | 无 | FAIL → PASS |
| 保留重复 Unicode 标签 | 7 | 5,060 / 328 / 618 | 0/2 | 无 | PASS → PASS |
| 两个会话同时结束 | 9 | 20,992 / 230 / 675 | 1/2 | 重选一次并修改两处草稿 | UNKNOWN → PASS |

三次各需确认一次。受阻样例需把交付来源放到最后，手工转录 `ready=true`，将暂定提交更正为 D 未知。选择被拒到重试约 6.03 秒，预览被拒到提交更正预览约 9.78 秒，均包含协调耗时。23 次调用中含两次预期报错。另测无映射时缺失 2/2。练习发现零请求提示误导，以及 `withdraw lines-extra` 的前缀误匹配。按旧建议批准会在观察值为 2 时错误撤销 `lines=3`。修复后保留该条件并要求复核。本次练习无法估计实际节省、人工分钟数或 WSL 结果。

## 7. 同材料脚本演练

先用 `python -I tools/prepare_trial.py` 预览，再在干净的 wheel 环境中执行 `python -I tools/prepare_trial.py --run`。[脚本](../tools/prepare_trial.py)只接受自身生成的数据。它把演示拆为两个合成会话，交替安排两种流程的顺序，并核对生成的核准记录和审计报告完全一致。模板流程转录条款文件、必要时修改草稿，并填写观察模板。直接流程用命令行选项提供同样的事实。脚本先核对预期范围，再确认虚构的交付。

2026-12-31 在 Linux 上复跑时使用 Python 3.12.14、中间源码树 `c17b7bd` 和脚本文件对象 `b4b065d`。该开发 wheel 的版本仍为 `0.1.0rc2`。下表按毫秒列出脚本从列出记录到核准、从生成模板到完成审计的用时。不含样例准备和安装时间。两份记录的对照在计时结束后进行。

| D → N | 模板准备 / 复核 | 直接准备 / 复核 | 模板 / 直接 CLI 调用 | 模板 / 直接编写或修改的 JSON 文档 |
|---|---:|---:|---:|---:|
| FAIL → PASS | 653 / 572 | 679 / 405 | 7 / 8 | 3 / 0 |
| PASS → PASS | 637 / 446 | 450 / 310 | 7 / 7 | 2 / 0 |
| UNKNOWN → PASS | 396 / 382 | 513 / 488 | 7 / 7 | 3 / 0 |

两种流程各需三次确认，六个 D、N 位置中均缺一个版本。一次 D 更正在脚本直接修改文件时耗时 1 毫秒，另调一次 CLI 时耗时 139 毫秒，均计入准备时间。文档数不含工具自动生成的输出和原始检查器文件。操作员仍要选择轮次、提供标识、核对条款并取得独立结果。缺失案例中直接流程更慢。这些是重复的合成对照，没有人工对照组。由此无法估算实际人工步骤数、节省时间、实际收益、私人历史覆盖情况或原生 WSL 结果。
