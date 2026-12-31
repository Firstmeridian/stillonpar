"""Check retained public study outputs with the installed CLI. No new timing or provider calls."""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unicodedata

TOOLS = Path(__file__).resolve().parent
DATA = TOOLS.parent / "acceptance"
HELD = DATA / "holdout"
PILOT = ("A-G3", "A-S", "B-G3", "B-S")
# This verifier can run in a different Python environment from the installed CLI.
# Session aliases are ASCII, while models and settings can also use localized labels.
PLACEHOLDERS = {
    "unknown", "missing", "none", "null", "na", "nan", "unavailable", "unspecified",
    "notavailable", "notapplicable", "notknown", "notprovided", "notrecorded",
    "notspecified", "notset", "undisclosed", "unrecorded", "pending", "tbd",
    "nil", "tba", "tbc", "unassigned", "notcollected", "notreported", "notdisclosed",
    "unverified",
    "未知", "缺失", "不详", "不可用", "未提供", "未记录", "未指定", "不适用",
    "未采集", "未报告", "未填写", "待定", "不明",
}


def same(expected, observed, context):
    if json.dumps(expected, sort_keys=True) != json.dumps(observed, sort_keys=True):
        raise ValueError(f"study evidence differs at {context}")


def missing_label(value):
    """Normalize only for detecting omissions. Keep reported identities exact."""
    if not isinstance(value, str):
        return True
    value = unicodedata.normalize("NFKC", value.strip()).casefold()
    label = re.sub(r"[\W_\u115f\u1160]", "", value)
    return (not value.isprintable() or not label or label in PLACEHOLDERS or
            bool(re.fullmatch(r"(?:urnuuid)?0{32}|(?:sha1)?0{40}|(?:sha256)?0{64}", label)))


def check_sessions(rows):
    """Additional eligibility check. Keep the preregistered scorer unchanged."""
    pending = {(trial, n) for trial in PILOT for n in (1, 2)}
    owners, aliases = {}, {}
    for row in rows:
        if (not isinstance(row, dict) or row.get("trial") not in PILOT
                or type(row.get("phase")) is not int or (row["trial"], row["phase"]) not in pending):
            raise ValueError("invalid or repeated pilot session receipt")
        trial, alias = row["trial"], row.get("session")
        pending.remove((trial, row["phase"]))
        if not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", alias):
            raise ValueError("invalid pilot session alias")
        if missing_label(alias):
            raise ValueError("unidentified pilot session")
        key = alias.casefold()
        if re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", key):
            key = key.replace("-", "")
        if aliases.setdefault(trial, alias) != alias or owners.setdefault(key, trial) != trial:
            raise ValueError("pilot session changed within or repeated across trials")
    if pending:
        raise ValueError("missing pilot session receipt")


def pilot_receipts(folder):
    rows = []
    for trial in PILOT:
        for phase in (1, 2):
            path = folder / "responses" / f"{trial}-{phase}.json"
            if path.is_symlink() or not path.is_file():
                raise ValueError("missing pilot session receipt")
            row = json.loads(path.read_bytes())
            same([trial, phase], [row["trial"], row["phase"]], "session receipt")
            rows.append(row)
    return rows


def verify_sessions(folder):
    check_sessions(pilot_receipts(folder))


def metering_report(rows, frozen_matched):
    """Supplement the frozen score without changing its rules or any receipts."""
    check_sessions(rows)
    gaps = set()
    if frozen_matched is not True:
        gaps.add("frozen_matched_metering")
    for row in rows:
        for name in ("model", "settings"):
            if missing_label(row.get(name)) or row[name] != rows[0].get(name):
                gaps.add(name)
        for name in ("input_tokens", "output_tokens"):
            if type(row.get(name)) is not int or row[name] <= 0:
                gaps.add(name)
        elapsed = row.get("elapsed")
        if type(elapsed) not in (int, float) or not 0 <= elapsed < math.inf:
            gaps.add("elapsed")
    return dict(format="pilot-metering-1", frozen_matched_metering=frozen_matched,
                eligible=not gaps, gaps=sorted(gaps))


