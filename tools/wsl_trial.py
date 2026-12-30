"""Offline trial on a synthetic demo or explicit local files. Output aggregates only."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "src"))

from stillonpar.evaluate import loads
from stillonpar.history import load_histories
from stillonpar.review import review


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid trial arguments. See --help. No input values displayed.\n")


def nonnegative(value):
    n = int(value)
    if n < 0:
        raise ValueError
    return n


def arguments():
    parser = PrivateParser(description=__doc__)
    parser.add_argument("--index", action="append", type=Path,
                        help="Selected Codex page index or rollout.jsonl. Repeat as needed.")
    parser.add_argument("--repo", type=Path, help="Local checkout for an optional audit")
    parser.add_argument("--input", type=Path, help="Optional local review-1 manifest")
    parser.add_argument("--snapshot", type=Path, action="append", help="Selected snapshot")
    group = parser.add_argument_group("Optional operator-reported measurements, whole numbers")
    for name, explanation in {
        "preparation-seconds": "Elapsed preparation including corrections",
        "manual-steps": "Manual steps needed to prepare evidence",
        "correction-seconds": "Time spent correcting drafts, included in preparation",
        "corrections": "Corrections made before approval",
        "review-seconds": "Assisted review after preparation including tool time",
        "manual-total-seconds": "Same-scope independent manual total including preparation",
        "reviewed-actions": "Actions checked against independent evidence",
        "useful-actions": "Reviewed actions confirmed useful",
        "false-alarms": "Reviewed actions shown to be false alarms",
    }.items():
        group.add_argument("--" + name, type=nonnegative, help=explanation)
    parser.set_defaults(since=None, until=None, timezone="UTC")
    args = parser.parse_args()
    if ((args.input or args.repo or args.snapshot) and not args.index
            or args.input and not args.repo or args.snapshot and not args.input):
        parser.error("select inputs explicitly")
    return args


def measures(args):
    fields = ("preparation_seconds", "manual_steps", "correction_seconds", "corrections",
              "review_seconds", "manual_total_seconds", "reviewed_actions", "useful_actions",
              "false_alarms")
    values = {key: getattr(args, key) for key in fields}
    if (args.correction_seconds is not None and args.preparation_seconds is not None and
            args.correction_seconds > args.preparation_seconds):
        raise ValueError
    if (args.useful_actions is not None or args.false_alarms is not None) and (
            args.reviewed_actions is None or
            (args.useful_actions or 0) + (args.false_alarms or 0) > args.reviewed_actions):
        raise ValueError
    values["seconds_saved"] = None
    if None not in (args.preparation_seconds, args.review_seconds, args.manual_total_seconds):
        values["seconds_saved"] = (args.manual_total_seconds - args.preparation_seconds
                                   - args.review_seconds)
    return values


def trial(args, directory):
    result = {"format": "stillonpar-field-1", "mode": "selected" if args.index else "synthetic",
              "wsl_detected": "microsoft" in platform.release().lower(), **measures(args)}
    if not args.index:
        sample = directory / "synthetic"
        subprocess.run([sys.executable, "-I", ROOT / "acceptance/demo.py", sample],
                       capture_output=True, check=True, timeout=30, cwd=directory)
        args.index = [sample / "codex/index.json"]
        args.repo, args.input = sample / "repo", sample / "review.json"
    start = time.perf_counter()
    history = load_histories(args.index)
    turns = history["turns"]
    incomplete = sum(not t["complete"] or any(not i["complete"] for i in t["items"])
                     for t in turns)
    result.update(turns=len(turns), incomplete_turns=incomplete,
                  sessions=len({(t["thread"], t["branch"]) for t in turns}),
                  history_gaps=len(history["gaps"]), deliveries=None, available_actions=None, missing_D=None,
                  missing_N=None, missing_version_fraction=None, unknown_verdicts=None,
                  unchecked_verdicts=None, mapping_corrections=None)
    if args.input:
        if args.input.is_symlink() or not args.input.is_file():
            raise ValueError
        data = loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("format") != "review-1":
            raise ValueError
        report = review(args, data)
        result["available_actions"] = len(report["cases"])
        rows = [r for r in report["cases"] if r["kind"] == "delivery"]
        for stage in ("D", "N"):
            result["missing_" + stage] = sum(r["versions"][stage] is None for r in rows)
        verdicts = [v for row in rows for v in row["verdicts"].values()]
        result.update(deliveries=len(rows), unknown_verdicts=verdicts.count("UNKNOWN"),
                      unchecked_verdicts=verdicts.count("UNCHECKED"),
                      mapping_corrections=sum(len(r["corrections"]) for r in rows))
        if rows:
            missing = result["missing_D"] + result["missing_N"]
            result["missing_version_fraction"] = missing / (2 * len(rows))
        if result["mode"] == "synthetic" and (
                len(turns) != 2 or report["counts"] != {
                    "FIX": 1, "NOT_REPRODUCED": 1, "RECOVER": 1, "NOT_DELIVERED": 1, "PASS": 1}):
            raise ValueError
    if args.reviewed_actions is not None and (result["available_actions"] is None
                                              or args.reviewed_actions > result["available_actions"]):
        raise ValueError
    result["processing_ms"] = round(1000 * (time.perf_counter() - start))
    return result


def main():
    try:
        args = arguments()
        with tempfile.TemporaryDirectory(prefix="stillonpar-field-") as work:
            result = trial(args, Path(work))
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, OverflowError, RecursionError):
        print("Trial failed. Check selected inputs locally with stillonpar history and audit, "
              "or verify Git and operator counts. No input values displayed.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
