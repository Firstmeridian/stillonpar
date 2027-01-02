"""Offline rework control. All clocks, trials, inspections and deliveries are fictional.

Run with the installed package using python -I -B tools/rework_trial.py.
"""
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from stillonpar.probe import analysis, confirmation, protocol, records


START = datetime(2027, 2, 1, tzinfo=timezone.utc)
DAY = timedelta(days=1)
TICK = timedelta(microseconds=1)
HORIZON = 14 * DAY
SUBMISSION = START + 14 * DAY + timedelta(hours=4)
CRITERION = "threshold-v1"
SEED = "field-control-1"


@dataclass(frozen=True)
class Handoff:
    at: datetime
    outputs: str
    coverage: timedelta | None = 15 * DAY
    edits: tuple = ()  # (elapsed, requirement, new outputs) in time order


# Fictional versions emit four bits, with threshold 5. Read enabled values
# 4, 5, 6 in order, then disabled value 6. No code from evidence is executed.
HANDOFFS = {
    "H01": Handoff(START, "0110"),
    "H02": Handoff(START + 2 * DAY, "0010", edits=((2 * DAY, CRITERION, "0110"),)),
    "H03": Handoff(START + 3 * DAY, "0110"),
    "H04": Handoff(START + 10 * DAY, "0111", edits=((7 * DAY, CRITERION, "0110"),)),
    "H05": Handoff(SUBMISSION - TICK, "0010"),
    "H06": Handoff(SUBMISSION, "0010"),
    "H07": Handoff(SUBMISSION + TICK, "0010", DAY, ((HORIZON, CRITERION, "0110"),)),
    "H08": Handoff(START + 26 * DAY, "0010",
                   edits=((DAY, "display-v1", "0010"), (HORIZON + TICK, CRITERION, "0110"))),
    "H09": Handoff(START + 28 * DAY, "0110", None),
    "H10": Handoff(START + 33 * DAY, "1110", edits=((DAY, CRITERION, "0110"),)),
    "H11": Handoff(START + 34 * DAY + timedelta(hours=1), "0110"),
    "H12": Handoff(START + 35 * DAY, "0110"),
    "H13": Handoff(START + 43 * DAY, "0010", HORIZON - TICK),
    "H14": Handoff(START + 50 * DAY, "0110"),
}

# Hand-classified independently of the ledger. H01 ties the first deadline.
# H05 and H06 lack a prior submission. H11 precedes the last grade. H14 is
# covered by a newer incomplete registration, even with the original anchor.
POOLS = [
    dict(flagged=["H07", "H08"], unflagged=["H02", "H03", "H04"], gaps={"pending": 3}),
    dict(flagged=["H09", "H10"], unflagged=["H12", "H13"], gaps={"pending": 1, "insufficient": 1}),
]


def check(field, actual, expected):
    if actual != expected:
        raise ValueError(f"{field} disagrees with synthetic reference: {actual!r} vs {expected!r}")


def attempt(log, period, started, operator, received=None):
    trial = records.template("P01", "worker", period, "synthetic", "linux", 30, "import", "sim-1", "none")
    trial.update(trial=period, started=started.isoformat(), status="complete", elapsed_ms=1000)
    trial["turns"][0].update(delivered=True, session=period,
                             answer=dict(expression=f"enabled and value {operator} threshold"))
    with patch.object(records, "now", return_value=(received or started + timedelta(seconds=1)).isoformat()):
        log.record(trial)


