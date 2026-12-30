# 为历史交付准备证据

[English](prepare.md) · [审计约定](usage_ZH.md) · [证据规则](evidence_ZH.md) · [安装](../README_ZH.md)

在本仓库根目录执行 `python3 -I tools/wsl_trial.py`，即可用合成样例离线验证。准备实际审计时，使用已安装的 `stillonpar prepare`，明确选择本地文件。无需账号或预先安装记录器。工具不会请求服务商、沿会话正文中的路径查找文件或运行被审项目的程序。已保存的分页索引可引用同一目录下的分页文件。

## 1. 选择材料

在被审仓库外使用私有 Linux 目录。草稿、输出和原始材料均留在本地。尽可能使用脱敏副本。只提供获准文件，切勿传入会话目录。每个 `--index` 接受以下一种输入。

* 带 `session_meta` 文件头、以 `.jsonl` 结尾且未压缩的 Codex rollout。仅有输入历史的文件（如 `history.jsonl`）不足以审计交付。
* StillOnPar 索引与已保存的 `thread/turns/list` 结果体。参照[索引样例](../acceptance/synthetic/codex/index.json)，把 `fixture` 替换为 `"format":"stillonpar-codex-pages-1"`。将 `source` 设为实际 CLI 版本，保留原始线程 ID、排序方向、请求的 `itemsView`、游标和响应的 `nextCursor`。不同线程或分支分别建索引。仍支持原有的合成样例格式。

```bash
stillonpar prepare list --index selected.jsonl --index other/index.json --repo repo
stillonpar prepare list --index selected.jsonl --since 2026-12-29 --until 2026-12-30 \
  --timezone Asia/Taipei --contains export --format json
```

结果列出会话和轮次标识、计数、命令位置和候选结束时间。仅在材料已脱敏时使用 `--include-text` 预览正文。文本筛选在本地执行，对可显示消息进行不区分大小写的匹配。候选日期按轮次结束时间的记录精度筛选，最高精确到微秒。审计窗口只依据已声明的交付时间。标识绑定线程、分支、来源版本和轮次修订。完整分页必须来自绑定的版本，不能用其他版本的完整副本补齐当前版本的部分记录。材料变化后请重新列出。

选择范围时请纳入较早的指令。按开始时间顺序重复使用 `--turn TOKEN` 选择提供佐证的轮次，最后指定交付来源。如果会话 A 的轮次进行期间，会话 B 补充了说明，最终由 A 交付，请用对应的轮次标识按 `--turn "$B" --turn "$A"` 排列。别名按选择顺序分配，因此 B 为 `U1`，A 为 `U2`。只有在所有输入轮次均属于同一范围时，才使用 `--all-turns`。如果其他会话可能与候选交付来源同时或更晚结束，包括结束时间缺失的情况，请显式选择各轮次。仅设置 `--at` 无法确定交付来源。

合并同一会话中有重叠的导出时，时间边界相同的共同轮次连接两段游标顺序。重复副本各自保留位置，内容不同的修订分别保留。分页或时间矛盾时记录顺序缺口。批量选取多轮时，需要有无冲突的游标链通向来源轮次，链外轮次的结束时间必须严格更早。发生冲突时请核查选中的导出并重复使用 `--turn` 显式指定。仅凭展示顺序无法确定哪条指令更晚。

提供 `--repo` 时，按提交时间与最新列出的结束时间或拟议交付时间之间的绝对距离排序，最多列出五条候选。搜索范围为从所选仓库 HEAD 可达的最多 5,000 个提交。时间差为负表示较早。其他分支、时钟偏差和未提交修改都可能使这一方法失效。候选不会自动绑定版本或证明作者身份。用 `--map B=...`、`--map T=...`、`--map D=...` 和 `--map N=...` 提供已核实的完整 ID。缺少证据的阶段请省略。`START..END` 区间仍属不确定。选择快照时，使用其 `sha256:...` 标识，并在每个需要解析版本的阶段重复提供 `--snapshot FILE`。

## 2. 起草、检查和核准

