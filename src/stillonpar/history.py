"""Read selected, offline thread/turns/list exports. Never evaluate their contents."""

import hashlib
import json
import re
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path

from .order import bounds, consistent_item, consistent_turn, edit_after, turn_end_us
from .evaluate import loads

# These exact clients were exercised with both formats. Coverage of
# unrecognized events and later versions must still be checked separately.
READERS_TESTED = ("0.172.0-alpha.2", "0.180.0")
# Preserve RC2's tie-break for existing turn tokens across repeated exports.
_SOURCE = "codex-cli 0.172.0-alpha.2"
_STATUSES = {"completed", "failed", "interrupted", "cancelled", "canceled", "inProgress"}


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[\w.:-]{1,256}", value):
        raise ValueError("expected a history identifier")
    return value


def _number(value):
    if value is not None and (type(value) is not int or not -(1 << 63) <= value < 1 << 63):
        raise ValueError("expected a signed 64-bit integer history field or null")
    return value


def _read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a regular history file")
    data = loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("expected a history object")
    return data


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _masked(text):
    """Mask common paths and credentials without rewriting other JSON literals."""
    text = re.sub(r"[^\w\s]*(?:/|~[/\\]|[A-Za-z]:\\)\S+", "[path]", text)
    return re.sub(r"(?i)\b(token|password|secret|api[_-]?key|bearer)[= :]+\S+", "[hidden]", text)


def _display(text):
    """Extra safeguards for opted-in, already sanitized previews."""
    return _masked("".join(c if c.isprintable() else " " for c in text))


def _incomplete(data):
    return data.get("truncated") or any(data.get(k) for k in (
        "nextItemsCursor", "itemsNextCursor", "itemsCursor", "nextCursor"
    ))


def _item(raw, position, where, gaps, text_mode):
    if not isinstance(raw, dict):
        raise ValueError("expected an item object")
    before = len(gaps)
    kind = _identifier(raw.get("type") or "unknown")
    identifier = raw.get("id")
    if identifier is None:
        gaps.append(f"{where} missing item ID")
    item = {"type": kind, "id": "" if identifier is None else _identifier(identifier),
            "position": position}
    if _incomplete(raw):
        gaps.append(f"{where} truncated item")
    if raw.get("outputDeferred"):
        gaps.append(f"{where} deferred item output")
    if "sourceLine" in raw:
        item["line"] = _number(raw["sourceLine"])
    if (call := raw.get("callId", raw.get("call_id"))) is not None:
        item["call_id"] = _identifier(call)
    for field, name in (("startedAt", "started_at"), ("completedAt", "completed_at"),
                        ("startedAtMs", "started_at_ms"), ("completedAtMs", "completed_at_ms")):
        if field in raw:
            item[name] = _number(raw[field])
    if kind in {"fileChange", "commandExecution"}:
        item["status"] = _identifier(raw.get("status") or "unknown")
        if item["status"] not in _STATUSES:
            gaps.append(f"{where} missing or unknown item status")
    if kind == "commandExecution":
        item["exitCode"] = _number(raw.get("exitCode"))
        if item["exitCode"] is None:
            gaps.append(f"{where} missing command exit code")
        command = raw.get("command")
        if isinstance(command, str) and command:
            item["command_sha256"] = _digest(command)
            if text_mode == "preview":
                item["command"] = _display(command)
        else:
            gaps.append(f"{where} missing command")
    elif kind == "fileChange":
        if not raw.get("changes"):
            gaps.append(f"{where} missing changes")
    elif kind in {"userMessage", "agentMessage"}:
        if kind == "agentMessage":
            text = raw.get("text")
            if raw.get("phase") is not None:
                item["phase"] = _identifier(raw["phase"])
        else:
            content = raw.get("content", [])
            if not isinstance(content, list):
                raise ValueError("expected a user content list")
            parts = [p["text"] for p in content if isinstance(p, dict)
                     and p.get("type") == "text" and isinstance(p.get("text"), str)]
            if len(parts) != len(content):
                gaps.append(f"{where} unknown user content")
            if any(_incomplete(p) for p in content if isinstance(p, dict)):
                gaps.append(f"{where} truncated user content")
            text = " ".join(parts)
        if not isinstance(text, str) or not text.strip():
            gaps.append(f"{where} missing message text")
        elif text_mode == "preview":
            item["text"] = _display(text)
        elif text_mode == "suggest" and kind == "userMessage":
            item["text"] = _masked(text)
    else:
        gaps.append(f"{where} unknown item {kind}")
    item["complete"] = len(gaps) == before
    return item


