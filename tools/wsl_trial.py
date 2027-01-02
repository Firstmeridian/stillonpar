"""Offline trial on a synthetic demo or explicitly selected copies. Aggregates only."""
import argparse
import base64
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile
import time
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True

LEGACY = "stillonpar-field-1"
FORMAT = "stillonpar-field-2"
OPERATORS = ("human", "agent", "script")
MEASURES = {
    "preparation_seconds": "Preparation through approval, including corrections",
    "manual_steps": "Manual steps to prepare evidence",
    "correction_seconds": "Time spent correcting drafts, included in preparation",
    "corrections": "Corrections made before approval",
    "review_seconds": "Assisted review after approval including independent checks",
    "manual_total_seconds": "Same-scope manual total including preparation",
    "reviewed_actions": "Cases checked against independent evidence",
    "useful_actions": "Checked cases with a useful recommendation",
    "false_alarms": "Checked cases with a false alarm",
}
CONTROL = {
    "manual_reviewed_actions": "Cases checked in the manual comparison",
    "manual_useful_actions": "Manual cases with a useful recommendation",
    "manual_false_alarms": "Manual cases with a false alarm",
}
HISTORY = {"turns", "sessions", "incomplete_turns", "history_gaps", "processing_ms"}
AUDIT = {"deliveries", "available_actions", "missing_D", "missing_N", "unknown_verdicts",
         "unchecked_verdicts", "mapping_corrections"}
COVERAGE = {"unconfirmed_deliveries", "missing_observations", "pending_clauses"}
REASONS = ("unmapped", "declared_unknown", "range", "unresolved")


class PrivateParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid trial arguments. See --help. No input values displayed.\n")


def nonnegative(value):
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError
    return int(value)


def arguments():
    parser = PrivateParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--preview", action="store_true", help="Show scope without opening evidence")
    parser.add_argument("--installed", action="store_true",
                        help="Use this isolated venv's installed wheel, never the source fallback")
    parser.add_argument("--require-wsl", action="store_true",
                        help="Stop unless the Linux kernel release identifies Microsoft")
    parser.add_argument("--check", type=Path, help="Validate a field-1 or field-2 return. Use alone.")
    parser.add_argument("--index", action="append", type=Path,
                        help="Selected Codex page index or rollout.jsonl. Repeat for other copies.")
    parser.add_argument("--repo", type=Path, help="Local checkout for the selected audit")
    parser.add_argument("--input", type=Path, help="Selected review-1 manifest")
    parser.add_argument("--snapshot", type=Path, action="append", help="Selected snapshot")
    parser.add_argument("--since", help="First local delivery date for the selected audit")
    parser.add_argument("--until", help="First excluded local delivery date")
    parser.add_argument("--timezone", default="UTC", help="IANA zone for the delivery dates")
    group = parser.add_argument_group("Optional operator reports. Use whole nonnegative numbers.")
    group.add_argument("--operator", choices=OPERATORS, help="Who made the reported measurements")
    group.add_argument("--independent-control", action="store_true", default=None,
                       help="Attest to a fresh manual comparison on the same cases and budget")
    for field, description in {**MEASURES, **CONTROL}.items():
        group.add_argument("--" + field.replace("_", "-"), type=nonnegative, help=description)

    # Reject unset shell variables before Path("") can select the current checkout.
    for arg in sys.argv[1:]:
        value = arg.partition("=")[2] if arg.startswith("--") and "=" in arg else arg
        if not value.strip():
            parser.error("empty option value")
    # Explicitly repeatable options cannot replace or double-count an input.
    options = [arg.partition("=")[0] for arg in sys.argv[1:] if arg.startswith("--")]
    single = [opt for opt in options if opt not in ("--index", "--snapshot")]
    if len(single) != len(set(single)) or "--check" in options and len(options) != 1:
        parser.error("duplicate option or mixed checks")
    args = parser.parse_args()
    for paths in (args.index, args.snapshot):
        if paths and len(paths) != len(set(paths)):
            parser.error("duplicate file selection")
    audit_only = {"--repo", "--snapshot", "--since", "--until", "--timezone"}
    if (args.input and not (args.index and args.repo)) or (not args.input and audit_only.intersection(options)):
        parser.error("an audit needs --index, --repo and --input together")
    if args.index and not args.input and (args.independent_control or args.review_seconds is not None
            or args.manual_total_seconds is not None or args.reviewed_actions is not None
            or args.manual_reviewed_actions is not None):
        parser.error("review measurements require an audit")
    return args


