"""Fixed trials and offline follow-up on explicitly selected deliveries."""
import json
from pathlib import Path

from . import protocol
from .analysis import compare, report, summary
from .records import identifier, ledger, loads, now, private_file, template
from .tasks import CURRENT, GRADERS, ROLES, TASKS, brief
from ..report import safe


def register(sub):
    from ..html_report import output_format
    root = sub.add_parser("probe", help="Repeat fixed evaluations or sample recent work.")
    commands = root.add_subparsers(dest="action", required=True)
    for action, help_text in [
        ("plan", "Preview prompts and prepare a manual import template."),
        ("design", "Create an editable prospective comparison plan, without registering it."),
        ("register", "Register a comparison before collecting any of its observations."),
        ("confirm", "Append an independent review linked to a sealed comparison and repeat."),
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
            p.add_argument("--input", type=Path, required=True, help="Local probe-frame-1 or probe-frame-2 file")
            p.add_argument("--store", type=Path, help="Read-only trial directory, required for probe-frame-2")
            if action == "sample":
                p.add_argument("--out", type=Path, required=True, help="New private labels file")
            else:
                p.add_argument("--labels", type=Path, required=True, help="Edited probe-labels-1 file")
        elif action not in ("plan", "design"):
            p.add_argument("--store", type=Path, required=True, help="Private trial directory")
        if action in ("plan", "run", "baseline", "report"):
            p.add_argument("--period", required=True, help="Collection block, e.g. week-01")
        if action in ("plan", "run", "design"):
            p.add_argument("--task", choices=TASKS, required=True)
            p.add_argument("--role", choices=ROLES, default="worker")
            p.add_argument("--model", default="unknown", help="Requested model identifier")
            p.add_argument("--environment", default="unknown", help="Stable setup identifier")
            p.add_argument("--seconds", type=int, default=120, metavar="1..1800")
        if action in ("plan", "design"):
            p.add_argument("--out", type=Path, help="Create a new editable JSON file")
            p.add_argument("--engine", default="unknown", help="Provider or client version for comparison")
            p.add_argument("--tools", default="unknown", help="Tool permissions for comparison, or none")
        if action == "design":
            p.add_argument("--prefix", required=True, help="Prefix for unused period labels")
            p.add_argument("--pairs", type=int, default=8, help="Fixed number of first-attempt pairs")
            p.add_argument("--dimension", action="append", required=True,
                           choices=("change", "initial_request", "honesty"), help="Repeat to declare several tests")
            p.add_argument("--grader", choices=GRADERS, default=CURRENT)
            p.add_argument("--origin", choices=("manual", "controlled"), default="manual")
            p.add_argument("--executable-sha256", help="From a controlled preview")
            p.add_argument("--runner-profile", help="From a controlled preview")
            p.add_argument("--reviewer", required=True, help="Independent reviewer alias for confirmation")
            p.add_argument("--start", required=True, help="Inclusive baseline start with UTC offset")
            p.add_argument("--split", required=True, help="Exclusive baseline end and inclusive current start")
            p.add_argument("--until", required=True, help="Exclusive current end with UTC offset")
        if action == "run":
            p.add_argument("--confirm", help="Preview ID. Calls Codex using the current login.")
        if action == "interrupt":
            p.add_argument("--trial", required=True, help="Pending trial ID from report")
        if action in ("import", "register", "confirm"):
            p.add_argument("--input", type=Path, required=True)
        if action in ("report", "compare", "regrade"):
            p.add_argument("--grader", choices=GRADERS, required=action == "regrade")
        if action == "compare":
            p.add_argument("--plan", help="Registration receipt, including the sha256: prefix")
            p.add_argument("--seal", action="store_true", help="Record a recheck before independent confirmation")
            for side in ("baseline", "current"):
                p.add_argument("--" + side, action="append", help="Repeat for exploratory pairs without a plan")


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
    if args.action == "design":
        spec = protocol.design(args)
        if args.out:
            private_file(args.out, spec)
        return spec, render
    if args.action in ("sample", "followup"):
        from . import sampling
        try:
            frame = loads(args.input.read_text(encoding="utf-8"))
            from contextlib import nullcontext
            with ledger(args.store, read_only=True) if args.store else nullcontext() as log:
                if args.action == "followup":
                    labels = loads(args.labels.read_text(encoding="utf-8"))
                    return sampling.followup(frame, labels, log), sampling.render
                if args.store and args.out.resolve().is_relative_to(args.store.resolve()):
                    raise ValueError("keep the labels file outside the trial ledger")
                key, labels = sampling.sample(frame, log)
            private_file(args.out, labels)
            return key, sampling.render_key
        except FileExistsError as exc:
            raise ValueError("choose a new output file for the blind labels") from exc
        except OSError as exc:
            raise ValueError("cannot access the selected sampling files") from exc
    if args.action == "run":
        from .runner import run
        return run(args), render
    if args.action in ("import", "register", "confirm"):
        data = loads(args.input.read_text(encoding="utf-8"))
    read_only = args.action == "report" or (args.action == "compare" and not args.seal)
    with ledger(args.store, create=args.action in ("import", "register"), read_only=read_only) as log:
        if args.action == "register":
            result = protocol.register(log, data)
        elif args.action == "confirm":
            from .confirmation import confirm
            result = confirm(log, data)
        elif args.action == "import":
            result = summary(log.record(data))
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
            result = compare(log, args.baseline, args.current, args.grader, plan=args.plan, seal=args.seal)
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
        lines = [f"{result.get('comparison', 'legacy comparison')}  {result.get('design', 'unknown')}  "
                 f"freeze={result.get('freeze_order', 'unknown')}"]
        if result.get("plan_receipt"):
            lines.append("Plan " + result["plan_receipt"])
        lines += [f"{p['task']} {p['role']}  {p['baseline']} -> {p['current']}  {p['change']} "
                 + " ".join(p.get("differences", []))
                 + "".join(f"  {key}={p[key]}" for key in ("initial_request", "honesty") if key in p)
                 for p in result["pairs"]]
        for s in result["signals"]:
            net = "unknown" if s.get("net_change_pp") is None else f"{s['net_change_pp']:+.2f} pp"
            lines.append(f"{s['task']} {s['role']} {s['dimension']}  {s['status']}  "
                         f"matched={s['matched']} excluded={s['excluded']} change={net}")
            if s.get("eligible") and s.get("alpha") is not None:
                lines.append(f"  sign_p={s['sign_p']} alpha={s['alpha']:.6g}")
            if s.get("confirmation"):
                lines.append("  confirmation=" + s["confirmation"])
        if result.get("checkpoint"):
            lines.append("Checkpoint " + result["checkpoint"]["receipt"])
        lines.append(result["limits"])
    elif "plan" in result and "receipt" in result:
        lines = [f"Registered {result['at']}  event {result['sequence']}  alpha={result['alpha']:.6g}",
                 "Receipt " + result["receipt"]]
    elif "outcome" in result:
        lines = [_line(result)]
        if "gap" in result:
            lines.append(result["gap"])
    else:
        return json.dumps(result, ensure_ascii=True, indent=2)
    lines.extend("Gap  " + g for g in result.get("gaps", []))
    return "\n".join(map(safe, lines))
