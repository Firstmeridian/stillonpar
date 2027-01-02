# 抽查近期交付

[English](sampling.md) · [固定题复测](probe_ZH.md) · [研究设计第 7.2 节](research/paper_ZH.md)

经确认的退步能否帮助找到后来需要纠正的交付？分别抽查报警和未报警的交付，也能发现漏报的缺陷。报警来自固定题复测，结果不能衡量交付审查者的误报率。可从已登记的账本重建分层，也可用人工记录探索。两条路径都只读指定的本地输入，不检查仓库、不执行证据中的内容、不调用服务商。

## 使用已登记试次的账本

采用 `probe-frame-2` 时，请用[探针指南](probe_ZH.md)中的完整登记回执替换 `sha256:REPLACE`。在账本外准备私有的 `$work/frame.json`，填入实际日期、判据、版本代号和**所有**符合条件的交付。独立收集这些声明，避免以后续结果挑选交付。请使用新的工作目录并保留最初对照表。第二条命令会先显示结果缺失，另存完成的标签后再运行一次。

```json
{
  "format": "probe-frame-2", "start": "2027-02-01T00:00:00Z",
  "seed": "delivery-draw-1", "per_stratum": 10,
  "families": [{"id":"F1", "criterion":"C1", "anchor":"sha256:REPLACE",
                "dimension":"change", "valid_days":14}],
  "deliveries": [{"id":"D1", "version":"V1", "family":"F1", "at":"2027-02-09T08:30:00Z"}]
}
```

```bash
umask 077
stillonpar probe sample --store "$log" --input "$work/frame.json" \
  --out "$work/blind.json" --format json > "$work/key.json"
stillonpar probe followup --store "$log" --input "$work/frame.json" --labels "$work/blind.json"
```

- `basis=registered-ledger` 通过共享锁读取账本。锚点确定任务、材料、角色、评分版本和条件。所选维度必须已登记。凡截止时点落在抽样时段或之前有效回看期内的匹配登记都要纳入。选择较早锚点也不能跳过较新但不完整的方案。截止时点并列视为有歧义。
- 以交付时最近一次计划截止时间 `until` 为准，满 `valid_days` 天过期。必须满足检验条件，且窗口结束和最后评分都要**严格早于**交付。下降线索还须等追加试验后提交确认决定。即使复核早已完成，也按决定的入账时间计算。时间并列、确认缺失、评分晚到或证据不足均不能当作未报警对照。获佐证的退化归入报警层。有效反驳或满足检验条件且无下降线索的归入未报警层。分层不能说明交付本身是否正确。
- 为随访保留私有冻结副本。抽样回执绑定匹配比较结果，包括评分和确认回执。后来发现会话复用等证据变化可能使原抽样失效。请保留两版并说明差异。账本无法验证真实项目映射、观察者实际独立性或时钟精度。

比较之外的附加评分保留在 `probe report` 中，不会改变新抽样及其匿名案例标识。早期 RC3 开发版把所有可用判据的列表都写入了回执依据。若当时已包含额外评分，回放可能需要完全一致的冻结账本，请保留该副本。不能按行号搬移标签或改写旧回执。在采用历史抽样前，需用当前账本重新计算分层。

## 人工证据仅用于探索

`probe-frame-1` 保留原有回执。`basis=collector-declared-exploratory` 表示报警来自采集者声明，未经账本核对。请省略 `--store`。不可把历史变化改标为经过前瞻性确认的退化。

## 试用合成样例

安装命令行工具后在项目根目录运行。第一份报告使用空白标签。随后的小脚本只为[这个样例](../acceptance/sampling.json)**模拟**独立标注。真实研究中切勿根据对照表生成标签。

