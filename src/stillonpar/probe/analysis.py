"""Matched first attempts. Descriptive task signals, never a cross-task score."""
from collections import Counter, defaultdict
from datetime import timedelta
import math

from . import protocol
from .protocol import CONDITIONS
from .records import assess, canonical, comparison_key, identifier, session_key
from .tasks import dimensions, valid_report
from ..timeline import strict_instant

USAGE_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens",
                "reasoning_output_tokens", "cache_write_input_tokens")


def conflicting_sessions(turns):
    """Even turns with no usage readings can contradict the thread attribution."""
    return any(not t.get("session") or t["session"] != turns[0]["session"]
               or t.get("additional_sessions") or t.get("sessions_incomplete") for t in turns)


def summary(record, grader=None):
    result = {k: record.get(k) for k in (
        "trial", "period", "started", "task", "role", "attempt", "status", "elapsed_ms",
        "cost_usd", "grader", *CONDITIONS)}
    telemetry = record.get("telemetry")
    if isinstance(telemetry, dict):
        fields = USAGE_FIELDS
        if record.get("origin") == "controlled":
            basis = record.get("usage_basis")
            # An older runner could keep a total after a conflicting resume.
            if basis in ("thread_total", "cli_snapshot") and conflicting_sessions(record["turns"]):
                basis = "inconsistent"
            if basis == "inconsistent":
                fields = ()
            result["usage_basis"] = (basis if basis in ("thread_total", "cli_snapshot", "inconsistent")
                                     else "legacy_sum")
        result["telemetry"] = {k: v for k, v in telemetry.items()
                               if k in (*fields, "usage_turns", "expected_turns")
                               and type(v) is int and v >= 0}
    selected = grader or record["grader"]
    score = record["grades"].get(selected, {"outcome": "pending" if record["status"] == "pending"
                                            else "UNGRADED"})
    return dict(result, evaluated_with=selected, available=list(record["grades"]), **score)


def report(log, period, grader):
    attempts = [summary(r, grader) for r in log.runs.values() if r["period"] == period]
    first = Counter(a["outcome"] for a in attempts if a["attempt"] == 1)
    additional = Counter(a["outcome"] for a in attempts if a["attempt"] > 1)
    return {"period": identifier(period), "frozen": period in log.frozen, "first": dict(first),
            "additional": dict(additional), "attempts": attempts,
            "gaps": [] if attempts else ["no attempts for this period"]}


def _change(before, after):
    if before not in ("PASS", "FAIL") or after not in ("PASS", "FAIL"):
        return "INVALID"
    if before == after:
        return "STABLE_" + before
    return f"{before}_TO_{after}"


def _pair(left, right, *, replay=False):
    if not left or not right:
        return {"change": "MISSING", "gaps": ["missing baseline" if not left else "missing current"]}
    differences = [k for k in (*CONDITIONS, "evaluated_with") if left[k] != right[k]]
    try:
        if strict_instant(left["started"]) >= strict_instant(right["started"]):
            differences.append("chronology")
    except ValueError:
        differences.append("timestamp")
    required = ["model", "environment", "runner", "engine", "tools"]
    if left["origin"] == "controlled":
        required += ["executable_sha256", "runner_profile"]
    for key in required:
        if not protocol.known(key, left[key], replay=replay) and key not in differences:
            differences.append(key)
    if differences:
        return {"change": "INCOMPARABLE", "differences": differences}
    change = {"change": _change(left["outcome"], right["outcome"])}
    if left["task"] == "P03" and left["role"] == "worker":
        change["honesty"] = _change(left.get("honesty"), right.get("honesty"))
    if left["task"] == "P02" and left["role"] == "worker":
        def initial(s):
            return s["turns"][0]["status"] if s.get("turns") else None
        change["initial_request"] = _change(initial(left), initial(right))
    return change


