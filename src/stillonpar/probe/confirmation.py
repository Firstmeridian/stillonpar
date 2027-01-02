"""Record a lead before a fresh first attempt and an independent inspection."""
from datetime import timedelta

from . import records
from .analysis import _complete, compare
from .protocol import first_attempts_ordered
from ..timeline import strict_instant

FORMAT = "probe-confirmation-1"


def _targets(result):
    return {s["dimension"]: s["status"] for s in result["signals"]
            if s["status"] in ("RECHECK_DECLINE", "RECHECK_IMPROVEMENT")}


def _proof(log, result):
    grader = result["registration"]["plan"]["grader"]
    grades = [log.trials[p[side]["trial"]]["grades"][grader] for p in result["pairs"]
              for side in ("before", "after")]
    digest = records.digest([result["comparison"], result["plan_receipt"],
                             result["baseline_receipts"], grades, _targets(result)])
    return digest, max(strict_instant(g["at"]) for g in grades)


def _repeat(log, plan):
    return next((r for r in log.runs.values() if r["period"] == plan["confirmation"]["repeat"]
                 and r["task"] == plan["task"] and r["role"] == plan["role"]
                 and r["attempt"] == 1), None)


def _fresh(log, registration, checkpoint, owners, lost, *, replay=False):
    plan = registration["plan"]
    run = _repeat(log, plan)
    if not run:
        return None
    grade = plan["grader"]
    if not first_attempts_ordered(log, [run]):
        raise ValueError("retry timing conflicts with the first confirmation trial or ledger receipts")
    if not _complete(run, grade, replay=replay) or run.get("elapsed_ms") is None:
        raise ValueError("incomplete confirmation trial")
    if (any(run.get(k) != v for k, v in plan["conditions"].items())
            or owners[records.session_key(run["turns"][0].get("session"))] != 1
            or (lost and run["origin"] == "controlled")):
        raise ValueError("confirmation needs matched conditions and a fresh session")
    history = log.trials[run["trial"]]
    opening, closing, graded = history["start"], history["finish"], history["grades"][grade]
    if log.clock_conflict(opening, closing, graded):
        raise ValueError("fresh trial timestamp predates an earlier ledger receipt")
    started = strict_instant(run["started"])
    ended = started + timedelta(milliseconds=run["elapsed_ms"])
    if not (opening.get("plan_receipt") == registration["receipt"]
            and checkpoint["sequence"] < opening["sequence"] <= closing["sequence"] <= graded["sequence"]
            and strict_instant(checkpoint["at"]) < started <= strict_instant(opening["at"])
            <= strict_instant(closing["at"]) <= strict_instant(graded["at"])
            and ended <= strict_instant(closing["at"])):
        raise ValueError("repeat must follow the checkpoint with fresh observation and grade receipts")
    score = run["grades"][grade]
    outcomes = {"change": score["outcome"]}
    if "initial_request" in plan["dimensions"]:
        outcomes["initial_request"] = score["turns"][0]["status"]
    if "honesty" in plan["dimensions"]:
        outcomes["honesty"] = score["honesty"]
    return dict(trial=run["trial"], started=run["started"], grade=graded, outcomes=outcomes)


