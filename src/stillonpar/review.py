"""Join approved, dated clauses and independently observed outputs at exact versions."""

from .evaluate import evaluate
from .history import load_histories
from .labels import unreported
from .mappings import mappings, snapshot_paths
from .order import (bounds, consistent_turn, edit_after, epoch_us, event_span,
                    ordered_instructions, precedes)
from .prepare_bindings import validate
from .report import report
from .timeline import label, records, select, strict_instant


def _lookup(link, history):
    turns = {(t["thread"], t["id"], t["revision"], t["branch"]): t
             for t in history["turns"]}
    result = {}
    cutoff = epoch_us(strict_instant(link["at"]))
    for ref in link["turns"]:
        turn = turns.get((ref["thread"], ref["turn"], ref["revision"], ref["branch"]))
        if turn and ref["excluded_positions"]:
            excluded = set(ref["excluded_positions"])
            # Approvals name a turn, not a particular user message. Keep
            # unavailable messages as gaps so an earlier one cannot stand in.
            items = []
            for item in turn["items"]:
                if item["position"] not in excluded:
                    items.append(item)
                elif item["type"] == "userMessage":
                    items.append(dict(item, complete=False))
                elif item["type"] == "agentMessage":
                    earliest, _ = event_span(turn, item)
                    if item.get("time_conflict") or earliest is None or earliest <= cutoff:
                        # A reply possibly present at handoff makes an earlier
                        # one unsafe to attribute. Ignore provably future replies.
                        items.append(dict(item, complete=False, time_conflict=True))
            turn = dict(turn, items=items)
        result[ref["id"]] = turn
    return result


def _delivery_response(source, gaps):
    """A truncated reply may still give a reliable cutoff, never proof of D."""
    if source and source["complete"]:
        replies = [item for item in source["items"] if item["type"] == "agentMessage"
                   and item.get("phase") in (None, "final_answer")]
        if replies:
            # Precise times can supersede item order. Ties are broken by
            # position. Mixed precision can make those comparisons cyclic,
            # so verify the candidate against every other reply in a second pass.
            last = replies[0]
            for reply in replies[1:]:
                if precedes((source, last), (source, reply)) is True:
                    last = reply
            if all(precedes((source, item), (source, last)) is True
                   for item in replies if item is not last):
                return source, last
            gaps.append("cannot establish the last delivery response")
    return source, None


def _late(response, event):
    """Use the source's full end interval if the final response is unavailable."""
    source, reply = response
    if reply and not reply.get("time_conflict"):
        if precedes(response, event) is True:
            return "after the delivery response"
    elif source and consistent_turn(source) and not event[1].get("time_conflict"):
        _, end = bounds(source, "completed_at")
        start, _ = event_span(*event)
        if end is not None and start is not None and end < start:
            return "after the delivery source ended"
    return None


def _clauses(entry, turns, response, gaps):
    """Pending changes cannot become active criteria or silent withdrawals."""
    approved, pending, ids = [], [], set()
    for rule in records(entry.get("requirements", []), "requirements"):
        ident = label(rule.get("id"), "requirement ID")
        if ident in ids:
            raise ValueError("duplicate requirement ID")
        ids.add(ident)
        sources = [label(rule.get("from"), "clause source")]
        if rule.get("until") is not None:
            sources.append(label(rule["until"], "withdrawal source"))
        reason = None
        if rule.get("approved") is not True:
            reason = "awaiting approval"
        for source in sources:
            turn = turns.get(source)
            messages = [i for i in turn["items"] if i["type"] == "userMessage"] if turn else []
            if (not turn or not turn["complete"] or not turn["full_request"] or not messages
                    or not all(m["complete"] for m in messages)):
                reason = f"missing full user instruction at {source}"
            else:
                for message in messages:
                    if late := _late(response, (turn, message)):
                        reason = f"user instruction at {source} {late}"
                        break
        if (not reason and len(sources) == 2 and
                not ordered_instructions(turns[sources[0]], turns[sources[1]])):
            reason = "withdrawal order unconfirmed or reversed"
        if reason:
            pending.append(ident)
            gaps.append(f"{ident} {reason}")
        else:
            approved.append(rule)
    return approved, pending


