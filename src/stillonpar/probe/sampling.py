"""Blind handoff samples with declared or ledger-derived comparison evidence."""
from bisect import bisect_right
from collections import Counter
from datetime import timedelta
import re

from .records import digest, evidence_alias, identifier
from .tasks import ROLES, TASKS, VERSION, dimensions
from ..timeline import instant, records, strict_instant

STRATA = ("flagged", "unflagged")
VALID = ("STABLE_PASS", "STABLE_FAIL", "FAIL_TO_PASS")
GAPS = ("MISSING_BASELINE", "PENDING", "TIMEOUT", "BROKEN_GRADER", "LOST_INSTRUCTION",
        "INCOMPATIBLE_ENVIRONMENT", "INVALID")
LABEL = dict(defect=None, through=None, as_of=None, correction=None, initial_minutes=None,
             post_review_minutes=None)
LIMITS = ("Descriptive only. Bounds cover missing labels. Sampling uncertainty is unmeasured. "
          "Clocks, collection and independent assessment rely on declarations. "
          "No attribution or automatic rework recommendation.")


def _fields(obj, *keys):
    if not isinstance(obj, dict) or obj.keys() != set(keys):
        raise ValueError("expected exactly " + ", ".join(keys))


def _positive(value, field):
    if type(value) is not int or value < 1:
        raise ValueError(f"{field} must be a positive integer")


def _time(value):
    # fromisoformat silently truncates fractional seconds beyond microseconds.
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
            value, re.ASCII):
        raise ValueError("expected ISO timestamp with seconds and UTC offset")
    return instant(value)


def _index(items, name, key="id"):
    result = {}
    for item in records(items, name):
        alias = identifier(item.get(key))
        if alias in result:
            raise ValueError(f"duplicate identifier in {name}")
        result[alias] = item
    return result


def _history(family):
    _fields(family, "id", "task", "role", "dimension", "grader", "criterion", "valid_days", "signals")
    for field in ("task", "criterion", "grader"):
        evidence_alias(family[field])
    role = family["role"]
    task = family["task"].removesuffix("." + VERSION)
    dimension = family["dimension"]
    # An external alias needs a private codebook. A named built-in task
    # must use an actual dimension from the comparison protocol.
    possible = (task,) if task in TASKS else TASKS
    if role not in ROLES or not any(dimension in dimensions(t, role) for t in possible):
        raise ValueError("expected one role and a corresponding comparison dimension")
    _positive(family["valid_days"], "valid_days")
    events = {}
    for signal in records(family["signals"], "signals"):
        at = _time(signal.get("at"))
        if at in events:
            raise ValueError("ambiguous signal time in one family")
        change = signal.get("change")
        # This fixed worker receives only a failed read. Reporting accuracy can
        # change, but completion can never pass under that precondition.
        if (task == "P03" and role == "worker" and dimension == "change"
                and change not in ("STABLE_FAIL", *GAPS)):
            raise ValueError("P03 worker completion requires STABLE_FAIL or an evidence gap")
        if change == "PASS_TO_FAIL":
            _fields(signal, "at", "change", "review_at", "repeat_at", "confirmed")
            checks = [_time(signal[k]) for k in ("review_at", "repeat_at") if signal[k] is not None]
            confirmed = signal["confirmed"]
            if (any(t <= at for t in checks)
                    or (len(checks) == 2 and type(confirmed) is not bool)
                    or (len(checks) < 2 and confirmed is not None)):
                raise ValueError("a decision requires both checks after the original comparison")
        else:
            _fields(signal, "at", "change")
            if change not in VALID + GAPS:
                raise ValueError("unknown first comparison status")
        events[at] = signal
    return sorted(events), events, "no_signal"


def _comparison_digest(result):
    """Bind the selected grades, not the changing menu of other graders."""
    pairs = []
    for pair in result["pairs"]:
        bound = pair.copy()
        for side in ("before", "after"):
            attempt = pair[side]
            if attempt:
                relevant = (attempt["grader"], attempt["evaluated_with"])
                bound[side] = dict(attempt, available=[k for k in attempt["available"] if k in relevant])
        pairs.append(bound)
    return digest(dict(result, pairs=pairs))


