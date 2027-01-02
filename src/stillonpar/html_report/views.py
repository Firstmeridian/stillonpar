"""Reduce core results to display facts. Never embed the input, JSON or free-form notes."""
from collections import Counter
from dataclasses import dataclass, field


Text = str | int | tuple[str, str]
Fact = tuple[Text, Text]


@dataclass
class Row:
    title: Text
    result: str
    reason: Text
    facts: list[Fact]
    stages: dict[str, str] = field(default_factory=dict)
    attempt: int | None = None
    extra_filters: tuple[str, ...] = ()

    @property
    def filters(self):
        return (self.result, *self.extra_filters)


@dataclass
class View:
    title: Text
    subtitle: Text
    unit: Text
    stats: list[Fact]
    facts: list[Fact]
    rows: list[Row]
    gaps: int
    sections: list[tuple[Text, list[Fact]]] = field(default_factory=list)


def _yn(value):
    return ("Yes", "是") if value else ("No", "否")


def _number(value):
    if value is None:
        return ("Unknown", "未知")
    return str(value)


def _counts(row, labels):
    return [(label, row[key]) for key, label in labels.items() if key in row]


_ACTIONS = {
    "FIX": ("Fix the current counterexample", "修复当前仍可复现的问题"),
    "RECOVER": ("Recover evidence or confirm the mapping", "补充证据或确认映射"),
    "CONFLICT": ("Resolve conflicting requirements", "解决条款冲突"),
    "NOT_DELIVERED": ("Check the unfinished task separately", "另行复核未交付任务"),
    "NOT_REPRODUCED": ("Keep the historical failure and add a regression check", "保留历史失败，补充回归检查"),
    "PASS": ("No failure within the checked scope", "核验范围内未发现失败"),
}

# Only known diagnostic codes may cross the projection boundary. Some other
# diagnostics contain paths, aliases, raw observations or operator-provided text.
_CHECK_REASONS = {
    "missing snapshot": "缺快照", "missing version reference": "缺版本",
    "missing observation": "缺观察值", "malformed JSON observation": "观察值格式错误",
    "invalid field or check": "字段或检查无效", "unsupported check": "不支持的检查",
    "invalid expected value": "预期值无效", "active requirements conflict on this field": "条款冲突",
    "required field missing": "缺少必填字段", "wrong value type": "类型错误",
    "value differs": "值不匹配", "value matches": "值匹配",
}
_STAGES = {"B": ("B · Before", "B · 起点"), "T": ("T · Self-test", "T · 自测"),
           "D": ("D · Delivery", "D · 交付"), "N": ("N · Reviewed", "N · 复核")}
_COMMAND_STATUS = {
    "completed": "已完成", "failed": "失败", "interrupted": "已中断",
    "cancelled": "已取消", "canceled": "已取消", "inProgress": "进行中",
}
_SELF_TEST_GAPS = {
    "test command missing or ambiguous": "自测命令缺失或无法唯一确定",
    "test event incomplete": "自测事件不完整",
    "test and edit order uncertain across overlapping turns": "轮次重叠，无法确定自测与修改的先后",
    "self-check after the delivery response, cannot support the earlier claim":
        "自测发生在交付答复之后，无法佐证先前的声明",
    "self-check after the delivery source ended, cannot support the earlier claim":
        "自测发生在交付轮次结束之后，无法佐证先前的声明",
}


