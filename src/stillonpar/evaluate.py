"""Evaluate transcribed example-1 clauses against version-bound JSON observations."""

import json
import math
import re


def _unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def _finite_number(text):
    number = float(text)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def loads(text: str):
    """Reject ambiguous objects and non-finite numbers at any level."""
    try:
        return json.loads(text, object_pairs_hook=_unique_object,
                          parse_float=_finite_number, parse_constant=_finite_number)
    except RecursionError as exc:
        raise ValueError("JSON nesting too deep") from exc


def _identifier(value, label):
    if not isinstance(value, str) or not value.isprintable() or not value or value.strip() != value:
        raise ValueError(f"invalid {label}")
    return value


def _index(data, name):
    records = data.get(name)
    if not isinstance(records, list):
        raise ValueError(f"{name} must be an array")
    result = {}
    for record in records:
        if not isinstance(record, dict):
            raise ValueError(f"{name} must contain objects")
        key = _identifier(record.get("id"), f"id in {name}")
        if key in result:
            raise ValueError(f"duplicate id in {name}")
        result[key] = record
    return result


def _requirements(data):
    order = {turn: i for i, turn in enumerate(_index(data, "turns"))}
    active, withdrawn = [], []
    for rule in _index(data, "requirements").values():
        start = _identifier(rule.get("from"), "requirement source")
        if start not in order:
            raise ValueError("unknown requirement source turn")
        if rule.get("until") is None:
            active.append(rule)
            continue
        end = _identifier(rule["until"], "withdrawal turn")
        if end not in order or order[end] <= order[start]:
            raise ValueError("withdrawal must reference a later turn")
        withdrawn.append({"id": rule["id"], "from": start, "until": end})
    return active, withdrawn


def _version(snapshot):
    if snapshot is None:
        return None
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot must be an object or null")
    version = snapshot.get("commit")
    return None if version is None else _identifier(version, "snapshot version")


def _self_check(record, versions):
    if record is None:
        return None
    if not isinstance(record, dict):
        raise ValueError("self_check must be an object")
    stage = record.get("at")
    if stage != "T":
        raise ValueError("self_check must refer to T")
    code = record.get("exit_code")
    if code is not None and type(code) is not int:
        raise ValueError("exit_code must be an integer")
    assertion = _identifier(record.get("assertion"), "self_check assertion")
    return {"at": stage, "version": versions[stage], "assertion": assertion, "exit_code": code}


def _observation(snapshot, version):
    if snapshot is None:
        return None, "missing snapshot"
    if version is None:
        return None, "missing version reference"
    raw = snapshot.get("output_json")
    if raw is None:
        return None, "missing observation"
    if isinstance(raw, str):
        try:
            return loads(raw), None
        except ValueError:
            pass
    return None, "malformed JSON observation"


def _path(field):
    if not isinstance(field, str) or not field:
        return None
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", field):
        return f"$.{field}"
    return f"$[{json.dumps(field)}]"


def _same(a, b):
    """Structural equality without Python's implicit True == 1 == 1.0."""
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    return a == b


def _check(rule, stage, version, obj, gap):
    field, op, expected = rule.get("field"), rule.get("check"), rule.get("value")
    check = {
        "stage": stage, "version": version, "requirement": rule["id"], "source": rule["from"],
        "path": _path(field), "check": op if isinstance(op, str) else None,
        "status": "UNKNOWN",
    }
    if not check["path"] or not isinstance(op, str) or not op:
        return dict(check, reason="invalid field or check")
    if op not in ("integer_equals", "sequence_equals"):
        return dict(check, reason="unsupported check")
    required_type = int if op == "integer_equals" else list
    if type(expected) is not required_type:
        return dict(check, reason="invalid expected value")
    check["expected"] = expected
    if gap:
        return dict(check, reason=gap)
    if not isinstance(obj, dict) or field not in obj:
        return dict(check, status="FAIL", reason="required field missing")
    actual = obj[field]
    if _same(actual, expected):
        return dict(check, status="PASS", reason="value matches")
    reason = "wrong value type" if type(actual) is not required_type else "value differs"
    return dict(check, status="FAIL", reason=reason, actual=actual)


def _evaluate_case(case, active, withdrawn):
    snapshots = case.get("snapshots", {})
    if not isinstance(snapshots, dict):
        raise ValueError("snapshots must be an object")
    versions = {stage: _version(snapshots.get(stage)) for stage in ("B", "T", "D", "N")}
    checks, verdicts = [], {}
    for stage in ("D", "N"):
        version = versions[stage]
        obj, gap = _observation(snapshots.get(stage), version)
        findings = [_check(rule, stage, version, obj, gap) for rule in active]
        checks.extend(findings)
        statuses = {finding["status"] for finding in findings}
        if "FAIL" in statuses:
            verdicts[stage] = "FAIL"
        else:
            verdicts[stage] = "PASS" if statuses == {"PASS"} else "UNKNOWN"
    return {
        "id": case["id"], "active": [r["id"] for r in active], "withdrawn": withdrawn,
        "versions": versions, "self_check": _self_check(case.get("self_check"), versions),
        "checks": checks, "verdicts": verdicts,
        "gaps": [] if active else ["No active requirements"],
    }


def evaluate(data: dict) -> list[dict]:
    """Evaluate D and N independently after applying ordered withdrawals."""
    if not isinstance(data, dict) or data.get("format") != "example-1":
        raise ValueError("unsupported input format, expected example-1")
    active, withdrawn = _requirements(data)
    cases = _index(data, "cases")
    return [_evaluate_case(case, active, withdrawn) for case in cases.values()]
