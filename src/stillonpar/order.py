"""Event order for deliveries that combine overlapping sessions."""
from datetime import datetime, timedelta, timezone


EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
SECOND = 1_000_000


def epoch_us(when):
    """Use integers for inclusive handoff comparisons, even outside float precision."""
    return (when - EPOCH) // timedelta(microseconds=1)


def bounds(record, field):
    """Possible UTC microseconds. Whole seconds alone cannot resolve event order."""
    exact = record.get(field + "_us")
    ms = record.get(field + "_ms")
    if exact is None and ms is not None:
        exact = ms * 1000
    if exact is not None:
        return exact, exact
    seconds = record.get(field)
    if seconds is None:
        return None, None
    return seconds * SECOND, (seconds + 1) * SECOND - 1


def readings(record, field):
    """Keep both intervals if a coarse clock contradicts the precise one."""
    first, last = bounds(record, field)
    if first is not None:
        yield first, last
        seconds = record.get(field)
        if seconds is not None and seconds != first // SECOND:
            yield bounds({field: seconds}, field)


def consistent_turn(turn):
    first, _ = bounds(turn, "started_at")
    _, last = bounds(turn, "completed_at")
    return ((turn.get("started_at") is None or first // SECOND == turn["started_at"]) and
            (turn.get("completed_at") is None or last // SECOND == turn["completed_at"]) and
            (first is None or last is None or first <= last))


def consistent_item(turn, item):
    """An explicit item time must agree with its other units and fit the turn."""
    earliest, _ = bounds(turn, "started_at")
    for field in ("started_at", "completed_at"):
        lower, upper = bounds(item, field)
        if lower is None:
            continue
        if item.get(field) is not None and item[field] != lower // SECOND:
            return False
        # Keep the earliest feasible instant in each successive interval.
        # A second-only completion can follow a precise start in that second.
        if earliest is not None and earliest > upper:
            return False
        earliest = lower if earliest is None else max(lower, earliest)
    _, end = bounds(turn, "completed_at")
    return earliest is None or end is None or earliest <= end


def turn_end_us(turn):
    """Share the last known turn time across listing, drafting and item availability."""
    lower, upper = bounds(turn, "completed_at")
    if lower is None or not consistent_turn(turn):
        return None
    if lower == upper:
        return lower
    # A coarse end includes any more precise time in its last recorded second.
    latest = lower
    for record in (turn, *turn["items"]):
        for field in ("started_at", "completed_at"):
            stamp, _ = bounds(record, field)
            if stamp is not None and latest < stamp <= upper:
                latest = stamp
    return latest


def latest_start_us(turn):
    """A turn cannot start after its known end or a reliable event within it."""
    first, latest = bounds(turn, "started_at")
    if first == latest or not consistent_turn(turn):
        return latest
    end = bounds(turn, "completed_at")[1]
    if end is not None:
        latest = min(latest, end)
    if turn["complete"]:
        for item in turn["items"]:
            if not item["complete"] or item.get("time_conflict"):
                continue
            for field in ("started_at", "completed_at"):
                upper = bounds(item, field)[1]
                if upper is not None:
                    latest = min(latest, upper)
    return latest


def event_span(turn, item):
    """Intersect the item's completion range with all known start and end bounds."""
    done, latest = bounds(item, "completed_at")
    lower = (bounds(turn, "started_at")[0], bounds(item, "started_at")[0], done)
    upper = (latest, bounds(turn, "completed_at")[1])
    return (max((t for t in lower if t is not None), default=None),
            min((t for t in upper if t is not None), default=None))


def precedes(first, second):
    """Return True, False or None when the order is unobservable."""
    a, x = first
    b, y = second
    if x.get("time_conflict") or y.get("time_conflict"):
        return None
    low, high = event_span(a, x)
    other_low, other_high = event_span(b, y)
    if high is not None and other_low is not None and high < other_low:
        return True
    if other_high is not None and low is not None and other_high < low:
        return False
    if a is b:
        return x["position"] < y["position"]
    return None


def ordered_instructions(first, second):
    """A clause names a turn, not a specific item, so require unambiguous order."""
    left, right = ([i for i in turn["items"] if i["type"] == "userMessage"]
                   for turn in (first, second))
    return bool(left and right) and all(precedes((first, x), (second, y)) is True
                                        for x in left for y in right)


def edit_after(events, command=None):
    """A later edit is known if any pair establishes it. Otherwise retain gaps."""
    commands = [command] if command else [(turn, item) for turn, item in events
                                        if item["type"] == "commandExecution"]
    uncertain = False
    for turn, item in events:
        if item["type"] != "fileChange" or item["status"] != "completed":
            continue
        for run in commands:
            relation = precedes(run, (turn, item))
            if relation is True:
                return True
            uncertain |= relation is None
    return None if uncertain else False
