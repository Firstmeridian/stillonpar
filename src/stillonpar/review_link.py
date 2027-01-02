"""Project one approved audit into a private, unapproved review draft."""
import json
from pathlib import Path

from .mappings import snapshot_paths
from .labels import only_placeholders
from .panel_material import (_file_name, _normalized, digest, encoded, fields, material, require,
                             screen_disclosure, text)
from .prepare import _entries, _save
from .prepare_bindings import validate
from .prepare_candidates import SENSITIVE_LITERAL
from .report import rule_version
from .review import review
from .revisions import selected_text


FORMAT = "review-link-1"


def options(command, required):
    command.set_defaults(since=None, until=None, timezone="UTC")
    command.add_argument("--audit", type=Path, required=required, help="Approved prepare output")
    command.add_argument("--entry", required=required, help="One approved delivery ID in --audit")
    command.add_argument("--repo", type=Path, required=required, help="Local Git checkout for that audit")
    command.add_argument("--index", type=Path, action="append", required=required,
                         help="Selected Codex evidence, repeat for each file")
    command.add_argument("--file", action="append", required=required,
                         help="One literal path to copy at D and, when known, B. Repeat per file.")
    command.add_argument("--snapshot", type=Path, action="append", help="Allow a saved snapshot")
    if not required:
        command.add_argument("--reword", action="append", metavar="CLAUSE",
                             help="Acknowledge one reworded nonblank clause such as C2. Repeat per change.")


def _select(args):
    require(args.audit and args.entry and args.repo and args.index and args.file,
            "repeat --audit, --entry, --repo, --index and --file for the linked draft")
    data = _entries(args.audit)
    validate(data, required=True)
    selected = [e for e in data["entries"] if e.get("id") == args.entry]
    require(len(selected) == 1 and selected[0].get("kind") == "delivery",
            "select exactly one approved delivery by entry ID")
    entry, = selected
    result = review(args, dict(data, entries=selected))
    require(len(result["cases"]) == 1, "delivery unavailable")
    row, = result["cases"]
    require(row["versions"]["D"], "review requires an exact D mapping")
    require(row["delivery_confirmed"], "cannot attribute D without a confirmed delivery response")
    require(all(t["revision"] for t in row["turns"]), "recheck all selected turn revisions")
    require(row["active"] and not row["pending"], "confirm all effective requirements first")
    require(all(c["status"] != "CONFLICT" for c in row["checks"]),
            "resolve conflicting requirements before preparing a review")
    active = set(row["active"])
    return entry, row["versions"], [r for r in entry["requirements"] if r["id"] in active]


def _wording(rule):
    # Manual criteria need an operator's wording. Never use a reply, test or
    # a later observation as the source of the expected behavior.
    if rule["check"] == "manual":
        return ""
    field = json.dumps(rule["field"], ensure_ascii=False)
    value = json.dumps(rule["value"], ensure_ascii=False, sort_keys=True)
    # Rephrasing an assignment as a sentence can hide its sensitive key.
    if SENSITIVE_LITERAL.search(field) or SENSITIVE_LITERAL.search(value):
        return ""
    try:
        screen_disclosure(text(field + " " + value, "clause", public=True))
    except ValueError:
        return ""
    return (f"Require top-level field {field} to equal {value} with exact JSON types. "
            "Preserve array order, duplicates and case.")