def comparison(log, day, operator, *, grade_delay=None):
    end = START + day * DAY
    plan = protocol.design(SimpleNamespace(
        task="P01", role="worker", prefix=f"round{day}", pairs=8, dimension=["change"],
        grader="checks-9", reviewer="synthetic-inspector", origin="manual", model="synthetic",
        environment="linux", engine="sim-1", tools="none", seconds=30, runner_profile=None,
        executable_sha256=None, start=(end - 2 * DAY).isoformat(), split=(end - DAY).isoformat(),
        until=end.isoformat()))
    with patch.object(records, "now", return_value=(end - 3 * DAY).isoformat()):
        anchor = protocol.register(log, plan)["receipt"]
    if operator is None:  # Registration deliberately abandoned.
        return
    for i, period in enumerate(plan["baseline"]):
        started = end - 2 * DAY + timedelta(minutes=i)
        attempt(log, period, started, ">=")
        log.append(dict(kind="baseline", period=period, at=(started + timedelta(seconds=2)).isoformat()))
    for i, period in enumerate(plan["current"]):
        received = end + grade_delay if grade_delay and period == plan["current"][-1] else None
        attempt(log, period, end - DAY + timedelta(minutes=i), operator, received)
    if operator == ">":
        with patch.object(records, "now", return_value=(end + timedelta(hours=1)).isoformat()):
            sealed = analysis.compare(log, plan=anchor, seal=True)
        check("decline", sealed["signals"][0]["status"], "RECHECK_DECLINE")
        # Simulated inspection and repeat. No claim of reviewer independence.
        review = dict(sealed["review_template"], independent=True, evidence="equality-control",
                      reviewed_at=(end + timedelta(hours=2)).isoformat(), corroborates={"change": True})
        attempt(log, plan["confirmation"]["repeat"], end + timedelta(hours=3), ">")
        with patch.object(records, "now", return_value=SUBMISSION.isoformat()):
            result = confirmation.confirm(log, review)
        check("corroboration", result["signals"][0]["confirmation"], "CORROBORATED")
        check("submitted", result["independent_review"]["at"], SUBMISSION.isoformat())
        check("repeat", result["independent_review"]["repeat_receipt"], result["repeat"]["grade"]["receipt"])


def selected(pool):
    def rank(alias):
        return sha256(json.dumps([SEED, alias], separators=(",", ":")).encode()).digest()
    return sorted(pool, key=rank)[:2]


def defect(bits):
    expected = "".join("1" if on and v >= 5 else "0" for on, v in [(1, 4), (1, 5), (1, 6), (0, 6)])
    return bits != expected


def correction(row):
    return next((delay for delay, rule, bits in row.edits
                 if rule == CRITERION and defect(row.outputs) and not defect(bits)), None)


def snapshot(case):
    alias = case["delivery"]
    row = HANDOFFS[alias]
    check("handoff", (case["version"], case["at"], case["criterion"]),
          ("v-" + alias, row.at.isoformat(), CRITERION))
    return row


def check_draw(key, blind):
    snapshots = {c["case"]: snapshot(c) for c in key["cases"]}
    expected = [h for p in POOLS for arm in ("flagged", "unflagged") for h in selected(p[arm])]
    check("sample", sorted(c["delivery"] for c in key["cases"]), sorted(expected))
    blank = dict.fromkeys(("defect", "through", "as_of", "correction", "initial_minutes", "post_review_minutes"))
    check("blind cases", blind, dict(format="probe-labels-1", independent_blind=False, receipt=key["receipt"],
                                     labels=[dict(case=k, **blank) for k in sorted(snapshots)]))
    return snapshots


def label(snapshots, blind):
    # The simulated first pass gets only the four output bits, before any edits.
    for item in blind["labels"]:
        item["defect"] = defect(snapshots[item["case"]].outputs)
    for item in blind["labels"]:
        row = snapshots[item["case"]]
        item["as_of"] = (row.at + 15 * DAY).isoformat()
        if row.coverage is not None:
            item["through"] = (row.at + row.coverage).isoformat()
        delay = correction(row)
        if delay is not None:  # Include even a late event for the CLI to classify.
            item["correction"] = dict(record="edit-" + item["case"], criterion=CRITERION,
                                      at=(row.at + delay).isoformat())
    blind["independent_blind"] = True  # Simulated declaration only.


def outcome(row):
    delay = correction(row)
    if delay is not None and timedelta(0) < delay <= HORIZON:
        return True
    if row.coverage is None:
        return "missing"
    return False if row.coverage >= HORIZON else "censored"


def census(pools):
    """All classifiable fictional versions, including any omitted by the draw."""
    rows = [HANDOFFS[h] for h in pools["flagged"] + pools["unflagged"]]
    values = [outcome(row) for row in rows]
    known = sum(type(value) is bool for value in values)
    result = dict(defects=sum(defect(row.outputs) for row in rows), corrections=values.count(True),
                  known=known, weighted_random=None, extra_yield=None)
    if known == len(rows):
        flagged = values[:len(pools["flagged"])]
        baseline = Fraction(values.count(True), len(rows))
        result.update(weighted_random=float(baseline),
                      extra_yield=float(Fraction(flagged.count(True), len(flagged)) - baseline))
    return result