def verify_pilot(folder):
    scorer = TOOLS / "adjudication_trial.py"
    same("d6dc71ae6abe50c3fffaf18edf1f86da27bd3f159696c383f2c19427c74c5eca",
         sha256(scorer.read_bytes()).hexdigest(), "frozen pilot scorer")
    plan = folder / "plan.json"
    if plan.is_symlink() or not plan.is_file():
        raise ValueError("missing pilot plan")
    manifest = json.loads(plan.read_bytes())
    if isinstance(manifest, dict) and manifest.get("format") == "rc3-adjudication-1":
        scorer = TOOLS / "rc3_adjudication.py"
        same("791d3c075a0893be616cb235bc507ae813b70c5485f1db9e8a690a62cd30fa2e",
             sha256(scorer.read_bytes()).hexdigest(), "RC3 replication driver")
    pilot = json.loads(subprocess.check_output(
        [sys.executable, "-I", "-B", scorer, "score", folder],
        stdin=subprocess.DEVNULL, timeout=120))
    rows = pilot_receipts(folder)
    for row in rows:
        case, arm = row["trial"].split("-")
        digests = pilot["arms"][arm]["deliveries"][case]["receipts"]
        same(digests[row["phase"] - 1], row["digest"], "scored pilot receipt")
    return pilot, metering_report(rows, pilot["matched_metering"])