def _projection(args):
    entry, versions, active = _select(args)
    # Recreate only from current CLI arguments, never paths inside a draft.
    for path in args.file:
        _file_name(path)
    snapshots = snapshot_paths(args.snapshot)
    end = selected_text(args.repo, versions["D"], args.file, snapshots)
    start = {}
    limits = ["Only the selected files and effective clauses are in scope."]
    if versions["B"]:
        start = selected_text(args.repo, versions["B"], args.file, snapshots)
    else:
        limits.append("The starting version is unavailable.")
    source = {"entry": entry["id"], "approval": entry["approval"], "clauses": {}, "files": {}}
    files, clauses = [], []
    for n, rule in enumerate(active, 1):
        ident = f"C{n}"
        source["clauses"][ident] = rule["id"]
        clauses.append(dict(id=ident, text=_wording(rule), approved=False))
    for n, name in enumerate(sorted(end), 1):
        alias = f"F{n}"
        source["files"][alias] = name
        require(start.get(name) is not None or end[name] is not None,
                "selected file unavailable on both sides")
        if versions["B"] and start[name] is None:
            limits.append(f"{alias} was absent at the start.")
        if end[name] is None:
            limits.append(f"{alias} was absent at delivery.")
        files.append(dict(name=alias, before=start.get(name), delivered=end[name], approved=False))
    case = dict(format="review-case-1", version=versions["D"], delivery="delivery-1",
                requirements="requirements-1", rules=rule_version(active),
                approved=False, allow_external=False, clauses=clauses, files=files,
                checks=[], limitations=limits, process=[], private_markers=[])
    source["binding"] = digest([FORMAT, source, versions["B"], case])
    return {"format": FORMAT, "source": source, "case": case}


def prepare(args):
    draft = _projection(args)
    _save(args, draft)
    case = draft["case"]
    return {"format": "review-link-receipt-1", "audit_binding": draft["source"]["binding"],
            "clauses": len(case["clauses"]), "files": len(case["files"]),
            "needs_wording": [r["id"] for r in case["clauses"] if not r["text"]],
            "next": "Inspect the private draft. Fill blank clauses and explain any changes in limitations. "
                    "Approve each clause, file and case before review init. Repeat the selection arguments. "
                    "Keep this file private."}


def verify(args, draft):
    """Rebind the edited projection before creating a round. Keep source labels local."""
    fields(draft, "format source case", "linked draft")
    expected = _projection(args)
    require(encoded(draft["source"]) == encoded(expected["source"]),
            "audit or selection changed, prepare another draft")
    folder = args.store.resolve()
    require(not folder.is_relative_to(args.repo.resolve()) and ".git" not in folder.parts,
            "choose a private review directory outside the audited checkout")
    case, original = draft["case"], expected["case"]
    if isinstance(case, dict) and isinstance(case.get("clauses"), list):
        for i, rule in enumerate(case["clauses"], 1):
            if isinstance(rule, dict) and rule.get("text") == "":
                raise ValueError(f"fill blank clause C{i} privately and append a limitation")
    material(case)
    require(case["version"] == original["version"], "delivery version changed")
    require(case["rules"] == original["rules"], "audit rule version changed")
    require([r["id"] for r in case["clauses"]] == [r["id"] for r in original["clauses"]],
            "keep the complete clause inventory in order")
    require([f["name"] for f in case["files"]] == [f["name"] for f in original["files"]],
            "keep the selected file aliases in order")
    edits = [b for a, b in zip(case["clauses"], original["clauses"]) if a["text"] != b["text"]]
    require(sorted(args.reword or []) == sorted(r["id"] for r in edits if r["text"]),
            "use --reword CLAUSE once per changed nonblank criterion after checking its meaning")
    changed = bool(edits)
    for chosen, full in zip(case["files"], original["files"]):
        for side in ("before", "delivered"):
            part, value = chosen[side], full[side]
            if part != value:
                require(value is not None and part and part.strip() and part in value,
                        "use exact, nonblank excerpts from each original side")
                changed = True
    limits = original["limitations"]
    require(case["limitations"][:len(limits)] == limits, "retain the original limitations")

    def limitation_key(note):
        return _normalized(note).rstrip(" .。!?！？")

    existing = {limitation_key(item) for item in limits}
    require(not changed or any(limitation_key(note) not in existing and not only_placeholders(note)
                               for note in case["limitations"][len(limits):]),
            "append a limitation explaining the reworded criteria or selected excerpts")
    return case, expected["source"]["binding"]
