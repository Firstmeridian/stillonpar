"""Event order for deliveries that combine overlapping sessions."""


def _span(turn, item):
    exact = item.get("completed_at_ms")
    if exact is not None:
        return exact, exact
    # Whole seconds do not resolve two events within the same second.
    if item.get("completed_at") is not None:
        start = item["completed_at"] * 1000
        return start, start + 999
    lower = item.get("started_at_ms")
    start = item.get("started_at")
    if start is None:
        start = turn["started_at"]
    if lower is None and start is not None:
        lower = start * 1000
    upper = turn.get("completed_at_ms")
    if upper is None and turn["completed_at"] is not None:
        upper = turn["completed_at"] * 1000 + 999
    return lower, upper


def precedes(first, second):
    """Return True, False or None when the order is unobservable."""
    a, x = first
    b, y = second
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