def _installed_package(dist):
    """Check installed Python files against the local RECORD. No authenticity claim."""
    root = Path(dist.locate_file("stillonpar")).resolve(strict=True)
    if not root.is_relative_to(Path(sys.prefix).resolve()):
        raise ValueError
    files = set()
    for member in dist.files or ():
        if member.parts[0] != "stillonpar" or member.suffix != ".py":
            continue
        path = Path(member.locate()).resolve(strict=True)
        if not path.is_relative_to(root) or not member.hash or member.hash.mode != "sha256":
            raise ValueError
        digest = base64.urlsafe_b64encode(hashlib.sha256(path.read_bytes()).digest())
        if digest.rstrip(b"=").decode("ascii") != member.hash.value:
            raise ValueError
        files.add(path)
    if root / "__init__.py" not in files or files != set(root.rglob("*.py")):
        raise ValueError
    return root / "__init__.py"


def runtime(installed):
    """Select the package only after parsing. Editable installs cannot stand in for wheels."""
    if installed:
        if not sys.flags.isolated or sys.prefix == sys.base_prefix:
            raise ValueError
        dist = metadata.distribution("stillonpar")
        expected = _installed_package(dist)
        version = dist.version
    else:
        sys.path.insert(0, str(ROOT / "src"))
        expected = (ROOT / "src/stillonpar/__init__.py").resolve(strict=True)
        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    import stillonpar
    if Path(stillonpar.__file__).resolve() != expected:
        raise ValueError
    return version


def comparison(data):
    """Compute arithmetic differences only on observed operands. Preserve negative results."""
    prepare, correction = data["preparation_seconds"], data["correction_seconds"]
    control, review = data["manual_total_seconds"], data["review_seconds"]
    if None not in (prepare, correction) and correction > prepare:
        raise ValueError
    saved = None if None in (prepare, review, control) else control - prepare - review
    if data.get("independent_control") and saved is None:
        raise ValueError
    for prefix in ("", "manual_"):
        count = data.get(prefix + "reviewed_actions")
        useful, false = data.get(prefix + "useful_actions"), data.get(prefix + "false_alarms")
        if count is None:
            if useful is not None or false is not None:
                raise ValueError
        elif ((useful or 0) + (false or 0) > count or
              ("available_actions" in data and
               (data["available_actions"] is None or count > data["available_actions"]))):
            raise ValueError
    difference = None
    if (data.get("independent_control") and data.get("available_actions")
            and data["available_actions"] == data["reviewed_actions"] == data["manual_reviewed_actions"]
            and None not in (data["useful_actions"], data["manual_useful_actions"])):
        difference = data["useful_actions"] - data["manual_useful_actions"]
    return saved, difference


def _fraction(n, total):
    return n / total if total else None


def _reason(row, entry, stage):
    ref = entry.get("versions", {}).get(stage)
    for change in entry.get("corrections", []):
        if change["stage"] == stage:
            ref = change["ref"]
    if ref is None:
        return "unmapped"
    if isinstance(ref, dict) and ref.get("kind") == "unknown":
        return "declared_unknown"
    return "range" if row["references"][stage]["kind"] == "range" else "unresolved"


def _observed(row, entry, stage):
    """Unattributed checks and malformed or absent outputs cannot fill a slot."""
    if stage not in row["observations"]:
        return False
    from stillonpar.evaluate import loads
    output = entry["observations"][stage].get("output_json")
    if not isinstance(output, str):
        return False
    try:
        loads(output)
    except ValueError:
        return False
    return True


