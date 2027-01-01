"""Prepare a local, human-approved review-1 file without executing target code."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from zoneinfo import ZoneInfo

from .evaluate import CHECKS, loads, valid_expected
from .history import load_histories
from .labels import unreported
from .mappings import mappings, snapshot_paths
from .prepare_bindings import PREPARED, OBSERVATIONS, approval, binding, digest, validate
from .prepare_candidates import candidate_time, commits, describe, proposals, session, token
from .prepare_inputs import fill_results, mapping_args, raw_results, reported, transcribe
from .report import safe, withdrawal_notes
from .review import review
from .timeline import label, records, select, strict_instant, window


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("select a regular JSON file")
    return loads(path.read_text(encoding="utf-8"))


def _save(args, obj):
    """Publish a new private file without overwriting an input or editing the target."""
    parent = args.out.parent.resolve(strict=True)
    repo = args.repo.resolve(strict=True)
    if not (repo / ".git").is_dir() or (repo / ".git").is_symlink():
        raise ValueError("select an ordinary local Git checkout")
    if parent.is_relative_to(repo) or ".git" in parent.parts:
        raise ValueError("choose a new private destination outside the selected checkout")
    try:
        with tempfile.NamedTemporaryFile(dir=parent) as temp:
            temp.write((json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
            temp.flush()
            os.link(temp.name, parent / args.out.name)
    except OSError as exc:
        raise ValueError("choose a new private file on a filesystem supporting hard links") from exc


def _listing(args):
    includes = window(args.since, args.until, args.timezone)
    zone = ZoneInfo(args.timezone)
    history = load_histories(args.index, include_text=args.include_text or bool(args.contains))
    sessions = {session(t) for t in history["turns"]}
    if set(args.session) - sessions:
        raise ValueError("unknown session handle, run prepare list without --session")
    rows = []
    for turn in history["turns"]:
        if args.session and session(turn) not in args.session:
            continue
        when = candidate_time(turn)
        dated = bool(args.since or args.until)
        if dated and not when:
            history["gaps"].append("undated turn excluded from candidate window")
        matched = (not dated or bool(when and includes(when))) and (
            not args.contains or any(args.contains.casefold() in i.get("text", "").casefold()
                                     for i in turn["items"]))
        if not matched and not args.context:
            continue
        try:
            local = strict_instant(when).astimezone(zone).isoformat() if when else None
        except OverflowError as exc:
            raise ValueError("timestamp outside the supported range") from exc
        rows.append(dict(describe(turn, args.include_text and matched),
                         candidate_local=local, matched=matched))
    matches = sum(r["matched"] for r in rows)
    anchor = max((strict_instant(r["candidate_at"]).timestamp() for r in rows
                  if r["matched"] and r["candidate_at"]), default=None)
    return {"turns": rows, "gaps": history["gaps"], "matches": matches, "timezone": args.timezone,
            "git_candidates": commits(args.repo, anchor, history["gaps"]) if matches else [],
            "next": ("Choose tokens for prepare draft. Include earlier instructions and put the "
                     "delivery source last. Turn ends and Git times are candidates only." if matches else
                     "No matches. Check the local dates, session filters and selected files.")}


def _check_maps(refs, checked):
    for stage, ref in refs.items():
        if ref["kind"] != "unknown" and checked["references"][stage]["kind"] == "unknown":
            raise ValueError(f"unresolved {stage} mapping, use an available full ID or leave it out")


def _read_rules(paths):
    rules, ids = [], set()
    for path in paths:
        for rule in records(_read(path), "rules"):
            ident = label(rule.get("id"), "requirement ID")
            if ident in ids:
                raise ValueError("duplicate requirement ID in supplied rules")
            ids.add(ident)
            rules.append(dict(rule, approved=False))
    return rules


def _draft(args):
    versions = mapping_args(args.mapping, args.missing)
    rules = transcribe(args.clauses)
    if rules and (args.rules or args.suggest):
        raise ValueError("use --expect and --manual separately from --suggest or --rules")
    history = load_histories(args.index, for_suggestions=args.suggest, require_bulk_order=args.all_turns)
    turns = history["turns"]
    if args.turn:
        by_token = {token(t): t for t in turns}
        if len(by_token) != len(turns) or any(key not in by_token for key in args.turn):
            raise ValueError("ambiguous or stale token, run prepare list again")
        turns = [by_token[key] for key in args.turn]
    if not turns:
        raise ValueError("select at least one available turn")
    refs = [{"id": f"U{n}", "thread": t["thread"], "turn": t["id"], "branch": t["branch"],
             "revision": t["revision"], "source_version": t["source"]}
            for n, t in enumerate(turns, 1)]
    at = args.at or candidate_time(turns[-1])
    if not at:
        raise ValueError("no reliable turn end, use --at with a documented offset timestamp")
    if rules:
        aliases = {ref["id"] for ref in refs}
        if any(rule[k] not in aliases for rule in rules for k in ("from", "until") if k in rule):
            raise ValueError("name the selected turn aliases, starting at U1")
    elif args.rules:
        rules = _read_rules(args.rules)
    else:
        rules = proposals(turns, args.suggest, history["gaps"])
    row = {"id": args.id, "task": args.task or args.id, "kind": "candidate", "at": at,
           "turns": refs, "source": refs[-1]["id"], "requirements": rules,
           "versions": versions, "corrections": [], "observations": {}}
    checked = mappings(args.repo, row, snapshot_paths(args.snapshot))
    _check_maps(versions, checked)
    if args.test or args.assertion:
        match = re.fullmatch(r"U([1-9][0-9]*):([1-9][0-9]*)", args.test or "")
        if not match or not args.assertion:
            raise ValueError("provide --test U2:2 together with --assertion SCOPE")
        num, pos = map(int, match.groups())
        if num > len(turns) or pos > len(turns[num - 1]["items"]):
            raise ValueError("unknown command position")
        item = turns[num - 1]["items"][pos - 1]
        if item["type"] != "commandExecution" or not item["complete"]:
            raise ValueError("select a complete command event")
        row["test"] = {"source": f"U{num}", "item": item["id"], "assertion": args.assertion}
    data = {"format": "review-1", "entries": [row]}
    link, = select(history, data)["candidates"]
    gaps = history["gaps"] + link["gaps"]
    gaps.extend(f"{s} no mapping selected" for s in "BTDN" if s not in row["versions"])
    gaps.extend(f"{s} no exact version ({ref['kind']})" for s, ref in versions.items()
                if checked["versions"][s] is None)
    result = {"id": row["id"], "candidate_at": at, "clauses": len(rules), "gaps": gaps,
              "turns": [{"alias": ref["id"], "token": token(t)} for ref, t in zip(refs, turns)],
              "git_candidates": commits(args.repo, strict_instant(at).timestamp(), gaps),
              "next": "Check all clauses, withdrawals, versions and time. Use prepare correct for "
                      "mapping changes. Then preview with prepare approve."}
    _save(args, data)
    return result


def _entries(path):
    data = _read(path)
    if not isinstance(data, dict) or data.get("format") != "review-1":
        raise ValueError("expected a review-1 draft")
    if not records(data.get("entries"), "entries"):
        raise ValueError("no entries to prepare")
    return data


def _candidate(entry):
    if (entry.get("kind") != "candidate" or entry.get("observations")
            or "approval" in entry or "withdrawal_cutoff" in entry):
        raise ValueError("use a candidate draft without observations")
    for ref in records(entry.get("turns"), "turns"):
        if not all(k in ref for k in ("revision", "source_version", "branch")):
            raise ValueError("refresh the draft to pin turn revisions")


def _correct(args):
    reason = reported(args.reason, "correction reason")
    refs = mapping_args([args.mapping], reason=reason)
    stage, = refs
    data = _entries(args.input)
    if len(data["entries"]) != 1 or "preparation" in data:
        raise ValueError("correct one candidate draft, then repeat approval")
    entry, = data["entries"]
    _candidate(entry)
    at = args.at if args.at is not None else datetime.now(timezone.utc).isoformat()
    records(entry.setdefault("corrections", []), "corrections").append(
        {"stage": stage, "ref": refs[stage], "reason": reason, "at": at})
    checked = mappings(args.repo, entry, snapshot_paths(args.snapshot))
    _check_maps(refs, checked)
    change = checked["corrections"][-1]
    _save(args, data)
    return {"correction": {"stage": stage, "at": at, "before": change["before"]["id"],
                           "after": change["after"]["id"]},
            "gaps": [] if change["after"]["id"] else [f"{stage} has no exact version"],
            "next": "Check the new draft and reason. Repeat prepare approve and use a fresh template."}


def _approve(args):
    if (args.confirm is None) != (args.out is None):
        raise ValueError("preview first, then use both --confirm ID and --out NEW_FILE")
    entries = []
    for path in args.input:
        for entry in _entries(path)["entries"]:
            _candidate(entry)
            rules = records(entry.get("requirements"), "requirements")
            if not rules:
                raise ValueError("transcribe the effective requirements before approval")
            for rule in rules:
                if not isinstance(rule.get("field"), str) or not rule["field"].strip():
                    raise ValueError("replace or remove every empty manual clause")
                rule["approved"] = True
            entry["kind"] = "delivery"
            entries.append(entry)
    # Resolve the contract before binding it. An until pin does not imply
    # retirement at this delivery, and an active criterion needs a valid check.
    check = review(args, {"format": "review-1", "entries": entries})
    cases = {row["id"]: row for row in check["cases"]}
    gaps = list(check["gaps"])
    preview = []
    for number, entry in enumerate(entries, 1):
        case = cases[entry["id"]]
        # Point to the private file by position. Never include message text,
        # transcribed values or user-assigned identifiers in an error.
        if not case["source"]:
            raise ValueError(f"entry {number} needs an explicit delivery source as its last turn")
        for pos, ref in enumerate(case["turns"], 1):
            if not ref["revision"]:
                raise ValueError(f"entry {number}, turn {pos} is unavailable at the handoff, "
                                 "check the date and run prepare list to refresh the draft")
        if case["pending"]:
            pos = next(i for i, rule in enumerate(entry["requirements"], 1)
                       if rule["id"] == case["pending"][0])
            raise ValueError(f"entry {number}, clause {pos} needs review, "
                             "check the complete user instruction, withdrawal order and "
                             "timing against the delivery response and declaration")
        active = set(case["active"])
        for rule in entry["requirements"]:
            if rule["id"] not in active:
                continue
            op = rule.get("check")
            if op not in (*CHECKS, "manual"):
                raise ValueError("choose integer_equals, sequence_equals, json_equals or manual")
            if op != "manual" and not valid_expected(rule):
                raise ValueError("invalid expected value for the selected check")
        # Ordinary pre-response withdrawals retain their original bindings.
        # Bind changed scope into every dependent observation and linked review.
        if any(r["relative_to_response"] != "before" or r["status"] == "active"
               for r in case.get("withdrawal_evidence", [])):
            entry["withdrawal_cutoff"] = case["withdrawal_cutoff"]
        entry["approval"] = approval(entry)
        gaps.extend(f"{entry['id']} {gap}" for gap in case["gaps"])
        turns = [{"alias": t["id"], "token": token(dict(t, id=t["turn"], source=t["source_version"]))}
                 for t in case["turns"]]
        preview.append({"id": entry["id"], "at": entry["at"], "versions": case["versions"],
                        "turns": turns, "source": case["source"], "task": entry["task"],
                        "delivery_confirmed": case["delivery_confirmed"],
                        "corrections": [{"stage": c["stage"], "at": c["at"],
                                         "before": c["before"]["id"], "after": c["after"]["id"],
                                         **({"reason": c["reason"]} if args.include_text else {})}
                                        for c in case["corrections"]],
                        **{k: case[k] for k in ("withdrawal_cutoff", "withdrawal_evidence") if k in case},
                        "requirements": [dict(r, approved=args.confirm is not None) if args.include_text else
                                         {k: r[k] for k in ("id", "from", "until", "check") if k in r}
                                         for r in entry["requirements"]]})
    # Preserve the serialized envelope when rebuilding an unchanged approval.
    data = {"format": "review-1", "preparation": PREPARED, "entries": entries}
    validate(data, required=True)
    confirmation = digest([data, check])
    if args.confirm is not None:
        if confirmation != args.confirm:
            raise ValueError("changed approval preview, inspect the candidate again")
        _save(args, data)
    return {"entries": preview, "confirmation": confirmation, "saved": args.confirm is not None,
            "gaps": gaps, "next": ("Use prepare template to collect independent D and N checks."
                                    if args.confirm else
                                    "Inspect the private draft and source. Confirm the deliveries and "
                                    "all clauses with --confirm ID --out NEW_FILE.")}


def _observation_records(paths):
    for path in paths:
        supplied = _read(path)
        if not isinstance(supplied, dict) or supplied.get("format") != OBSERVATIONS:
            raise ValueError("expected a prepared observation template")
        seen = set()
        for row in records(supplied.get("records"), "observation records"):
            key = label(row.get("entry"), "entry"), label(row.get("stage"), "stage")
            if key in seen:
                raise ValueError("duplicate observation request in template")
            seen.add(key)
            yield key, row


def _observation_rows(args):
    chosen = raw_results(args) if args.action == "observe" else {}
    data = _entries(args.input)
    validate(data, required=True)
    selected = snapshot_paths(args.snapshot)
    requests, entries, gaps = {}, {}, []
    for entry in data["entries"]:
        ident = entry["id"]
        if ident in entries:
            raise ValueError("duplicate entry ID")
        entries[ident] = entry
        versions = mappings(args.repo, entry, selected)["versions"]
        for stage in ("D", "N"):
            if stage in entry.get("observations", {}):
                continue
            if not versions[stage]:
                gaps.append(f"{ident} {stage} no exact version available for an independent check")
                continue
            version = versions[stage]
            requests[ident, stage] = {"entry": ident, "stage": stage, "version": version,
                                      "binding": binding(entry, stage, version)}
    if args.action == "template":
        rows = [dict(row, checker=None, environment=None, output_json=None)
                for row in requests.values()]
        _save(args, {"format": OBSERVATIONS, "records": rows})
        guidance = ("Verify each actual version. Import with prepare observe --result ENTRY STAGE "
                    "VERSION FILE --checker NAME --environment NAME or fill the template.")
        if not rows:
            guidance = "No checks to import. Run stillonpar audit on the input review."
            if gaps:
                guidance += " Recover missing versions in a new draft if evidence becomes available."
        return {"requests": len(rows), "gaps": gaps, "next": guidance,
                "targets": [{k: r[k] for k in ("entry", "stage", "version")} for r in rows]}

    supplied = _observation_records(args.observations)
    if chosen:
        supplied = fill_results(supplied, requests, chosen, args)
    count = 0
    for key, row in supplied:
        expected = requests.get(key)
        if not expected or any(row.get(k) != v for k, v in expected.items()):
            raise ValueError("duplicate, misplaced or stale observation, refresh the template")
        encoding = "raw_json"
        if "output" in row:
            if "output_json" in row or not isinstance(row["output"], dict):
                raise ValueError("use either a structured output object or a raw output_json string")
            row["output_json"] = json.dumps(row.pop("output"), allow_nan=False)
            encoding = "structured"
        if set(row) != set(expected) | {"checker", "environment", "output_json"}:
            raise ValueError("preserve the observation template fields")
        # Copies may leave the same request blank. Validate every binding,
        # then accept only one filled result per entry and stage across files.
        if all(row[k] is None for k in ("checker", "environment", "output_json")):
            continue
        observations = entries[key[0]].setdefault("observations", {})
        if key[1] in observations:
            raise ValueError("duplicate observation for the same entry and stage")
        for field in ("checker", "environment"):
            if unreported(label(row[field], field)):
                raise ValueError(f"provide the actual {field} or leave the observation unfilled")
        # Validate both import routes before sealing. Keep literal whitespace
        # and leave existing receipts readable under their original bindings.
        raw = row["output_json"]
        try:
            if not isinstance(raw, str) or not isinstance(loads(raw), dict):
                raise ValueError
        except ValueError as exc:
            raise ValueError("output_json must be a string containing one valid JSON object") from exc
        evidence = {k: v for k, v in row.items() if k not in ("entry", "stage")}
        evidence["encoding"] = encoding
        evidence["seal"] = digest(evidence)
        observations[key[1]] = evidence
        count += 1
    if not count:
        raise ValueError("no new observations supplied")
    validate(data, required=True)
    _save(args, data)
    return {"imported": count, "gaps": gaps, "next": "Run stillonpar audit on the new file."}


def _render(data):
    lines = []
    if data.get("saved") is False:
        lines.append("Preview only. No declarations or approvals saved.")
    if "matches" in data:
        lines.append(f"Matches  {data['matches']}  time zone={data['timezone']}")
    for row in data.get("turns", []):
        if "alias" in row:
            lines.append(f"{row['alias']}  {row['token']}")
            continue
        lines.append(f"{row['token']}  {row['session']}  {row['candidate_local'] or '?'}  "
                     f"{row['status']}  instructions={row['instructions']}  responses={row['responses']}"
                     + ("" if row["matched"] else "  context only")
                     + ("  archived" if row["archived"] else ""))
        for cmd in row["commands"]:
            lines.append(f"  command at position {cmd['position']}  exit={cmd['exit']}")
        for item in row.get("preview", []):
            lines.append(f"  {item['position']}  {item['type']}  {item['body']}")
    for candidate in data.get("git_candidates", []):
        lines.append(f"Git candidate  {candidate['id']}  offset seconds={candidate['offset_seconds']}")
    if "clauses" in data:
        lines.append(f"Draft  {data['id']}  {data['candidate_at']}  clauses={data['clauses']}")
    for row in data.get("entries", []):
        lines.append(f"Delivery  {row['id']}  {row['at']}  task={row['task']}  source={row['source']}")
        lines.extend(f"  {t['alias']}  {t['token']}" for t in row["turns"])
        if not row["delivery_confirmed"]:
            lines.append("  Delivery response unconfirmed. D remains unknown.")
        lines.extend(f"  {stage}  {v or '?'}" for stage, v in row["versions"].items())
        lines.extend(_change_line(c) for c in row["corrections"])
        lines.extend("  " + json.dumps(r, ensure_ascii=False) for r in row["requirements"])
        lines.extend(withdrawal_notes(row))
    if "correction" in data:
        lines.append(_change_line(data["correction"]))
    for row in data.get("targets", []):
        lines.append(f"  {row['entry']}  {row['stage']}  {row['version']}")
    for field in ("confirmation", "requests", "imported"):
        if field in data:
            lines.append(f"{field.capitalize()}  {data[field]}")
    lines.extend(f"Gap  {gap}" for gap in data["gaps"])
    lines.append(data["next"])
    return "\n".join(map(safe, lines))


def _change_line(change):
    return (f"  Correction  {change['at']}  {change['stage']}  "
            f"{change['before'] or '?'} -> {change['after'] or '?'}"
            + (f"  {change['reason']}" if "reason" in change else ""))


def _run(args):
    # Empty shell variables must not broaden a search or substitute a default
    # delivery, timestamp or task before the user has examined the selection.
    for option in ("since", "until", "timezone", "contains", "id", "task", "at", "test",
                   "assertion", "confirm"):
        value = getattr(args, option, None)
        if value is not None and not value.strip():
            raise ValueError(f"empty --{option}, supply a value or omit it")
    for option in ("session", "turn"):
        values = getattr(args, option, None) or []
        if any(not value.strip() for value in values):
            raise ValueError(f"empty --{option}, use a handle from prepare list")
        if len(set(values)) != len(values):
            raise ValueError(f"duplicate {option}, select each {option} once")
    handlers = {"list": _listing, "draft": _draft, "correct": _correct, "approve": _approve,
                "template": _observation_rows, "observe": _observation_rows}
    return handlers[args.action](args), _render


def register(sub):
    parser = sub.add_parser("prepare", help="Select local turns, confirm requirements and import checks.")
    commands = parser.add_subparsers(dest="action", required=True)

    def command(name, help_text):
        p = commands.add_parser(name, help=help_text, description=help_text)
        p.set_defaults(handler=_run, since=None, until=None, timezone="UTC")
        p.add_argument("--format", choices=("text", "json"), default="text")
        p.add_argument("--repo", type=Path, required=name != "list", help="Local Git checkout")
        if name in ("list", "draft", "approve"):
            p.add_argument("--index", action="append", type=Path, required=True,
                           help="Selected page index or rollout.jsonl. Repeat for multiple sessions.")
        if name != "list":
            p.add_argument("--snapshot", type=Path, action="append", help="Allow a saved snapshot")
            p.add_argument("--out", type=Path, required=name != "approve",
                           help="New private file outside the checkout")
        if name in ("template", "observe"):
            p.add_argument("--input", type=Path, required=True, help="Approved review")
        return p

    listing = command("list", "Find turn tokens in selected sources. Dates filter candidate ends only.")
    listing.add_argument("--since", help="First local candidate date")
    listing.add_argument("--until", help="Exclusive local candidate date")
    listing.add_argument("--timezone", default="UTC", help="IANA zone for the dates")
    listing.add_argument("--contains", help="Local substring filter on displayable messages")
    listing.add_argument("--session", action="append", default=[],
                         help="Keep this displayed session handle. Repeat to include others.")
    listing.add_argument("--context", action="store_true",
                         help="Also list nonmatching turns in these sessions, without preview text")
    listing.add_argument("--include-text", action="store_true", help="Show pre-sanitized previews")
    draft = command("draft", "Build an editable candidate. Last selected turn is the proposed source.")
    choose = draft.add_mutually_exclusive_group(required=True)
    choose.add_argument("--turn", action="append",
                        help="Repeat chronologically, with the delivery source last even if it overlaps.")
    choose.add_argument("--all-turns", action="store_true", help="Use all turns from all selected files")
    draft.add_argument("--id", default="delivery-1", help="Unique delivery ID")
    draft.add_argument("--task", help="Reuse a task ID for rework")
    draft.add_argument("--at", help="Time with offset. Default candidate is final turn end.")
    draft.add_argument("--map", dest="mapping", action="append", default=[],
                       help="B, T, D or N followed by = and a full ID, snapshot ID or START..END")
    draft.add_argument("--missing", action="append", nargs=2, default=[], metavar=("STAGE", "REASON"),
                       help="Record a reason for a missing mapping, e.g. --missing D 'lost edits'")
    draft.add_argument("--test", help="Turn alias and command position such as U2:2")
    draft.add_argument("--assertion", help="Self-check scope")
    rules = draft.add_mutually_exclusive_group()
    rules.add_argument("--rules", type=Path, action="append",
                       help="Transcribed JSON clause array. Repeat to combine files with distinct clause IDs.")
    rules.add_argument("--suggest", action="store_true", help="Copy tentative literal rules to the private draft")
    draft.add_argument("--expect", action="append", nargs=3, dest="clauses", default=[],
                       metavar=("TURN", "FIELD", "JSON"),
                       help="Transcribe one equality. Repeat as needed. U1..U2 names source and withdrawal.")
    draft.add_argument("--manual", action="append", nargs=2, dest="clauses", metavar=("TURN", "FIELD"),
                       help="Retain an unsupported criterion as unknown. Use U1..U2 for a withdrawal.")
    correct = command("correct", "Append a version correction to a new copy of one candidate draft.")
    correct.add_argument("--input", type=Path, required=True, help="Single candidate draft")
    correct.add_argument("--map", dest="mapping", required=True,
                         help="One replacement, e.g. D=FULL_ID, D=START..END or D=unknown")
    correct.add_argument("--reason", required=True, help="Why the original mapping needs correction")
    correct.add_argument("--at", help="Correction timestamp with offset. Default is current UTC.")
    approve = command("approve", "Preview declarations. Confirm only after inspecting every draft.")
    approve.add_argument("--input", type=Path, action="append", required=True, help="Repeat for a batch")
    approve.add_argument("--include-text", action="store_true", help="Show transcribed fields and values")
    approve.add_argument("--confirm", help="Exact preview ID, confirms deliveries and scope")
    command("template", "Write one empty observation request per exact unobserved D or N.")
    observe = command("observe", "Add independent results from the filled private template.")
    observe.add_argument("--observations", type=Path, action="append", required=True,
                         help="Prepared template. Repeat for separate results from the same review.")
    observe.add_argument("--result", action="append", nargs=4, metavar=("ENTRY", "STAGE", "VERSION", "FILE"),
                         help="Match a raw output to an unchanged blank template. Repeat for independent files.")
    observe.add_argument("--checker", help="Actual checker and version shared by the --result files")
    observe.add_argument("--environment", help="Observed environment shared by the --result files")
