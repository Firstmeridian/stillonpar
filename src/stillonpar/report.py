"""Render actions and evidence from the same model for text and JSON consumers."""
from collections import Counter
import json
import unicodedata

ACTIONS = {
    "FIX": "Fix the current counterexample",
    "CONFLICT": "Resolve the conflicting active requirements before judging this field",
    "RECOVER": "Recover missing evidence or confirm the mapping",
    "NOT_DELIVERED": "Review the unfinished task separately",
    "NOT_REPRODUCED": "Keep the historical failure and add a regression check",
    "PASS": "No failure observed within the checked scope",
}


def action(case):
    d, n = (case["verdicts"][s] for s in ("D", "N"))
    if d == "NOT_DELIVERED":
        return "NOT_DELIVERED"
    if n == "FAIL":
        return "FIX"
    if "CONFLICT" in (d, n):
        return "CONFLICT"
    if n != "PASS" or d not in ("PASS", "FAIL"):
        return "RECOVER"
    if d == "FAIL":
        return "NOT_REPRODUCED"
    return "PASS"


def rule_version(rules):
    # Existing approvals and evidence bundles keep their original rule binding.
    return ("field-checks-2" if any(isinstance(r, dict) and r.get("check") == "json_equals"
                                    for r in rules) else "field-checks-1")


def report(cases, **metadata):
    for case in cases:
        case["action"] = action(case)
        case["recommendation"] = ACTIONS[case["action"]]
        if case["action"] == "FIX":
            first = next(c for c in case["checks"] if c["stage"] == "N" and c["status"] == "FAIL")
            target = f"{first['path']} to satisfy {first['requirement']}"
            if first["check"] == "sequence_equals":
                target += " including order and duplicates"
            case["recommendation"] = "Fix " + target
    ordered = sorted(cases, key=lambda c: list(ACTIONS).index(c["action"]))
    version = rule_version(c for case in cases for c in case["checks"])
    return {"format": "stillonpar-report-1", "rules": version,
            "counts": dict(Counter(c["action"] for c in ordered)),
            "cases": ordered, **metadata}


def safe(value):
    """Ensure imported text cannot inject terminal control sequences."""
    return "".join(c if unicodedata.category(c)[0] != "C" else "?"
                   for c in str(value))


def short(value):
    encoded = json.dumps(value, ensure_ascii=False)
    return encoded if len(encoded) <= 130 else encoded[:127] + "..."


def ref_label(ref):
    if ref.get("id"):
        return ref["id"]
    fields = ref.get("supplied", ref)
    if fields.get("id"):
        return "unverified " + fields["id"]
    if "start" in fields and "end" in fields:
        return fields["start"] + ".." + fields["end"]
    return "unknown"


def withdrawal_notes(case):
    for change in case.get("withdrawal_evidence", []):
        origin = f"{change['id']} at {change['until']}"
        if change["status"] == "active":
            yield f"  Withdrawal {origin} after declared delivery. Clause active at delivery."
        elif change["status"] == "withdrawn":
            if change["relative_to_response"] == "after":
                yield (f"  Withdrawal {origin} after the delivery response and before declared delivery."
                       " No evidence inferred about what the agent saw.")
            elif change["relative_to_response"] == "uncertain":
                yield f"  Withdrawal {origin} before declared delivery. Order relative to response uncertain."


def render(data):
    lines = []
    for case in data["cases"]:
        d, n = (case["verdicts"][s] for s in ("D", "N"))
        lines.append(f"{case['action']}  {case['id']}  D={d}  N={n}  {case['recommendation']}")
        if "task" in case:
            lines.append(f"  {case['task']}  {case['kind']}  {case['at']}")
        if case.get("versions"):
            lines.append("  " + "  ".join(f"{k}={v or '?'}" for k, v in case["versions"].items()))
        if case.get("self_check"):
            test = case["self_check"]
            lines.append(f"  T self-check  {test['assertion']}  exit={test['exit_code']}"
                         + (f"  status={test['status']}" if "status" in test else ""))
        if case.get("edit_after_test"):
            lines.append("  Review edit after test. The earlier result cannot verify the later edit.")
        elif case.get("edit_after_command"):
            lines.append("  Review edit after command. No later test coverage inferred.")
        for stage, ref in case.get("references", {}).items():
            if not ref.get("id") and ref_label(ref) != "unknown":
                lines.append(f"  {stage} reference  {ref_label(ref)}")
        for change in case.get("corrections", []):
            lines.append(f"  Mapping corrected at {change['at']}  {change['stage']}  "
                         f"{ref_label(change['before'])} -> {ref_label(change['after'])}  "
                         f"{change['reason']}")
        if case.get("withdrawn"):
            lines.append("  Withdrawn  " + ", ".join(
                f"{r['id']} at {r['until']}" for r in case["withdrawn"]))
        lines.extend(withdrawal_notes(case))
        passed = [f"{c['stage']} {c['requirement']} ({c['source']}) {c['path']}"
                  for c in case["checks"] if c["status"] == "PASS"]
        if passed:
            lines.append("  Passed  " + ", ".join(passed))
        for check in case["checks"]:
            if check["status"] == "PASS":
                continue
            desc = (f"  {check['stage']}@{check.get('version') or '?'} "
                    f"{check['requirement']} ({check.get('source', '?')}) "
                    f"{check['path']} {check['status']}  {check['reason']}")
            if "actual" in check:
                desc += f"  expected {short(check['expected'])}, got {short(check['actual'])}"
            lines.append(desc)
        for gap in case.get("gaps", []):
            lines.append(f"  Gap  {gap}")
    if not lines:
        lines.append("No matching deliveries or unfinished tasks in scope.")
    for candidate in data.get("candidates", []):
        lines.append(f"Candidate only  {candidate['id']}  {candidate['at']}")
    for gap in data.get("gaps", []):
        lines.append(f"Gap  {gap}")
    lines.append("D = delivery, N = reviewed version. Results apply only to the listed checks.")
    return "\n".join(map(safe, lines))
