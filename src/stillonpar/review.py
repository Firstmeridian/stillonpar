"""Join approved, dated clauses and independently observed outputs at exact versions."""

from dataclasses import dataclass

from .evaluate import evaluate
from .history import load_histories
from .labels import missing_observer
from .mappings import mappings, snapshot_paths
from .order import (bounds, consistent_turn, edit_after, epoch_us, event_span,
                    ordered_instructions, precedes, readings, turn_end_us)
from .prepare_bindings import WITHDRAWAL_CUTOFF, validate
from .report import report
from .timeline import available_at, label, records, select, strict_instant


def _possible_reply(turn, item, cutoff):
    earliest, _ = event_span(turn, item)
    return item.get("time_conflict") or earliest is None or earliest <= cutoff


def _lookup(link, history):
    turns = {(t["thread"], t["id"], t["revision"], t["branch"]): t
             for t in history["turns"]}
    result, original_source = {}, None
    cutoff = epoch_us(strict_instant(link["at"]))
    for ref in link["turns"]:
        selected = ref.get("timing_only", ref)
        turn = turns.get((ref["thread"], ref["turn"], selected["revision"], selected["branch"]))
        if ref["id"] == link["source"]:
            original_source = turn
        if turn and "timing_only" in ref:
            # A different occurrence may have supplied the complete payload.
            # The selected one can supply response timing only.
            turn = dict(turn, complete=False, full_request=False,
                        items=[item for item in turn["items"] if item["type"] == "agentMessage"])
        if turn and ref["excluded_positions"]:
            excluded = set(ref["excluded_positions"])
            # Approvals name a turn, not a particular user message. Keep
            # unavailable messages as gaps so an earlier one cannot stand in.
            items = []
            for item in turn["items"]:
                if item["position"] not in excluded:
                    items.append(item)
                elif item["type"] == "userMessage":
                    # Preserve content quality separately. A complete future
                    # withdrawal can establish that a clause still applied.
                    items.append(dict(item, excluded=True))
                elif item["type"] == "agentMessage" and _possible_reply(turn, item, cutoff):
                    # A reply spanning D may constrain demands at N, but
                    # cannot establish a delivery or restore an earlier reply.
                    items.append(dict(item, complete=False, excluded=True))
            turn = dict(turn, items=items)
        result[ref["id"]] = turn
    return result, original_source


@dataclass(frozen=True)
class _Response:
    """Keep the last reply's identity separate from its possible completion times."""
    source: dict | None
    reply: dict | None = None
    span: tuple[int | None, int | None] | None = None
    alternatives: tuple[dict, ...] = ()
    candidate_end: int | None = None

    def candidates(self):
        return (self.reply,) if self.reply else self.alternatives

    def requires_order(self, origin, cutoff):
        # A closed turn is only an upper bound. A damaged reply or partial
        # export cannot use the legacy fallback for wholly undated items.
        if self.span is not None:
            return True
        if not self.source or self.source is origin:
            return False
        if not self.source["complete"] or self.alternatives or (self.reply and not self.reply["complete"]):
            return True
        # A legacy handoff may use only a turn already closed at that
        # declaration, even when the export contains no final message.
        return self.candidate_end is None or self.candidate_end > cutoff

    def follows(self, event):
        if event[1].get("time_conflict") or (not self.source and self.span is None):
            return None
        if self.span is not None:
            first, last = self.span
        elif self.reply:
            return precedes(event, (self.source, self.reply))
        else:
            # A missing reply cannot precede its own turn.
            first, last = bounds(self.source, "started_at")[0], None
        low, high = event_span(*event)
        if high is not None and first is not None and high < first:
            return True
        if low is not None and last is not None and last < low:
            return False
        if event[0] is self.source:
            # Even when the last reply cannot be identified, the instruction
            # may precede every candidate within this one ordered turn.
            positions = set()
            for reply in self.candidates():
                if not reply.get("time_conflict"):
                    positions.add(precedes(event, (self.source, reply)))
                elif low is not None and any(end < low for _, end in readings(reply, "completed_at")):
                    # Position cannot override a contrary completion reading.
                    return None
                else:
                    positions.add(event[1]["position"] < reply["position"])
            if len(positions) == 1:
                return positions.pop()
        return None