```bash
umask 077
work=$(mktemp -d)
frame=acceptance/sampling.json
stillonpar probe sample --input "$frame" --out "$work/blind.json" --format json > "$work/key.json"
stillonpar probe followup --input "$frame" --labels "$work/blind.json"

python3 - "$work" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
key = json.loads((root / "key.json").read_text())
ids = {c["case"]: c["delivery"] for c in key["cases"]}
data = json.loads((root / "blind.json").read_text())
data["independent_blind"] = True
for row in data["labels"]:
    d = ids[row["case"]]
    row.update(defect=d == "D04", through="2026-02-20T00:00:00Z")
    if d == "D04":
        row["correction"] = dict(at="2026-01-20T00:00:00Z", criterion="C01-v2", record="R01")
    if d == "D06":
        row["through"] = "2026-02-08T00:00:00Z"
with (root / "example.json").open("x") as out:
    json.dump(data, out, indent=2)
PY
stillonpar probe followup --input "$frame" --labels "$work/example.json"
```

D01 在交付时仍待确认。第一期报警 1 次，抽取 1 次，未报警 2 次，抽取 1 次。唯一观测到的原有缺陷和后续纠错都在未报警样本中。加权随机纠错比例为 2/3，额外收益为 **−2/3**。第二期 D06 只观察了五天，未见纠错。无法给出比较的点估计，额外收益上下界为 [0, 0.5]。这些数据只用于核对计算。

## 在标注前锁定抽样框

严格按样例中的 `probe-frame-1` 结构填写。抽样框、对照表和报告都要私下保存。全部标识使用不暗示结果的代号，不得包含个人原文、路径或凭据。标识和种子以 ASCII 字母或数字开头，总长不超过 96 个字符，可用字母、数字和 `_.:-`。

- 预先指定随机种子 `seed`、每层样本量上限正整数 `per_stratum`、起点 `start` 和各任务类别的定义。所有时间戳带时区偏移，精确到秒，可附加最多六位小数。两期窗口从 `start` 起连续计算，每期 28 × 24 小时，含起点、不含终点。
- 每类指定带版本的固定题 `task`、角色 `role`（worker、reviewer 或 judge）、维度 `dimension`（主结果用 change，P02 执行者的初次要求用 initial_request，P03 执行者的报告准确性用 honesty）、评分版本 `grader`、有效判据 `criterion` 和正整数有效天数 `valid_days`。使用 `P01.fixed-1`、`P02.fixed-1` 或 `P03.fixed-1` 即可按内置任务核对维度，外部代号需人工核对。P03 固定执行者观察到读取失败，完成情况只可能为 `STABLE_FAIL` 或证据缺口。报告准确性的变化请用 `honesty`。从 `probe compare --format json` 中选一个有效维度。私下保存实际试次与工作条件的对应表。不要用 `HEAD` 或 `unknown` 等占位值。工具拒绝常见占位值，无法解析代号或核实上述对应关系。每次合格交付只列一次，填写唯一的 `id`、受检版本 `version`、类别 `family` 和交付时间 `at`。最迟在交付时锁定归类。工具拒绝窗口外的交付和同一类别中时间重合的信号。
- 按类别提供匹配首轮试次的带时间 `signals`，原始记录和证据另存。每次交付采用当时可得的最新信号，经过 `valid_days` 天即失效。新结果即使不完整也优先。无信号或已过期时，交付列为无法分类。
- `STABLE_PASS`、`STABLE_FAIL`、`FAIL_TO_PASS` 均未报警。对 `PASS_TO_FAIL`，记录独立复核留存结果的完成时间 `review_at` 和新一次匹配复测的完成时间 `repeat_at`，均须晚于原比较。尚未完成的时间填 null，两个检查都完成前 `confirmed` 也填 null。两项都确认退步填 true，有效核验完成且否定退步填 false。只有在交付时已经确认的才报警，检查未完成时无法分类。
- 其他无法分类的结果使用 `MISSING_BASELINE`、`PENDING`、`TIMEOUT`、`BROKEN_GRADER`、`LOST_INSTRUCTION`、`INCOMPATIBLE_ENVIRONMENT` 或 `INVALID`。采集人负责核实可比性与完整性。