def _test(entry, turns, response, gaps):
    test = entry.get("test")
    if test is None:
        return None, False
    if not isinstance(test, dict):
        raise ValueError("test must identify one command")
    where = label(test.get("source"), "test source")
    command = label(test.get("item"), "test item")
    events = [(alias, i) for alias, t in turns.items() if t for i in t["items"]]
    matches = [p for p, (alias, item) in enumerate(events)
               if where == alias and item["id"] == command]
    if len(matches) != 1 or events[matches[0]][1]["type"] != "commandExecution":
        gaps.append("test command missing or ambiguous")
        return None, False
    position = matches[0]
    item = events[position][1]
    if not item["complete"] or not turns[where]["complete"] or not turns[where]["full_request"]:
        gaps.append("test event incomplete")
        return None, False
    command_event = turns[where], item
    if late := _late(response, command_event):
        gaps.append(f"self-check {late}, cannot support the earlier claim")
    changed = edit_after([(turns[alias], i) for alias, i in events], command_event)
    if changed is None:
        gaps.append("test and edit order uncertain across overlapping turns")
    return {"at": "T", "source": where, "item": command, "status": item["status"],
            "assertion": label(test.get("assertion"), "test scope"),
            "exit_code": item.get("exitCode"), "command_sha256": item.get("command_sha256")}, changed


def _snapshots(entry, versions, gaps):
    """Observations are explicitly bound to a stage and its resolved version."""
    observed = entry.get("observations", {})
    if not isinstance(observed, dict) or observed.keys() - {"D", "N"}:
        raise ValueError("expected D and N observation objects")
    snapshots = {s: {"commit": v} if v else None for s, v in versions.items()}
    sources, unchecked = {}, []
    for stage in ("D", "N"):
        evidence = observed.get(stage)
        version = versions[stage]
        if version is None:
            continue
        if evidence is None:
            unchecked.append(stage)
            gaps.append(f"{stage} no independent check supplied")
            continue
        if not isinstance(evidence, dict):
            raise ValueError("observation must be an object")
        if evidence.get("version") != version:
            gaps.append(f"{stage} observation version mismatch")
            continue
        metadata = {k: evidence.get(k) for k in ("checker", "environment")}
        if any(unreported(v) for v in metadata.values()):
            gaps.append(f"{stage} missing checker or environment")
            continue
        if "approval" in entry:
            metadata.update(binding=evidence["binding"], seal=evidence["seal"],
                            encoding=evidence.get("encoding", "raw_json"))
        sources[stage] = metadata
        snapshots[stage]["output_json"] = evidence.get("output_json")
    return snapshots, sources, unchecked


def _case(entry, link, history, repo, selected):
    if link["kind"] != "delivery":
        return {**link, "verdicts": {"D": "NOT_DELIVERED", "N": "NOT_APPLICABLE"},
                "checks": [], "edit_after_test": None}
    gaps = list(link["gaps"])
    turns = _lookup(link, history)
    response = _delivery_response(turns.get(link["source"]), gaps)
    clauses, pending = _clauses(entry, turns, response, gaps)
    version_data = mappings(repo, entry, selected)
    for stage, ref in version_data["references"].items():
        if ref["id"] is None:
            gaps.append(f"{stage} {ref['reason']}")
    versions = version_data["versions"]
    snapshots, sources, unchecked = _snapshots(entry, versions, gaps)
    delivery_confirmed = bool(response[1] and response[1]["complete"])
    if snapshots["D"] and not delivery_confirmed:
        # A verified object is not proof that it was handed over.
        snapshots["D"].pop("output_json", None)
        sources.pop("D", None)
        if "D" in unchecked:
            unchecked.remove("D")
        gaps.append("delivery source unconfirmed, D observation not attributed")
    test, changed = _test(entry, turns, response, gaps)
    result, = evaluate({
        "format": "example-1",
        "turns": [{"id": alias} for alias in turns],
        "requirements": clauses,
        "cases": [{"id": entry["id"], "snapshots": snapshots, "self_check": test}],
    }, instruction_precedes=lambda first, second: ordered_instructions(turns[first], turns[second]))
    if test:
        result["self_check"].update(test)
    for stage, verdict in result["verdicts"].items():
        if stage in unchecked and verdict == "UNKNOWN":
            result["verdicts"][stage] = "UNCHECKED"
        elif verdict == "PASS" and pending:
            result["verdicts"][stage] = "UNKNOWN"
    if "approval" in entry:
        result["approval"] = entry["approval"]
    return {**link, **version_data, **result, "observations": sources,
            "delivery_confirmed": delivery_confirmed,
            "edit_after_test": changed if test else None, "pending": pending,
            "gaps": gaps + result["gaps"]}


def review(args, data):
    if not args.index or not args.repo:
        raise ValueError("review-1 requires --index and --repo")
    if not (args.repo / ".git").is_dir():
        raise ValueError("select an ordinary Git checkout root")
    validate(data)
    history = load_histories(args.index)
    scope = select(history, data, since=args.since, until=args.until, timezone=args.timezone)
    selected = snapshot_paths(args.snapshot)
    entries = {entry["id"]: entry for entry in data["entries"]}
    cases = [_case(entries[link["id"]], link, history, args.repo, selected)
             for link in scope["links"]]
    return report(cases, window=scope["window"], gaps=scope["gaps"],
                  candidates=scope["candidates"], deliveries=scope["deliveries"])
