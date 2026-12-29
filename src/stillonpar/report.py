"""Render actions and evidence from the same model for text and JSON consumers."""
from collections import Counter
import json
import unicodedata

ACTIONS = {
    "FIX": "Fix the current counterexample",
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
    if n != "PASS" or d not in ("PASS", "FAIL"):
        return "RECOVER"
    if d == "FAIL":
        return "NOT_REPRODUCED"
    return "PASS"


def report(cases, **metadata):
    for case in cases:
        case["action"] = action(case)
        case["recommendation"] = ACTIONS[case["action"]]
    ordered = sorted(cases, key=lambda c: list(ACTIONS).index(c["action"]))
    return {"format": "stillonpar-report-1", "rules": "field-checks-1",
            "counts": dict(Counter(c["action"] for c in ordered)),
            "cases": ordered, **metadata}


def safe(value):
    """Ensure imported text cannot inject terminal control sequences."""
    return "".join(c if unicodedata.category(c)[0] != "C" else "?"
                   for c in str(value))


def short(value):
    encoded = json.dumps(value, ensure_ascii=False)
    return encoded if len(encoded) <= 130 else encoded[:127] + "..."


def render(data):
    lines = []
    for case in data["cases"]:
        d, n = (case["verdicts"][s] for s in ("D", "N"))
        lines.append(f"{case['action']}  {case['id']}  D={d}  N={n}  {case['recommendation']}")
        if case.get("versions"):
            lines.append("  " + "  ".join(f"{k}={v or '?'}" for k, v in case["versions"].items()))
        if case.get("self_check"):
            test = case["self_check"]
            lines.append(f"  T self-check  {test['assertion']}  exit={test['exit_code']}")
        if case.get("withdrawn"):
            lines.append("  Withdrawn  " + ", ".join(
                f"{r['id']} at {r['until']}" for r in case["withdrawn"]))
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
    for gap in data.get("gaps", []):
        lines.append(f"Gap  {gap}")
    lines.append("D = delivery, N = reviewed version. Results apply only to the listed checks.")
    return "\n".join(map(safe, lines))
