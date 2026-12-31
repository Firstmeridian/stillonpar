"""Public command-line interface. No implicit access to user data."""
import argparse
import json
from pathlib import Path
import sys

from . import html_report, integrations, panel, prepare, probe
from .evaluate import evaluate, loads
from .mappings import mapping_report, render_mappings, render_snapshot, snapshot
from .timeline import render_timeline, timeline
from .review import review
from .report import render, report, safe


def _nonblank(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("blank selector, supply a value or omit this option")
    return value


def _path(value):
    # Path("") means the current working directory. It is never an explicit selection.
    return Path(_nonblank(value))


def history_options(command, *, required):
    command.add_argument("--index", type=Path, action="append", required=required,
                         help="Saved Codex page index. Repeat for multiple threads.")
    command.add_argument("--since", type=_nonblank, metavar="YYYY-MM-DD", help="First included delivery date")
    command.add_argument("--until", type=_nonblank, metavar="YYYY-MM-DD", help="First excluded delivery date")
    command.add_argument("--timezone", type=_nonblank, default="UTC", help="IANA name, default UTC")


class _SingleValue(argparse.Action):
    """Make accidentally repeated sources and permissions fail before any I/O."""
    def __call__(self, parser, namespace, values, option_string=None):
        supplied = vars(namespace).setdefault("_supplied", set())
        if self.dest in supplied:
            raise argparse.ArgumentError(self, "supply this option only once")
        supplied.add(self.dest)
        setattr(namespace, self.dest, values)


class _Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Inherited by subcommands. Repeatable arguments opt in with action="append".
        self.register("action", None, _SingleValue)
        self.register("type", Path, _path)

    def parse_args(self, *args, **kwargs):
        result = super().parse_args(*args, **kwargs)
        vars(result).pop("_supplied", None)
        return result


class _Version(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        from importlib.metadata import PackageNotFoundError, version
        try:
            release = version("stillonpar")
        except PackageNotFoundError:
            release = "source"
        print(f"stillonpar {release}")
        parser.exit()


def parser():
    root = _Parser(prog="stillonpar", description="Audit deliveries and repeat fixed evaluations.")
    root.add_argument("--version", action=_Version, nargs=0, help="Show installed distribution version.")
    sub = root.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit", help="Compare delivered and current observations.")
    audit.add_argument("--input", type=Path, action="append", required=True,
                       help="Explicit JSON evidence file. Repeat for separate example-1 contracts.")
    history_options(audit, required=False)
    audit.add_argument("--repo", type=Path, help="Git checkout root for review-1")
    audit.add_argument("--snapshot", type=Path, action="append", help="Allow a saved snapshot.")
    html_report.output_format(audit, html=True)
    history = sub.add_parser("history", help="Inspect selected Codex pages and gaps.")
    history_options(history, required=True)
    history.add_argument("--links", type=Path, help="review-1 file with dated declarations")
    history.add_argument("--include-text", action="store_true",
                         help="Display texts and commands from already sanitized fixtures.")
    html_report.output_format(history)
    versions = sub.add_parser("versions", help="Verify B/T/D/N references and corrections.")
    versions.add_argument("--repo", type=Path, required=True)
    versions.add_argument("--input", type=Path, required=True)
    versions.add_argument("--snapshot", type=Path, action="append", help="Allow a saved snapshot.")
    html_report.output_format(versions)

    snap = sub.add_parser("snapshot", help="Preview selected files or save to a new private file.")
    snap.add_argument("--repo", type=Path, required=True)
    snap.add_argument("--file", action="append", required=True, help="Literal path relative to repo")
    snap.add_argument("--out", type=Path, help="New file outside the target repository")
    snap.add_argument("--confirm", help="ID printed by preview")
    html_report.output_format(snap)
    probe.register(sub)
    panel.register(sub)
    prepare.register(sub)
    integrations.register(sub)
    return root


def run(args):
    if hasattr(args, "handler"):
        return args.handler(args)
    if args.command == "history":
        return timeline(args), render_timeline
    if args.command == "snapshot":
        return snapshot(args), render_snapshot
    if args.command == "versions":
        return mapping_report(args, loads(args.input.read_text(encoding="utf-8"))), render_mappings
    data = loads(args.input[0].read_text(encoding="utf-8"))
    if isinstance(data, dict) and data.get("format") == "review-1":
        if len(args.input) != 1:
            raise ValueError("use one review-1 document with multiple entries")
        return review(args, data), render
    if args.repo or args.snapshot or args.index or args.since or args.until or args.timezone != "UTC":
        raise ValueError("repository, history and time options require review-1")
    cases = evaluate(data)
    for path in args.input[1:]:
        cases.extend(evaluate(loads(path.read_text(encoding="utf-8"))))
    if len({case["id"] for case in cases}) != len(cases):
        raise ValueError("duplicate case ID across input contracts")
    return report(cases), render


def main(argv=None):
    root = parser()
    args = root.parse_args(argv)
    if args.format != "html" and (getattr(args, "lang", None) or getattr(args, "include_labels", False)):
        root.error("--lang and --include-labels require --format html")
    if args.format == "html" and getattr(args, "seal", False):
        root.error("HTML reports are read-only. Use text or JSON with --seal first.")
    try:
        result, formatter = run(args)
        if args.format == "html":
            document = html_report.render(result, args.lang or "en", args.include_labels)
            # A standalone file declares UTF-8 even when stdout uses a legacy locale.
            if hasattr(sys.stdout, "buffer"):
                sys.stdout.buffer.write((document + "\n").encode("utf-8"))
            else:
                print(document)
        elif args.format == "json":
            print(json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2))
        else:
            print(formatter(result))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"stillonpar: {safe(exc)}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"stillonpar: internal error ({type(exc).__name__})", file=sys.stderr)
        return 1
    return 0