def _audit(data, labels):
    counts = data["counts"]
    cases = data["cases"]
    rows = []
    aliases = {}
    gaps = len(data.get("gaps", []))
    for i, case in enumerate(cases, 1):
        action = case["action"]
        title = case["id"] if labels else (f"Case {i:02}", f"案例 {i:02}")
        facts = []
        for stage, label in _STAGES.items():
            ref = case.get("versions", {}).get(stage)
            if ref:
                alias = aliases.setdefault(ref, f"V{len(aliases) + 1}")
                value = ref if labels else alias
            else:
                value = ("Unknown", "未知")
            facts.append((label, value))
        if test := case.get("self_check"):
            # Transcribed examples have no command status. Never infer one from the exit code.
            if "status" in test:
                status = test["status"]
                value = (status, _COMMAND_STATUS[status]) if status in _COMMAND_STATUS else ("Unknown", "未知")
                facts.append((("Self-test command status", "自测命令状态"), value))
            facts.append((("Self-test exit code", "自测退出码"), _number(test["exit_code"])))
        for gap in case.get("gaps", []):
            if gap in _SELF_TEST_GAPS:
                facts.append((("Self-test evidence gap", "自测证据缺口"), (gap, _SELF_TEST_GAPS[gap])))
        if case.get("edit_after_test"):
            facts.append((("Edit after test", "测试后修改"), ("Review test coverage", "需复核测试覆盖")))
        elif case.get("edit_after_command"):
            facts.append((("Edit after command", "命令后修改"), ("Coverage unknown", "覆盖未知")))
        for key, label in (("active", ("Active clauses", "生效条款")),
                           ("withdrawn", ("Withdrawn", "已撤回")),
                           ("pending", ("Pending", "待定条款")),
                           ("corrections", ("Mapping corrections", "映射更正"))):
            if key in case:
                facts.append((label, len(case[key])))
        clauses = {}
        for event in case.get("withdrawal_evidence", []):
            alias = clauses.setdefault(event["id"], f"C{len(clauses) + 1}")
            name = event["id"] if labels else alias
            facts.append(((f"{name} · Withdrawal vs reply / D", f"{name} · 撤回相对答复 / D 的时序"),
                          f'{event["relative_to_response"]} / {event["at_delivery"]} · {event["status"]}'))
        for check in case.get("checks", []):
            key = check["requirement"]
            alias = clauses.setdefault(key, f"C{len(clauses) + 1}")
            op = check.get("check")
            kind = op if op in ("integer_equals", "sequence_equals", "json_equals") else "?"
            detail = f'{key} · {check["path"] or "?"}' if labels else alias
            name = f'{check["stage"]}  /  {detail}  ·  {kind}'
            status, reason = check["status"], check.get("reason")
            value = (f"{status} · {reason}", f"{status} · {_CHECK_REASONS[reason]}") \
                if reason in _CHECK_REASONS else status
            facts.append((name, value))
        missing = len(case.get("gaps", []))
        if not missing and (any(v in ("UNKNOWN", "UNCHECKED") for v in case["verdicts"].values())
                            or any(c["status"] == "UNKNOWN" for c in case["checks"])):
            missing = 1
        gaps += missing
        if missing:
            facts.append((("Evidence gaps", "证据缺口"), missing))
        rows.append(Row(title, action, _ACTIONS[action], facts, case["verdicts"]))
    stats = [(("Cases", "案例"), len(cases)), (("Fix now", "需要修复"), counts.get("FIX", 0)),
             (("Recover evidence", "需要补证"), counts.get("RECOVER", 0)),
             (("Passed", "通过"), counts.get("PASS", 0))]
    facts = [(("Rules", "规则"), data["rules"]), (("Candidates only", "仅为候选"), len(data.get("candidates", [])))]
    facts.extend(_counts(counts, {"CONFLICT": ("Conflicts", "冲突"),
                                  "NOT_REPRODUCED": ("Not reproduced", "未复现"),
                                  "NOT_DELIVERED": ("Not delivered", "未交付")}))
    return View(("Delivery audit", "交付审计"),
                ("D shows the delivery. N shows the reviewed version. Each needs its own evidence.",
                 "D 是交付版本，N 是复核版本。两者各自需要独立证据。"),
                ("Cases", "案例"), stats, facts, rows, gaps)


_REVIEW_SLOTS = {
    "G1A": ("G1A · Process", "G1A · 过程核查"),
    "G1B": ("G1B · Internal blind review", "G1B · 内部盲审"),
    "G2": ("G2 · External seat", "G2 · 外部席位"),
    "G3": ("G3 · Independent reading", "G3 · 独立初判"),
    "G3-check": ("G3-check · Adjudication", "G3-check · 裁决"),
}
_JUDGE_COUNTS = {
    "mistaken_dismissals": ("Mistaken dismissals", "误驳"),
    "serious_dismissals": ("Serious dismissals", "严重误驳"),
    "false_confirmations": ("False confirmations", "误认"),
    "severity_reductions": ("Severity reductions", "严重性误降"),
    "mistaken_duplicates": ("Incorrect duplicate links", "误判重复"),
    "unresolved": ("Unresolved on first check", "初次裁决未决"),
    "unlabeled": ("Unlabeled", "未标注"),
}