def _recorded_time(record, field, us):
    """Keep the containing millisecond and any finer rollout precision."""
    if us is not None:
        record[field + "_ms"] = us // 1000
        if us % 1000:
            record[field + "_us"] = us


def _turn(raw, location, metadata, where, gaps, text_mode, *, recorded=None):
    if not isinstance(raw, dict):
        raise ValueError("expected a turn object")
    status = _identifier(raw.get("status") or "unknown")
    started, ended = _number(raw.get("startedAt")), _number(raw.get("completedAt"))
    times = {"started_at": started, "completed_at": ended,
             "completed_at_ms": _number(raw.get("completedAtMs"))}
    if "startedAtMs" in raw:
        times["started_at_ms"] = _number(raw["startedAtMs"])
    if recorded:
        for field in ("started_at", "completed_at"):
            _recorded_time(times, field, recorded.get(field))
    unambiguous = consistent_turn(times)
    if status not in _STATUSES:
        gaps.append(f"{where} missing or unknown turn status")
    if (not unambiguous or bounds(times, "started_at")[0] is None
            or bounds(times, "completed_at")[0] is None):
        gaps.append(f"{where} incomplete or inconsistent times")
    view = _identifier(raw.get("itemsView") or "unknown")
    if view != "full" or _incomplete(raw):
        gaps.append(f"{where} incomplete items")
    events = raw.get("items")
    if events is None or events == []:
        gaps.append(f"{where} missing items")
        events = []
    if not isinstance(events, list):
        raise ValueError("expected an item list")
    items, identifiers = [], set()
    for pos, event in enumerate(events, 1):
        item = _item(event, pos, f"{where} item {pos}", gaps, text_mode)
        if recorded:
            _recorded_time(item, "completed_at", recorded["items"].get(item["line"]))
        if not consistent_item(times, item):
            gaps.append(f"{where} item {pos} inconsistent times")
            item["complete"] = False
            item["time_conflict"] = True
        if item["id"] and item["id"] in identifiers:
            unambiguous = False
            gaps.append(f"{where} item {pos} duplicate item ID")
        identifiers.add(item["id"])
        items.append(item)
    turn = {
        **metadata, "id": _identifier(raw.get("id")), "status": status,
        "revision": _digest(json.dumps(raw, sort_keys=True, separators=(",", ":"))),
        "items_view": view,
        "complete": bool(items) and view == "full" and not _incomplete(raw) and unambiguous,
        "locations": [dict(location, source=metadata["source"], archived=metadata["archived"],
                           full_request=metadata["full_request"])],
        **times, "items": items,
    }
    turn["edit_after_command"] = edit_after([(turn, item) for item in items])
    return turn


def _cursor(value):
    if value is not None and (not isinstance(value, str) or not value):
        raise ValueError("invalid history cursor")
    return value


