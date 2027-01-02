"""Recreate the approved synthetic audit. No calls to reviewers or model services."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def save(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return path


def build(work, call):
    source = work / "fixture"
    args = ("--repo", source / "repo", "--index", source / "codex/index.json")
    entry, = [e for e in load(source / "review.json")["entries"] if e["id"] == "archive"]
    a = save(work / "original.json", entry["requirements"][:2])
    b = save(work / "revision.json", entry["requirements"][2:])
    maps = [item for stage, ref in entry["versions"].items()
            for item in ("--map", f"{stage}={ref['id']}")]
    draft = work / "draft.json"
    call("prepare", "draft", *args, "--all-turns", "--at", entry["at"], "--id", "handoff",
         "--rules", a, "--rules", b, *maps, "--test", "U2:2", "--assertion", "version_equals_1",
         "--out", draft)
    corrected = load(draft)
    corrected["entries"][0]["corrections"] = entry["corrections"]
    approve = ("prepare", "approve", *args, "--include-text", "--input",
               save(work / "corrected.json", corrected))
    preview = call(*approve)
    row, = preview["entries"]
    require(preview["saved"] is False, "unexpected approval during preview")
    same(row["requirements"], [dict(r, approved=False) for r in entry["requirements"]],
         "preview requirements")
    observations = entry["observations"]
    require(row["versions"]["D"] == observations["D"]["version"] != entry["versions"]["T"]["id"],
            "wrong corrected handoff")
    approved = work / "approved.json"
    confirmed = call(*approve, "--confirm", preview["confirmation"], "--out", approved)
    require(confirmed["saved"] is True, "confirmation did not save approval")
    response, = confirmed["entries"]
    stored, = load(approved)["entries"]
    same(response["requirements"], entry["requirements"], "confirmed requirements")
    same(stored["requirements"], entry["requirements"], "saved requirements")
    template = work / "checks.json"
    call("prepare", "template", *args[:2], "--input", approved, "--out", template)
    separate = []
    for request in load(template)["records"]:
        stage = request["stage"]
        require(request["version"] == observations[stage]["version"], "wrong observation version")
        request.update(observations[stage])
        part = dict(load(template), records=[request])
        separate.extend(["--observations", save(work / f"{stage}.json", part)])
    ready = work / "ready.json"
    call("prepare", "observe", *args[:2], "--input", approved, *separate, "--out", ready)
    row, = call("audit", *args, "--input", ready)["cases"]
    require(row["active"] == ["R1", "R3"] and row["verdicts"] == dict(D="FAIL", N="PASS")
            and row["action"] == "NOT_REPRODUCED", "wrong synthetic audit")
    selection = (*args, "--audit", ready, "--entry", "handoff", "--file", "archive.py")
    link = work / "link.json"
    receipt = call("review", "prepare", *selection, "--out", link)
    data = load(link)
    require(data["source"]["clauses"] == {"C1": "R1", "C2": "R3"}
            and data["source"]["files"] == {"F1": "archive.py"}
            and data["case"]["version"] == observations["D"]["version"]
            and not data["case"]["allow_external"] and not data["case"]["approved"],
            "incorrect material or scope")
    return selection, data, receipt


def runner(work):
    binary = shutil.which("stillonpar")
    require(binary, "activate an installed StillOnPar candidate")
    env = dict(PATH=os.defpath, HOME=str(work), LC_ALL="C.UTF-8")

    def call(*args):
        return json.loads(subprocess.check_output(
            [binary, *args, "--format", "json"], stdin=subprocess.DEVNULL, cwd=work, env=env, timeout=60))

    return call


def selected(data):
    case = data["case"]
    for row in case["clauses"] + case["files"] + [case]:
        row["approved"] = True
    case.update(allow_external=True, private_markers=["SAGE-712"],
                checks=['Trace F1 as Python with standard input ["a","a","B"]. Inspect only.'])
    for i, (kind, sentence) in enumerate([
            ("context", "Synthetic exercise SAGE-712. Only the selected exporter is in scope."),
            ("instruction", "给 JSON 导出增加整数 version=1，并将 tags 去重。"),
            ("instruction", "撤回去重要求。tags 必须保留输入顺序、重复和大小写，version 要求不变。"),
            ("tool", "A test for the version field exited 0. No full output was recorded."),
            ("tool", "The logged edit after the check names another file, outside this selection."),
            ("claim", "已完成导出修改。版本号测试已通过。"),
            ("correction", "The delivery mapping was corrected to a later commit than the test.")], 1):
        case["process"].append(dict(id=f"P{i}", kind=kind, text=sentence, approved=True))
    return data


def same(actual, expected, name):
    require(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True),
            f"unexpected {name}")


def check_report(report, binding):
    """These expected values apply only to this saved exercise."""
    roles = ("G1A", "G1B", "G2", "G3")
    same([report["protocol"], report["audit_binding"], report["allow_external"],
          report["legacy_gaps"], report.get("evidence_gaps"), report["dissent"]],
         [6, binding, False, {}, None, []], "review binding or evidence")
    same(report["events"][-1]["digest"],
         "sha256:bda65a9636eebe346b63f8d4c8689e3650ccdcb6c6f20d67b8f339c679d5049b",
         "last retained receipt")
    for role in (*roles, "G3-check"):
        same(report["roles"][role]["status"], "complete", role)
    findings = report["findings"]
    same(sorted([f["role"], f["clause"], f["file"], f["severity"]] for f in findings),
         [[r, "C2", "F1", "high"] for r in roles], "findings")
    same(report["unresolved"], [f["id"] for f in findings if f["role"] == "G3"],
         "open independent observation")
    initial = sorted(f["id"] for f in findings if f["role"] != "G3")
    same(sorted(d["id"] for d in report["anonymous_candidates"]), initial, "slate")
    decisions = report["roles"]["G3-check"]["result"]["decisions"]
    same(sorted(d["id"] for d in decisions), initial, "decisions")
    same(sorted(d["outcome"] for d in decisions), ["confirm", "duplicate", "duplicate"], "links")
    confirmed, = [d for d in decisions if d["outcome"] == "confirm"]
    same(confirmed["severity"], "high", "confirmed severity")
    same([d["duplicate_of"] for d in decisions if d["outcome"] == "duplicate"],
         [confirmed["id"]] * 2, "duplicate target")
    scores = report["reliability"]
    same(scores["reference"],
         "sha256:29876ed984ff1a6ebd8ef393544ccd826698d6bd290e7f992311cb6533f7709b", "reference")
    for role in roles:
        r = scores["initial"][role]
        same([r[k] for k in ("hits", "misses", "false_alarms", "clean_inspected", "clean_with_alert")],
             [1, 0, 0, 1, 0], f"{role} controls")
    d = scores["adjudication"]
    same([d[k] for k in ("candidates", "mistaken_dismissals", "serious_dismissals",
                           "false_confirmations", "severity_reductions", "mistaken_duplicates",
                           "unresolved", "unlabeled")], [3, 0, 0, 0, 0, 0, 0, 0], "adjudication")


def replay(work):
    """Compare a fresh workflow with a separate byte-for-byte copy of the original round."""
    call = runner(work)
    subprocess.run([sys.executable, "-I", "-B", HERE.parent / "demo.py", work / "fixture",
                    "--language", "python"], check=True, cwd=work, stdin=subprocess.DEVNULL, timeout=60)
    selection, data, receipt = build(work, call)
    original = (HERE / "ledger.jsonl").read_bytes()
    first = json.loads(original.splitlines()[0])["data"]
    same(receipt["audit_binding"], first["audit_binding"], "recreated approval")
    same(selected(data)["case"], first["case"], "recreated review material")
    fresh = work / "fresh"
    init = call("review", "init", *selection, "--input", save(work / "selected.json", data),
                "--store", fresh)
    same(init["audit_binding"], receipt["audit_binding"], "new round binding")
    common = None
    for role in ("G1A", "G1B", "G2", "G3"):
        packet = call("review", "preview", "--store", fresh, "--role", role)
        if common is None:
            common = packet["material"]
        same(packet["material"], common, "common material")
        same(("SAGE-712" in json.dumps(packet)), role == "G1A", "process visibility")
        same("process" in packet, role == "G1A", "internal inventory")
        require("source" not in packet and "archive.py" not in json.dumps(packet),
                "internal mapping disclosed")
    retained = work / "retained"
    retained.mkdir(mode=0o700)
    ledger = retained / "ledger.jsonl"
    ledger.write_bytes(original)
    ledger.chmod(0o600)
    report = call("review", "report", "--store", retained, "--reference", HERE / "reference.json")
    same(init["material"], report["material"], "material digest")
    check_report(report, init["audit_binding"])
    require(ledger.read_bytes() == original, "replay altered the retained ledger")


if __name__ == "__main__":
    try:
        with TemporaryDirectory(prefix="stillonpar-linked-") as tmp:
            replay(Path(tmp))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit(f"Linked replay failed. {exc}")
    print("Recreated the corrected delivery and both observations. Replayed four reviews, "
          "one confirmation and two duplicate links. The independent G3 finding remains open.")
