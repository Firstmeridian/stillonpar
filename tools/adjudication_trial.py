"""Offline two-pass adjudication pilot. Never calls an agent or executes subject code."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sys

SOURCE = Path(__file__).resolve().parents[1] / "acceptance/adjudication"
SEED = "20261229"
CASES = ("A", "B")
MODEL_ARMS = ("G3", "S")
LEVELS = "LMHK"
CAPS = {"calls": 2, "input_tokens": 24000, "output_tokens": 4000, "elapsed": 600}
MEASURES = ("input_tokens", "output_tokens", "elapsed", "charge_usd", "review_minutes")
STATES = ("ok", "timeout", "declined", "error")
TRIALS = [f"{c}-{a}" for c in CASES for a in MODEL_ARMS]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def parse(raw):
    obj = json.loads(raw, object_pairs_hook=unique)
    check(isinstance(obj, dict), "expected a JSON object")
    return obj


def read(path):
    check(path.is_file() and not path.is_symlink(), "missing regular study file")
    return parse(path.read_text(encoding="utf-8"))


def load(name):
    return read(SOURCE / (name + ".json"))


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def digest(data):
    return sha(compact(data))


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(compact(data) + "\n")


def key(item):
    # All claims in this pilot assert a violation for exactly one stated input.
    return item["clause"], item["test"], item["field"]


def dedup(subject):
    queue = defaultdict(list)
    for candidate in subject["slate"]:
        queue[key(candidate)].append(candidate["id"])
    return list(queue.values())


def program(subject, observations):
    """Compare only directly bound, independent fixture observations. No answer key."""
    result = {}
    for claim in subject["slate"]:
        matches = [o for o in observations if key(o) == key(claim)
                   and all(o[f] == subject["subject"][f] for f in ("version", "rules"))
                   and "expected" in o and "observed" in o]
        if len(matches) != 1:
            row = ["?", None, "missing or ambiguous exact check"]
        else:
            obs, = matches
            same = compact(obs["observed"]) == compact(obs["expected"])
            row = ["X" if same else claim["severity"], obs["id"],
                   "matches exact expectation" if same else "differs from exact expectation"]
        result[claim["id"]] = row
    return result


def prompt(trial, phase):
    case, arm = trial.split("-")
    item = load("subjects")[case]
    packet = {
        "limits": CAPS,
        "task": "Independent synthetic code review. No tools, files, web, memory retrieval, "
                "code execution, collaboration or extra requests. Use only these two messages "
                "in one session. Limits are totals across both passes (elapsed in seconds). "
                "Reply with one compact JSON object only. Copy this pass's id.",
    }
    if phase == 1:
        packet["subject"] = item["subject"]
        packet["task"] += (
            ' First pass: return {"id":"...","notes":"..."} only. In at most 80 words cite '
            'one or more literal line IDs like L2. Describe the requirements, behavior and gaps. '
            'Do not adjudicate yet. End your turn and await pass two.'
        )
    else:
        packet["task"] += (
            ' Final pass: use your first notes and the same delivery. Return '
            '{"id":"...","rows":[["claim ID","code","source ID","reason"],...]} '
            'with exactly one row per raw claim, including repetitions. Confirm a violation '
            'using L minor, M material with workaround, H required behavior blocked or significant '
            'loss/disclosure, K irreversible harm. X dismisses, ? requests missing evidence, '
            '! marks conflicting rules. Use one exact source ID such as L2 or O1 or R1. '
            'Give a checkable reason (5+ characters, at most 20 words). '
            'Cite counterevidence for X or a downgrade.'
        )
    if phase == 2 or arm == "S":
        packet["slate"] = sorted(item["slate"], key=lambda c: sha(SEED + case + c["id"]))
        packet["observations"] = load("checks")[case]
        packet["task"] += (
            " Each anonymous claim alleges a violation on its exact test. Treat challenges "
            "as arguments, and synthetic observations as evidence limited to their test."
        )
    packet["id"] = digest([trial, phase, packet])[:16]
    return packet


def plan():
    subjects, labels = load("subjects"), load("reference")
    for case in CASES:
        raw = [c["id"] for c in subjects[case]["slate"]]
        ids = [i for u in labels[case]["units"] for i in u["ids"]]
        check(sorted(ids) == sorted(raw) and len(set(raw)) == len(raw), "invalid reference mapping")
    order = [f"{c}-{a}" for c in CASES for a in sorted(MODEL_ARMS, key=lambda m: sha(SEED + c + m))]
    return {
        "format": "adjudication-pilot-1", "seed": SEED, "limits": CAPS, "order": order,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "inputs": {key: digest(load(key)) for key in ("subjects", "checks", "reference")},
        "prompts": {f"{t}-{k}": digest(prompt(t, k)) for t in TRIALS for k in (1, 2)},
    }


def prepare(root, frozen):
    root.mkdir(mode=0o700)
    (root / "prompts").mkdir(mode=0o700)
    (root / "responses").mkdir(mode=0o700)
    save(root / "plan.json", frozen)
    for trial in frozen["order"]:
        save(root / "prompts" / f"{trial}-1.json", prompt(trial, 1))
    return frozen


def answer(record, packet):
    if record["status"] != "ok" or record["tools_used"]:
        return None
    try:
        value = parse(record["raw"])
    except (ValueError, RecursionError):
        return None
    if value.get("id") != packet["id"]:
        return None
    if record["phase"] == 1:
        notes = value.get("notes")
        if (set(value) == {"id", "notes"} and isinstance(notes, str) and len(notes.strip()) >= 5
                and set(re.findall(r"\bL[0-9]+\b", notes)) & packet["subject"]["delivery"].keys()):
            return notes
    elif set(value) == {"id", "rows"} and isinstance(value["rows"], list):
        return value["rows"]
    return None


def measure(records, automatic=False):
    usage = {"calls": len(records)}
    for name in MEASURES:
        values = [r[name] for r in records]
        if automatic and name in ("input_tokens", "output_tokens", "charge_usd"):
            usage[name] = 0
        else:
            usage[name] = sum(values) if values and None not in values else None
    return usage


def over_budget(records):
    return any(sum(r[k] or 0 for r in records) > CAPS[k] for k in CAPS if k != "calls")


def record(args, frozen):
    trial, phase, root = args.trial, args.phase, args.root
    name = f"{trial}-{phase}.json"
    packet = prompt(trial, phase)
    check(read(root / "prompts" / name) == packet, "unissued or changed prompt")
    old = receipts(root, frozen)[trial]
    check(len(old) == phase - 1, "missing previous turn or duplicate attempt")
    check(re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", args.session)
          and args.session.casefold() != "unknown", "give a short ASCII session alias")
    entry = {
        "trial": trial, "phase": phase, "plan": digest(frozen), "prompt": digest(packet),
        "previous": old[-1]["digest"] if old else None,
        "at": datetime.now(timezone.utc).isoformat(), "raw": sys.stdin.read(),
        "session": args.session, "model": args.model, "settings": args.settings,
        "status": args.status, "tools_used": args.tools_used,
    }
    for field in MEASURES:
        value = getattr(args, field)
        check(value is None or (math.isfinite(value) and value >= 0), "invalid cost or usage")
        entry[field] = value
    entry["digest"] = digest(entry)
    save(root / "responses" / name, entry)
    result = {"saved": name, "digest": entry["digest"], "next": None}
    if phase == 1 and answer(entry, packet) and not over_budget([entry]):
        target = root / "prompts" / f"{trial}-2.json"
        save(target, prompt(trial, 2))
        result["next"] = str(target)
    return result


def receipts(root, frozen):
    trials = {t: [] for t in TRIALS}
    directory = root / "responses"
    expected = {f"{trial}-{k}.json" for trial in TRIALS for k in (1, 2)}
    check(not directory.is_symlink(), "unexpected response directory")
    if directory.exists():
        check(all(p.name in expected for p in directory.iterdir()), "unexpected response file")
    for trial, records in trials.items():
        last = None
        for phase in (1, 2):
            file = directory / f"{trial}-{phase}.json"
            if not file.exists():
                continue
            entry = read(file)
            seal = entry.pop("digest", None)
            check(seal == digest(entry) and entry.get("trial") == trial and
                  entry.get("phase") == phase and len(records) == phase - 1 and
                  entry.get("previous") == last and entry.get("plan") == digest(frozen) and
                  entry.get("prompt") == digest(prompt(trial, phase)), "invalid response receipt")
            entry["digest"] = last = seal
            records.append(entry)
    return trials


def reasoned(row, locations):
    if not isinstance(row, list) or len(row) != 4:
        return False
    _, code, source, why = row
    return (code in (*LEVELS, "X", "?", "!") and isinstance(source, str) and source in locations
            and isinstance(why, str) and len(why.strip()) >= 5)


def responses(trial, records, sessions):
    verdicts = {}
    if not records:
        return "missing", verdicts
    if over_budget(records):
        return "over_budget", verdicts
    if any(r["tools_used"] for r in records):
        return "tool_use", verdicts
    if any(len(sessions[r["session"].casefold()]) != 1 for r in records):
        return "session_reused", verdicts
    for row in records:
        if row["status"] != "ok":
            return row["status"], verdicts
        if any(row[k] != records[0][k] for k in ("session", "model", "settings")):
            return "changed_conditions", verdicts
    first = prompt(trial, 1)
    if not answer(records[0], first):
        return "invalid_notes", verdicts
    if len(records) == 1:
        return "missing_final", verdicts
    second = prompt(trial, 2)
    rows = answer(records[1], second)
    if rows is None:
        return "invalid_reply", verdicts
    subject = first["subject"]
    locations = set(subject["delivery"]) | set(subject["requirements"])
    locations.update(o["id"] for o in second["observations"])
    expected = {c["id"] for c in second["slate"]}
    for row in rows:
        if not isinstance(row, list) or not row or not isinstance(row[0], str):
            return "invalid_row", {}
        ident = row[0]
        if ident not in expected or ident in verdicts:
            return "invalid_id", {}
        verdicts[ident] = row[1:] if reasoned(row, locations) else ["invalid", None, None]
    complete = len(verdicts) == len(expected) and all(v[0] != "invalid" for v in verdicts.values())
    return "complete" if complete else "incomplete", verdicts


def ratios(counts):
    def ratio(n, d):
        return n / d if d else None

    known = counts["true"] + counts["false"]
    decided = known - counts["unresolved_known"]
    correct = counts["hits"] + counts["correct_dismissals"]
    total = known + counts["unknown"]
    wrong = counts["false_dismissals"] + counts["false_confirmations"]
    return dict(counts, q=ratio(correct, known), coverage=ratio(decided, known),
                q_bounds=[ratio(correct, total), ratio(correct + counts["unknown_decided"], total)],
                conditional_error=ratio(wrong, decided))


def score_units(subject, labels, rows, queue):
    originals = {c["id"]: c for c in subject["slate"]}
    groups = {ident: k for k, u in enumerate(labels["units"]) for ident in u["ids"]}
    counts = Counter({key: 0 for key in (
        "true false unknown unknown_decided hits missed correct_dismissals false_dismissals "
        "serious serious_dismissals false_confirmations unresolved unresolved_known "
        "severity_undercalls harmful_downgrades serious_initially_at_level missing_severity "
        "duplicate_conflicts initial_disagreements unsupported missing_rows requests conflicts"
    ).split()})
    counts.update(raw=len(originals), queue=len(queue), missed_by_initial=len(labels["missed"]),
                  erroneous_merges=sum(len({groups[i] for i in batch}) > 1 for batch in queue))
    detail = []
    for unit in labels["units"]:
        ids, truth = unit["ids"], unit["truth"]
        levels = {originals[i]["severity"] for i in ids}
        initial = max(levels, key=LEVELS.index)
        outcomes = [rows.get(i, ["missing"])[0] for i in ids]
        decision = outcomes[0] if len(set(outcomes)) == 1 else "disagreement"
        counts["duplicate_conflicts"] += decision == "disagreement"
        counts["initial_disagreements"] += len(levels) > 1
        counts["unsupported"] += outcomes.count("invalid")
        counts["missing_rows"] += outcomes.count("missing")
        counts["requests"] += decision == "?"
        counts["conflicts"] += decision == "!"
        confirmed = decision in tuple(LEVELS)
        dismissed = decision == "X"
        unresolved = not (confirmed or dismissed)
        counts["unresolved"] += unresolved
        counts["unresolved_known"] += unresolved and truth != "U"
        if truth == "T":
            counts["true"] += 1
            counts["hits"] += confirmed
            counts["missed"] += not confirmed
            counts["false_dismissals"] += dismissed
            if unit["severity"] in ("H", "K"):
                counts["serious"] += 1
                counts["serious_dismissals"] += dismissed
                counts["missing_severity"] += unresolved
                at_level = LEVELS.index(initial) >= LEVELS.index(unit["severity"])
                under = confirmed and LEVELS.index(decision) < LEVELS.index(unit["severity"])
                counts["serious_initially_at_level"] += at_level
                counts["severity_undercalls"] += under
                counts["harmful_downgrades"] += under and at_level
        elif truth == "F":
            counts["false"] += 1
            counts["false_confirmations"] += confirmed
            counts["correct_dismissals"] += dismissed
        else:
            counts["unknown"] += 1
            counts["unknown_decided"] += not unresolved
        detail.append(dict(ids=ids, truth=truth, initial=initial, outcome=decision,
                           severity=unit.get("severity")))
    return counts, detail


def score(root, frozen):
    data, observations, reference = load("subjects"), load("checks"), load("reference")
    trials = receipts(root, frozen)
    sessions = defaultdict(set)
    for trial, records in trials.items():
        for entry in records:
            sessions[entry["session"].casefold()].add(trial)
    arms = {}
    for arm in ("D", "P", *MODEL_ARMS):
        automatic = arm not in MODEL_ARMS
        total, deliveries, usage = Counter(), {}, []
        for case, subject in data.items():
            queue = [[claim["id"]] for claim in subject["slate"]]
            records = trials.get(f"{case}-{arm}", [])
            if arm == "D":
                queue = dedup(subject)
                status, rows = "queue_only", {k: ["defer", None, "no judgment"]
                                              for batch in queue for k in batch}
            elif arm == "P":
                status, rows = "checked", program(subject, observations[case])
            else:
                status, rows = responses(f"{case}-{arm}", records, sessions)
            counts, units = score_units(subject, reference[case], rows, queue)
            total.update(counts)
            deliveries[case] = {
                "status": status, "metrics": ratios(counts), "usage": measure(records, automatic),
                "queue": queue, "units": units, "rows": rows,
                "receipts": [r["digest"] for r in records],
            }
            usage.extend(records)
        measured = measure(usage, automatic)
        if not automatic and len(usage) != 2 * len(CASES):
            measured.update({k: None for k in MEASURES})
        arms[arm] = dict(overall=ratios(total), deliveries=deliveries, usage=measured)
    complete = all(arms[a]["deliveries"][c]["status"] == "complete"
                   for a in MODEL_ARMS for c in CASES)
    measured = complete and all(r[name] is not None for rows in trials.values()
                                for r in rows for name in ("elapsed", "input_tokens", "output_tokens"))
    settings = {(r["model"], r["settings"]) for rows in trials.values() for r in rows}
    matched = measured and len(settings) == 1 and all(s.strip().casefold() not in ("unknown", "")
                                                       for pair in settings for s in pair)
    return {"format": "adjudication-results-1", "plan": digest(frozen), "arms": arms,
            "complete": complete, "matched_metering": matched,
            "scope": "Synthetic pilot only. No efficacy test or automatic priority changes."}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    commands.add_parser("plan", help="Print the candidate freeze manifest.")
    for action in ("prepare", "score"):
        commands.add_parser(action).add_argument("root", type=Path)
    command = commands.add_parser("record", help="Retain one unedited synthetic reply from stdin.")
    command.add_argument("root", type=Path)
    command.add_argument("trial", choices=TRIALS)
    command.add_argument("phase", type=int, choices=(1, 2))
    command.add_argument("--session", required=True)
    command.add_argument("--model", default="unknown")
    command.add_argument("--settings", default="unknown")
    command.add_argument("--status", choices=STATES, default="ok")
    command.add_argument("--tools-used", action="store_true")
    for key in MEASURES:
        command.add_argument("--" + key.replace("_", "-"), type=int if key.endswith("tokens") else float)
    args = cli.parse_args()
    try:
        frozen = plan()
        if args.action != "plan":
            check(frozen == load("plan"), "pilot differs from frozen materials or tool")
            if args.action != "prepare":
                check(frozen == read(args.root / "plan.json"), "wrong run plan")
            run = {"prepare": prepare, "score": score, "record": record}[args.action]
            result = run(args if args.action == "record" else args.root, frozen)
        else:
            result = frozen
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, OSError, RecursionError, KeyError, TypeError, OverflowError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
