"""Prospective comparison plans and their evidence in the local trial ledger."""
from datetime import timedelta
import re

from . import records
from .tasks import GRADERS, brief, dimensions
from ..timeline import strict_instant

COMPARATOR = "matched-9"
PLAN = "probe-comparison-1"
SETTINGS = ("environment", "model", "runner", "engine", "tools", "seconds", "origin",
            "executable_sha256", "runner_profile")
CONDITIONS = ("material", "version", *SETTINGS)
THRESHOLD = dict(test="two-sided-exact-sign", min_pairs=8, min_net_pp=25,
                 family_alpha=0.05, adjustment="ledger-bonferroni-1")


def known(key, value, *, replay=False):
    if key == "tools" and isinstance(value, str) and value.casefold() == "none":
        return True
    if not records.comparison_key(value, replay=replay):
        return False
    return key != "engine" or value.casefold() not in ("manual-1", "head", "latest")


def design(args):
    if not 1 <= args.pairs <= 1000:
        raise ValueError("use 1..1000 pairs")
    material = brief(args.task, args.role)
    controlled = args.origin == "controlled"
    plan = dict(format=PLAN, comparison=COMPARATOR, task=args.task, role=args.role,
                version=material["version"], material=records.digest(material),
                dimensions=args.dimension, grader=args.grader,
                conditions=dict(environment=args.environment, model=args.model,
                                runner="codex" if controlled else "import", engine=args.engine,
                                tools=args.tools, seconds=args.seconds, origin=args.origin,
                                executable_sha256=args.executable_sha256,
                                runner_profile=args.runner_profile),
                start=args.start, split=args.split, until=args.until,
                baseline=[f"{args.prefix}-b{i + 1}" for i in range(args.pairs)],
                current=[f"{args.prefix}-c{i + 1}" for i in range(args.pairs)],
                threshold=THRESHOLD.copy(),
                confirmation=dict(method="independent-review-and-fresh-trial",
                                  reviewer=args.reviewer, repeat=f"{args.prefix}-repeat"))
    validate(plan)
    return plan


def validate(plan, *, replay=False):
    required = {"format", "comparison", "task", "role", "version", "material", "dimensions",
                "grader", "conditions", "start", "split", "until", "baseline", "current",
                "threshold", "confirmation"}
    if (not isinstance(plan, dict) or set(plan) != required or plan["format"] != PLAN
            or plan["comparison"] != COMPARATOR):
        raise ValueError(f"expected a complete {PLAN} plan for {COMPARATOR}")
    task, role = plan["task"], plan["role"]
    material = brief(task, role)
    if (plan["version"] != material["version"] or plan["material"] != records.digest(material)
            or plan["grader"] not in GRADERS):
        raise ValueError("unknown comparison material or grader")
    outcomes = plan["dimensions"]
    if (not isinstance(outcomes, list) or not outcomes
            or any(d not in dimensions(task, role) for d in outcomes)
            or len(outcomes) != len(set(outcomes))):
        raise ValueError("select distinct dimensions for this task and role")
    if records.canonical(plan["threshold"]) != records.canonical(THRESHOLD):
        raise ValueError("unsupported comparison threshold or adjustment")
    c = plan["conditions"]
    if not isinstance(c, dict) or set(c) != set(SETTINGS):
        raise ValueError("supply all comparison conditions")
    for key in ("environment", "model", "runner", "engine", "tools"):
        if not known(key, records.identifier(c[key]), replay=replay):
            raise ValueError(f"unknown comparison condition: {key}")
    if type(c["seconds"]) is not int or not 1 <= c["seconds"] <= 1800:
        raise ValueError("seconds must be in 1..1800")
    if c["origin"] == "controlled":
        if c["runner"] != "codex" or c["tools"] != "minimal-read-only":
            raise ValueError("expected controlled runner and permissions")
        for key, prefix in (("executable_sha256", ""), ("runner_profile", "sha256:")):
            if (not known(key, c[key]) or not re.fullmatch(prefix + "[0-9a-f]{64}", c[key])):
                raise ValueError("supply the controlled preview's executable and profile digests")
    elif c["origin"] != "manual" or c["executable_sha256"] is not None or c["runner_profile"] is not None:
        raise ValueError("manual trials require null controlled runner bindings")
    if not strict_instant(plan["start"]) < strict_instant(plan["split"]) < strict_instant(plan["until"]):
        raise ValueError("supply ordered start, split and until instants")
    confirmation = plan["confirmation"]
    if (not isinstance(confirmation, dict) or set(confirmation) != {"method", "reviewer", "repeat"}
            or confirmation["method"] != "independent-review-and-fresh-trial"
            or not records.comparison_key(records.identifier(confirmation["reviewer"]), replay=replay)):
        raise ValueError("specify an independent reviewer and fresh repeat")
    before, after = plan["baseline"], plan["current"]
    if (not isinstance(before, list) or not isinstance(after, list)
            or not 1 <= len(before) == len(after) <= 1000):
        raise ValueError("use equal baseline and current windows of 1..1000 periods")
    labels = [records.identifier(p) for p in before + after + [confirmation["repeat"]]]
    if len(set(labels)) != len(labels):
        raise ValueError("use distinct periods for both windows and the repeat")
    return labels


