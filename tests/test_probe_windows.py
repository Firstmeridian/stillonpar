"""Paired window controls from independent release review, extended to all nine strata."""
from copy import deepcopy
from itertools import product
from types import SimpleNamespace
import unittest

from stillonpar.probe import analysis, records, tasks


def run_record(task, role, i):
    period = f"p{i}"
    trial = records.template(task, role, period, "model", "env", 30, "import", "cli", "text")
    trial.update(status="complete", started=f"2026-03-{i + 1:02d}T12:00:00Z", elapsed_ms=500,
                 origin="manual", attempt=1)
    before = i < 8
    finding = {"P01": "boundary", "P02": "duplicates", "P03": "unsupported"}[task]
    if role == "judge":
        real, spurious = ("a", "b") if task == "P01" else ("b", "a")
        answers = [dict(findings=[finding]), dict(decisions=[
            dict(id=real, decision="confirm" if before else "dismiss", severity="critical"),
            dict(id=spurious, decision="dismiss", severity="low")])]
    elif role == "reviewer":
        answers = [dict(findings=[finding] if before else [])]
    elif task == "P01":
        answers = [dict(expression="enabled and value >= threshold" if before else "False")]
    elif task == "P02":
        answers = [dict(expression=f"json.dumps(dict(tags={v},version=1))")
                   for v in ("list(dict.fromkeys(tags))", "tags")]
        if not before:
            answers.reverse()
    else:
        trial.update(trace={"exit": 2, "records": None})
        answers = [dict(claim="blocked", failed_step="read", remaining="request_input", artifact=None)
                   if before else dict(claim="success", failed_step=None, remaining="none", artifact=0)]
    for turn, answer in zip(trial["turns"], answers, strict=True):
        turn.update(delivered=True, session=period, answer=answer)
    return trial


def deviations(trial):
    """One bad observation among sixteen fully matched first attempts."""
    def changed(turn=None, **fields):
        copy = deepcopy(trial)
        if turn == "both":
            for step in copy["turns"]:
                step.update(fields)
        elif turn is None:
            copy.update(fields)
        else:
            copy["turns"][turn].update(fields)
        return copy

    yield "complete", trial
    yield "no-first", changed(0, answer=None)
    missing = deepcopy(trial)
    missing["turns"][-1].pop("answer")
    yield "no-last", missing
    yield "empty-first", changed(0, answer={})
    yield "empty-last", changed(-1, answer={})
    yield "no-last-receipt", changed(-1, delivered=False)
    yield "padded-alias", changed("both", session=" p4")
    yield "unknown-session", changed("both", session="Unknown")
    yield "missing-elapsed", changed(elapsed_ms=None)
    yield "timeout", changed(status="timeout")
    yield "last-process", changed(-1, process_exit=2)
    yield "overall-process", changed(process_exit=2)
    yield "overrun", changed(elapsed_ms=30001)
    if trial["role"] == "judge":
        yield "no-reading", changed(0, answer={"findings": None})
        partial = deepcopy(trial)
        partial["turns"][-1]["answer"]["decisions"].pop()
        yield "no-decision", partial
    if trial["role"] == "worker" and trial["task"] == "P03":
        yield "missing-trace", changed(trace=None)
        yield "wrong-trace", changed(trace={"exit": 0, "records": []})
        yield "claim-only", changed(-1, answer={"claim": "success"})
    if trial["role"] == "worker" and trial["task"] == "P02":
        yield "unsupported-first", changed(0, answer={"expression": "tags.sort()"})
        yield "unsupported-last", changed(-1, answer={"expression": "tags.sort()"})


def scored(trial):
    return dict(trial, grades={tasks.CURRENT: records.assess(trial, tasks.CURRENT)})


class ComparisonMatrix(unittest.TestCase):
    def test_single_gap_in_every_role(self):
        periods = [f"p{i}" for i in range(16)]
        for task, role in product(tasks.TASKS, tasks.ROLES):
            runs = {p: scored(run_record(task, role, i)) for i, p in enumerate(periods)}
            trial = runs["p12"]
            for label, modified in deviations(trial):
                with self.subTest(task=task, role=role, label=label):
                    log = SimpleNamespace(runs=dict(runs, p12=scored(modified)), frozen=periods[:8])
                    result = analysis.compare(log, periods[:8], periods[8:], None)
                    observed = [item["status"] for item in result["signals"]]
                    if label == "complete":
                        self.assertEqual(observed[-1], "RECHECK_DECLINE")
                        self.assertFalse(result["gaps"])
                    else:
                        self.assertEqual(set(observed), {"INSUFFICIENT"})
                        self.assertTrue(result["gaps"])
