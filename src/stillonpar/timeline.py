"""Join declarations to selected turns. Never infer a delivery from a timestamp."""
from collections import defaultdict
from datetime import date, datetime
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .evaluate import loads
from .history import full_sources, load_histories
from .order import (bounds, consistent_turn, edit_after, epoch_us, event_span,
                    latest_start_us, turn_end_us)
from .report import safe


def label(value, name):
    if not isinstance(value, str) or not value.isprintable() or not value.strip():
        raise ValueError(f"missing or invalid {name}")
    return value


def instant(value):
    """Original decoder retained for reading existing trial events."""
    parsed = datetime.fromisoformat(label(value, "timestamp"))
    if parsed.tzinfo is None:
        raise ValueError("include a time zone offset in the timestamp")
    return parsed


def strict_instant(value):
    """Reject offsets that roll over and fractions that move a cutoff on parsing."""
    if not isinstance(value, str) or not re.fullmatch(
            r"\d{4}-\d\d-\d\d[Tt ]\d\d:\d\d(?::\d\d(?:[.,]\d{1,6}0*)?)?"
            r"(?:Z|[+-](?:[01]\d|2[0-3]):?[0-5]\d)", value, re.ASCII):
        raise ValueError("expected an ISO timestamp with a valid time zone offset "
                         "and at most microsecond precision")
    return instant(value)


def records(value, name):
    if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
        raise ValueError(f"{name} must be an array of objects")
    return value


def window(since=None, until=None, timezone="UTC"):
    try:
        zone = ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("unknown time zone") from exc
    first = date.fromisoformat(since) if since is not None else date.min
    end = date.fromisoformat(until) if until is not None else None
    if end and first >= end:
        raise ValueError("--until must follow --since")

    def includes(stamp):
        try:
            day = strict_instant(stamp).astimezone(zone).date()
        except OverflowError as exc:
            raise ValueError("timestamp outside the supported range") from exc
        return first <= day and (end is None or day < end)

    return includes


def available_at(turn, item, cutoff, end_us):
    """Require a completed event by D. A whole second can span the cutoff."""
    if item.get("time_conflict") or not consistent_turn(turn):
        return False
    done = (end_us if bounds(item, "completed_at")[0] is None
            else event_span(turn, item)[1])
    return done is not None and done <= cutoff


def _response_proves_overlap(turn, last_start, cutoff):
    """Bound an open source without assigning a turn end to its undated items."""
    if not turn["complete"] or bounds(turn, "completed_at")[0] is not None:
        return False
    for item in turn["items"]:
        if (item["type"] == "agentMessage" and item.get("phase") in (None, "final_answer")
                and item["complete"] and not item.get("time_conflict")):
            # A precise item start can narrow a whole-second completion.
            # No explicit completion means there is no upper bound here.
            low, high = event_span(turn, item)
            if high is not None and last_start <= low <= high <= cutoff:
                return True
    return False


def _supplied_pins(ref):
    """Retain recognizable unresolved selectors without echoing opaque extras."""
    formats = {"revision": r"[0-9a-f]{64}", "branch": r"[\w.:-]{1,256}",
               "source_version": r"[\w. +-]{1,128}"}
    pins = {key: ref[key] for key, pattern in formats.items()
            if isinstance(ref.get(key), str) and re.fullmatch(pattern, ref[key])}
    if "branch" in ref and ref["branch"] is None:
        pins["branch"] = None  # Explicitly selecting the unbranched source is meaningful.
    return pins


def _choices(ref, by_turn):
    key = label(ref.get("thread"), "thread"), label(ref.get("turn"), "turn")
    version = label(ref["source_version"], "source version") if "source_version" in ref else None
    matches = [turn for turn in by_turn.get(key, ())
               if all(k not in ref or ref[k] == turn[k] for k in ("branch", "revision"))
               and (version is None or version in turn["sources"])]
    return key, version, matches


def _possibly_present(turn, cutoff):
    start = bounds(turn, "started_at")[0]
    return start is None or start <= cutoff or not consistent_turn(turn)


