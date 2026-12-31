"""Detect stale approvals and accidental reuse. These digests are not signatures."""
import hashlib
import json

from .report import rule_version
from .timeline import records

PREPARED = "stillonpar-prepared-1"
OBSERVATIONS = "stillonpar-observations-1"
WITHDRAWAL_CUTOFF = "declaration-1"


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return "sha256:" + hashlib.sha256(data.encode("ascii")).hexdigest()


def approval(entry):
    context = {k: v for k, v in entry.items() if k not in ("observations", "approval")}
    return digest([PREPARED, rule_version(entry.get("requirements", [])), context])


def binding(entry, stage, version):
    return digest([OBSERVATIONS, entry["id"], entry["approval"], stage, version])


def validate(data, *, required=False):
    """Keep legacy review-1 readable. A prepared file must retain all its bindings."""
    prepared = data.get("preparation") == PREPARED
    if not prepared and ("preparation" in data or required):
        raise ValueError("expected an approved StillOnPar preparation")
    for entry in records(data.get("entries"), "entries"):
        evidence = entry.get("observations", {})
        if "withdrawal_cutoff" in entry and entry["withdrawal_cutoff"] != WITHDRAWAL_CUTOFF:
            raise ValueError("unsupported withdrawal cutoff")
        if not prepared:
            if "approval" in entry or (isinstance(evidence, dict) and any(
                    isinstance(row, dict) and ("binding" in row or "seal" in row)
                    for row in evidence.values())):
                raise ValueError("prepared evidence is missing the preparation marker")
            continue
        if entry.get("approval") != approval(entry):
            raise ValueError("stale preparation approval, review the draft again")
        if not isinstance(evidence, dict) or evidence.keys() - {"D", "N"}:
            raise ValueError("prepared observations must map D or N")
        for stage, row in evidence.items():
            if (not isinstance(row, dict) or
                    row.get("binding") != binding(entry, stage, row.get("version")) or
                    row.get("seal") != digest({k: v for k, v in row.items() if k != "seal"})):
                raise ValueError("prepared observation changed or belongs to another entry or stage")
