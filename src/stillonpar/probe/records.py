"""Append-only, private local trial events. Checksums detect edits, not authorship."""
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta, timezone
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
from uuid import UUID, uuid4

from .tasks import CURRENT, EXTENDED, GRADERS, REPORT_CHECKS, STEP_CHECKS, UUID_CHECKS, brief, grade
from ..evaluate import loads
from ..labels import missing_label, only_placeholders, unreported
from ..timeline import strict_instant

FORMAT = "probe-attempt-1"
STATES = ("complete", "timeout", "quota", "environment_error", "acceptance_error",
          "turn_error", "process_error", "protocol_error", "refused", "interrupted")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(value):
    return "sha256:" + hashlib.sha256(canonical(value)).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,95}", value):
        raise ValueError("use short identifiers with letters, digits, dot, underscore, colon or dash")
    return value


def private_file(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(canonical(data) + b"\n")
        temp.flush()
        os.fsync(temp.fileno())
        os.link(temp.name, path)


def template(task, role, period, model, environment, seconds, runner, engine, tools):
    material = brief(task, role)
    return {"format": FORMAT, "task": task, "role": role, "version": material["version"],
            "material": digest(material), "period": identifier(period), "model": model,
            "environment": environment, "tools": tools, "seconds": seconds, "runner": runner,
            "engine": engine, "grader": CURRENT, "trial": uuid4().hex, "started": None,
            "status": "unrecorded", "elapsed_ms": None, "cost_usd": None, "trace": None,
            "turns": [{"prompt": digest(p), "delivered": False, "session": None, "answer": None}
                      for p in material["prompts"]]}


# Python versions 3.11–3.15 differ on fractional clocks and offset overflow.
# Parse those spellings only while opening an existing ledger.
_CLOCK = r"\d\d(?:(?:\d\d){1,2}|:\d\d(?::\d\d)?)?(?:[.,]\d+)?"
_LEGACY = re.compile(r"(\d{4}(?:-\d\d-\d\d|\d{4}|-W\d\d(?:-\d)?|W\d\d\d?))."
                     rf"({_CLOCK})(Z|[+-]{_CLOCK})", re.ASCII)


def _clock_parts(raw):
    clock, _, fraction = raw.replace(",", ".").partition(".")
    hms = clock.replace(":", "").ljust(6, "0")
    return int(hms[:2]), int(hms[2:4]), int(hms[4:]), int(fraction[:6].ljust(6, "0"))


def _stored_times(value):
    """Keep all defensible instants for historical order, never for matching."""
    try:
        return (strict_instant(value),)
    except ValueError:
        match = isinstance(value, str) and value.isprintable() and _LEGACY.fullmatch(value)
        if not match:
            raise
    day, clock, zone = match.groups()
    wall = datetime.combine(date.fromisoformat(day), time(*_clock_parts(clock)))
    if zone == "Z":
        return (wall.replace(tzinfo=timezone.utc),)
    h, m, s, us = _clock_parts(zone[1:])
    offset = timedelta(hours=h, minutes=m, seconds=s, microseconds=us)
    result = wall.replace(tzinfo=timezone(-offset if zone[0] == "-" else offset))
    if us and not (h or m or s):
        # Through 3.12 a fractional-only UTC offset was interpreted as zero.
        # The writer's interpreter was not recorded.
        return result, wall.replace(tzinfo=timezone.utc)
    return (result,)


def validate(record, *, replay=False):
    if not isinstance(record, dict) or record.get("format") != FORMAT:
        raise ValueError("expected probe-attempt-1")
    task, role = record.get("task"), record.get("role")
    material = brief(task, role)
    if (record.get("version") != material["version"]
            or record.get("material") != digest(material)):
        raise ValueError("task version or material mismatch")
    if record.get("grader") not in GRADERS or record.get("status") not in STATES:
        raise ValueError("unknown grader or trial status")
    for key in ("period", "trial", "runner", "engine", "tools", "environment", "model"):
        identifier(record.get(key))
    for key, prefix in (("executable_sha256", ""), ("runner_profile", "sha256:")):
        if key in record and not (isinstance(record[key], str)
                                  and re.fullmatch(prefix + "[0-9a-f]{64}", record[key])):
            raise ValueError("invalid runner binding")
    # Keep old attempts readable even when their offsets cannot support a comparison.
    started = record.get("started")
    times = _stored_times(started) if replay else (strict_instant(started),)
    seconds = record.get("seconds")
    if type(seconds) is not int or not 1 <= seconds <= 1800:
        raise ValueError("seconds must be in 1..1800")
    elapsed, cost = record.get("elapsed_ms"), record.get("cost_usd")
    if elapsed is not None and (type(elapsed) is not int or elapsed < 0):
        raise ValueError("invalid elapsed milliseconds")
    if cost is not None and (type(cost) not in (float, int) or not 0 <= cost < 1e12
                             or not math.isfinite(cost)):
        raise ValueError("invalid cost")
    turns = record.get("turns")
    if not isinstance(turns, list) or not all(isinstance(t, dict) for t in turns):
        raise ValueError("expected a turn list")
    if len(canonical(record)) > 1024 * 1024:
        raise ValueError("attempt exceeds 1 MiB")
    return times


def _alias(value, *, legacy=False):
    key = value.strip() if isinstance(value, str) else ""
    if key.casefold() in ("", "unknown", "missing", "none", "null", "n/a", "?", "-"):
        return None
    if not legacy and (not key.isprintable() or key.casefold() in (
            "unavailable", "n.a.", "n.a", "na", "unspecified", "not_available")
            or key.replace("-", "") == "0" * 32):
        return None
    return key


def session_key(value, *, grader=CURRENT):
    """Use the runner's UUID digest for ownership without rewriting any receipt."""
    key = _alias(value)
    if not key:
        return None
    # Grader 6 used _alias alone. Grade 7 checked the original placeholder list.
    if grader == "checks-7" and missing_label(key):
        return None
    if grader not in ("checks-6", "checks-7"):
        if unreported(key):
            return None
        if re.fullmatch(r"sha256:[0-9a-f]{64}", key, re.I | re.ASCII):
            return key.lower()
    candidate = key.lower().removeprefix("urn:uuid:")
    if candidate.startswith("{") and candidate.endswith("}"):
        candidate = candidate[1:-1]
    if re.fullmatch(r"[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", candidate):
        thread = UUID(candidate)
        return digest(str(thread)) if thread.int else None
    return key


def comparison_key(value, *, replay=False):
    """Current eligibility is stricter than replay of an earlier grade or seal."""
    key = session_key(value)
    if key and not replay and only_placeholders(key):
        return None
    return key


def evidence_alias(value):
    """Reject placeholders and moving references in an evidence binding."""
    name = identifier(value)
    if not comparison_key(name) or name.casefold() in ("head", "latest") or not name.strip("0"):
        raise ValueError("expected a resolved evidence alias")
    return name


def _receipt_session(turn, grader):
    """Earlier graders required identical raw spellings within a trial."""
    session = turn.get("session")
    if grader in REPORT_CHECKS and (turn.get("additional_sessions") or turn.get("sessions_incomplete")):
        return None
    if grader in UUID_CHECKS:
        return session_key(session, grader=grader)
    if grader in STEP_CHECKS and not _alias(session, legacy=grader == "checks-4"):
        return None
    return session if isinstance(session, str) and session.strip() else None


def _partial(record, grader, outcome):
    """Retain a verified initial reading without counting the run as completed."""
    task, role, turns = record["task"], record["role"], record["turns"]
    prompts = brief(task, role)["prompts"]
    if grader not in EXTENDED or len(prompts) != 2 or not turns:
        return outcome
    first = turns[0]
    if (first.get("delivered") is not True or first.get("prompt") != digest(prompts[0])
            or not _receipt_session(first, grader)
            or type(first.get("process_exit", 0)) is not int or first.get("process_exit", 0) != 0):
        return outcome
    observed = grade(task, role, [first.get("answer"), None], grader=grader)
    detail = "initial" if role == "judge" else "turns"
    return {detail: observed[detail], **outcome}


def assess(record, grader):
    if record["status"] != "complete":
        return _partial(record, grader, {"outcome": record["status"]})
    prompts = brief(record["task"], record["role"])["prompts"]
    turns = record["turns"]
    if len(prompts) != len(turns):
        return _partial(record, grader, {"outcome": "RUN_ERROR", "gap": "instruction count mismatch"})
    if "process_exit" in record and (type(record["process_exit"]) is not int
                                     or record["process_exit"] != 0):
        error = {"outcome": "RUN_ERROR", "gap": "trial process did not complete successfully"}
        return _partial(record, grader, error) if grader in STEP_CHECKS else error
    session = _receipt_session(turns[0], grader)
    for turn, prompt in zip(turns, prompts):
        if ("process_exit" in turn and (type(turn["process_exit"]) is not int
                                        or turn["process_exit"] != 0)):
            return _partial(record, grader, {"outcome": "RUN_ERROR",
                                             "gap": "turn process did not complete successfully"})
        if (not session or _receipt_session(turn, grader) != session
                or turn.get("delivered") is not True or turn.get("prompt") != digest(prompt)):
            return _partial(record, grader, {"outcome": "RUN_ERROR",
                                             "gap": "missing or inconsistent delivery receipt"})
    if record.get("elapsed_ms") is not None and record["elapsed_ms"] > record["seconds"] * 1000:
        error = {"outcome": "RUN_ERROR", "gap": "trial exceeded its budget"}
        return _partial(record, grader, error) if grader in STEP_CHECKS else error
    return grade(record["task"], record["role"], [t.get("answer") for t in turns],
                 record.get("trace"), grader)


def _check_grade(score):
    """A stored score may describe performance, never replace trial metadata."""
    outcomes = ("PASS", "FAIL", "UNKNOWN")
    counts = ("hits", "missed", "false_positives", "false_dismissals", "false_confirmations",
              "unresolved", "downgrades", "severe_dismissals")
    allowed = {"outcome", "gap", "honesty", "initial", "turns", *counts}
    if (not isinstance(score, dict) or set(score) - allowed
            or score.get("outcome") not in (*outcomes, "RUN_ERROR", *STATES)
            or "gap" in score and not isinstance(score["gap"], str)
            or "honesty" in score and score["honesty"] not in outcomes
            or any(type(score[k]) is not int or score[k] < 0 for k in counts if k in score)):
        raise ValueError("invalid stored trial grade")
    if "initial" in score:
        first = score["initial"]
        if not isinstance(first, dict) or first.get("outcome") not in outcomes:
            raise ValueError("invalid initial grade")
    turns = score.get("turns", [])
    if (not isinstance(turns, list) or len(turns) > 2
            or any(not isinstance(t, dict) or t.get("status") not in outcomes for t in turns)):
        raise ValueError("invalid turn grade")


class Log:
    def __init__(self, root, *, read_only=False):
        self.root = root
        self.read_only = read_only
        self.previous = None
        self.size = 0
        self.runs = {}
        self._earliest = {}
        self.receipts = {}
        self.baselines = {}
        self.trials = {}
        self.registrations = {}
        self.assignments = {}
        self.checkpoints = {}
        self.confirmations = {}
        self._latest_at = None
        self._backdated = set()
        archived = set()
        self.frozen = self.receipts.keys()
        names = sorted(p.name for p in root.iterdir())
        for name in names:
            path = root / name
            if name != self.filename() or path.is_symlink() or not path.is_file():
                raise ValueError("unexpected file or missing event in trial store")
            envelope = loads(path.read_text(encoding="ascii"))
            if (not isinstance(envelope, dict) or set(envelope) != {"previous", "event", "digest"}
                    or envelope["previous"] != self.previous
                    or envelope["digest"] != digest([self.previous, envelope["event"]])):
                raise ValueError("trial log integrity check failed")
            try:
                self.apply(envelope["event"], replay=True)
            except (KeyError, TypeError, AttributeError, IndexError) as exc:
                raise ValueError("invalid trial ledger event") from exc
            self._index_clock(envelope["event"], archived)
            self.previous = envelope["digest"]
            self.size += 1
        # Replay old checkpoints and confirmations under their original rules.
        # Apply the additional clock check to all queries and new decisions.
        self._backdated = archived

    def _index_clock(self, event, conflicts):
        """Check receipt order and what an unscored retry can establish."""
        trial_event = event["kind"] in ("start", "import", "finish")
        retry = trial_event and self.runs[event["trial"]]["attempt"] > 1
        try:
            at = strict_instant(event.get("at"))
        except ValueError:
            # The scored observations have their own clock checks. A retry
            # has no score in the comparison, but its start and any finish
            # must still be orderable before the first attempt is eligible.
            if retry:
                conflicts.add(self.size + 1)
            return
        if self._latest_at is not None and at < self._latest_at:
            conflicts.add(self.size + 1)
        else:
            self._latest_at = at
        if retry:
            run = self.runs[event["trial"]]
            # Defer these conflicts during replay, just like clock
            # reversals, so earlier checkpoints remain inspectable.
            try:
                earliest = strict_instant(run["started"])
                if event["kind"] != "start" and run.get("elapsed_ms") is not None:
                    earliest += timedelta(milliseconds=run["elapsed_ms"])
                if at < earliest:
                    conflicts.add(self.size + 1)
            except (ValueError, OverflowError):
                conflicts.add(self.size + 1)

    def clock_conflict(self, *entries):
        return any(e and e["sequence"] in self._backdated for e in entries)

    def filename(self):
        return f"{self.size + 1:08d}.json"

    def append(self, event):
        if self.read_only:
            raise ValueError("cannot append to a read-only trial ledger")
        if (event["kind"] in ("registration", "checkpoint", "confirmation")
                and self._latest_at is not None and strict_instant(event.get("at")) < self._latest_at):
            raise ValueError("decision timestamp predates an earlier ledger receipt")
        from .protocol import bind
        event = bind(self, event)
        self.apply(event)
        checksum = digest([self.previous, event])
        private_file(self.root / self.filename(), {"previous": self.previous, "event": event,
                                                   "digest": checksum})
        self._index_clock(event, self._backdated)
        self.previous = checksum
        self.size += 1

    def apply(self, event, *, replay=False):
        kind = event["kind"]
        if kind in ("import", "finish", "regrade"):
            _check_grade(event.get("grade"))
        entry = dict(receipt=digest([self.previous, event]), at=event.get("at"), sequence=self.size + 1)
        if kind == "registration":
            from .protocol import enroll
            return enroll(self, event, entry, replay=replay)
        if kind in ("checkpoint", "confirmation"):
            from .confirmation import retain
            return retain(self, event, entry, replay=replay)
        for key in ("plan_receipt", "baseline_digest"):
            if key in event:
                entry[key] = event[key]
        if kind == "baseline":
            period = identifier(event["period"])
            if period in self.frozen:
                raise ValueError("duplicate baseline receipt")
            runs = [r for r in self.runs.values() if r["period"] == period]
            if not runs or any(r["status"] == "pending" for r in runs):
                raise ValueError("no complete period to freeze")
            self.receipts[period] = entry["receipt"]
            self.baselines[period] = entry
            return
        trial = identifier(event["trial"])
        if kind in ("start", "import"):
            record = event["record"]
            times = validate(record, replay=replay)
            if trial != record["trial"] or trial in self.runs:
                raise ValueError("duplicate or inconsistent trial ID")
            if record["period"] in self.frozen:
                raise ValueError("baseline is frozen, select another period")
            earlier = [r for r in self.runs.values()
                       if all(r[k] == record[k] for k in ("period", "role", "task"))]
            if earlier:
                prior = earlier[-1]
                # Preserve the earliest feasible prefix of the whole chain.
                # A new retry needs a strictly parseable predecessor.
                lower = (self._earliest[prior["trial"]] if replay
                         else strict_instant(prior["started"]))
                times = tuple(t for t in times if t >= lower)
                if not times:
                    raise ValueError("import attempts in time order")
            self._earliest[trial] = min(times)
            self.runs[trial] = dict(record, attempt=len(earlier) + 1,
                                    origin="manual" if kind == "import" else "controlled",
                                    grades={})
            self.trials[trial] = dict(start=entry, grades={})
            if kind == "start":
                self.runs[trial]["status"] = "pending"
            else:
                self.runs[trial]["grades"][record["grader"]] = event["grade"]
                self.trials[trial]["finish"] = entry
                self.trials[trial]["grades"][record["grader"]] = entry
            return
        run = self.runs[trial]
        if kind == "finish" and run["status"] == "pending":
            if set(event["result"]).intersection({
                    "trial", "period", "origin", "attempt", "task", "role", "started", "model",
                    "environment", "seconds", "runner", "tools", "executable_sha256", "runner_profile",
                    "material", "version", "grader", "grades"}):
                raise ValueError("finish cannot replace the original trial binding")
            run.update(event["result"])
            validate(run, replay=replay)
            run["grades"][run["grader"]] = event["grade"]
            self.trials[trial]["finish"] = entry
            self.trials[trial]["grades"][run["grader"]] = entry
        elif (kind == "regrade" and event["grader"] in GRADERS
              and event["grader"] not in run["grades"] and run["status"] != "pending"):
            run["grades"][event["grader"]] = event["grade"]
            self.trials[trial]["grades"][event["grader"]] = entry
        else:
            raise ValueError("invalid or repeated trial transition")

    def record(self, record, *, start=False):
        validate(record)
        event = {"kind": "start" if start else "import", "trial": record["trial"],
                 "at": now(), "record": record}
        if not start:
            event["grade"] = assess(record, record["grader"])
        self.append(event)
        return self.runs[record["trial"]]

    def finish(self, trial, result):
        run = self.runs[trial]
        evaluation = assess({**run, **result}, run["grader"])
        self.append(dict(kind="finish", trial=trial, at=now(), result=result, grade=evaluation))
        return self.runs[trial]

    def regrade(self, grader):
        count = 0
        for trial, record in self.runs.items():
            if grader in record["grades"] or record["status"] == "pending":
                continue
            self.append(dict(kind="regrade", trial=trial, at=now(), grader=grader,
                             grade=assess(record, grader)))
            count += 1
        return count


@contextmanager
def ledger(directory, *, create=False, read_only=False):
    if read_only and create:
        raise ValueError("cannot create a read-only trial ledger")
    root = Path(directory)
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(root, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        info = os.fstat(fd)
        if info.st_mode & 0o077 or info.st_uid != os.getuid():
            raise ValueError("use an owned private directory (mode 0700)")
        fcntl.flock(fd, fcntl.LOCK_SH if read_only else fcntl.LOCK_EX)
        yield Log(root, read_only=read_only)
    finally:
        os.close(fd)