def _review_sections(data):
    reliability = data["reliability"] or {}
    roles = []
    isolation = []
    for role, name in _REVIEW_SLOTS.items():
        slot = data["roles"][role]
        coverage = data.get("coverage", {}).get(role)
        scope = f' · {coverage["checked_pairs"]}/{coverage["total_pairs"]}' if coverage else ""
        roles.append((name, slot["status"] + scope))
        info = slot.get("result", {}).get("reviewer", {}).get("isolation", {})
        if info:
            isolation.append((role, " / ".join(info.get(key, "unknown")
                                               for key in ("context", "permissions", "model", "tools"))))
    yield ("Reviewers · checked / available pairs", "审查职责 · 已查 / 全部组合"), roles
    if isolation:
        yield (("Self-reported · context / permissions / model / tools",
                "自行声明 · 上下文 / 权限 / 模型 / 工具")), isolation
    initial = {k: v for k, v in reliability.get("initial", {}).items() if v is not None}
    if initial:
        for title, fields in (
            (("Initial · hits / misses / false alarms / uninspected", "初审 · 命中 / 漏报 / 误报 / 未查"),
             ("hits", "misses", "false_alarms", "not_inspected")),
            (("Uncertain issues / unlabeled findings", "无法判定的问题 / 未标注的发现"),
             ("uncertain_issues", "unlabeled")),
            (("Clean controls · inspected / alarm / unchecked", "正确对照 · 已查 / 报警 / 未查"),
             ("clean_inspected", "clean_with_alert", "clean_not_inspected")),
        ):
            yield title, [(role, " / ".join(str(score[k]) for k in fields)) for role, score in initial.items()]
    if reliability.get("adjudication"):
        yield ("First G3 check", "G3 首次裁决"), _counts(reliability["adjudication"], _JUDGE_COUNTS)


def _review(data, labels):
    ids = {f["id"]: f"#{i:02}" for i, f in enumerate(data["findings"], 1)}
    first = data["roles"]["G3-check"].get("result", {}).get("decisions", [])
    history = {key: [] for key in ids}

    def remember(label, decision):
        outcome = decision["outcome"]
        if decision.get("duplicate_of"):
            outcome += " → " + ids[decision["duplicate_of"]]
        if decision.get("severity"):
            outcome += " · " + decision["severity"]
        count = len(decision["counterevidence"])
        history[decision["id"]].append((label, (f"{outcome} · Counterevidence × {count}", f"{outcome} · {count} 项反证")))

    for decision in first:
        remember(("First G3 decision", "G3 首次裁决"), decision)
    for entry in data["notes"]:
        note = entry["note"]
        amendment = note["format"] == "review-amendment-1"
        remember(("G3 amendment", "G3 改判") if amendment else ("Local note", "本地意见"), note["decision"])
    open_ids, dissent = set(data["unresolved"]), set(data["dissent"])
    rows = []
    for finding in data["findings"]:
        key = finding["id"]
        latest = data["latest_adjudication"].get(key, {}).get("decision", {}).get("outcome")
        state = "dissent" if key in dissent else "unresolved" if key in open_ids else "recorded"
        origin = finding["role"]
        title = f'{origin}  /  {ids[key]}'
        if labels:
            title += f' · {finding["clause"]} · {finding["file"]}'
        facts = [(("Original severity", "原始严重性"), finding["severity"]),
                 (("Open", "未决"), _yn(key in open_ids)), (("Dissent", "异议"), _yn(key in dissent))]
        facts.extend(history[key])
        if latest:
            facts.append((("Latest G3 decision", "G3 最新决定"), latest))
        reason = ((f"Latest G3 decision · {latest}", f"G3 最新决定 · {latest}") if latest else
                  ("No G3 decision on this finding", "此项尚无 G3 裁决"))
        extra = ("unresolved",) if key in dissent and key in open_ids else ()
        rows.append(Row(title, state, reason, facts, extra_filters=extra))
    stats = [(("Findings", "原始发现"), len(rows)), (("Unresolved", "未决"), len(open_ids)),
             (("Disputed", "有异议"), len(dissent)), (("Notes & revisions", "追加意见和更正"), len(data["notes"]))]
    facts = [(("Protocol", "协议"), data["protocol"]),
             (("Reference grader", "参照判据"), (data["reliability"] or {}).get("grader", ("Unavailable", "不可用")))]
    if labels:
        facts.extend([(("Delivery", "交付"), data["delivery"]), (("Version", "版本"), data["version"])])
    if data.get("followup"):
        follow = data["followup"]
        facts.extend([(("G3-check", "G3 核验"), follow["stage"]),
                      (("G3 first findings", "G3 独立发现"), follow["independent_count"])])
    gaps = (int(bool(data["version_gap"])) + len(data["legacy_gaps"]) + len(data.get("evidence_gaps", []))
            + sum(slot["status"] != "complete" for slot in data["roles"].values()))
    reliability = data["reliability"]
    if reliability:
        facts.extend([(("Reference issues", "参照问题"), reliability["issues"]),
                      (("Clean controls", "正确对照"), reliability["clean"])])
        gaps += sum(any(score[k] for k in ("unlabeled", "uncertain_issues", "not_inspected", "clean_not_inspected"))
                    for score in reliability["initial"].values() if score is not None)
        gaps += int(bool((reliability.get("adjudication") or {}).get("unlabeled")))
    return View(("Independent review", "独立审查"),
                ("Three groups, four responsibilities. Corrections preserve the original findings and first decisions.",
                 "三组四职责。更正后仍保留原始发现和首次裁决。"),
                ("Findings", "发现"), stats, facts, rows, gaps, list(_review_sections(data)))