def register(log, plan):
    log.append(dict(kind="registration", at=records.now(), plan=plan))
    return log.registrations[log.previous]


def enroll(log, event, entry, *, replay=False):
    plan = event["plan"]
    labels = validate(plan, replay=replay)
    if strict_instant(entry["at"]) >= strict_instant(plan["start"]):
        raise ValueError("register before the baseline window starts")
    if set(labels).intersection(log.assignments) or any(r["period"] in labels for r in log.runs.values()):
        raise ValueError("registration needs unused periods, use compare for historical results")
    # The kth plan consumes 1/(k*(k+1)) of a ledger's family budget. The sum
    # over all k is one. Abandoned plans retain their allocation.
    number = len(log.registrations) + 1
    divisor = number * (number + 1) * len(plan["dimensions"])
    log.registrations[entry["receipt"]] = dict(entry, plan=plan, number=number,
                                               alpha=THRESHOLD["family_alpha"] / divisor)
    for label in labels:
        log.assignments[label] = entry["receipt"]


def baseline_digest(log, plan):
    return records.digest([(p, log.receipts.get(p)) for p in plan["baseline"]])


def bind(log, event):
    """Link each new event to receipts actually available at collection."""
    if event["kind"] not in ("baseline", "import", "start"):
        return event
    period = event.get("record", event)["period"]
    receipt = log.assignments.get(period)
    if not receipt:
        return event
    plan = log.registrations[receipt]["plan"]
    if period in plan["current"]:
        event = dict(event, baseline_digest=baseline_digest(log, plan))
    return dict(event, plan_receipt=receipt)


def _freeze_order(log, before, after, freezes):
    """A single demonstrated late lock suffices. Ties and gaps prove no order."""
    if not after or not any(freezes) or not getattr(log, "trials", None):
        return "unknown"
    first = min(log.trials[r["trial"]]["start"]["sequence"] for r in after)
    if any(f and f["sequence"] >= first for f in freezes):
        return "after_current"
    try:
        stamps = [strict_instant(f["at"]) for f in freezes if f]
        first_start = min(strict_instant(r["started"]) for r in after)
        if any(t > first_start for t in stamps):
            return "after_current"
        if len(stamps) != len(freezes) or not before or max(stamps) == first_start:
            return "unknown"
        for run in before:
            if run.get("elapsed_ms") is None:
                return "unknown"
            end = strict_instant(run["started"]) + timedelta(milliseconds=run["elapsed_ms"])
            if end > strict_instant(log.baselines[run["period"]]["at"]):
                return "unknown"
        for run in after:
            if max(stamps) >= strict_instant(log.trials[run["trial"]]["start"]["at"]):
                return "unknown"
    except (ValueError, OverflowError, TypeError):
        return "unknown"
    return "before_current"


def first_attempts_ordered(log, selected):
    """A selected trial must precede its retries, with consistent receipts."""
    starts = {(r["task"], r["role"], r["period"]): strict_instant(r["started"]) for r in selected}
    for retry in log.runs.values():
        if retry["attempt"] > 1:
            first = starts.get((retry["task"], retry["role"], retry["period"]))
            if first is not None:
                receipts = log.trials[retry["trial"]]
                if (strict_instant(retry["started"]) <= first
                        or log.clock_conflict(receipts["start"], receipts.get("finish"))):
                    return False
    return True