def coverage(report, data):
    entries = {entry["id"]: entry for entry in data["entries"]}
    rows = [r for r in report["cases"] if r["kind"] == "delivery"]
    reasons = dict.fromkeys(REASONS, 0)
    missing = {"D": 0, "N": 0}
    unobserved = 0
    for row in rows:
        entry = entries[row["id"]]
        for stage in ("D", "N"):
            if row["versions"][stage] is None:
                missing[stage] += 1
                reasons[_reason(row, entry, stage)] += 1
            elif not _observed(row, entry, stage):
                unobserved += 1
    verdicts = [v for row in rows for v in row["verdicts"].values()]
    slots, gaps = len(rows) * 2, sum(missing.values())
    return dict(deliveries=len(rows), available_actions=len(report["cases"]),
                missing_D=missing["D"], missing_N=missing["N"], missing_reasons=reasons,
                missing_version_fraction=_fraction(gaps, slots), missing_observations=unobserved,
                missing_observation_fraction=_fraction(unobserved, slots - gaps),
                unconfirmed_deliveries=sum(not r["delivery_confirmed"] for r in rows),
                pending_clauses=sum(len(r["pending"]) for r in rows),
                unknown_verdicts=verdicts.count("UNKNOWN"), unchecked_verdicts=verdicts.count("UNCHECKED"),
                mapping_corrections=sum(len(r["corrections"]) for r in rows))


def _read(path):
    from stillonpar.evaluate import loads
    if path.is_symlink() or not path.is_file():
        raise ValueError
    data = loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError
    return data


def trial(args, directory, result):
    from stillonpar.history import load_histories
    from stillonpar.review import review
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
                  history_gaps=len(history["gaps"]))
    if args.input:
        data = _read(args.input)
        if data.get("format") != "review-1":
            raise ValueError
        report = review(args, data)
        result.update(coverage(report, data))
        if result["mode"] == "synthetic" and (
                len(turns) != 2 or report["counts"] != {
                    "FIX": 1, "NOT_REPRODUCED": 1, "RECOVER": 1, "NOT_DELIVERED": 1, "PASS": 1}):
            raise ValueError
    else:
        result.update(dict.fromkeys(AUDIT | COVERAGE))
        result.update(missing_reasons=None, missing_version_fraction=None, missing_observation_fraction=None)
    result["processing_ms"] = round(1000 * (time.perf_counter() - start))
    result["seconds_saved"], result["useful_action_difference"] = comparison(result)
    return result


def _count(value):
    return type(value) is int and value >= 0


def _derived(value, expected):
    if type(value) is not type(expected) or value != expected:
        raise ValueError


def _basis(data):
    return "self_report" if any(data[k] is not None for k in (*MEASURES, *CONTROL, "operator")) else None