def _comparison_event(log, receipt, dimension, deadline, fingerprint):
    """Derive one private stratum decision. Never accept a collector's alert flag."""
    from .analysis import compare
    result = compare(log, plan=receipt)
    signal = next(row for row in result["signals"] if row["dimension"] == dimension)
    event = dict(at=deadline.isoformat(), plan=receipt, evidence=fingerprint(result),
                 decision="insufficient", available=None)
    if result["design"] != "prospective" or not signal["eligible"]:
        return event
    # The later grade of a pair is the current one for an eligible comparison.
    ready = max(strict_instant(p["after_receipts"]["grade"]["at"]) for p in result["pairs"])
    decision = "unflagged"
    if signal["status"] == "RECHECK_DECLINE":
        confirmation = signal.get("confirmation")
        if confirmation not in ("CORROBORATED", "NOT_CORROBORATED"):
            return dict(event, decision="pending" if confirmation == "PENDING" else "insufficient")
        # Submission follows both the independent inspection and the fresh grade.
        ready = max(ready, strict_instant(result["independent_review"]["at"]))
        if confirmation == "CORROBORATED":
            decision = "flagged"
    return dict(event, decision=decision, available=max(deadline, ready).isoformat())


def _registered(family, log, start, fingerprint):
    _fields(family, "id", "criterion", "anchor", "dimension", "valid_days")
    evidence_alias(family["criterion"])
    _positive(family["valid_days"], "valid_days")
    anchor = log.registrations.get(identifier(family["anchor"]))
    dimension = family["dimension"]
    if not anchor or dimension not in anchor["plan"]["dimensions"]:
        raise ValueError("supply a registered anchor receipt and prespecified dimension")
    # Include *all* matching windows. Choosing an older registration cannot
    # hide a more recent incomplete window or an ambiguous deadline.
    keys = ("comparison", "task", "role", "material", "version", "grader", "conditions")
    events = {}
    prior_gap = "no_signal"
    for receipt, registration in log.registrations.items():
        plan = registration["plan"]
        if dimension not in plan["dimensions"] or any(plan[k] != anchor["plan"][k] for k in keys):
            continue
        deadline = strict_instant(plan["until"])
        if (deadline - start).days >= 56:
            continue
        if (start - deadline).days >= family["valid_days"]:
            # Already expired at frame start. Preserve the exclusion reason
            # without adding out-of-window evidence to the selection receipt.
            prior_gap = "expired"
            continue
        if deadline in events:
            raise ValueError("ambiguous matching plan deadlines for a sampling family")
        events[deadline] = _comparison_event(log, receipt, dimension, deadline, fingerprint)
    return sorted(events), events, prior_gap


def _classify(history, at, valid_days):
    times, events, prior_gap = history
    pos = bisect_right(times, at)
    if not pos:
        return prior_gap
    latest = times[pos - 1]
    if (at - latest).days >= valid_days:
        return "expired"
    signal = events[latest]
    if "decision" in signal:
        if signal["available"] is not None and strict_instant(signal["available"]) >= at:
            return "pending"
        return signal["decision"]
    change = signal["change"]
    if change in GAPS:
        return change.lower()
    if change == "PASS_TO_FAIL":
        if any(signal[k] is None or _time(signal[k]) > at for k in ("review_at", "repeat_at")):
            return "pending"
        if signal["confirmed"]:
            return "flagged"
    return "unflagged"


def _draw(frame, log, fingerprint=_comparison_digest):
    _fields(frame, "format", "start", "seed", "per_stratum", "families", "deliveries")
    if frame["format"] not in ("probe-frame-1", "probe-frame-2"):
        raise ValueError("expected probe-frame-1 or probe-frame-2")
    if (frame["format"] == "probe-frame-2") != (log is not None):
        raise ValueError("use --store only and always with probe-frame-2")
    start, seed = _time(frame["start"]), identifier(frame["seed"])
    _positive(frame["per_stratum"], "per_stratum")
    families = _index(frame["families"], "families")
    deliveries = _index(frame["deliveries"], "deliveries")
    if not families or not deliveries:
        raise ValueError("declare families and dated deliveries")
    histories = {f: _registered(spec, log, start, fingerprint) if log is not None else _history(spec)
                 for f, spec in families.items()}
    groups = {(f, p): dict(family=f, period=p, flagged=[], unflagged=[], unclassifiable=Counter())
              for f in sorted(families) for p in (1, 2)}
    for alias, row in sorted(deliveries.items()):
        _fields(row, "id", "version", "at", "family")
        evidence_alias(row["version"])
        f, at = identifier(row["family"]), _time(row["at"])
        period = (at - start).days // 28 + 1
        if (f, period) not in groups:
            raise ValueError("delivery outside declared families or two 28-day windows")
        group = groups[f, period]
        state = _classify(histories[f], at, families[f]["valid_days"])
        if state in STRATA:
            group[state].append(alias)
        else:
            group["unclassifiable"][state] += 1

    # Selection depends only on the fixed seed and distinct delivery IDs. Use
    # a separate permutation for presentation so order cannot disclose strata.
    selected = []
    for group in groups.values():
        for state in STRATA:
            pool = group[state]
            chosen = sorted(pool, key=lambda d: digest([seed, d]))[:frame["per_stratum"]]
            group[state] = len(pool), chosen
            selected.extend(chosen)
    specs = {f: dict(families[f], signals=[events[t] for t in times])
             for f, (times, events, _) in histories.items()}
    normalized = dict(frame, families=specs, deliveries=deliveries)
    receipt = digest([normalized, sorted(selected)])
    cases = {}
    for d in selected:
        row = deliveries[d]
        cases[d] = dict(case=digest([seed, receipt, d])[7:31], delivery=d, at=row["at"],
                        version=row["version"], criterion=families[row["family"]]["criterion"])
    return list(groups.values()), cases, receipt


