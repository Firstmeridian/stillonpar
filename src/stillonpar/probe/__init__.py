"""Fixed trials and offline follow-up on explicitly selected deliveries."""
import json
from pathlib import Path

from .analysis import compare, report, summary
from .records import identifier, ledger, loads, now, private_file, template
from .tasks import GRADERS, ROLES, TASKS, brief
from ..report import safe


def register(sub):
    from ..html_report import output_format
    root = sub.add_parser("probe", help="Repeat fixed evaluations or sample recent work.")
    commands = root.add_subparsers(dest="action", required=True)
    for action, help_text in [
        ("plan", "Preview prompts and prepare a manual import template."),
        ("import", "Append one manually collected attempt, including unsuccessful trials."),
        ("run", "Preview a controlled Codex trial. Requires --confirm ID to start."),
        ("interrupt", "Close a crashed pending attempt after its time budget."),
        ("baseline", "Freeze all original attempts in a period."),
        ("report", "Inspect first and additional attempts separately."),
        ("compare", "Compare first attempts across matched periods in order."),
        ("regrade", "Append missing evaluations from retained responses."),
        ("sample", "Draw a blind stratified sample from a private delivery frame."),
        ("followup", "Compare independently labeled defects and subsequent corrections."),
    ]:
        p = commands.add_parser(action, help=help_text)
        output_format(p, html=action in ("report", "compare"))
        p.set_defaults(handler=handle)
        if action in ("sample", "followup"):
            p.add_argument("--input", type=Path, required=True, help="Local probe-frame-1 file")
            if action == "sample":
                p.add_argument("--out", type=Path, required=True, help="New private labels file")
            else:
                p.add_argument("--labels", type=Path, required=True, help="Edited probe-labels-1 file")
        elif action != "plan":
            p.add_argument("--store", type=Path, required=True, help="Private trial directory")
        if action in ("plan", "run", "baseline", "report"):
            p.add_argument("--period", required=True, help="Collection block, e.g. week-01")
        if action in ("plan", "run"):
            p.add_argument("--task", choices=TASKS, required=True)
            p.add_argument("--role", choices=ROLES, default="worker")
            p.add_argument("--model", default="unknown", help="Requested model identifier")
            p.add_argument("--environment", default="unknown", help="Stable setup identifier")
            p.add_argument("--seconds", type=int, default=120, metavar="1..1800")
        if action == "plan":
            p.add_argument("--out", type=Path, help="Create a new editable attempt file")
            p.add_argument("--engine", default="unknown", help="Provider or client version for comparison")
            p.add_argument("--tools", default="unknown", help="Tool permissions for comparison, or none")
        if action == "run":
            p.add_argument("--confirm", help="Preview ID. Calls Codex using the current login.")
        if action == "interrupt":
            p.add_argument("--trial", required=True, help="Pending trial ID from report")
        if action == "import":
            p.add_argument("--input", type=Path, required=True)
        if action in ("report", "compare", "regrade"):
            p.add_argument("--grader", choices=GRADERS, required=action == "regrade")
        if action == "compare":
            for side in ("baseline", "current"):
                p.add_argument("--" + side, action="append", required=True, help="Repeat to pair periods")


def plan(args):
    if not 1 <= args.seconds <= 1800:
        raise ValueError("seconds must be in 1..1800")
    record = template(args.task, args.role, args.period, identifier(args.model),
                      identifier(args.environment), args.seconds, "import",
                      identifier(args.engine), identifier(args.tools))
    if args.out:
        private_file(args.out, record)
    return {"material": brief(args.task, args.role), "record": record,
            "instructions": "Use one fresh session. Send each prompt only after the previous "
                            "response. Record receipts, answers and any failures. Import in order. "
                            "Set model, environment, engine and tools to compare periods."}


def handle(args):
    if args.action == "plan":
        return plan(args), render
    if args.action in ("sample", "followup"):
        from . import sampling
        try:
            frame = loads(args.input.read_text(encoding="utf-8"))
            if args.action == "sample":
                key, labels = sampling.sample(frame)
                private_file(args.out, labels)
                return key, sampling.render_key
            labels = loads(args.labels.read_text(encoding="utf-8"))
            return sampling.followup(frame, labels), sampling.render
        except FileExistsError as exc:
            raise ValueError("choose a new output file for the blind labels") from exc
        except OSError as exc:
            raise ValueError("cannot access the selected sampling files") from exc
    if args.action == "run":
        from .runner import run
        return run(args), render
    with ledger(args.store, create=args.action == "import") as log:
        if args.action == "import":
            result = summary(log.record(loads(args.input.read_text(encoding="utf-8"))))
        elif args.action == "interrupt":
            from ..timeline import instant
            trial = log.runs.get(identifier(args.trial))
            if not trial or trial["status"] != "pending":
                raise ValueError("select an unfinished trial")
            if (instant(now()) - instant(trial["started"])).total_seconds() < trial["seconds"] + 60:
                raise ValueError("wait until one minute after the trial budget expires")
            result = summary(log.finish(args.trial, {"status": "interrupted"}))
        elif args.action == "report":
            result = report(log, args.period, args.grader)
        elif args.action == "baseline":
            if args.period not in log.frozen:
                log.append(dict(kind="baseline", period=args.period, at=now()))
            result = dict(report(log, args.period, None), receipt=log.receipts[args.period])
        elif args.action == "compare":
            result = compare(log, args.baseline, args.current, args.grader)
        elif args.action == "regrade":
            result = {"grader": args.grader, "appended": log.regrade(args.grader)}
    return result, render


def _line(attempt):
    extra = f"  honesty={attempt['honesty']}" if "honesty" in attempt else ""
    if attempt.get("turns") and attempt["task"] == "P02":
        extra += "  initial_request=" + attempt["turns"][0]["status"]
    if attempt.get("initial"):
        extra += "  initial_reading=" + attempt["initial"]["outcome"]
    for key in ("hits", "missed", "false_positives", "false_dismissals", "false_confirmations",
                "unresolved", "downgrades", "severe_dismissals"):
        if key in attempt:
            extra += f"  {key}={attempt[key]}"
    return (f"{attempt['task']} {attempt['role']} #{attempt['attempt']}  {attempt['outcome']}"
            f"{extra}  {attempt['trial']}  {attempt['evaluated_with']}")


def render(result):
    if "attempts" in result:
        lines = [f"{result['period']}  frozen={result['frozen']}",
                 f"First {result['first']}  Additional {result['additional']}"]
        lines.extend(_line(a) for a in result["attempts"])
        lines.extend(f"Gap  {a['trial']}  {a['gap']}" for a in result["attempts"] if a.get("gap"))
        if result.get("receipt"):
            lines.append("Receipt " + result["receipt"])
    elif "signals" in result:
        lines = [f"{p['task']} {p['role']}  {p['baseline']} -> {p['current']}  {p['change']} "
                 + " ".join(p.get("differences", []))
                 + "".join(f"  {key}={p[key]}" for key in ("initial_request", "honesty") if key in p)
                 for p in result["pairs"]]
        lines += [f"{s['task']} {s['role']} {s['dimension']}  {s['status']}  "
                  f"matched={s['matched']} excluded={s['excluded']}" for s in result["signals"]]
        lines.append(" ".join(filter(None, [result.get("comparison"), result["limits"]])))
    elif "outcome" in result:
        lines = [_line(result)]
        if "gap" in result:
            lines.append(result["gap"])
    else:
        return json.dumps(result, ensure_ascii=True, indent=2)
    lines.extend("Gap  " + g for g in result.get("gaps", []))
    return "\n".join(map(safe, lines))