def _read_index(index, ordinal, gaps, text_mode, order_gaps):
    if index.suffix == ".jsonl":
        from .prepare_rollout import read_rollout
        return read_rollout(index, ordinal, gaps, text_mode)
    manifest = _read(index)
    production = manifest.get("format") == "stillonpar-codex-pages-1"
    fixture = "format" not in manifest and manifest.get("fixture") == "stillonpar-synthetic-pages-1"
    if not (production or fixture) or manifest.get("method") != "thread/turns/list":
        raise ValueError("unsupported Codex index format or method")
    pages = manifest.get("pages")
    if not isinstance(pages, list):
        raise ValueError("expected a list of Codex pages")
    source = manifest.get("source")
    if not isinstance(source, str) or not re.fullmatch(r"[\w. -]{1,128}", source):
        raise ValueError("invalid Codex source")
    if source not in {f"codex-cli {v}" for v in READERS_TESTED}:
        gaps.append(f"index {ordinal} unverified source version")
    archived, branch = manifest.get("archived", False), manifest.get("branch")
    if type(archived) is not bool:
        raise ValueError("expected a boolean archive flag")
    if branch is not None:
        _identifier(branch)
    cursors, by_cursor = {}, {}
    thread = direction = None
    for page_number, entry in enumerate(pages, 1):
        where = f"index {ordinal} page {page_number}"
        if not isinstance(entry, dict) or not isinstance(entry.get("params"), dict):
            raise ValueError("expected a page with request parameters")
        file, params = entry.get("file"), entry["params"]
        if not isinstance(file, str) or not file or Path(file).name != file or file == "..":
            raise ValueError("pages must be siblings of the selected index")
        page_thread = _identifier(params.get("threadId"))
        order = params.get("sortDirection")
        if order is None and production:
            order = "desc"
        if order not in ("asc", "desc"):
            raise ValueError("expected a page sort direction")
        if thread is not None and (page_thread, order) != (thread, direction):
            raise ValueError("provide a separate index per thread and order")
        thread, direction = page_thread, order
        cursor = _cursor(params.get("cursor"))
        if params.get("itemsView") != "full":
            gaps.append(f"{where} partial items requested")
        path = index.parent / file
        if not path.exists():
            gaps.append(f"{where} missing page")
            continue
        try:
            page = _read(path)
        except (json.JSONDecodeError, UnicodeError, OSError):
            gaps.append(f"{where} unreadable or truncated page")
            continue
        data = page.get("data")
        if not isinstance(data, list):
            raise ValueError("expected a turn list")
        following = _cursor(page.get("nextCursor"))
        if page.get("truncated") or "nextCursor" not in page:
            gaps.append(f"{where} truncated or missing cursor")
        turns = []
        for turn_number, raw in enumerate(data, 1):
            location = {"index": ordinal, "page": page_number, "turn": turn_number,
                        "page_truncated": bool(page.get("truncated"))}
            metadata = {"full_request": params.get("itemsView") == "full", "source": source, "thread": thread, "archived": archived, "branch": branch}
            turns.append(_turn(raw, location, metadata, f"{where} turn {turn_number}",
                               gaps, text_mode))
        if direction == "desc":
            turns.reverse()
        response = following, tuple(turn["revision"] for turn in turns)
        if cursors.setdefault(cursor, response) != response:
            order_gaps.append(f"{where} inconsistent pagination")
        by_cursor.setdefault(cursor, []).extend(turns)

    # Use the forward chain, independent of the order of files in the index.
    chain, seen, cursor = [], set(), None
    while cursor in cursors and cursor not in seen:
        seen.add(cursor)
        chain.append(cursor)
        cursor, _ = cursors[cursor]
        if cursor is None:
            break
    if cursor is not None or len(seen) != len(cursors) or not seen:
        order_gaps.append(f"index {ordinal} missing, disconnected or cyclic pages")
        chain.extend(c for c in cursors if c not in seen)
    if direction == "desc":
        chain.reverse()
    result = [turn for c in chain for turn in by_cursor[c]]
    if not result:
        gaps.append(f"index {ordinal} no turns in saved pages, verify source coverage")
    return result


def _cursor_order(parents, gaps):
    """Visit predecessors first, dropping only edges that close a cycle."""
    # Use an explicit stack so long sessions do not exhaust the recursion limit.
    active, done = set(), set()
    for root in parents:
        stack = [root]
        while stack:
            node = stack.pop()
            if node in done:
                continue
            if node in active:
                active.remove(node)
                done.add(node)
                yield node
                continue
            active.add(node)
            stack.append(node)
            for parent in tuple(parents[node]):
                if parent in active:
                    gaps.append(f"conflicting cursor order for thread {node[0]} turn {node[2]}")
                    del parents[node][parent]
                else:
                    stack.append(parent)


def _sort_keys(parents, gaps):
    """Merge cursor constraints for display only. Never change event times."""
    keys, earliest = {}, {}
    for node in _cursor_order(parents, gaps):
        when, latest = node[-2:]
        previous = max((earliest[p] for p in parents[node] if earliest[p] is not None),
                       default=None)
        if when is not None and previous is not None and when < previous:
            if previous <= latest:
                when = previous
            else:
                gaps.append(f"cursor order conflicts with times for thread {node[0]} turn {node[2]}")
        earliest[node] = previous if when is None else when
        keys[node] = when is None, when, 0

    # Count backwards from the earliest dated successor across all selected
    # indexes. A shared turn can have several successors or predecessors.
    for node in reversed(keys):
        missing, anchor, position = keys[node]
        for parent in parents[node]:
            if parent[-2] is None or keys[parent][1] == anchor:
                keys[parent] = min(keys[parent], (missing, anchor, position - 1))
    return keys