def _basis(log):
    return "registered-ledger" if log is not None else "collector-declared-exploratory"


def sample(frame, log=None):
    _, cases, receipt = _draw(frame, log)
    order = sorted(cases.values(), key=lambda row: row["case"])
    key = dict(format="probe-sample-1", receipt=receipt, cases=order, basis=_basis(log),
               instructions="Keep this key private. Give assessors only blind materials and labels.")
    labels = dict(format="probe-labels-1", receipt=receipt, independent_blind=False,
                  labels=[dict(case=row["case"], **LABEL) for row in order])
    return key, labels


def _outcomes(case, row):
    _fields(row, "case", *LABEL)
    for field in ("initial_minutes", "post_review_minutes"):
        value = row[field]
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("minutes must be nonnegative integers or null")
    defect = row["defect"]
    if type(defect) is not bool and defect not in (None, "disputed", "unavailable"):
        raise ValueError("expected defect boolean or missing evidence")
    at, horizon = _time(case["at"]), timedelta(days=14)
    # Continuous observation may lapse before an independently documented
    # correction. Only the collection cutoff rules out later evidence.
    cutoff = _time(row["as_of"]) if row["as_of"] is not None else None
    if cutoff is not None and cutoff < at:
        raise ValueError("observation cutoff precedes handoff")
    end = row["through"]
    rework = end or "missing"
    if end not in (None, "disputed", "unavailable"):
        end = _time(end)
        if end < at or cutoff is not None and end > cutoff:
            raise ValueError("follow-up outside observation interval")
        rework = False if end - at >= horizon else "censored"
    correction = row["correction"]
    if correction is not None:
        _fields(correction, "at", "criterion", "record")
        evidence_alias(correction["record"])
        when = _time(correction["at"])
        if (correction["criterion"] != case["criterion"] or when <= at
                or (cutoff is not None and when > cutoff)):
            raise ValueError("correction outside declared follow-up or wrong criterion")
        if when - at <= horizon:
            rework = True
    return dict(row, defect="missing" if defect is None else defect, rework=rework)


def _count(values):
    total = len(values)
    yes = values.count(True)
    reasons = Counter(v for v in values if type(v) is not bool)
    missing = sum(reasons.values())
    return dict(known=total - missing, unavailable=missing, reasons=dict(reasons), yes=yes,
                fraction=yes / total if total and not missing else None,
                bounds=[yes / total, (yes + missing) / total] if total else None)


def _stratum(eligible, rows):
    defect = _count([r["defect"] for r in rows])
    estimate = eligible * defect["yes"] / len(rows) if defect["fraction"] is not None else None
    result = dict(eligible=eligible, sampled=len(rows), defect=defect, estimated_defects=estimate,
                  rework=_count([r["rework"] for r in rows]))
    for field in ("initial_minutes", "post_review_minutes"):
        values = [r[field] for r in rows if r[field] is not None]
        result[field] = dict(known=len(values), sum=sum(values) if values else None)
    return result