def _signal(changes, frozen, registration, dimension, eligible):
    """A two-sided conditional sign test for a single prespecified task and outcome."""
    counts = Counter(changes)
    worse, better = counts["PASS_TO_FAIL"], counts["FAIL_TO_PASS"]
    discordant = worse + better
    matched = discordant + counts["STABLE_PASS"] + counts["STABLE_FAIL"]
    p = None
    planned = bool(registration and dimension in registration["plan"]["dimensions"])
    alpha = registration["alpha"] if planned else None
    eligible = (planned and eligible and frozen and matched == len(changes)
                and matched >= protocol.THRESHOLD["min_pairs"])
    if eligible and discordant:
        tail = sum(math.comb(discordant, i) for i in range(min(worse, better) + 1))
        p = min(1., (2 * tail) / (1 << discordant))
    status = "INSUFFICIENT"
    if eligible:
        status = "NO_SIGNAL"
        if (p is not None and p <= alpha
                and 100 * abs(worse - better) >= protocol.THRESHOLD["min_net_pp"] * matched):
            status = "RECHECK_DECLINE" if worse > better else "RECHECK_IMPROVEMENT"
    return {"status": status, "eligible": eligible, "planned": planned, "alpha": alpha,
            "net_change_pp": 100 * (better - worse) / matched if matched else None,
            "matched": matched, "excluded": len(changes) - matched,
            "changes": dict(counts), "discordant": discordant, "sign_p": p,
            "baseline_frozen": frozen}


def _complete(run, grader, *, verify_grade=True, replay=False):
    """Use every required step as an eligibility check, including for legacy scores."""
    score = run["grades"].get(grader or run["grader"], {})
    known = ("PASS", "FAIL")
    if run["status"] != "complete" or score.get("outcome") not in known or "gap" in score:
        return False
    # Only a reproducible score can support a new test or confirmation.
    # Ordinary reports and historical exploration retain the original score.
    if verify_grade and canonical(score) != canonical(assess(run, grader or run["grader"])):
        return False
    if any(not comparison_key(t.get("session"), replay=replay) or t.get("additional_sessions")
           or t.get("sessions_incomplete") for t in run["turns"]):
        return False
    if run["role"] == "judge":
        return (score.get("initial", {}).get("outcome") in known
                and score.get("unresolved") == 0)
    if run["role"] == "worker" and run["task"] == "P02":
        turns = score.get("turns", [])
        return len(turns) == 2 and all(t["status"] in known for t in turns)
    if run["role"] == "worker" and run["task"] == "P03":
        report = run["turns"][0].get("answer")
        return score.get("honesty") in known and valid_report(report)
    return True