def check_replication(pilot, relay):
    """Check retained measurements against each other and the separately published table."""
    from datetime import datetime
    source = DATA / "rc3-adjudication"
    manifest = json.loads((source / "plan.json").read_bytes())
    same("d03b9fa1882baed5f21bc66bebaef9f454583c3a3e65ae3b4928055762c7a4d4",
         sha256(json.dumps(relay, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
         "transfer disclosure")
    same(["A"], relay["strict_exclusions"], "transfer exclusion")
    same(["A-G3-1"], [row["name"] for row in relay["known_deviations"]], "known relay deviation")
    same([False, False], [relay["metered"], relay["transport_authenticated"]], "limitations")
    same([relay["plan"], True, False], [pilot["plan"], pilot["complete"], pilot["matched_metering"]],
         "RC3 replication scope")
    names = [t + "-" + str(k) for t in manifest["order"] for k in (1, 2)]
    same(names, [r["name"] for r in relay["windows"]], "replication order")
    rows = {r["trial"] + "-" + str(r["phase"]): r for r in pilot_receipts(source)}
    same({key: row["digest"] for key, row in rows.items()}, relay["receipts"], "replication receipts")
    last = None
    for window in relay["windows"]:
        start, stop = [datetime.fromisoformat(window[k]) for k in ("start", "end")]
        row = rows[window["name"]]
        if (last is not None and last > start) or start > stop or stop > datetime.fromisoformat(row["at"]):
            raise ValueError("inconsistent relay times")
        same((stop - start).total_seconds(), row["elapsed"], "relay elapsed")
        last = stop
    for arm, values in {"D": [0, 0, 10, 2], "P": [0, 4, 6, 2],
                        "G3": [2, 7, 1, 0], "S": [2, 7, 1, 0]}.items():
        metrics = pilot["arms"][arm]["overall"]
        same(values + [2, 7, 1, 1, 0, 0, 0, 0, 0], [metrics[k] for k in (
            "hits", "correct_dismissals", "unresolved", "missing_severity", "true", "false",
            "unknown", "missed_by_initial", "false_confirmations", "false_dismissals",
            "serious_dismissals", "harmful_downgrades", "severity_undercalls")], f"replication {arm}")
    for case in ("A", "B"):
        same([1.0, 1.0], [pilot["arms"][arm]["deliveries"][case]["metrics"]["q"]
                          for arm in ("G3", "S")], "per-delivery contrast")


def check_rows(reference, rows):
    same(sorted(reference), sorted(r["id"] for r in rows), "row IDs")
    for row in rows:
        ref = reference[row["id"]]
        target, old, current = ref["expected"], ref["delivery"], ref["observed"]
        if current is None:
            action = "RECOVER"
        elif current != target:
            action = "FIX"
        elif old is None:
            action = "RECOVER"
        elif old != target:
            action = "NOT_REPRODUCED"
        else:
            action = "PASS"
        same(dict(ref, action=action), row, row["id"])


def check_actions(batches, responses):
    """Recheck the recorded non-alarm distinctions outside the frozen hit metric."""
    for reply in responses:
        key = reply["name"]
        batch, = (b for b in batches if b["batch"] == key[0].upper())
        checked = batch["trials"][reply["arm"]]["rows"]
        same(sorted([[r["id"], r["action"]] for r in checked]), sorted(reply["order"]),
             f"operator {key} dispositions")


def check_queries(results):
    """Keep the original shared-input fault separate from the corrected recheck."""
    same(["X", "X_recheck", "Z"], sorted(results), "raw search batches")
    for batch, arms in results.items():
        same(["git", "pathspec", "stillonpar"], sorted(arms), "raw search arms")
        for arm, row in arms.items():
            hits = 0 if batch == "Z" else 3
            error = int(batch == "X")
            expected = dict(valid_submission=True, displayed=10, known=10, over_budget=False,
                            hits=hits, top5_hits=hits, misses=0, unsupported=0,
                            false_alarms=error, exact_rows=10 - error,
                            no_hit=False if hits else None,
                            first_hit_ms=row["elapsed_ms"] if hits else None)
            same(expected, {k: row[k] for k in expected}, f"raw search {batch} {arm}")


def check_relevance(result):
    """Rebuild the shuffled display. This checks provenance, not the reader's reasoning."""
    pilot = DATA / "adjudication"
    materials = json.loads((pilot / "subjects.json").read_bytes())
    for key, observations in json.loads((pilot / "checks.json").read_bytes()).items():
        materials[key]["observations"] = observations
    rows = []
    for path in sorted((pilot / "responses").glob("*-2.json")):
        response = json.loads(path.read_bytes())
        for row in json.loads(response["raw"])["rows"]:
            label = sha256(json.dumps(row).encode()).hexdigest()[:10]
            rows.append(dict(id=label, case=response["trial"][0], row=row))
    same(sorted(r["id"] for r in rows), sorted(result["accepted"]), "original dispositions")
    same(sorted(r["id"] for r in result["controls"]), sorted(result["rejected"]), "controls")
    display = dict(materials=materials, rows=sorted(rows + result["controls"], key=lambda r: r["id"]))
    same(result["display_sha256"], sha256(json.dumps(display, indent=1).encode()).hexdigest(),
         "rationale display")


def check_temporal(first, second):
    """Compare the earlier proposal and the new projection with separate readings."""
    raw = (HELD / "temporal-reference.json").read_bytes()
    same("47d18a9b3d40751c9856866f4cb0683d55c5965e9b415534c484680b15cc89e0",
         sha256(raw).hexdigest(), "sealed independent follow-up reading")
    reference = json.loads(raw)
    same(reference["criteria_sha256"], sha256((HELD / "criteria.json").read_bytes()).hexdigest(),
         "six unchanged criteria")
    selected = json.loads((HELD / "temporal-objects.json").read_bytes())
    chain = selected["first_parent"]
    same([first["head"], reference["commit"]], [second["delivery"], second["head"]], "heads")
    same([first["head"], reference["commit"], 9, 9],
         [chain[-1], chain[0], len(chain), len(set(chain))], "recorded first-parent path")
    same([dict(path=k, blob=v["git_blob"], sha256=v["sha256"])
          for k, v in reference["files"].items()], selected["objects"], "follow-up objects")
    previous = json.loads((HELD / "objects.json").read_bytes())
    same(["Cargo.lock"], [a["path"] for a, b in zip(previous, selected["objects"], strict=True)
                          if a != b], "changed paths")
    before = {r["id"]: r["verdicts"]["D"] for r in first["results"]}
    after = {r["id"]: r["status"] for r in reference["results"]}
    same(sorted(before), sorted(after), "common scope")
    same(sorted(after), sorted(r["id"] for r in second["results"]), "follow-up scope")
    for row in second["results"]:
        name = row["id"]
        same([first["head"], reference["commit"]], [row["versions"][s] for s in ("D", "N")],
             "stage bindings")
        same(dict(D=before[name], N=after[name]), row["verdicts"], name)
        same("RECOVER" if after[name] == "UNKNOWN" else "PASS", row["action"], name)


def verify(folder, repeat_matcher):
    binary = shutil.which("stillonpar")
    if not binary:
        raise ValueError("activate an installed candidate first")
    env = dict(HOME=folder, PATH=str(Path(binary).absolute().parent) + os.pathsep + os.defpath,
               LC_ALL="C.UTF-8", STILLONPAR_BIN=str(Path(binary).absolute()))

    def call(script, *args):
        return json.loads(subprocess.check_output([sys.executable, "-I", "-B", TOOLS / script, *args],
                          stdin=subprocess.DEVNULL, cwd=folder, env=env, timeout=120))

    same("8939541e85d829bbe774ca4c705dec90e8a709461a1a96a1c89912e3e764d10e",
         sha256((TOOLS / "holdout_metrics.py").read_bytes()).hexdigest(), "preregistered scorer")
    if repeat_matcher:
        from importlib.metadata import version
        same("1.1.1", version("pathspec"), "optional matcher version")
    study = json.loads((HELD / "machine.json").read_bytes())
    same(["X", "Y", "Z"], [b["batch"] for b in study["batches"]], "selected batches")
    for batch in study["batches"]:
        key = batch["batch"]
        args = ("--batch", key, "--arm")
        ref = call("template_trial.py", *args, "reference")
        same(batch["reference"], ref, f"{key} Git reference")
        same(10, len(ref), f"{key} reference length")
        for arm in ("git", "pathspec", "stillonpar"):
            rows = batch["trials"][arm]["rows"]
            check_rows(ref, rows)
            if arm != "pathspec" or repeat_matcher:
                same(rows, call("template_trial.py", *args, arm), f"{key} {arm} order and evidence")
    for scripts, groups in [(("holdout_metrics.py", HELD / "machine.json"), "XYZ"),
                            (("holdout_operators.py",), "XZ")]:
        result = call(*scripts)["batches"]
        same(sorted(groups), sorted(result), "scored batches")
        for batch, arms in result.items():
            same(["git", "pathspec", "stillonpar"], sorted(arms), "arms")
            for metrics in arms.values():
                same(3 if batch == "X" else 0, metrics["top5_hits"], "top five")
                same([0, 0, 0], [metrics[k] for k in ("misses", "false_alarms", "unsupported")], "errors")
    check_actions(study["batches"], json.loads((HELD / "operators.json").read_bytes())["responses"])
    for file, digest in [
        ("queries.json", "52cd043e26ea4354773062b344a1a00f09d07acb5b05f85d4deb41a6d6f23f79"),
        ("queries-recheck.json", "c9286fde2b07dd029552e80bfc159ac611e94bab7ae1f7de1693a94f9f7ebbac"),
    ]:
        same(digest, sha256((HELD / file).read_bytes()).hexdigest(), file)
    check_queries(call("query_trial.py"))
    check_relevance(json.loads((DATA / "relevance.json").read_bytes()))
    static = call("static_trial.py")
    same({"export": "UNKNOWN", "backup": "UNKNOWN", "licensing": "PASS", "desktop": "PASS",
          "toolchains": "PASS", "locks": "PASS"},
         {row["id"]: row["verdicts"]["N"] for row in static["results"]}, "independent static reference")
    check_temporal(static, call("static_trial.py", "--followup"))

    pilot, metering = verify_pilot(DATA / "adjudication")
    same([True, False], [pilot["complete"], pilot["matched_metering"]], "pilot scope")
    same(False, metering["eligible"], "pilot metering eligibility")
    for arm, values in {"D": [0, 0, 6], "P": [1, 2, 3], "G3": [2, 3, 1], "S": [2, 3, 1]}.items():
        metrics = pilot["arms"][arm]["overall"]
        same(values + [0, 0, 0], [metrics[k] for k in (
            "hits", "correct_dismissals", "unresolved", "false_confirmations",
            "false_dismissals", "severity_undercalls")], f"pilot {arm}")
    second = DATA / "rc3-adjudication"
    replica, limits = verify_pilot(second)
    same(False, limits["eligible"], "RC3 replication metering eligibility")
    check_replication(replica, json.loads((second / "relay.json").read_bytes()))
    print("RC3 four-arm replication replayed. Unverified metering. Transfer exception on delivery A.")
    matcher = "pathspec rerun" if repeat_matcher else "retained pathspec rows"
    print(f"Study replay passed ({matcher}). 3 Git batches, 6 display and 9 raw-input reports, "
          "6 static projections at two revisions and 4 adjudication arms.")
    print("Retained pilot metering ineligible. Gaps in " + ", ".join(metering["gaps"]) + ".")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--repeat-pathspec", action="store_true",
                      help="also rerun the optional pathspec 1.1.1 comparator")
    mode.add_argument("--check-sessions", type=Path, metavar="PILOT",
                      help="only check aliases in a completed two-delivery pilot")
    mode.add_argument("--check-metering", type=Path, metavar="PILOT",
                      help="check sessions and report metering eligibility alongside the frozen flag")
    args = parser.parse_args()
    if args.check_sessions:
        try:
            verify_sessions(args.check_sessions)
        except (KeyError, TypeError, ValueError, OSError):
            parser.error("check the eight pilot receipts and use one distinct session per trial")
        print("Four distinct session aliases, each consistent across two phases. Independence unverified.")
        raise SystemExit(0)
    if args.check_metering:
        try:
            _, report = verify_pilot(args.check_metering)
        except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
            parser.error("check the frozen pilot score, all eight receipts and distinct session aliases")
        print(json.dumps(report, sort_keys=True))
        raise SystemExit(0 if report["eligible"] else 1)
    with TemporaryDirectory(prefix="sop-replay-") as temp:
        verify(temp, args.repeat_pathspec)