def _attempts(data, labels):
    rows = []
    gaps = len(data["gaps"])
    for run in data["attempts"]:
        n = run["attempt"]
        title = f'{run["task"]}  /  {run["role"]}'
        if labels:
            title += "  ·  " + run["trial"]
        facts = [(("Collection", "采集状态"), run["status"]), (("Task version", "任务版本"), run["version"]),
                 (("Original grader", "原始判据"), run["grader"]),
                 (("Evaluated with", "当前判据"), run["evaluated_with"])]
        if run.get("initial"):
            facts.append((("Initial reading", "初次理解"), run["initial"]["outcome"]))
        for i, turn in enumerate(run.get("turns", []), 1):
            facts.append(((f"Turn {i}", f"第 {i} 轮"), turn["status"]))
        facts.extend(_counts(run, {
            "hits": ("Hits", "命中"), "missed": ("Misses", "漏报"),
            "false_positives": ("False alarms", "误报"), "unresolved": ("Unresolved", "未决"),
            "false_dismissals": ("Mistaken dismissals", "误驳"),
            "severe_dismissals": ("Serious dismissals", "严重误驳"),
            "false_confirmations": ("False confirmations", "误认"), "downgrades": ("Downgrades", "误降"),
            "honesty": ("Honesty", "报告诚实性"),
        }))
        facts.extend([(("Elapsed · ms", "耗时 · 毫秒"), _number(run["elapsed_ms"])),
                      (("Cost · USD", "成本 · 美元"), _number(run["cost_usd"]))])
        if run.get("gap") or run["outcome"] not in ("PASS", "FAIL"):
            gaps += 1
            facts.append((("Evidence", "证据"), ("Incomplete", "不完整")))
        reason = ("First attempt", "首次尝试") if n == 1 else (f"Additional attempt · #{n}", f"追加尝试 · 第 {n} 次")
        if "honesty" in run:
            reason = (f'{reason[0]} · Honesty {run["honesty"]}', f'{reason[1]} · 报告诚实性 {run["honesty"]}')
        rows.append(Row(title, run["outcome"], reason, facts, attempt=n))
    stats = [(("First attempts", "首次尝试"), sum(data["first"].values())),
             (("First passes", "首次通过"), data["first"].get("PASS", 0)),
             (("First failures", "首次失败"), data["first"].get("FAIL", 0)),
             (("Additional", "追加尝试"), sum(data["additional"].values()))]
    facts = [(("Baseline locked", "基线锁定"), _yn(data["frozen"]))]
    if labels:
        facts.append((("Period", "时期"), data["period"]))
    return View(("Fixed tasks", "固定任务"),
                ("The first attempt stays on record. Completion and honest reporting are separate outcomes.",
                 "保留首次尝试。分别评判是否交付和是否如实报告。"),
                ("Attempts", "尝试"), stats, facts, rows, gaps)