def full_sources(turn):
    """One occurrence must supply both the requested source and a full page."""
    return {loc["source"] for loc in turn["locations"]
            if loc["full_request"] and not loc["page_truncated"]}


def _link_pages(pages, parents, order_gaps):
    """A page can repeat an earlier suffix. Never discard its own order."""
    positions, tail = {}, None
    for page in pages:
        overlap = any(node in positions for node in page)
        if tail is not None and not overlap:
            parents[page[0]][tail] = None
        last = -1
        for node in page:
            if node not in positions:
                positions[node] = len(positions)
                tail = node
            if positions[node] < last:
                order_gaps.append(f"overlapping pages disagree on order for thread {node[0]} turn {node[2]}")
            last = positions[node]
        for earlier, later in pairwise(page):
            if earlier != later:
                parents[later][earlier] = None


def _check_bulk_source(nodes, groups, parents, order_gaps):
    """The chosen last turn needs cursor evidence or a strictly later end."""
    if len(nodes) < 2:
        return
    message = "ambiguous handoff, repeat --turn TOKEN with the delivery source last"
    if order_gaps:
        raise ValueError(message)
    source = nodes[-1]
    earlier, stack = set(), [source]
    while stack:
        for parent in parents[stack.pop()]:
            if parent not in earlier:
                earlier.add(parent)
                stack.append(parent)
    earliest_end = turn_end_us(groups[source][0])
    for node in nodes[:-1]:
        if node in earlier:
            continue
        turn = groups[node][0]
        if (earliest_end is None or turn_end_us(turn) is None
                or bounds(turn, "completed_at")[1] >= earliest_end):
            raise ValueError(message)


def load_histories(indexes: Iterable[Path], *, include_text=False, for_suggestions=False,
                   require_bulk_order=False) -> dict:
    """Merge explicitly selected exports. A completed turn makes no delivery claim."""
    text_mode = "suggest" if for_suggestions else "preview" if include_text else None
    gaps, order_gaps, revisions, parents, groups = [], [], {}, {}, {}
    for ordinal, index in enumerate(indexes, 1):
        pages = {}
        for turn in _read_index(index, ordinal, gaps, text_mode, order_gaps):
            key = turn["thread"], turn["branch"], turn["id"]
            # Revisions with the same time bounds share a cursor position,
            # but retain independent evidence and locations.
            when, latest = bounds(turn, "started_at")
            if when is None:
                when, latest = bounds(turn, "completed_at")
            node = (*key, when, latest)
            parents.setdefault(node, {})
            pages.setdefault(turn["locations"][0]["page"], []).append(node)
            previous = revisions.setdefault(key, {})
            revision = turn["revision"]
            if revision in previous:
                previous[revision]["locations"].extend(turn["locations"])
                continue
            if previous:
                gaps.append(f"multiple revisions for thread {key[0]} turn {key[2]}")
            previous[revision] = turn
            groups.setdefault(node, []).append(turn)
        _link_pages(pages.values(), parents, order_gaps)

    keys = _sort_keys(parents, order_gaps)
    gaps.extend(order_gaps)
    nodes = sorted(groups, key=keys.get)
    if require_bulk_order:
        _check_bulk_source(nodes, groups, parents, order_gaps)
    turns = [turn for node in nodes for turn in groups[node]]

    for turn in turns:
        locations = turn["locations"]
        locations.sort(key=lambda loc: (loc["index"], loc["page"], loc["turn"]))
        turn["location"] = {key: locations[0][key] for key in ("index", "page", "turn")}
        turn["full_request"] = any(loc["full_request"] for loc in locations)
        available = full_sources(turn)
        turn["complete"] &= bool(available)
        turn["archived"] = all(loc["archived"] for loc in locations)
        turn["sources"] = sorted({loc["source"] for loc in locations})
        preferred = available or turn["sources"]
        turn["source"] = _SOURCE if _SOURCE in preferred else min(preferred)
    return {"turns": turns, "gaps": gaps}


def load_history(index: Path, *, include_text=False) -> dict:
    return load_histories([index], include_text=include_text)