以下练习仅使用仓库生成的示例。先在仓库根目录执行。请在支持硬链接和私有权限的文件系统上使用新目录。示例脚本只运行自身固定的合成程序，并提供独立采集的输出，其中 D 的映射有一条已知更正。

```bash
work="$(mktemp -d)"
python3 acceptance/demo.py "$work/demo"
cd "$work"
repo=demo/repo
index=demo/codex/index.json
stillonpar prepare list --index "$index" --repo "$repo" --include-text
python3 - <<'PY'
import json
from pathlib import Path
data = json.loads(Path("demo/review.json").read_text())
entry = next(e for e in data["entries"] if e["id"] == "archive")
Path("clauses.json").write_text(json.dumps(entry["requirements"]))
obs = entry["observations"]
Path("versions.txt").write_text(obs["D"]["version"] + " " + obs["N"]["version"] + "\n")
PY
read -r d n <versions.txt
stillonpar prepare draft --index "$index" --repo "$repo" --all-turns --id handoff \
  --rules clauses.json --map "D=$d" --map "N=$n" --test U2:2 \
  --assertion version_equals_1 --out draft.json
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json --include-text
```

审计自己的项目时，用选定证据替换生成的数据。草稿只代表候选。请将其中的 `at` 与实际交接时间核对，或用 `--at` 给出带时区偏移的时间。返工沿用同一 `--task`，每次交付使用不同的 `--id`。命令位置在每个已选轮次中从 1 开始。可用 `--test U2:2` 和 `--assertion` 标注自测。该记录与 T 的版本及独立验收观察值分开。

* 未使用 `--rules` 或 `--suggest` 时，手工补齐占位条款。使用 `--suggest` 后，私有草稿可包含暂定的整数相等和有序 JSON 数组相等要求，例如 `size=1` 或 `tags=["a","a"]`。自动生成的建议会保留数组值中的 Unicode 字符。带连字符的字段名请手工转录。以完整语句 `withdraw size` 或 `撤回 size` 开头，可建议结束一条较早的要求。语句在消息末尾结束，或用句号分隔。带后缀、疑问、条件和否定的表达须手工判定。例如，`withdraw size-extra` 会让 `size` 继续生效。含义不清、否定句、遮蔽文本或一句多项要求均需人工复核。即便多条建议看似正确也要检查遗漏。过滤不能保证移除所有敏感值。
* 同一次交付的转录条款可在起草时用 `--rules original.json --rules changes.json` 合并。每个文件包含一个 JSON 数组。草稿按文件顺序保留所有条款，条款 ID 在全部文件中必须唯一。
* 每条要求包含 `id`、来源别名 `from`、按字面取值的字段名、检查方法和适用的期望值。可选的 `until` 必须指向更晚的指令。请添加遗漏要求并移除空占位条款。没有自动判据时，可用字段名和 `manual` 保留该要求，结论维持未知。已撤回的条件无需可执行的检查器。请独立检查原文和撤回指令。
* 按[使用说明](usage_ZH.md)向草稿追加版本映射更正，保留此前的文件和报告。核准时可重复使用 `--input` 合并多份候选草稿。任何修改后都应重新预览。确认前请对照私有文件检查具体值。预览摘要绑定拟议交付、条款、轮次修订、版本引用和已计算的检查结果。核准同时声明交付并确认全部转录条款。

在本合成练习中，核对预览后再输入显示的确认标识。

```bash
read -r -p "Confirmation ID: " confirmation
stillonpar prepare approve --index "$index" --repo "$repo" --input draft.json \
  --confirm "$confirmation" --out approved.json
stillonpar prepare template --input approved.json --repo "$repo" --out checks.json
```

## 3. 导入独立观察值

模板为每个尚未检查且可精确定位的 D 和 N 各生成一条请求。请保留其交付条目、阶段、版本和绑定标识。填写带版本的 `checker`、`environment` 和原始 JSON 字符串 `output_json`。也可将 `output_json` 换成结构化的 `output` 对象，工具会记录该值经过重新编码。未做检查时保留三个空值。请独立采集结果。即便两次交付使用同一个提交，也不得直接照搬通过结果。