def bind(entry, by_turn):
    """Resolve ordered, human-assigned aliases without discarding missing links."""
    aliases, gaps, refs = set(), [], []
    visible = []
    withdrawals = {rule["until"] for rule in records(entry.get("requirements", []), "requirements")
                   if isinstance(rule.get("until"), str)}
    references = records(entry.get("turns", []), "turns")
    previous_start = latest_start = None
    session_starts = {}
    cutoff = epoch_us(strict_instant(entry["at"]))
    selected = set()
    for ref in references:
        alias = label(ref.get("id"), "turn alias")
        if alias in aliases:
            raise ValueError("duplicate turn alias")
        aliases.add(alias)
        key, version, matches = _choices(ref, by_turn)
        # A client version is not a revision pin. Losing the full payload
        # of one matching revision must not select a different revision.
        found = matches[0] if len(matches) == 1 else None
        partial = None
        if found and version and version not in full_sources(found):
            partial, found = found, None
        excluded = []
        # An inconsistent turn cannot prove that its response lies entirely
        # in the future. Keep the gap, without admitting any of its events.
        when, latest = bounds(found, "started_at") if found and consistent_turn(found) else (None, None)
        # A named withdrawal has its own effective time. Requiring overlap
        # would discard a waiver between a dated reply and the handoff when
        # the source end is absent. The clause checks still require the actual
        # user messages and their order. Never infer that from alias order.
        withdrawal = alias in withdrawals and alias != entry.get("source")
        if when is not None and when > cutoff:
            gaps.append(f"{alias} starts after the declaration")
            if not withdrawal:
                found = None
        if partial is not None:
            gaps.append(f"{alias} lacks a full page from the selected source version")
        elif not found:
            reason = "a missing or future" if len(matches) < 2 else "an ambiguous"
            gaps.append(f"{alias} has {reason} turn reference")
        else:
            # One logical turn cannot serve as both an instruction and its
            # subsequent withdrawal merely by selecting two revisions.
            identity = (*key, found["branch"])
            if identity in selected:
                raise ValueError("duplicate resolved turn in one declaration")
            selected.add(identity)
            end_us = turn_end_us(found)
            session = found["thread"], found["branch"]
            if previous_start is not None and end_us is not None:
                # Even a missing or coarse start cannot follow a proven end.
                if bounds(found, "completed_at")[1] < previous_start:
                    raise ValueError("list bound turns in chronological order")
            if when is not None and not withdrawal:
                if previous_start is not None and latest < previous_start:
                    # The explicit source stays last even if its session was
                    # already open when another session supplied a clarification.
                    if (alias != entry.get("source") or latest < session_starts.get(session, when)
                            or (end_us is None and not _response_proves_overlap(found, latest_start, cutoff))):
                        raise ValueError("list bound turns in chronological order")
                previous_start = when if previous_start is None else max(when, previous_start)
                support_bound = latest_start_us(found)
                latest_start = support_bound if latest_start is None else max(support_bound, latest_start)
                session_starts[session] = max(when, session_starts.get(session, when))
            for item in found["items"]:
                if not available_at(found, item, cutoff, end_us):
                    excluded.append(item["position"])
                    continue
                if item["type"] in ("commandExecution", "fileChange"):
                    visible.append((found, item))
            if excluded:
                gaps.append(f"{alias} items after declaration or without reliable time bounds")
        bound = {"id": alias, "thread": key[0], "turn": key[1],
                 "excluded_positions": excluded,
                 "revision": found["revision"] if found else None,
                 "branch": found["branch"] if found else None}
        if found and version:
            bound["source_version"] = version
        elif not found and (pins := _supplied_pins(ref)):
            bound["supplied"] = pins
        # A matching partial occurrence can constrain a later demand. Keep
        # the binding unresolved so approval and review still require the
        # complete selected source, even when another client has a full copy.
        if partial and alias == entry.get("source") and _possibly_present(partial, cutoff):
            bound["timing_only"] = {k: partial[k] for k in ("revision", "branch")}
            end = turn_end_us(partial)
            excluded.extend(item["position"] for item in partial["items"]
                            if item["type"] == "agentMessage" and not available_at(partial, item, cutoff, end))
        elif alias == entry.get("source") and len(matches) > 1:
            # Do not pick a revision. Only their common timing implications
            # may constrain a demand from an independently resolved turn.
            bound["timing_candidates"] = [
                {k: t[k] for k in ("revision", "branch")}
                for t in sorted(matches, key=lambda t: (t["revision"], t["branch"] or ""))
                if _possibly_present(t, cutoff)]
        refs.append(bound)
    edit_after_command = edit_after(visible)
    if edit_after_command is None:
        gaps.append("command and edit order uncertain across overlapping turns")
    source = entry.get("source")
    if source is not None and label(source, "delivery source") not in aliases:
        raise ValueError("unknown delivery source alias")
    if source is not None and source != refs[-1]["id"]:
        raise ValueError("end each declaration with its source turn")
    if source is None:
        gaps.append("no explicit source for this declaration")
    return {"id": entry["id"], "task": entry["task"], "kind": entry["kind"],
            "edit_after_command": edit_after_command,
            "at": entry["at"], "source": source, "turns": refs, "gaps": gaps}