def _last_span(source, replies, last):
    """Only an answer known to be available by D can advance a prior cutoff."""
    # A wholly undated legacy reply can use the operator's turn end only
    # when it is complete and uniquely identified. Otherwise keep the
    # turn bounds and require agreement across possible local positions.
    if (last and last["complete"]
            and not any(bounds(r, k)[0] is not None for r in replies for k in ("started_at", "completed_at"))):
        return None
    # A clock conflict supplies only the independent bounds of its turn.
    spans = [event_span(source, {} if r.get("time_conflict") else r) for r in replies]
    available = [lo for r, (lo, _) in zip(replies, spans) if not r.get("excluded")]
    if available:
        first = max((lo for lo in available if lo is not None), default=None)
    else:
        # Any one of these answers could be the only one present at D.
        # Keep only a lower bound shared by all of them.
        starts = [lo for lo, _ in spans]
        first = None if None in starts else min(starts)
    if last and not last.get("time_conflict"):
        return first, event_span(source, last)[1]
    # When no last message is identifiable, keep the full possible range.
    ends = [hi for _, hi in spans]
    return first, None if None in ends else max(ends)


def _last_reply(source, replies):
    """Verify the candidate against every reply. Mixed precision can produce cycles."""
    if not replies:
        return None
    last = replies[0]
    for reply in replies[1:]:
        if precedes((source, last), (source, reply)) is True:
            last = reply
    if all(precedes((source, item), (source, last)) is True for item in replies if item is not last):
        return last
    return None


def _delivery_response(source, gaps, *, original):
    """A truncated reply may still give a reliable cutoff, never proof of D."""
    if source and not consistent_turn(source):
        # A broken end need not erase an earlier, independent instruction.
        # Require it to precede every competing reading, including a
        # reversed turn boundary. Use the original clocks before filtering
        # out instructions, commands or edits from a timing-only copy. They
        # can weaken a bound but never supply content or establish delivery.
        first = bounds(source, "started_at")[0]
        if first is not None:
            first = min(lo for record in (original, *original["items"])
                        for field in ("started_at", "completed_at") for lo, _ in readings(record, field))
        return _Response(source, span=(first, None))
    if source:
        # Use the same candidate end as listing and item availability.
        # A filtered-out item can still narrow the turn's last second.
        end = turn_end_us(original)
        replies = [item for item in source["items"] if item["type"] == "agentMessage"
                   and item.get("phase") in (None, "final_answer")]
        if replies:
            last = _last_reply(source, replies)
            # Even a uniquely latest reply might have arrived after D.
            # Do not use its position to override the earlier candidates.
            if last is None or (len(replies) > 1 and last.get("excluded")):
                gaps.append("cannot establish the last delivery response")
                known = _last_reply(source, [r for r in replies if not r.get("excluded")])
                # A later answer proven available can supersede an earlier
                # one even if a subsequent update straddles the declaration.
                candidates = tuple(replies)
                if known:
                    possible = [r for r in replies if r.get("excluded")
                                and precedes((source, r), (source, known)) is not True]
                    candidates = (known, *possible)
                return _Response(source, span=_last_span(source, replies, None), alternatives=candidates)
            if not source["complete"]:
                gaps.append("incomplete source, visible response used for timing only")
                last = dict(last, complete=False)
            return _Response(source, last, _last_span(source, replies, last), candidate_end=end)
        return _Response(source, candidate_end=end)
    return _Response(None)


def _ambiguous_response(ref, history, cutoff):
    """Require the instruction to precede the last reply in every possible copy."""
    pins = {(p["revision"], p["branch"]) for p in ref["timing_candidates"]}
    spans = []
    for turn in history["turns"]:
        if ((turn["thread"], turn["id"]) != (ref["thread"], ref["turn"])
                or (turn["revision"], turn["branch"]) not in pins):
            continue
        end = turn_end_us(turn)
        items = [i if available_at(turn, i, cutoff, end) else dict(i, excluded=True, complete=False)
                 for i in turn["items"] if i["type"] == "agentMessage" and _possible_reply(turn, i, cutoff)]
        candidate = _delivery_response(dict(turn, items=items), [], original=turn)
        spans.append(candidate.span or event_span(turn, {}))
    starts, ends = zip(*spans)
    return _Response(None, span=(None if None in starts else min(starts),
                                 None if None in ends else max(ends)))


def _late(response, event):
    """Use the source's full end interval if the final response is unavailable."""
    source, reply = response.source, response.reply
    if response.span is not None or (reply and not reply.get("time_conflict")):
        if response.follows(event) is False:
            return "after the delivery response"
    elif source and consistent_turn(source) and not event[1].get("time_conflict"):
        _, end = bounds(source, "completed_at")
        start, _ = event_span(*event)
        if end is not None and start is not None and end < start:
            return "after the delivery source ended"
    return None


def _instructions(turn):
    if turn and turn["complete"] and turn["full_request"]:
        messages = [item for item in turn["items"] if item["type"] == "userMessage"]
        if all(item["complete"] for item in messages):
            return messages
    return []