如果分别检查了 D 和 N，可在 `prepare observe` 中使用 `--observations delivery.json --observations current.json`。请使用同一份已核准评审生成的模板。可以将记录分到不同文件，也可以在各份副本中将未填写的行留空。每个请求在每个文件中只能出现一次，所有文件合计只能为该请求填写一份结果。结果重复、模板无效或绑定过期时，整批导入都会停止，不会写入输出文件。

以下转录仅适用于该合成示例。复制两条匹配的观察值后检查结论。

```bash
python3 - <<'PY'
import json
from pathlib import Path
demo = json.loads(Path("demo/review.json").read_text())
obs = next(e for e in demo["entries"] if e["id"] == "archive")["observations"]
path = Path("checks.json")
data = json.loads(path.read_text())
for request in data["records"]:
    evidence = obs[request["stage"]]
    if request["version"] != evidence["version"]:
        raise ValueError("wrong version")
    request.update(evidence)
path.write_text(json.dumps(data))
PY
stillonpar prepare observe --input approved.json --repo "$repo" \
  --observations checks.json --out ready.json
stillonpar audit --input ready.json --repo "$repo" --index "$index"
```

应看到 `NOT_REPRODUCED`，即 D 失败、N 通过。B 和 T 仍未映射。缺少精确版本时返回 `UNKNOWN`，版本已知但未检查时可返回 `UNCHECKED`。请检查证据缺口。可从部分导入的文件重新生成模板以补充剩余检查。需要更正时，保留旧文件，修改原草稿，重新核准并为新绑定采集结果。观察值和核准摘要可识别常见的编辑错误、过期模板和放错位置的记录，无法认证个人身份或证明检查确实发生。已有的无绑定 `review-1` 文件仍沿用原有检查。

如需独立审查 archive 导出程序，保留此终端并[生成关联的私有评审草稿](panel_ZH.md)。草稿会重新核对 D 和有效条款，默认关闭所有共享。

## 4. 本地试用

在 StillOnPar 仓库根目录使用 [WSL 验证脚本](../tools/wsl_trial.py)，需要 Python 3.11+ 和 Git。以下命令可任选。

```bash
python3 -I tools/wsl_trial.py
python3 -I tools/wsl_trial.py --index "$SELECTED_COPY"
python3 -I tools/wsl_trial.py --index "$SELECTED_COPY" --repo "$TARGET" --input "$REVIEW"
```

第一条仅运行生成的样例。第二条测量来源覆盖情况。第三条增加审计计数。可按需重复 `--index` 和 `--snapshot`。无需 Codex 进程、凭据或模型调用。这些检查使用当前检出的代码。验证已安装的 wheel 时请另行运行 `python3 tools/verify.py`。

请在选择证据前开始计时，统计人工准备步骤和修改次数，在输入核准后停止。再计量辅助复核时间，含独立验证。以同样预算和范围安排一次独立人工审查，避免复用答案。用整数填写 `--preparation-seconds`、`--manual-steps`、`--corrections`、`--correction-seconds`（已包含在准备时间中）、`--review-seconds` 和 `--manual-total-seconds`。只有在核查报告中的建议后，才填写 `--reviewed-actions`、`--useful-actions` 和 `--false-alarms`。每个案例只计一次，包括未完成的工作。`available_actions` 表示可核查的建议总数。仅检查历史时没有报告，该值为 null。

只有获准分享时，才回传人工检查过的 `stillonpar-field-1` JSON。原始文件、路径、命令输出与终端日志均留在本地。脚本没有上传功能，只输出计数、用时和 WSL 检测标记。小样本汇总也可能暴露个案。`selected` 模式不能证明输入来自真实历史。未知值保留为 null。`incomplete_turns` 统计条目列表不完整或至少有一个条目不完整的轮次，每轮只计一次。`missing_version_fraction` 是 D、N 缺失映射数之和除以交付数的两倍。`processing_ms` 不含样例生成和人工时间。`seconds_saved` 为人工总时间减去辅助准备和复核时间，保留负数。

## 5. 兼容性与实测边界