def validate(data):
    """Check shape, arithmetic and necessary joint counts, without authenticating inputs."""
    current = data.get("format") == FORMAT
    fields = {"format", "mode", "wsl_detected", "seconds_saved", "missing_version_fraction"}
    measures, audit = set(MEASURES), set(AUDIT)
    if current:
        fields |= {"operator", "independent_control", "measurement_basis", "runtime", "product_version", "windowed",
                   "missing_observation_fraction", "missing_reasons", "useful_action_difference"}
        measures |= set(CONTROL)
        audit |= COVERAGE
    elif data.get("format") != LEGACY:
        raise ValueError
    if set(data) != fields | measures | HISTORY | audit:
        raise ValueError
    if (data["mode"] not in ("synthetic", "selected") or type(data["wsl_detected"]) is not bool
            or not all(_count(data[k]) for k in HISTORY)
            or max(data["incomplete_turns"], data["sessions"]) > data["turns"]
            or bool(data["turns"]) != bool(data["sessions"])
            or not all(data[k] is None or _count(data[k]) for k in measures)):
        raise ValueError
    if current and (data["operator"] not in (None, *OPERATORS) or data["measurement_basis"] != _basis(data)
                    or not (data["independent_control"] is True or data["independent_control"] is None)
                    or data["runtime"] not in ("source", "installed")
                    or not isinstance(data["product_version"], str)
                    or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}(?:rc[0-9]{1,3})?",
                                        data["product_version"])
                    or type(data["windowed"]) is not bool or (data["windowed"] and data["mode"] != "selected")):
        raise ValueError
    saved, difference = comparison(data)
    _derived(data["seconds_saved"], saved)
    if current:
        _derived(data["useful_action_difference"], difference)
    n = data["deliveries"]
    if n is None:
        if (data["mode"] != "selected" or data.get("windowed")
                or (current and (data["review_seconds"] is not None or data["manual_total_seconds"] is not None))
                or any(data.get(k) is not None for k in
                       audit | {"missing_version_fraction", "missing_observation_fraction", "missing_reasons"})):
            raise ValueError
        return
    if (not all(_count(data[k]) for k in audit) or data["available_actions"] < n
            or max(data["missing_D"], data["missing_N"]) > n
            or (not n and (data["mapping_corrections"] or data.get("pending_clauses")))):
        raise ValueError
    missing = data["missing_D"] + data["missing_N"]
    unchecked = data["unchecked_verdicts"]
    uncertain = data["unknown_verdicts"] + unchecked
    if unchecked > 2 * n - missing or uncertain > 2 * n:
        raise ValueError
    # Without a source turn no clause is active and no delivery is
    # confirmed. Only an exact N can still be marked UNCHECKED.
    if not data["turns"] and (uncertain != 2 * n or unchecked > n - data["missing_N"]
                              or (current and data["unconfirmed_deliveries"] != n)):
        raise ValueError
    _derived(data["missing_version_fraction"], _fraction(missing, 2 * n))
    if current:
        reasons = data["missing_reasons"]
        unavailable = data["missing_observations"]
        # An unconfirmed D with an exact version lacks an attributable
        # observation. Review removes it from the UNCHECKED slots.
        unconfirmed = data["unconfirmed_deliveries"]
        if (not isinstance(reasons, dict) or set(reasons) != set(REASONS)
                or not all(_count(v) for v in reasons.values()) or sum(reasons.values()) != missing
                or unconfirmed > n
                or not unchecked + max(0, unconfirmed - data["missing_D"]) <= unavailable <= 2 * n - missing):
            raise ValueError
        _derived(data["missing_observation_fraction"], _fraction(unavailable, 2 * n - missing))
    else:
        # Field-1 omits these counts. Use only their observable lower bounds.
        unconfirmed, unavailable = 0, unchecked

    # D and N share the clauses. A conflict can mask an unavailable stage,
    # but neither stage in that delivery can be UNKNOWN or UNCHECKED.
    # Pack the uncertain verdicts in pairs to give conflicts maximum room.
    possible_conflicts = n - (uncertain + 1) // 2
    # Each such pair can cover at most one D and one N. Missing versions
    # and unconfirmed D cannot be UNCHECKED. The two D gaps may coincide.
    forced_d = max(0, max(data["missing_D"], unconfirmed) - possible_conflicts)
    forced_n = max(0, data["missing_N"] - possible_conflicts)
    if (forced_d + forced_n > data["unknown_verdicts"]
            or missing + unavailable > 2 * possible_conflicts + uncertain):
        raise ValueError


def main():
    try:
        args = arguments()
        runtime_name = "installed" if args.installed else "source"
        mode = "selected" if args.index else "synthetic"
        wsl = sys.platform == "linux" and "microsoft" in platform.release().lower()
        if args.check:
            runtime(False)
            data = _read(args.check)
            validate(data)
            result = dict(valid=True, validation="schema_only", format=data["format"], runtime=data.get("runtime"),
                          operator=data.get("operator"), independent_control=data.get("independent_control"))
        elif args.preview:
            result = dict(mode="preview", inputs=mode, indexes=len(args.index or []),
                          audit=bool(args.input or not args.index), snapshots=len(args.snapshot or []),
                          runtime=runtime_name, wsl_detected=wsl, require_wsl=args.require_wsl)
        else:
            if args.require_wsl and not wsl:
                print("WSL kernel marker absent. Trial did not run.", file=sys.stderr)
                return 2
            result = {k: getattr(args, k) for k in (*MEASURES, *CONTROL)}
            result.update(format=FORMAT, mode=mode, runtime=runtime_name, wsl_detected=wsl,
                          operator=args.operator, independent_control=args.independent_control,
                          windowed=bool(args.since or args.until))
            result["measurement_basis"] = _basis(result)
            comparison(result)
            try:
                result["product_version"] = runtime(args.installed)
            except (ValueError, OSError, ImportError):
                print("Package unavailable or changed. For --installed use the wheel venv's python -I.",
                      file=sys.stderr)
                return 2
            with tempfile.TemporaryDirectory(prefix="stillonpar-field-") as work:
                trial(args, Path(work), result)
            validate(result)
        print(json.dumps(result, indent=2, allow_nan=False, sort_keys=True))
        return 0
    except (ValueError, TypeError, KeyError, OSError, ImportError, subprocess.SubprocessError,
            OverflowError, RecursionError):
        print("Trial failed. Check the selected files, aggregate format and operator counts locally. "
              "No input values displayed.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