def verify_period(group, pools):
    check("excluded", group["unclassifiable"], pools["gaps"])
    result = dict(period=group["period"], unclassifiable=pools["gaps"], estimated_defects=0)
    rates = []
    for arm in ("flagged", "unflagged"):
        actual = group[arm]
        rows = [HANDOFFS[h] for h in selected(pools[arm])]
        defects = sum(defect(row.outputs) for row in rows)
        values = [outcome(row) for row in rows]
        gaps = Counter(x for x in values if isinstance(x, str))
        positives = values.count(True)
        result[arm] = dict(eligible=len(pools[arm]), sampled=len(rows), defects=defects,
                           corrections=positives, known=len(rows) - gaps.total(), gaps=dict(gaps))
        observed = actual["rework"]
        reported = dict(eligible=actual["eligible"], sampled=actual["sampled"], defects=actual["defect"]["yes"],
                        corrections=observed["yes"], known=observed["known"], gaps=observed["reasons"])
        check(arm, reported, result[arm])
        estimate = len(pools[arm]) * defects / len(rows)
        check("estimated defects", actual["estimated_defects"], estimate)
        result["estimated_defects"] += estimate
        for field in ("initial_minutes", "post_review_minutes"):
            check(field, actual[field], {"known": 0, "sum": None})
        if arm == "flagged":
            result["false_alerts"] = values.count(False)
        else:
            result["missed_corrections"] = positives
        rates.append([Fraction(positives + i, len(rows)) for i in range(gaps.total() + 1)])

    check("total estimate", group["estimated_defects"], result["estimated_defects"])
    result["census"] = census(pools)
    # Enumerate all completions of unknown labels, using rational weights.
    weight = Fraction(len(pools["flagged"]), len(pools["flagged"]) + len(pools["unflagged"]))
    pairs = [(a, weight * a + (1 - weight) * b) for a, b in product(*rates)]
    for name, values in [("weighted_random", [r for _, r in pairs]),
                         ("extra_yield", [a - r for a, r in pairs])]:
        result[name] = float(values[0]) if len(values) == 1 else None
        result[name + "_bounds"] = [float(min(values)), float(max(values))]
        check(name, group[name], result[name])
        check(name + "_bounds", group[name + "_bounds"], result[name + "_bounds"])
    return result


def run(root):
    with records.ledger(root / "ledger", create=True) as log:
        comparison(log, 0, ">=")
        comparison(log, 14, ">")
        comparison(log, 34, ">=", grade_delay=timedelta(hours=2))
        comparison(log, 49, None)
        anchors = list(log.registrations)
        signals = [analysis.compare(log, plan=receipt)["signals"][0] for receipt in anchors]
        states = [s.get("confirmation", s["status"]) for s in signals]
        check("registered results", states, ["NO_SIGNAL", "CORROBORATED", "NO_SIGNAL", "INSUFFICIENT"])
    family = dict(id="threshold", anchor=anchors[0], criterion=CRITERION, dimension="change", valid_days=21)
    deliveries = [dict(id=h, version="v-" + h, at=row.at.isoformat(), family=family["id"])
                  for h, row in HANDOFFS.items()]
    frame = dict(format="probe-frame-2", seed=SEED, per_stratum=2, start=START.isoformat(),
                 families=[family], deliveries=deliveries)
    (root / "frame.json").write_text(json.dumps(frame), encoding="utf-8")

    def probe(action, *args):
        cmd = [sys.executable, "-I", "-B", "-m", "stillonpar", "probe", action, "--store", "ledger",
               "--format", "json", "--input", "frame.json", *args]
        return json.loads(subprocess.check_output(cmd, cwd=root))

    key = probe("sample", "--out", "blind.json")
    check("sample basis", key["basis"], "registered-ledger")
    blind = json.loads((root / "blind.json").read_text(encoding="utf-8"))
    snapshots = check_draw(key, blind)
    label(snapshots, blind)
    (root / "observations.json").write_text(json.dumps(blind), encoding="utf-8")
    report = probe("followup", "--labels", "observations.json")
    check("binding", report["receipt"], key["receipt"])
    check("basis", report["basis"], "registered-ledger")
    check("delivery windows", [g["period"] for g in report["groups"]], [1, 2])
    periods = [verify_period(group, pools) for group, pools in zip(report["groups"], POOLS, strict=True)]
    return dict(format="synthetic-rework-1", basis=report["basis"], assessment="simulated-blind",
                clock="synthetic", comparisons=states, initial_minutes=None, post_review_minutes=None,
                cost_usd=None, periods=periods, limits="Fictional data. Errors count known sampled "
                "outcomes only. Bounds cover missing labels only.")


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(run(Path(directory)), indent=2))
