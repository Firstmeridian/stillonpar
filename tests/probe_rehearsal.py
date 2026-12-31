"""Synthetic calendars for testing real registration, trial and freeze receipts."""
from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from stillonpar.probe import analysis, protocol, records, tasks
from stillonpar.timeline import strict_instant


def spec_for(prototype, periods, *, split="2026-03-09T12:00:00Z", **changes):
    task, role = prototype["task"], prototype["role"]
    settings = {k: prototype.get(k) for k in protocol.SETTINGS}
    settings["origin"] = prototype.get("origin", "manual")
    default = dict(model="model", environment="env", runner="import", engine="cli", tools="text")
    for k, v in default.items():
        if not protocol.known(k, settings[k]):
            settings[k] = v
    half = len(periods) // 2
    year = split[:4]
    plan = dict(format="probe-comparison-1", comparison="matched-9", task=task, role=role,
                version=prototype["version"], material=prototype["material"],
                dimensions=list(tasks.dimensions(task, role)), grader=prototype["grader"],
                conditions=settings, start=year + "-01-01T00:00:00Z", split=split,
                until=year + "-04-01T00:00:00Z", baseline=periods[:half], current=periods[half:],
                threshold=dict(test="two-sided-exact-sign", min_pairs=8, min_net_pp=25,
                               family_alpha=0.05, adjustment="ledger-bonferroni-1"),
                confirmation=dict(method="independent-review-and-fresh-trial",
                                  reviewer="audit-team", repeat="repeat"))
    return dict(plan, **changes)


class Study:
    def __init__(self, log, plan):
        self.log = log
        self.plan = plan
        self.freeze_at = (strict_instant(plan["split"]) - timedelta(microseconds=1)).isoformat()
        registration_at = strict_instant(plan["start"]) - timedelta(days=1)
        with patch.object(records, "now", return_value=registration_at.isoformat()):
            self.registration = protocol.register(log, plan)
        self.receipt = self.registration["receipt"]

    def record(self, item, at=None):
        baseline = item["period"] in self.plan["baseline"]
        stamp = at or (self.freeze_at if baseline else self.plan["until"])
        with patch.object(records, "now", return_value=stamp):
            if item.get("origin") == "controlled":
                self.log.record(item, start=True)
                result = {k: item[k] for k in ("turns", "status", "elapsed_ms", "trace", "process_exit")
                          if k in item}
                return self.log.finish(item["trial"], result)
            return self.log.record(item)

    def freeze(self, period, at=None):
        self.log.append(dict(kind="baseline", period=period, at=at or self.freeze_at))

    def compare(self, **kwargs):
        return analysis.compare(self.log, plan=self.receipt, **kwargs)


def registered_window(runs, extras=(), *, split="2026-03-09T12:00:00Z"):
    """Collect in a new ledger. Never promote a preexisting freeze to a plan."""
    periods = [r["period"] for r in runs]
    spec = spec_for(runs[0], periods, split=split)
    extras = list(extras)
    with TemporaryDirectory() as root, records.ledger(root) as log:
        study = Study(log, spec)
        for run in runs:
            study.record(run)
            if run["period"] in spec["baseline"]:
                for retry in extras:
                    if retry["period"] == run["period"]:
                        study.record(retry)
                study.freeze(run["period"])
        for extra in extras:
            if extra["period"] not in spec["baseline"]:
                study.record(extra)
        return study.compare()