def select(history, data, *, since=None, until=None, timezone="UTC"):
    if not isinstance(data, dict) or data.get("format") != "review-1":
        raise ValueError("expected review-1 declarations")
    includes = window(since, until, timezone)
    entries, tasks, by_turn = {}, defaultdict(list), defaultdict(list)
    for turn in history["turns"]:
        by_turn[turn["thread"], turn["id"]].append(turn)
    for entry in records(data.get("entries"), "entries"):
        ident = label(entry.get("id"), "entry ID")
        if ident in entries:
            raise ValueError("duplicate entry ID")
        task = label(entry.get("task"), "task")
        if entry.get("kind") not in ("delivery", "candidate", "not_delivered", "cancelled", "interrupted"):
            raise ValueError("invalid or missing declaration kind")
        entries[ident] = entry
        tasks[task].append(ident)

    links, candidates = [], []
    for ident, entry in entries.items():
        if not includes(entry.get("at")):
            continue
        link = bind(entry, by_turn)
        link["related"] = [other for other in tasks[entry["task"]] if other != ident]
        (candidates if entry["kind"] == "candidate" else links).append(link)
    return {**history, "links": links, "candidates": candidates,
            "window": {"since": since, "until": until, "timezone": timezone},
            "deliveries": sum(row["kind"] == "delivery" for row in links)}


def timeline(args):
    history = load_histories(args.index, include_text=args.include_text)
    if not args.links and (args.since or args.until):
        raise ValueError("date selection requires --links with explicit times")
    data = loads(args.links.read_text(encoding="utf-8")) if args.links else {
        "format": "review-1", "entries": []}
    return select(history, data, since=args.since, until=args.until, timezone=args.timezone)


def render_timeline(result):
    lines = []
    for turn in result["turns"]:
        lines.append(f"{turn['thread']} / {turn['id']}  {turn['status']}"
                     + ("  archived" if turn["archived"] else ""))
        for item in turn["items"]:
            line = f"  {item['position']}  {item['type']}  {item['id']}"
            if "status" in item:
                line += f"  status={item['status']}"
            if item["type"] == "commandExecution":
                line += f"  exit={item['exitCode']}  {item.get('command', '[hidden]')}"
            elif "text" in item:
                line += f"  {item['text']}"
            lines.append(line)
        if turn["edit_after_command"]:
            lines.append("  Review edit after command before relying on the result.")
    for link in [*result["links"], *result["candidates"]]:
        lines.append(f"{link['at']}  {link['kind']}  {link['task']}  {link['id']}")
        if link["edit_after_command"]:
            lines.append("  Review edit after command in the linked turns.")
        lines.extend("  Gap  " + gap for gap in link["gaps"])
    lines.extend("Gap  " + gap for gap in result["gaps"])
    lines.append(f"Declared deliveries in window  {result['deliveries']}")
    return "\n".join(map(safe, lines))
