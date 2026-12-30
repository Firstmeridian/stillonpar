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


def consistent_turn(turn):
    first, _ = bounds(turn, "started_at")
    _, last = bounds(turn, "completed_at")
    return ((first is None or first // SECOND == turn["started_at"]) and
            (last is None or last // SECOND == turn["completed_at"]) and
            (first is None or last is None or first <= last))


def consistent_item(turn, item):
    """An explicit item time must agree with its other units and fit the turn."""
    times = [bounds(turn, "started_at")[0]]
    for field in ("started_at", "completed_at"):
        value, _ = bounds(item, field)
        if item.get(field) is not None and item[field] != value // SECOND:
            return False
        times.append(value)
    times.append(bounds(turn, "completed_at")[1])
    known = [value for value in times if value is not None]
    return known == sorted(known)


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


def _span(turn, item):
    lower, upper = bounds(item, "completed_at")
    if lower is not None:
        return lower, upper
    lower, _ = bounds(item, "started_at")
    if lower is None:
        lower, _ = bounds(turn, "started_at")
    return lower, bounds(turn, "completed_at")[1]


def precedes(first, second):
    """Return True, False or None when the order is unobservable."""
    a, x = first
    b, y = second
    if x.get("time_conflict") or y.get("time_conflict"):
        return None
    low, high = _span(a, x)
    other_low, other_high = _span(b, y)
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