def _trial_order(log, run, registration, freeze, baseline_binding):
    """Cross-check collection and grading events against observation intervals."""
    plan = registration["plan"]
    baseline = run["period"] in plan["baseline"]
    evidence = log.trials[run["trial"]]
    opening = evidence["start"]
    closing = evidence.get("finish")
    graded = evidence["grades"].get(plan["grader"])
    if opening.get("plan_receipt") != registration["receipt"]:
        return "trial does not bind the selected plan"
    if not baseline and opening.get("baseline_digest") != baseline_binding:
        return "current trial does not bind all baseline receipts"
    if not closing or run.get("elapsed_ms") is None:
        return "missing completion or elapsed time"
    if not graded and run["attempt"] == 1:
        return "missing planned grade"
    started = strict_instant(run["started"])
    ended = started + timedelta(milliseconds=run["elapsed_ms"])
    lower, upper = ("start", "split") if baseline else ("split", "until")
    if not strict_instant(plan[lower]) <= started <= ended < strict_instant(plan[upper]):
        return "observation outside the registered window"
    if not (registration["sequence"] < opening["sequence"] <= closing["sequence"]
            and strict_instant(registration["at"]) < started <= strict_instant(opening["at"])
            <= strict_instant(closing["at"]) and ended <= strict_instant(closing["at"])):
        return "observation and collection order disagree"
    if run["attempt"] != 1:
        graded = closing
    if (graded["sequence"] < closing["sequence"]
            or strict_instant(graded["at"]) < strict_instant(closing["at"])):
        return "grade predates the observation receipt"
    if baseline and not (graded["sequence"] < freeze["sequence"]
                         and strict_instant(graded["at"]) <= strict_instant(freeze["at"])
                         < strict_instant(plan["split"])):
        return "baseline grade or receipt was late"


def chronology(log, baselines, currents, timed, registration):
    before = [r for r in timed if r["period"] in baselines]
    after = [r for r in timed if r["period"] in currents]
    # Historical projections can contain only first attempts and frozen
    # period labels. A label alone supplies neither a receipt nor a timestamp.
    recorded_freezes = getattr(log, "baselines", {})
    freezes = [recorded_freezes.get(p) for p in baselines]
    order = _freeze_order(log, before, after, freezes)
    issues = []
    late_plan = False
    if order == "before_current" and log.clock_conflict(*freezes):
        issues.append("baseline timestamp predates an earlier ledger receipt")
        order = "unknown"
    if order == "after_current":
        issues.append("baseline frozen after current observation or collection")
    if order == "unknown":
        issues.append("cannot prove the order of baseline freeze and current observations")
    if not registration:
        issues.append("no registered plan selected, exploratory analysis only")
    elif order == "before_current":
        plan = registration["plan"]
        if any(f.get("plan_receipt") != registration["receipt"] or f["receipt"] != log.receipts[p]
               for p, f in zip(baselines, freezes)):
            issues.append("baseline receipt does not bind the selected plan")
        selected = {r["period"]: r for r in timed if r["attempt"] == 1}
        if len(selected) != len(baselines) + len(currents):
            issues.append("missing planned first attempts")
        binding = baseline_digest(log, plan)
        try:
            registered_at = strict_instant(registration["at"])
            if any(strict_instant(r["started"]) < registered_at for r in timed):
                late_plan = True
                issues.append("plan registered after an observation")
            if not first_attempts_ordered(log, selected.values()):
                issues.append("retry timing conflicts with the first observation or ledger receipts")
            starts = [strict_instant(selected[p]["started"]) for p in baselines + currents if p in selected]
            if any(a >= b for a, b in zip(starts, starts[1:])):
                issues.append("first observations are tied or outside the registered period order")
            # Trial clocks and ledger clocks are independent sources. Ordering
            # by one must never repair a contradiction in the other.
            events = list(freezes)
            for r in timed:
                history = log.trials[r["trial"]]
                events.append(history["start"])
                if history.get("finish"):
                    events.append(history["finish"])
                if r["attempt"] == 1 and plan["grader"] in history["grades"]:
                    events.append(history["grades"][plan["grader"]])
            recorded = [strict_instant(e["at"]) for e in sorted(events, key=lambda e: e["sequence"])]
            if (log.clock_conflict(registration, *events)
                    or any(a > b for a, b in zip(recorded, recorded[1:]))):
                issues.append("ledger timestamps contradict event order")
            for r in timed:
                problem = _trial_order(log, r, registration, log.baselines.get(r["period"]), binding)
                if problem and problem not in issues:
                    issues.append(problem)
        except (ValueError, OverflowError):
            issues.append("invalid collection or grade timestamp")
    design = "prospective"
    if issues:
        design = ("retrospective" if order == "after_current" or late_plan or
                  (not registration and order == "before_current") else "unknown")
    return dict(design=design, freeze_order=order, registration=registration,
                plan_receipt=registration["receipt"] if registration else None,
                baseline_receipts=dict(zip(baselines, freezes)), chronology_gaps=issues)
