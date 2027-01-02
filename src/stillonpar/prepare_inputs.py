"""Explicit, typed CLI transcriptions for drafts and blank observation requests."""
import json
import os
from pathlib import Path
import re
import stat

from .evaluate import loads
from .labels import missing_observer, missing_evidence
from .timeline import label


def reported(value, field):
    if missing_evidence(label(value, field)):
        raise ValueError(f"provide the actual {field}")
    return value


def check_observer(value, field):
    if missing_observer(label(value, field)):
        raise ValueError(f"provide the actual {field} or leave the observation unfilled")


def mapping_args(pairs, missing=(), *, reason=None):
    """Parse the complete stage selection before consulting the checkout."""
    refs = {}
    for pair in pairs:
        stage, _, value = pair.partition("=")
        if stage not in ("B", "T", "D", "N") or stage in refs or not value:
            raise ValueError("map each stage once with --map D=FULL_ID")
        if value == "unknown" and reason is not None:
            refs[stage] = {"kind": "unknown", "reason": reason}
        elif value.startswith("sha256:"):
            refs[stage] = {"kind": "snapshot", "id": value}
        elif ".." in value:
            start, _, end = value.partition("..")
            refs[stage] = {"kind": "range", "start": start, "end": end}
        else:
            refs[stage] = {"kind": "commit", "id": value}
    for stage, why in missing:
        if stage not in ("B", "T", "D", "N") or stage in refs:
            raise ValueError("supply each stage once across --map and --missing")
        refs[stage] = {"kind": "unknown", "reason": reported(why, "missing version reason")}
    return refs


def equality(field, value):
    op = {int: "integer_equals", list: "sequence_equals"}.get(type(value), "json_equals")
    return {"field": field, "check": op, "value": value}


def transcribe(clauses):
    rules, seen = [], set()
    for scope, field, *raw in clauses:
        if not re.fullmatch(r"U[1-9][0-9]*(?:\.\.U[1-9][0-9]*)?", scope):
            raise ValueError("name a source like U1 or a source and withdrawal like U1..U2")
        start, _, end = scope.partition("..")
        if end == start:
            raise ValueError("a withdrawal needs a separate turn")
        rule = {"id": f"R{len(rules)+1}", "from": start, "approved": False,
                "field": label(field, "field"), "check": "manual"}
        if end:
            rule["until"] = end
        if raw:
            try:
                rule.update(equality(field, loads(raw[0])))
            except ValueError as exc:
                raise ValueError("use one exact JSON value for each --expect") from exc
        key = scope, field, rule["check"], json.dumps(rule.get("value"), sort_keys=True)
        if key in seen:
            raise ValueError("duplicate clause, transcribe each requirement once")
        seen.add(key)
        rules.append(rule)
    return rules


def _inputs(args):
    """No selected input file can also be an independent result."""
    return (args.input, *args.observations, *(args.snapshot or ()))


def raw_results(args):
    """Validate all selectors before reading any template or independent result."""
    if not args.result:
        if args.checker is not None or args.environment is not None:
            raise ValueError("--checker and --environment require --result")
        return {}
    if len(args.observations) != 1:
        raise ValueError("use one unfilled template with --result")
    check_observer(args.checker, "checker")
    check_observer(args.environment, "environment")
    chosen, paths = {}, set(_inputs(args))
    for entry, stage, version, filename in args.result:
        if not all(value.strip() for value in (entry, stage, version, filename)):
            raise ValueError("empty --result field, supply an entry, stage, version and file")
        key = entry, stage
        path = Path(filename)
        if stage not in ("D", "N"):
            raise ValueError("use --result ENTRY D VERSION FILE or --result ENTRY N VERSION FILE")
        if key in chosen or path in paths:
            raise ValueError("duplicate result, supply one independent file per entry and stage")
        paths.add(path)
        chosen[key] = (version, path)
    return chosen


def _open_result(filename, flags):
    """Keep every directory lookup and the final file outside symbolic links."""
    path = Path(filename)
    mode = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(path.anchor or ".", mode)
    try:
        for part in path.parts[int(path.is_absolute()):-1]:
            child = os.open(part, mode, dir_fd=parent)
            os.close(parent)
            parent = child
        return os.open(path.name, flags | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
    finally:
        os.close(parent)


def _raw_output(path, seen):
    """Keep literal whitespace. Neither pipes nor links are result files."""
    try:
        with open(path, "rb", opener=_open_result) as stream:
            info = os.fstat(stream.fileno())
            identity = info.st_dev, info.st_ino
            if not stat.S_ISREG(info.st_mode) or identity in seen:
                raise ValueError
            seen.add(identity)
            return stream.read().decode("utf-8")
    except (ValueError, OSError) as exc:
        raise ValueError("select a separate regular UTF-8 file per result, without links") from exc


def fill_results(records, requests, chosen, args):
    """Refuse to rebind files to a changed approval or a different version."""
    rows = dict(records)  # One template, already checked for duplicate requests.
    if rows.keys() != requests.keys() or any(
            rows[k] != dict(r, checker=None, environment=None, output_json=None)
            for k, r in requests.items()):
        raise ValueError("use the unchanged blank observation template for this approval")
    if any(key not in rows or rows[key]["version"] != version
           for key, (version, _) in chosen.items()):
        raise ValueError("check the entry, stage and independent version against the template")
    seen = {(info.st_dev, info.st_ino) for info in (path.stat() for path in _inputs(args))}
    for key, (_, path) in chosen.items():
        rows[key].update(checker=args.checker, environment=args.environment,
                         output_json=_raw_output(path, seen))
    return rows.items()