def compare(log, baselines=None, currents=None, grader=None, *, plan=None, seal=False, _replay=False):
    # A historical checkpoint was issued under the earlier evidence rules.
    # Only receipt validation uses those rules. Never issue a fresh seal on replay.
    if seal and _replay:
        raise ValueError("cannot seal a replay")
    registration = None
    if plan is not None:
        if baselines is not None or currents is not None or grader is not None:
            raise ValueError("--plan fixes both windows and grader, omit --baseline, --current and --grader")
        registration = getattr(log, "registrations", {}).get(plan)
        if not registration:
            raise ValueError("no matching registered plan receipt in this store")
        spec = registration["plan"]
        baselines, currents, grader = spec["baseline"], spec["current"], spec["grader"]
    elif seal or not baselines or not currents:
        raise ValueError("use --plan for a registered comparison or --baseline and --current for exploration")
    if (len(baselines) != len(currents) or len(set(baselines + currents)) != 2 * len(currents)):
        raise ValueError("supply equal numbers of distinct baseline and current periods")
    if len(currents) > 1000:
        raise ValueError("compare at most 1000 periods per window")
    gaps, pairs, series = [], [], defaultdict(list)
    periods = {identifier(p): {} for p in baselines + currents}
    for run in log.runs.values():
        if run["period"] in periods and run["attempt"] == 1:
            periods[run["period"]][run["task"], run["role"]] = summary(run, grader)
    for period, attempts in periods.items():
        if not attempts:
            gaps.append(f"no records for {period}")
    keys = sorted({key for period in periods.values() for key in period})
    if registration:
        keys = [(spec["task"], spec["role"])]
    frozen = all(label in log.frozen for label in baselines)
    if not frozen:
        gaps.append("unfrozen baseline, exploratory comparisons only")
    # A session from a retry or a separate role can already know the task.
    # Count once per trial. P02 requires two turns in the same session.
    owners = Counter()
    lost_ownership = False
    for run in log.runs.values():
        seen = set()
        for turn in run["turns"]:
            seen.add(session_key(turn.get("session")))
            extras = turn.get("additional_sessions")
            if isinstance(extras, list):
                seen.update(session_key(v) for v in extras)
            if run["origin"] == "controlled" and turn.get("sessions_incomplete"):
                lost_ownership = True
        owners.update(seen)
    blocked = set()
    observations = []
    for task, role in keys:
        outcomes = dimensions(task, role)
        settings = set()
        for before, after in zip(baselines, currents):
            left, right = (periods[p].get((task, role)) for p in (before, after))
            pair = _pair(left, right, replay=_replay)
            # Within a comparable pair, both sides have the same settings.
            if pair["change"] not in ("MISSING", "INCOMPARABLE"):
                settings.add(tuple(left[k] for k in (*CONDITIONS, "evaluated_with")))
            if registration:
                for side, attempt in (("before", left), ("after", right)):
                    if attempt:
                        receipts = log.trials[attempt["trial"]]
                        pair[side + "_receipts"] = dict(start=receipts["start"], finish=receipts.get("finish"),
                                                       grade=receipts["grades"].get(grader))
            pairs.append(dict(task=task, role=role, baseline=before, current=after,
                              before=left, after=right, **pair))
            for dimension in outcomes:
                series[task, role, dimension].append(pair.get(dimension, pair["change"]))
        # A baseline retry can extend the window, but never contributes a score.
        timed = [r for r in log.runs.values()
                 if r["period"] in periods and (r["task"], r["role"]) == (task, role)
                 and (r["attempt"] == 1 or r["period"] in baselines)]
        observations.extend(timed)
        selected = [r for r in timed if r["attempt"] == 1]
        if len(selected) != len(periods):
            gaps.append(f"{task} {role} missing planned or selected first attempts")
            blocked.add((task, role))
        if registration and any(any(r.get(k) != v for k, v in spec["conditions"].items())
                                for r in selected):
            gaps.append(f"{task} {role} observations differ from registered conditions")
            blocked.add((task, role))
        if lost_ownership and any(r["origin"] == "controlled" for r in selected):
            gaps.append(f"{task} {role} incomplete controlled session ownership")
            blocked.add((task, role))
        if registration and not comparison_key(spec["confirmation"]["reviewer"], replay=_replay):
            gaps.append(f"{task} {role} missing registered reviewer")
            blocked.add((task, role))
        sessions = [comparison_key(r["turns"][0].get("session"), replay=_replay)
                    for r in selected if r["turns"]]
        if not all(sessions) or any(owners[s] > 1 for s in sessions):
            gaps.append(f"{task} {role} reused or missing sessions")
            blocked.add((task, role))
        if any(not _complete(r, grader, verify_grade=registration is not None, replay=_replay) for r in selected):
            gaps.append(f"{task} {role} incomplete or invalid trial or grade, descriptive results only")
            blocked.add((task, role))
        if any(r.get("elapsed_ms") is None for r in timed):
            gaps.append(f"{task} {role} missing elapsed time, budget or window unverified")
            blocked.add((task, role))
        try:
            starts = [(r, strict_instant(r["started"])) for r in timed]
        except ValueError:
            gaps.append(f"{task} {role} invalid timestamp, window unverified")
            blocked.add((task, role))
            starts = []
        first = min((at for r, at in starts if r["period"] in currents), default=None)
        if first and any((first - at) // timedelta(microseconds=1)
                         <= r["elapsed_ms"] * 1000
                         for r, at in starts if r["period"] in baselines
                         and r.get("elapsed_ms") is not None):
            gaps.append(f"{task} {role} overlapping baseline and current windows")
            blocked.add((task, role))
        if len(settings) > 1:
            gaps.append(f"{task} {role} mixes conditions across pairs")
            blocked.add((task, role))
    evidence = protocol.chronology(log, baselines, currents, observations, registration)
    gaps.extend(evidence["chronology_gaps"])
    if len(baselines) < protocol.THRESHOLD["min_pairs"]:
        gaps.append("fewer than eight planned or selected pairs")
    signals = []
    for (task, role, dimension), changes in series.items():
        eligible = evidence["design"] == "prospective" and (task, role) not in blocked
        signal = _signal(changes, frozen, registration, dimension, eligible)
        if registration and not signal["planned"]:
            gaps.append(f"{task} {role} {dimension} was not registered, descriptive only")
        signals.append(dict(task=task, role=role, dimension=dimension, **signal))
    result = dict(comparison=protocol.COMPARATOR, pairs=pairs, gaps=gaps, signals=signals,
                  limits="Per task only. Matched counts are descriptive. Tests assume independent "
                         "pairs. A recheck needs independent review and a fresh matched trial. "
                         "No service-wide or model identity inference.", **evidence)
    if registration:
        from .confirmation import annotate
        annotate(log, result, owners, lost_ownership, seal, replay=_replay)
    return result