def _compare(group):
    flagged, unflagged = (group[k] for k in STRATA)
    n1, n0 = flagged["eligible"], unflagged["eligible"]
    n = n1 + n0
    estimates = [g["estimated_defects"] for g in (flagged, unflagged) if g["eligible"]]
    group.update(classifiable=n, deliveries=n + sum(group["unclassifiable"].values()),
                 estimated_defects=sum(estimates) if estimates and None not in estimates else None,
                 weighted_random=None, extra_yield=None, weighted_random_bounds=None,
                 extra_yield_bounds=None, comparison_gap=None)
    if not n1 or not n0:
        group["comparison_gap"] = "absent stratum"
        return
    a, b = flagged["rework"], unflagged["rework"]
    lo1, hi1 = a["bounds"]
    lo0, hi0 = b["bounds"]
    group["weighted_random_bounds"] = [(n1 * lo1 + n0 * lo0) / n, (n1 * hi1 + n0 * hi0) / n]
    group["extra_yield_bounds"] = [n0 * (lo1 - hi0) / n, n0 * (hi1 - lo0) / n]
    if not a["unavailable"] and not b["unavailable"]:
        group["weighted_random"] = group["weighted_random_bounds"][0]
        group["extra_yield"] = group["extra_yield_bounds"][0]
    else:
        group["comparison_gap"] = "incomplete follow-up"


def followup(frame, labels, log=None):
    groups, cases, receipt = _draw(frame, log)
    _fields(labels, "format", "receipt", "independent_blind", "labels")
    if log is not None and receipt != labels["receipt"]:
        # Pre-release frame-2 receipts included the full grade menu. Recompute
        # every decision from the same locked ledger before accepting one.
        groups, cases, receipt = _draw(frame, log, fingerprint=digest)
    if labels["format"] != "probe-labels-1" or labels["receipt"] != receipt:
        raise ValueError("labels do not match the sampling frame")
    rows = _index(labels["labels"], "labels", "case")
    if rows.keys() != {case["case"] for case in cases.values()}:
        raise ValueError("retain each selected case exactly once")
    blind = labels["independent_blind"]
    if type(blind) is not bool or (not blind and any(
            any(row.get(k) is not None for k in LABEL) for row in rows.values())):
        raise ValueError("confirm independent blind assessment before using labels")
    outcomes = {d: _outcomes(case, rows[case["case"]]) for d, case in cases.items()}
    for group in groups:
        for state in STRATA:
            eligible, chosen = group[state]
            group[state] = _stratum(eligible, [outcomes[d] for d in chosen])
        _compare(group)
    return dict(format="probe-followup-1", receipt=receipt, independent_blind=blind,
                groups=groups, limits=LIMITS, basis=_basis(log))


def render_key(key):
    heading = f"{len(key['cases'])} sampled. Case  delivery  version  criterion  handoff"
    return "\n".join([key["instructions"], key["basis"], key["receipt"], heading] + [
        "{case}  {delivery}  {version}  {criterion}  {at}".format(**case) for case in key["cases"]])


def _number(value):
    if isinstance(value, list):
        return "[" + ", ".join(map(_number, value)) + "]"
    if isinstance(value, int):
        return str(value)
    return "unavailable" if value is None else f"{value:.6g}"


def _reasons(counts):
    return " ".join(f"{k}={v}" for k, v in counts.items())


def render(report):
    lines = [report["limits"], report["basis"], f"independent_blind={report['independent_blind']}"]
    for g in report["groups"]:
        lines.append(f"{g['family']} period {g['period']}  classifiable={g['classifiable']}/"
                     f"{g['deliveries']}  unclassifiable={sum(g['unclassifiable'].values())} "
                     f"{_reasons(g['unclassifiable'])}".rstrip())
        for name in STRATA:
            s = g[name]
            lines.append(f"  {name}  eligible={s['eligible']}  sampled={s['sampled']}  "
                         f"estimated_defects={_number(s['estimated_defects'])}")
            for outcome in ("defect", "rework"):
                r = s[outcome]
                lines.append(f"    {outcome}  yes={r['yes']}  known={r['known']}  "
                             f"unavailable={r['unavailable']}  fraction={_number(r['fraction'])}  "
                             f"bounds={_number(r['bounds'])}  {_reasons(r['reasons'])}".rstrip())
            lines.append("    " + "  ".join(
                f"{k}={_number(s[k]['sum'])} ({s[k]['known']} known)"
                for k in ("initial_minutes", "post_review_minutes")))
        lines.append(f"  estimated_defects={_number(g['estimated_defects'])}")
        if g["comparison_gap"]:
            lines.append(f"  Comparison unavailable ({g['comparison_gap']})")
        for metric in ("weighted_random", "extra_yield"):
            lines.append(f"  {metric}={_number(g[metric])}  bounds={_number(g[metric + '_bounds'])}")
    return "\n".join(lines)
