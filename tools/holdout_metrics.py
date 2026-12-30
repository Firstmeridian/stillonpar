"""Score batch reports independently. Reads only frozen, non-executable JSON."""
import argparse
import json
from pathlib import Path

LIMIT_MS = 600_000
ACTIONS = ("FIX", "PASS", "RECOVER", "NOT_REPRODUCED", "CONFLICT", "NOT_DELIVERED")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def valid_row(row):
    return (isinstance(row, dict) and type(row.get("expected")) is bool
            and "observed" in row and (type(row["observed"]) is bool or row["observed"] is None)
            and isinstance(row.get("version"), str) and bool(row["version"]))


def measure(reference, trial):
    """All recommendations become observable together when a report is submitted."""
    require(isinstance(reference, dict) and reference and all(valid_row(r) for r in reference.values()),
            "expected labeled cases with boolean targets and a version")
    elapsed, rows = trial["elapsed_ms"], trial["rows"]
    require(type(elapsed) is int and elapsed >= 0 and isinstance(rows, list), "invalid measurements")
    known = {key for key, row in reference.items() if row["observed"] is not None}
    defects = {key for key in known if reference[key]["observed"] != reference[key]["expected"]}
    seen, verified = set(), []
    false = unsupported = uncertain = 0
    over = elapsed > LIMIT_MS
    for rank, row in enumerate(rows, 1):
        require(valid_row(row) and row.get("action") in ACTIONS, "invalid response")
        key = row["id"]
        require(key in reference and key not in seen, "unrecognized or repeated case")
        seen.add(key)
        if row["action"] != "FIX" or over:
            continue
        if key not in known:
            uncertain += 1
        elif key not in defects:
            false += 1
        elif all(reference[key][k] == row[k] for k in ("expected", "observed", "version")):
            verified.append(rank)
        else:
            unsupported += 1
    return {
        "eligible": len(reference), "known": len(known), "current_defects": len(defects),
        "displayed": len(rows), "top5_shown": min(5, len(rows)),
        "top5_hits": sum(rank <= 5 for rank in verified),
        "hits": len(verified), "misses": len(defects) - len(verified),
        "false_alarms": false, "unsupported": unsupported, "unverified_alerts": uncertain,
        "elapsed_ms": elapsed, "over_budget": over,
        "first_hit_ms": elapsed if verified else None,
        "no_hit": not verified if defects else None,
        "capped_ms": elapsed if verified else LIMIT_MS if defects else None,
        "serious_dismissals": None, "human_review_ms": None,
    }


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def score(document):
    require(document["format"] == "holdout-batches-1", "unknown study format")
    result = {}
    for batch in document["batches"]:
        key = batch["batch"]
        require(key not in result, "repeated batch ID")
        result[key] = {arm: measure(batch["reference"], trial)
                       for arm, trial in batch["trials"].items()}
    return {"format": "holdout-results-1", "limit_ms": LIMIT_MS, "batches": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    try:
        result = score(json.loads(args.study.read_text(encoding="utf-8"), object_pairs_hook=unique))
    except (TypeError, ValueError, KeyError, RecursionError, OSError) as exc:
        parser.error(f"cannot score these records ({type(exc).__name__})")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