def _withdrawal(turn, messages, response, cutoff):
    """Compare every possible withdrawal in the named turn to both boundaries."""
    delivery_order, response_order = set(), set()
    witnessed = turn is response.source and any(not r.get("excluded") for r in response.candidates())
    for item in messages:
        event = turn, item
        low, high = event_span(*event)
        earlier = response.follows(event)
        response_order.add({True: "before", False: "after", None: "uncertain"}[earlier])
        if low is not None and low > cutoff:
            delivery_order.add("after")
        elif high is not None and high < cutoff:
            delivery_order.add("before")
        elif witnessed and earlier is True and not item.get("excluded"):
            # Local item order can place an undated instruction before a
            # response available at handoff. Never transfer that order across turns.
            delivery_order.add("before")
        else:
            delivery_order.add("uncertain")
    # The approval identifies a turn, not a convenient message from it.
    return {"at_delivery": delivery_order.pop() if len(delivery_order) == 1 else "uncertain",
            "relative_to_response": response_order.pop() if len(response_order) == 1 else "uncertain"}


def _clauses(entry, turns, response, gaps):
    """Pending changes cannot become active criteria or silent withdrawals."""
    approved, pending, evidence, ids = [], [], [], set()
    cutoff = epoch_us(strict_instant(entry["at"]))
    for rule in records(entry.get("requirements", []), "requirements"):
        ident = label(rule.get("id"), "requirement ID")
        if ident in ids:
            raise ValueError("duplicate requirement ID")
        ids.add(ident)
        start = label(rule.get("from"), "clause source")
        origin = turns.get(start)
        messages = _instructions(origin)
        reason = None
        uses_turn_end = False
        if rule.get("approved") is not True:
            reason = "awaiting approval"
        elif not messages or any(m.get("excluded") for m in messages):
            reason = f"missing full user instruction at {start} by the declaration"
        else:
            for message in messages:
                event = origin, message
                if late := _late(response, event):
                    reason = f"user instruction at {start} {late}"
                    break
                if response.follows(event) is None:
                    if response.requires_order(origin, cutoff):
                        reason = f"user instruction at {start} cannot be ordered against the delivery response"
                        break
                    uses_turn_end = response.source is not None and response.source is not origin
        if rule.get("until") is not None:
            end = label(rule["until"], "withdrawal source")
            turn = turns.get(end)
            changes = _instructions(turn)
            timing = _withdrawal(turn, changes, response, cutoff)
            later = timing["at_delivery"] == "after"
            if not reason:
                if not changes:
                    reason = f"missing full user instruction at {end}"
                elif not ordered_instructions(origin, turn):
                    reason = "withdrawal order unconfirmed or reversed"
                elif timing["at_delivery"] == "uncertain":
                    reason = f"withdrawal at {end} cannot be ordered against the declaration"
                elif ("approval" in entry and entry.get("withdrawal_cutoff") != WITHDRAWAL_CUTOFF
                      and (later or any(_late(response, (turn, item)) for item in changes))):
                    reason = "refresh approval for the withdrawal at the declared delivery"
            evidence.append({"id": ident, "from": start, "until": end, **timing,
                             "status": "pending" if reason else "active" if later else "withdrawn"})
            if later:
                # Evaluate a copy. Keep the approved rule, including its until
                # pin, intact for receipts and for other declarations.
                rule = dict(rule, until=None)
        if reason:
            pending.append(ident)
            gaps.append(f"{ident} {reason}")
        else:
            if uses_turn_end and rule.get("until") is None:
                gaps.append(f"{ident} relies on the turn end. No reply time establishes order. "
                            "Please verify the instruction against the handoff.")
            approved.append(rule)
    return approved, pending, evidence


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
        if any(missing_observer(v) for v in metadata.values()):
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
    turns, original = _lookup(link, history)
    if link["source"] and link["turns"][-1].get("timing_candidates"):
        response = _ambiguous_response(link["turns"][-1], history, epoch_us(strict_instant(link["at"])))
    elif link["source"] and turns[link["source"]] is None:
        # An explicitly selected response still constrains new instructions
        # if its page disappears. Neither endpoint can now be established.
        # A legacy declaration without a source has no such reply binding.
        response = _Response(None, span=(None, None))
    else:
        response = _delivery_response(turns.get(link["source"]), gaps, original=original)
    clauses, pending, withdrawals = _clauses(entry, turns, response, gaps)
    version_data = mappings(repo, entry, selected)
    for stage, ref in version_data["references"].items():
        if ref["id"] is None:
            gaps.append(f"{stage} {ref['reason']}")
    versions = version_data["versions"]
    snapshots, sources, unchecked = _snapshots(entry, versions, gaps)
    delivery_confirmed = bool(response.reply and response.reply["complete"])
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
    if withdrawals:
        result.update(withdrawal_cutoff=WITHDRAWAL_CUTOFF, withdrawal_evidence=withdrawals)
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
