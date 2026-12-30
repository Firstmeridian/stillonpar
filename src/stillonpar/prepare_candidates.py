"""Local selection handles, conservative literal suggestions and Git candidates."""
from datetime import timedelta
import json
import re

from .evaluate import loads
from .order import EPOCH, ordered_instructions, turn_end_us
from .prepare_bindings import digest
from .revisions import _git


def token(turn):
    return "t" + digest([turn[k] for k in ("thread", "branch", "id", "revision", "source")])[7:23]


def candidate_time(turn):
    """Do not round the last known item down to the turn's whole second."""
    end_us = turn_end_us(turn)
    if end_us is None:
        return None
    try:
        return (EPOCH + timedelta(microseconds=end_us)).isoformat()
    except OverflowError:
        return None


def describe(turn, include_text):
    items = turn["items"]
    row = {
        "token": token(turn),
        "session": "s" + digest([turn["thread"], turn["branch"]])[7:19],
        "candidate_at": candidate_time(turn), "source": turn["source"],
        "archived": turn["archived"], "status": turn["status"],
        "complete": turn["complete"], "instructions": sum(i["type"] == "userMessage" for i in items),
        "responses": sum(i["type"] == "agentMessage" for i in items),
        "commands": [{"position": i["position"], "exit": i.get("exitCode")} for i in items
                     if i["type"] == "commandExecution"],
        "edit_after_command": turn["edit_after_command"],
    }
    if include_text:
        row["preview"] = [{"position": i["position"], "type": i["type"],
                           "body": i.get("text", i.get("command", ""))[:320]}
                          for i in items if "text" in i or "command" in i]
    return row


def commits(repo, at, gaps):
    """Bound the walk to recent, reachable commits. No checkout, messages or diffs."""
    if repo is None:
        return []
    try:
        rows = _git(repo, "rev-list", "--max-count=5001", "--timestamp", "HEAD", "--").splitlines()
    except ValueError:
        gaps.append("Git candidates unavailable from HEAD")
        return []
    if len(rows) > 5000:
        gaps.append("Git search limited to 5000 commits reachable from HEAD")
    pairs = [(int(stamp), oid.decode("ascii")) for stamp, oid in
             (row.split() for row in rows[:5000])]
    if at is not None:
        pairs.sort(key=lambda pair: abs(pair[0] - at))
    return [{"id": oid, "committed_at": stamp, "offset_seconds": None if at is None else stamp - at}
            for stamp, oid in pairs[:5]]


# Suggestions are explicit opt-in. Never interpret free prose as a verified
# claim, match a subexpression inside a nested array, or parse a decimal as int.
_LITERAL = re.compile(r'(?<![\w.-])"?([A-Za-z_][A-Za-z0-9_]*)"?\s*(?:==?|:|：)\s*')
SENSITIVE_LITERAL = re.compile(r"password|passwd|passcode|token|bearer|api[ _-]?key|secret|"
                               r"credential|private[ _-]?key|authorization|密码|密钥|私钥|"
                               r"口令|令牌|凭据|授权码", re.I)
_WITHDRAW_MARKER = re.compile(r"\bwithdraw\b|撤回", re.I)
_WITHDRAW = re.compile(
    r'^\s*(?:(?i:withdraw)\s+|撤回\s*)("?)'
    r'(?P<field>[A-Za-z_][A-Za-z0-9_]*)\1(?=\s*(?:$|。|\.(?:\s|$)))')


def _assignments(text):
    decoder = json.JSONDecoder()
    offset = 0
    while match := _LITERAL.search(text, offset):
        offset = match.end()
        try:
            _, end = decoder.raw_decode(text, offset)
            value = loads(text[offset:end])
        except (ValueError, RecursionError):
            continue
        offset = end
        if SENSITIVE_LITERAL.search(text[match.start():end]):
            continue
        if re.match(r"[\w+-]|\.\d", text[end:]) or type(value) not in (int, list):
            continue
        yield match[1], value


def proposals(turns, suggest, gaps):
    sources = {f"U{n}": turn for n, turn in enumerate(turns, 1)}
    proposed, withdrawals = {}, []
    manual = set()
    for alias, turn in sources.items():
        messages = [i for i in turn["items"] if i["type"] == "userMessage"]
        if not messages:
            continue
        proposed[alias] = []
        if suggest:
            for item in messages:
                text = item.get("text", "")
                if not item["complete"] or "[hidden]" in text or "[path]" in text:
                    continue
                # A suffix, question, condition or negation must never retire
                # an unrelated field merely because it shares a prefix.
                markers = _WITHDRAW_MARKER.findall(text)
                if markers:
                    match = _WITHDRAW.match(text)
                    if len(markers) == 1 and match:
                        withdrawals.append((alias, match["field"]))
                    else:
                        manual.add(alias)
                for field, value in _assignments(text):
                    check = "integer_equals" if type(value) is int else "sequence_equals"
                    proposed[alias].append({"field": field, "check": check, "value": value})

    # A later instruction can belong to an earlier alias. Keep the selected
    # alias order and only suggest a withdrawal proved by the user events.
    retired = set()
    for alias, field in withdrawals:
        turn = sources[alias]
        candidates = [(sources[key], rule) for key, rules in proposed.items() if key != alias
                      for rule in rules if rule["field"] == field and "until" not in rule
                      and not ordered_instructions(turn, sources[key])]
        if len(candidates) == 1 and ordered_instructions(candidates[0][0], turn):
            candidates[0][1]["until"] = alias
            retired.add(alias)
        else:
            manual.add(alias)

    result = []
    for alias, rules in proposed.items():
        if alias in manual:
            gaps.append(f"{alias} withdrawal needs manual interpretation")
        if alias in manual or (not rules and alias not in retired):
            rules.append({"field": None, "check": "manual"})
            gaps.append(f"{alias} transcribe or remove the empty manual placeholder")
        for rule in rules:
            result.append({"id": f"R{len(result)+1}", "from": alias, **rule, "approved": False})
    return result