[Codex App Server](https://developers.openai.com/codex/app-server/) 可用 `thread/read` 读取元数据，用 `thread/turns/list` 按游标分页。本地从 `codex-cli 0.172.0-alpha.2` 生成的协议默认降序并仅返回摘要。请显式请求 `itemsView: "full"`，逐页跟随 `nextCursor` 至 null。[请求处理代码](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/src/request_processors/thread_processor.rs) 将完整加载描述为过渡兼容路径。[官方协议说明](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/app-server/README.md) 详述了条目锚点、可选的毫秒时间戳与延迟返回的输出。在支持的情况下，`thread/items/list` 默认升序，可能还需单独分页。StillOnPar 会标记延迟或不完整记录，不会主动补取、自动发现线程。默认列表可能遗漏归档或 exec 线程，也可能更新索引。旧服务端可能忽略 ID 筛选。只读工作优先采用明确选定的文件。

实验性的 rollout 导入器依据[记录器](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/recorder.rs)、[持久化策略](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/rollout/src/policy.rs)和[类型化条目](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/protocol/src/items.rs)实现。它从 `event_msg` 提取明确的轮次边界、消息、命令完成记录及文件变更，支持 `item_completed`。`response_item` 中重复的模型上下文不可作为用户核准证据。起始记录截断或指向其他线程时，该轮次视为不完整。记录器在写入每行时标记时间。事件缺少明确的完成时间时，导入器会使用所在行的时间戳（若有）。参考版本的记录器精确到毫秒，导入器也会保留所选副本中的微秒。微秒之后仍有非零数字时会标记缺口。延迟写入导致时间与轮次边界矛盾时，也需要复核。

草稿默认采用 `prepare list` 显示的轮次结束时间。请对照实际交付时刻核查。恰好在交付时刻完成的完整条目可用。更晚的条目保留在历史中，不能作为此次交付的依据。只有 `startedAtMs` 或没有时间戳的条目使用列出的轮次结束时间，包括最后一秒内已知的小数部分。缺少或相互矛盾的结束时间无法证明该条目在交付时已可用。精确的轮次开始时间可以排除更早的条目。核准前请检查缺口。

有效要求和撤回都必须适用于本次交付。即使 `--at` 更晚，有证据表明发生在交付来源最终答复之后的澄清，也会保留为待核。若同一轮内有多条最终答复，优先看完成时间。同刻或时间区间重叠时，轮内按条目顺序判断。如果按这些规则不能确定哪条答复晚于其余所有答复，D 保持未知。内容截断的回复不能证实 D，但可信的回复时间仍限定适用要求。缺少可用的回复时间时，可依据来源轮次最晚可能结束的时刻，排除之后的变更。跨会话的时刻相同或区间重叠不能证明澄清更晚。指定自测若在回复后才完成，将保留并提示，不能用来支撑此前的声明。核准失败时，根据错误信息中从 1 起算的条目、轮次或条款位置检查私有草稿。核查完整用户消息、来源选择、时间和修订。更晚的变更请放在同一任务的另一次交付中处理。解析失败时，结构化审计可在 `supplied` 中保留格式可识别的原分支、修订和来源版本。已解析的修订仍为 null 时，缺口依旧存在。

毫秒时间可单独使用。同时提供秒数时，该秒必须包含对应的时刻。rollout 的载荷省略秒数时，可以使用所在行的时间戳约束轮次。比较事件先后时，将整秒与更精确的起止边界求交。核查交付截止时间时，对记录到的完成时间取最早可行时刻，包含截止时刻本身，只有整秒的轮次结束时间也采用此规则。例如，回复在 `10.500` 开始，完成时间记作第 `10` 秒，就不能支持 `10.499` 的交付。同一秒内的实际结束时刻仍然未知。判断依赖毫秒或微秒的情形时，请核实更精确的证据。若澄清轮次开始前交付轮次已确定结束，即使显式指定该交付来源，也不能把这项澄清列在它之前。

事件缺失、文件不完整、版本不明和不支持的工具都会限制覆盖。导入器不能回放经过压缩、继承或回退的历史，不能补出缺失工具记录，也不能从文件名推断归档状态。遇到这些情况，请提供已还原的分页导出。本地试验中，复制带连续序号的分页 rollout 后，在没有预先生成的历史数据库时，可获取元数据，但轮次和条目均为零。空结果意味着覆盖未知。参见[历史投影实现](https://github.com/openai/codex/blob/3abf31016e5dce07567454292571151829135df0/codex-rs/thread-store/src/local/thread_history_materialization.rs)。

[可选的本地 API 试验](../tools/codex_trial.py)仅用合成的旧格式 rollout。先运行 `python3 -I tools/codex_trial.py` 预览，再加 `--run`，使用临时主目录和最小环境启动可信的 `codex app-server --stdio`。需要 Linux 的 libseccomp.so.2。若无法启用套接字限制，工具会拒绝启动。该限制只适用于本试验，不能证明一般性的进程隔离。

在 2026-12-29 UTC 的一次 Linux 试验中，Codex 0.172.0-alpha.2 真实本地服务对两轮虚构内容返回了元数据和两页完整记录。旧格式下的 `thread/items/list` 返回 `-32601`。已保存分页未检测到缺口，直接导入 rollout 则记录了一项工具覆盖缺口。共找到四个 Git 候选和三条拟议要求，其中一条已撤回。D 失败，N 通过。四个版本中按设计缺少两个映射（B 和 T）。样例生成及 API 处理耗时 617 毫秒，八次脚本化 CLI 调用共耗时 704 毫秒。另一次合成试用在八个 D/N 位置中缺少一个版本。以上试验未测量人工成本、实际收益、私人历史覆盖、WSL 环境或在线模型行为。

人工编写的条款也可使用 `json_equals`，须提供显式 `value`。自动建议只覆盖整数和数组。见[判据说明](usage_ZH.md)。

所选会话重叠时，轮次起点顺序不能确定命令、编辑或撤回顺序。时间线比较事件时间与不重叠的边界，仅在同一轮中时间无法区分时使用条目位置。编辑标记为空并有顺序缺口表示关系未决。在 `review-1` 中，如果用户消息能证明撤回发生得更晚，来自 `U2` 的条款可以由 `U1` 撤回。指令时间矛盾或重叠时需要复核，不能无声移除条款。手工转录的 `example-1` 文件仍要求撤回指令在所列轮次中排在原条款之后。

如果 `prepare template` 显示零项请求，直接用同一份已批准的文件配合原索引和仓库运行 `stillonpar audit`。可能缺少版本映射，也可能已经收齐全部观察值。导入空模板会报错。若找回缺失证据，请另建草稿并保留原记录。

## 6. 独立首次使用练习

[操作计时](../acceptance/field.json)来自代理在隔离的 Linux 检出 `c1de61b` 上使用已安装的 RC2 wheel、合成输入和 Git 样例。准备从列出记录到确认批准，复核包括生成观察请求、收集数据、导入和检查结果。CLI 时间已包含在前两项中。不含生成样例和安装软件。

| 场景 | CLI 调用 | 准备 / 复核 / CLI（毫秒） | 缺失 D/N | 校正 | 观测 D → N |
|---|---:|---|---|---|---|
| 本文第 2 至 3 节 | 7 | 7,619 / 314 / 628 | 0/2 | 无 | FAIL → PASS |
| 保留重复 Unicode 标签 | 7 | 5,060 / 328 / 618 | 0/2 | 无 | PASS → PASS |
| 两个会话同时结束 | 9 | 20,992 / 230 / 675 | 1/2 | 重选一次并修改两处草稿 | UNKNOWN → PASS |

三次各需确认一次。受阻样例需把交付来源放到最后，手工转录 `ready=true`，将暂定提交更正为 D 未知。选择被拒到重试约 6.03 秒，预览被拒到提交更正预览约 9.78 秒，均包含协调耗时。23 次调用中含两次预期报错。另测无映射时缺失 2/2。练习发现零请求提示误导，以及 `withdraw lines-extra` 的前缀误匹配。按旧建议批准会在观察值为 2 时错误撤销 `lines=3`。修复后保留该条件并要求复核。本次练习无法估计实际节省、人工分钟数或 WSL 结果。