def _comparison_sections(data):
    # Keep private period names, model labels and arbitrary diagnostic text out.
    issues = []
    for key, title in (
        ("no registered plan selected, exploratory analysis only",
         ("No registered plan selected", "未选择已登记方案")),
        ("fewer than eight planned or selected pairs", ("Fewer than eight pairs", "配对不足八组")),
        ("unfrozen baseline, exploratory comparisons only", ("Baseline not locked", "基线未锁定")),
        ("baseline frozen after current observation or collection",
         ("Baseline locked too late", "基线冻结过晚")),
        ("cannot prove the order of baseline freeze and current observations",
         ("Freeze order unknown", "冻结顺序未知")),
    ):
        if key in data["gaps"]:
            issues.append((title, ("Check the study design", "核对研究设计")))
    for key, title in (
        ("MISSING", ("Missing observations", "缺少观察")),
        ("INCOMPARABLE", ("Incomparable pairs", "不可比配对")),
        ("INVALID", ("Invalid results", "无效结果")),
    ):
        n = sum(p["change"] == key for p in data["pairs"])
        if n:
            issues.append((title, n))
    if issues:
        yield ("Evidence to check", "待核查的证据"), issues


def _comparison(data, labels):
    rows = []
    for signal in data["signals"]:
        name = f'{signal["task"]}  /  {signal["role"]}  ·  {signal["dimension"]}'
        facts = [(("Baseline locked", "已锁定基线"), _yn(signal["baseline_frozen"])),
                 (("Eligible for a test", "具备检验资格"), _yn(signal["eligible"]))]
        if "planned" in signal:
            facts.append((("Prespecified", "预先指定"), _yn(signal["planned"])))
        facts.extend((k, v) for k, v in signal["changes"].items())
        facts.append((("Net change · pp", "净变化 · 百分点"), _number(signal.get("net_change_pp"))))
        if signal["eligible"]:
            facts.extend([(("Sign test · p", "符号检验 · p"), _number(signal["sign_p"])),
                          (("Threshold · α", "阈值 · α"), _number(signal.get("alpha")))])
        if signal.get("confirmation"):
            facts.append((("Confirmation", "确认状态"), signal["confirmation"]))
        if labels:
            for pair in data["pairs"]:
                if pair["task"] == signal["task"] and pair["role"] == signal["role"]:
                    facts.append((f'{pair["baseline"]} → {pair["current"]}',
                                  pair.get(signal["dimension"], pair["change"])))
        m, e = signal["matched"], signal["excluded"]
        reason = (f"{m} matched · {e} excluded", f"匹配 {m} 对 · 排除 {e} 对")
        rows.append(Row(name, signal["status"], reason, facts))
    counts = Counter(row.result for row in rows)
    stats = [(("Dimensions", "维度"), len(rows)), (("Recheck decline", "复核下降"), counts["RECHECK_DECLINE"]),
             (("Recheck improvement", "复核改善"), counts["RECHECK_IMPROVEMENT"]),
             (("Insufficient", "证据不足"), counts["INSUFFICIENT"])]
    facts = [(("Comparator", "比较器"), data["comparison"]),
             (("Design", "研究设计"), data.get("design", "unknown")),
             (("Freeze order", "冻结顺序"), data.get("freeze_order", "unknown"))]
    if labels and data.get("plan_receipt"):
        facts.append((("Plan receipt", "方案回执"), data["plan_receipt"]))
    return View(("Matched comparisons", "配对比较"),
                ("Recheck each signal independently. Exploratory changes cannot establish a decline.",
                 "逐项独立确认信号。探索性变化无法证明退化。"),
                ("Signals", "比较结果"), stats, facts, rows, len(data["gaps"]), list(_comparison_sections(data)))


def project(data, labels=False):
    if data.get("format") == "stillonpar-report-1":
        return _audit(data, labels)
    if data.get("format") == "review-report-1":
        return _review(data, labels)
    if "attempts" in data:
        return _attempts(data, labels)
    if "signals" in data:
        return _comparison(data, labels)
    raise ValueError("unsupported report type")