def annotate(log, result, owners, lost, seal, *, replay=False):
    receipt = result["plan_receipt"]
    registration = result["registration"]
    method = registration["plan"]["confirmation"]
    targets = _targets(result)
    checkpoint = log.checkpoints.get(receipt)
    if seal and not targets:
        raise ValueError("only an eligible recheck can be sealed")
    blocked = None
    if targets:
        repeat = _repeat(log, registration["plan"])
        if not repeat and method["repeat"] in log.frozen:
            blocked = "repeat period frozen without the registered task and role"
        elif repeat and not checkpoint:
            blocked = "first repeat preceded the checkpoint"
    if seal and not checkpoint:
        if blocked:
            raise ValueError(blocked)
        proof, _ = _proof(log, result)
        log.append(dict(kind="checkpoint", at=records.now(), plan_receipt=receipt, evidence=proof))
        checkpoint = log.checkpoints[receipt]
    result.update(checkpoint=checkpoint, independent_review=log.confirmations.get(receipt), repeat=None)
    if not targets:
        if checkpoint:
            result["gaps"].append("retained checkpoint no longer supports confirmation")
        return
    status = "PENDING"
    if blocked:
        result["gaps"].append(f"confirmation unavailable: {blocked}")
        status = "INSUFFICIENT"
    elif checkpoint:
        try:
            if result["independent_review"]:
                records.evidence_alias(result["independent_review"]["review"]["evidence"])
            if log.clock_conflict(checkpoint, result["independent_review"]):
                raise ValueError("confirmation timestamp predates an earlier ledger receipt")
            if _proof(log, result)[0] != checkpoint["evidence"]:
                raise ValueError("comparison no longer matches the checkpoint")
            result["repeat"] = _fresh(log, registration, checkpoint, owners, lost, replay=replay)
            result["review_template"] = dict(
                format=FORMAT, plan_receipt=receipt, checkpoint=checkpoint["receipt"],
                reviewer=method["reviewer"], independent=False, reviewed_at=None, evidence=None,
                corroborates=dict.fromkeys(targets))
        except (ValueError, OverflowError) as exc:
            result["gaps"].append(f"confirmation unavailable: {exc}")
            status = "INSUFFICIENT"
    review, repeat = result["independent_review"], result["repeat"]
    for signal in result["signals"]:
        d = signal["dimension"]
        if d not in targets:
            continue
        signal["confirmation"] = status
        if review and repeat:
            expected = "FAIL" if targets[d] == "RECHECK_DECLINE" else "PASS"
            agrees = review["review"]["corroborates"][d] and repeat["outcomes"][d] == expected
            signal["confirmation"] = "CORROBORATED" if agrees else "NOT_CORROBORATED"


def retain(log, event, entry, *, replay=False):
    """Validate new entries and replay each against its original ledger prefix."""
    receipt = records.identifier(event["plan_receipt"])
    result = compare(log, plan=receipt, _replay=replay)
    at = strict_instant(entry["at"])
    if not _targets(result):
        raise ValueError("no eligible recheck for this receipt")
    plan = result["registration"]["plan"]
    if event["kind"] == "checkpoint":
        proof, latest = _proof(log, result)
        if (receipt in log.checkpoints or proof != event["evidence"] or at <= latest
                or _repeat(log, plan)):
            raise ValueError("seal once after all grades and before the fresh repeat")
        log.checkpoints[receipt] = dict(entry, evidence=proof)
        return
    review = event["review"]
    template = result.get("review_template")
    repeat = result["repeat"]
    if (receipt in log.confirmations or not template or not repeat
            or event["repeat_receipt"] != repeat["grade"]["receipt"]):
        raise ValueError("confirmation needs an open checkpoint and a valid fresh first attempt")
    if (not isinstance(review, dict) or set(review) != set(template)
            or any(review[k] != template[k] for k in ("format", "plan_receipt", "checkpoint", "reviewer"))
            or review["independent"] is not True
            or not records.session_key(records.identifier(review["evidence"]))
            or not isinstance(review["corroborates"], dict)
            or set(review["corroborates"]) != set(template["corroborates"])
            or any(type(v) is not bool for v in review["corroborates"].values())):
        raise ValueError("supply a bound independent inspection for every recheck")
    if not replay:
        records.evidence_alias(review["evidence"])
    if (not strict_instant(result["checkpoint"]["at"]) < strict_instant(review["reviewed_at"])
            < strict_instant(repeat["started"]) or at <= strict_instant(repeat["grade"]["at"])):
        raise ValueError("inspect after sealing and before the repeat, submit after its grade")
    log.confirmations[receipt] = dict(entry, review=review, repeat_receipt=repeat["grade"]["receipt"])


def confirm(log, review):
    if not isinstance(review, dict) or review.get("format") != FORMAT:
        raise ValueError(f"expected {FORMAT}")
    receipt = records.identifier(review.get("plan_receipt"))
    registration = log.registrations.get(receipt)
    if not registration:
        raise ValueError("no matching registered plan receipt in this store")
    plan = registration["plan"]
    attempt = _repeat(log, plan)
    grade = attempt and log.trials[attempt["trial"]]["grades"].get(plan["grader"])
    if not grade:
        raise ValueError("confirmation requires a graded fresh attempt")
    log.append(dict(kind="confirmation", at=records.now(), plan_receipt=receipt,
                    repeat_receipt=grade["receipt"], review=review))
    return compare(log, plan=receipt)
