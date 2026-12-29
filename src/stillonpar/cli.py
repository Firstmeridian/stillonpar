"""Public command-line interface. No implicit access to user data."""
import argparse
import json
from pathlib import Path
import sys

from .evaluate import evaluate, loads
from .report import render, report, safe


def output_format(parser):
    parser.add_argument("--format", choices=("text", "json"), default="text")


def parser():
    root = argparse.ArgumentParser(prog="stillonpar", description="Audit a local delivery offline.")
    sub = root.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit", help="Compare delivered and current observations.")
    audit.add_argument("--input", type=Path, required=True, help="Explicit JSON evidence file")
    output_format(audit)
    return root


def run(args):
    data = loads(args.input.read_text(encoding="utf-8"))
    result = report(evaluate(data))
    return result, render


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result, formatter = run(args)
        if args.format == "json":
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
