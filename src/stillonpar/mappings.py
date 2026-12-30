"""Apply explicitly supplied mapping corrections in order, retaining prior evidence."""
import hashlib
import re
from pathlib import Path

from .revisions import capture, preview, resolve
from .timeline import label, records, strict_instant
from .report import ref_label, safe


def snapshot_paths(paths):
    selected = {}
    for path in paths or ():
        if path.is_symlink() or not path.is_file():
            raise ValueError("select a regular snapshot file")
        with path.open("rb") as f:
            selected["sha256:" + hashlib.file_digest(f, "sha256").hexdigest()] = path
    return selected


def mappings(repo: Path, entry, snapshots):
    def lookup(ref):
        if isinstance(ref, dict) and ref.get("kind") == "snapshot":
            # The manifest cannot select external files. Only the CLI can.
            key = label(ref.get("id"), "snapshot ID")
            ref = {**ref, "path": snapshots.get(key)}
        result = resolve(repo, ref)
        if result["kind"] == "unknown" and isinstance(ref, dict):
            # Preserve declared IDs even when the corresponding object is no
            # longer available. Never copy arbitrary paths or opaque extras.
            fields = {k: v for k, v in ref.items() if k in ("id", "start", "end")
                      and isinstance(v, str) and re.fullmatch(
                          r"(?:[0-9a-f]{40}|(?:sha256:)?[0-9a-f]{64})", v)}
            if fields:
                result["supplied"] = fields
        return result

    original = entry.get("versions", {})
    if not isinstance(original, dict) or original.keys() - set("BTDN"):
        raise ValueError("expected version mappings for B, T, D or N")
    current = {s: lookup(original.get(s)) for s in "BTDN"}
    log, last = [], None
    for correction in records(entry.get("corrections", []), "corrections"):
        stage = label(correction.get("stage"), "correction stage")
        if stage not in current or "ref" not in correction:
            raise ValueError("correction requires a valid stage and replacement ref")
        when = strict_instant(correction.get("at"))
        if last and when < last:
            raise ValueError("mapping corrections must be chronological")
        last = when
        after = lookup(correction["ref"])
        log.append({"at": correction["at"], "stage": stage,
                    "reason": label(correction.get("reason"), "correction reason"),
                    "before": current[stage], "after": after})
        current[stage] = after
    return {"id": label(entry.get("id"), "entry ID"), "references": current,
            "versions": {s: v["id"] for s, v in current.items()}, "corrections": log}


def mapping_report(args, data):
    if not isinstance(data, dict) or data.get("format") != "review-1":
        raise ValueError("expected review-1")
    selected = snapshot_paths(args.snapshot)
    rows = [mappings(args.repo, entry, selected)
            for entry in records(data.get("entries"), "entries")]
    if len({row["id"] for row in rows}) != len(rows):
        raise ValueError("duplicate entry ID")
    return {"format": "stillonpar-versions-1", "entries": rows}


def render_mappings(report):
    lines = []
    for entry in report["entries"]:
        lines.append(entry["id"])
        for stage, ref in entry["references"].items():
            detail = ref["id"] or ref["reason"]
            if ref["kind"] == "range":
                detail += f"  {ref['start']}..{ref['end']}"
            lines.append(f"  {stage}  {ref['kind']}  {detail}")
        for change in entry["corrections"]:
            lines.append(f"  {change['at']}  {change['stage']}  "
                         f"{ref_label(change['before'])} -> {ref_label(change['after'])}  {change['reason']}")
    return "\n".join(map(safe, lines))


def snapshot(args):
    if (args.out is None) != (args.confirm is None):
        raise ValueError("--out and --confirm are required together after preview")
    if args.out is None:
        return preview(args.repo, args.file)
    return capture(args.repo, args.file, args.confirm, args.out)


def render_snapshot(data):
    state = "Captured" if data["captured"] else "Preview only"
    lines = [f"{state}  {data['id']}", f"Base  {data['base']}"]
    for item in data["files"]:
        def size(key):
            return str(item[key]["bytes"]) + " B" if item[key] else "absent"
        lines.append(f"{item['path']}  index {size('index')}  working {size('working')}")
    if not data["captured"]:
        lines.append("Private file contents will be included. Save with --confirm ID --out NEW_PATH.")
    return "\n".join(map(safe, lines))