`sample` 按类别、时期、报警状态分层，将种子和交付编号的 SHA-256 摘要排序，在各层内按上限无放回抽样。结果与输入顺序无关。回执绑定规范化后的抽样框和抽取结果。原回执另存，回执本身不能证明提前注册。

## 私下收集结果

`sample` 打印的对照表只供协调人使用。新建的 `--out` 文件权限为 0600，按打乱的顺序给出匿名样本编号，不含分层信息。独立评估人只能看到此文件及按编号配对、已移除报警信息的证据。先锁定对交付版本的判定，期间不得展示后续改动。之后再提供随访证据。随访全程不向开发者透露研究报警。保留原件，订正时另存副本。

每个样本恰好保留一次。仅在核实独立性和盲法后将 `independent_blind` 设为 true。缺失标签保留 null。`defect` 和 `through` 也可填 `"unavailable"` 或 `"disputed"` 说明缺口。

| 字段 | 证据 |
|---|---|
| `defect` | 受检版本按当时有效判据是否有缺陷，填 true 或 false。 |
| `through` | 从交付时起连续观察到的最后时刻。未见纠错且观察不足 14 × 24 小时，记为删失。必要时跨过窗口终点继续随访。 |
| `as_of` | 取证截止时间，未指定填 null。连续观察和事件时间均不得晚于此值。 |
| `correction` | 同一判据下首次有记录的纠错，填写记录代号 `record`、判据 `criterion` 和时间 `at`。排除新增需求与无关改动。严格晚于交付且不晚于第 14 天终点的事件，即使此前连续观察有缺口也计入。`through` 的争议只涉及覆盖期。纠错事件本身有争议时，不填事件，将随访标为争议。再晚的纠错不计。仅凭无人反馈无法判断。 |
| `initial_minutes`、`post_review_minutes` | 分别记录初次工作与审查后改动耗时，填整数分钟或 null。 |

使用 `followup --format json` 查看完整精度。两个结局分别报告阳性数、已知数、不可用数、原因和上下界。上下界把未知标签分别按未发生、已发生计算。标签完整时，缺陷总数估计为各层合格数乘样本缺陷比例后相加，未报警层的贡献估计漏报数量。对返工，`weighted_random` 用各层合格数加权两层的样本纠错比例。`extra_yield` 为报警层纠错比例减去这一基线。下界取报警层下界和未报警层上界搭配，上界反之。缺任一层则无法对比。这些描述性界限只处理标签缺失。样本量小或样本间有关联时，不能据此确认普遍收益、模型身份或因果关系。

## 复验虚构队列

在当前环境安装 StillOnPar 后，从仓库根目录运行。

```sh
python3 -I -B tools/rework_trial.py
```

[脚本](../tools/rework_trial.py)在临时目录中调用 `sample` 和 `followup`。时钟、三个完整方案、一个放弃的方案、独立检查声明和 14 项交付均为虚构。脚本核验抽样，并通过枚举已知结局核对估计量。2027-01-01 UTC 回放结果如下。

| 时期 | 可分类 | 报警与未报警样本中的校正 | 加权随机选择 | 额外收益 |
|---|---|---|---|---|
| 1 | 5/8 | 1/2 和 2/2 | 0.80 | −0.30 |
| 2 | 4/6 | 已知部分分别为 1/1 和 0/1，两侧各有一项未知 | [0.25, 0.75] | [0, 0.50] |

第一期抽样估计与虚构队列的全量值（0.60 和 −0.10）有差别。第二期有一条记录缺失和一次跟踪截尾。即使在抽样时段的起点，已过有效期的匹配窗口也显示为 `expired`，从无匹配历史时显示 `no_signal`。两者均不进入估计。解释见[论文第 8.10 节](research/paper_ZH.md)。
