"""Local three-group review protocol and the opt-in external adapter boundary."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import stat

from .evaluate import loads
from . import review_link
from .panel_accuracy import assess, reference_template
from .panel_material import (ABSENCES, CURRENT_PROTOCOL, DIMENSIONS, INITIAL, ROLES, SEVERITY,
                             digest, encoded, explanation_gap, fields, material, packet, process_gap,
                             require, require_explanation, screen_disclosure, screen_process, slug,
                             text, version_gap)
from .panel_results import (amendment_covered, anonymize, check_session, comparisons, decision,
                            findings, inspected_pairs, session_gaps, slate_template, validate,
                            verify_duplicate)
from .report import safe


def _read(path):
    require(path.is_file() and not path.is_symlink(), "select a regular local JSON file")
    data = loads(path.read_text(encoding="utf-8"))
    require(isinstance(data, dict), "expected a JSON object")
    return data


def _write_new(path, data):
    body = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())


class _Round:
    """Rebuild state from immutable, ordered records. Fail closed on invalid transitions."""

    def __init__(self, case, nonce, protocol=CURRENT_PROTOCOL, *, replay=False):
        require(type(protocol) is int and 1 <= protocol <= CURRENT_PROTOCOL,
                "unsupported review protocol")
        self.protocol = protocol
        self.audit_binding = None
        self.legacy_gaps = {}
        self.slate_gaps = {}
        self.note_gaps = {}
        self.case = case
        self.public = material(case, protocol=protocol, replay=replay)
        self.version_gap = version_gap(self.public["version"])
        self.material_id = digest(self.public)
        self.nonce = slug(nonce, "round")
        self.external = case["allow_external"]
        self.disclosure_gap = None
        # A protocol 1 packet could predate the current disclosure checks.
        # Keep its receipt readable without advertising it as transferable.
        if self.protocol == 1:
            try:
                screen_disclosure(self.public)
            except ValueError as exc:
                self.disclosure_gap = str(exc)
        self.exports = {}
        self.replies = {}
        self.roles = {role: {"status": "missing"} for role in ROLES}
        self.slate = None
        self.anonymous = []
        self.latest = {}
        self.notes = []
        self.events = []

    @property
    def found(self):
        return findings(self.nonce, self.replies)

    @property
    def evidence_gaps(self):
        # A missing first reading must not unlock later hints on an old ledger.
        parts = {"material": self.public, **self.replies, "slate": self.slate}
        gaps = dict(session_gaps(self.replies))
        # Internal excerpts and absence reasons never enter the blind packets.
        if gap := explanation_gap(self.case["process"]):
            gaps["process"] = gap
        for role, record in self.roles.items():
            if record["status"] in ABSENCES and (gap := explanation_gap(record)):
                gaps[role] = gap
        for key, part in parts.items():
            gap = explanation_gap(part)
            if not gap and key != "G1A":
                gap = process_gap(self.case, part)
            if gap:
                gaps[key] = gap
        return gaps

    def _followup(self, found, evidence_gaps, *, replay=False):
        """Explain the same gate used by draft, preview, export and import."""
        independent = sum(f["role"] == "G3" for f in found.values())
        candidates = len(found) - independent
        stage, reason = "blocked", None
        if self.roles["G3-check"]["status"] != "missing":
            stage = "recorded"
        elif not replay and (self.version_gap or self.disclosure_gap):
            reason = self.version_gap or self.disclosure_gap
        elif not replay and self.slate_gaps:
            reason = "remove reviewer aliases, start a new round"
        elif not replay and evidence_gaps:
            reason = "incomplete evidence, start a new round"
        elif self.roles["G3"]["status"] != "complete":
            reason = "G3 must complete its independent review first"
        elif any(self.roles[role]["status"] == "missing" for role in INITIAL):
            reason = "collect all first reviews or explicitly record unavailable reviews"
        elif not candidates:
            reason = "no initial candidates to adjudicate"
        else:
            stage = "issued" if self.slate is not None else "ready_for_slate"
        return dict(stage=stage, reason=reason, candidate_count=candidates,
                    independent_count=independent)

    def candidates(self, *, replay=False):
        found = self.found
        gate = self._followup(found, None if replay else self.evidence_gaps, replay=replay)
        require(gate["stage"] in ("issued", "ready_for_slate"),
                gate["reason"] or "G3-check already recorded")
        return {k: f for k, f in found.items() if f["role"] != "G3"}

    def preview(self, role, slate=None, *, replay=False):
        require(replay or not self.version_gap, self.version_gap)
        require(replay or not self.evidence_gaps, "incomplete evidence, start a new round")
        require(role in ROLES and self.roles[role]["status"] == "missing",
                "unknown role or initial response already retained")
        require(role != "G2" or self.external, "external sharing unavailable or revoked")
        candidates = None
        if role == "G3-check":
            require(slate is None or self.slate is None or self.slate == slate,
                    "anonymous candidates already frozen")
            slate = self.slate if slate is None else slate
            candidates = anonymize(self.case, self.material_id, self.candidates(replay=replay),
                                   self.replies, slate,
                                   replay_gaps=self.slate_gaps if replay else None)
            if not replay:
                require_explanation(candidates)
        else:
            require(slate is None, "only the G3 follow-up receives anonymous candidates")
        return packet(self.case, digest(self.nonce), role, candidates,
                      protocol=self.protocol, replay=replay)

    def issued(self, role, *, replay=False):
        view = self.preview(role, replay=replay)
        require(self.exports.get(role) == view["id"], "confirm and export this packet first")
        return view

    def check_reply(self, role, data, *, replay=False):
        unchecked = validate(data, self.issued(role, replay=replay), self.replies, replay=replay)
        if not replay:
            require_explanation(data)
        if role != "G1A":
            screen_process(self.case, data, strict=not replay)
        return unchecked

    def dispositions(self):
        decisions = self.replies.get("G3-check", {}).get("decisions", [])
        outcomes = {k: set() for k in self.found}
        rows = [(d, True) for d in decisions]
        rows.extend((note["decision"], note["format"] == "review-amendment-1")
                    for note in (n["note"] for n in self.notes))
        for d, linked in rows:
            # A linked answer closes its own evidence request. Retain every
            # opposing judgment, independent note and original result.
            if (linked and d["outcome"] == "request" and d["id"] not in self.legacy_gaps
                    and self.latest[d["id"]]["decision"]["outcome"] != "request"):
                continue
            outcomes[d["id"]].add((d["outcome"], d["severity"], d["duplicate_of"]))
        return outcomes

    def accept(self, event, data, at, *, replay=False):
        if event == "export":
            fields(data, "role packet slate", "export record")
            role = data["role"]
            view = self.preview(role, data["slate"], replay=replay)
            require(view["id"] == data["packet"], "wrong export receipt")
            if role == "G3-check" and self.slate is None:
                self.slate = data["slate"]
                self.anonymous = view["candidates"]
            self.exports[role] = data["packet"]
        elif event == "import":
            require(isinstance(data, dict), "expected a review response")
            role = data.get("role")
            unchecked = self.check_reply(role, data, replay=replay)
            self.replies[role] = data
            self.roles[role] = dict(at=at, status=data["status"], result=data,
                                    unchecked=unchecked, digest=digest(data))
            if role == "G3-check":
                for d in data["decisions"]:
                    self.latest[d["id"]] = dict(at=at, decision=d, digest=self.roles[role]["digest"])
        elif event == "absent":
            fields(data, "role status reason", "absence")
            role = data["role"]
            require(role in ROLES and self.roles[role]["status"] == "missing" and
                    data["status"] in ABSENCES, "invalid or repeated absence")
            text(data["reason"], "absence reason")
            if not replay:
                require_explanation(data)
            self.roles[role] = dict(at=at, status=data["status"], reason=data["reason"])
        elif event == "append":
            require(replay or not self.version_gap, self.version_gap)
            self._append(data, at, replay=replay)
        elif event == "revoke":
            require(data == {} and self.external, "external sharing already unavailable")
            self.external = False
        else:
            raise ValueError("unknown review ledger event")

    def _append(self, data, at, *, replay=False):
        amendment = isinstance(data, dict) and data.get("format") == "review-amendment-1"
        fields(data, "format author material decision" +
               (" packet supersedes" if amendment else ""), "review note")
        require((amendment or data["format"] == "review-note-1") and
                data["material"] == self.material_id, "wrong note material")
        slug(data["author"], "author")
        d = data["decision"]
        # Compare with the highest previously asserted severity, including any
        # intervening escalation. The original findings remain unchanged.
        found = self.found
        dispositions = self.dispositions()
        for key, prior in dispositions.items():
            levels = [found[key]["severity"], *(s for _, s, _ in prior if s)]
            found[key]["severity"] = max(levels, key=SEVERITY.index)
        decision(d, found)
        if not replay:
            require(not self.evidence_gaps, "incomplete evidence, start a new round")
        if missing := explanation_gap(d):
            require(replay, missing)
            self.note_gaps[d["id"]] = missing
        severity = d["severity"]
        if d["outcome"] == "duplicate":
            linked = d["duplicate_of"]
            outcomes = dispositions[linked]
            target = next(iter(outcomes)) if len(outcomes) == 1 else None
            verify_duplicate(d, target, found[d["id"]])
            require(replay or (linked not in self.legacy_gaps and linked not in self.slate_gaps
                               and linked not in self.note_gaps),
                    "duplicate target has unresolved evidence")
            severity = target[1]
        # A duplicate inherits a confirmed severity even though its own
        # severity field is null. Preserve v1 records with a visible warning.
        inherited = [s for _, _, other in dispositions[d["id"]] if other
                     for _, s, _ in dispositions[other] if s]
        gap = None
        if severity and not d["counterevidence"] and any(
                SEVERITY.index(severity) < SEVERITY.index(level) for level in inherited):
            gap = "downgrade from a linked confirmation requires counterevidence"
        if amendment and d["duplicate_of"] and d["duplicate_of"] not in self.latest:
            gap = "G3 duplicate target outside the frozen slate"
        if gap:
            require(replay and self.protocol == 1, gap)
            self.legacy_gaps[d["id"]] = gap
        require(not any(n["note"] == data for n in self.notes), "duplicate note")
        if amendment:
            first = self.replies.get("G3-check")
            prior = self.latest.get(d["id"])
            require(first and prior and data["packet"] == first["packet"] and
                    data["author"] == first["reviewer"]["session"] and
                    data["supersedes"] == prior["digest"], "stale or unbound G3 amendment")
            require(d != prior["decision"], "unchanged G3 amendment")
            if not amendment_covered(d, found, first):
                gap = "G3 amendment outside inspected scope"
                require(replay, gap)
                self.legacy_gaps.setdefault(d["id"], gap)
            screen_process(self.case, data, strict=not replay)
            # Earlier writers screened exact copies. Retain a normalized
            # leak in a G3 amendment as an unresolved note, without changing
            # what was inspected or scored at the first reading.
            if replay and (warning := process_gap(self.case, data)):
                self.note_gaps.setdefault(d["id"], warning)
            self.latest[d["id"]] = dict(at=at, decision=d, digest=digest(data))
        self.notes.append(dict(at=at, note=data, digest=digest(data)))

    def report(self, reference):
        found = self.found
        dispositions = self.dispositions()
        # New isolation warnings must not change how a historical sequence
        # of requests, answers and linked decisions validates on replay.
        gaps = self.legacy_gaps.copy()
        gaps.update(session_gaps(self.replies))
        evidence_gaps = self.evidence_gaps
        # A late note cannot change the first score. A deficient note still
        # leaves its subject (and dependent duplicate findings) open.
        for group in (self.note_gaps, self.slate_gaps):
            for ident, warning in group.items():
                gaps[ident] = f"{gaps[ident]}. {warning}" if ident in gaps else warning
        dissent = [k for k, values in dispositions.items() if len(values) > 1]
        # Duplicate targets must be direct confirmations. A historical gap in
        # the target leaves existing links open without rewriting the decision.
        unresolved = [k for k, values in dispositions.items() if self.version_gap or evidence_gaps or
                      k in gaps or len(values) != 1 or
                      any(v[0] in ("conflict", "request") or v[2] in dissent or v[2] in gaps
                          for v in values)]
        inventory = {
            "clauses": {c["id"]: c["text"] for c in self.public["clauses"]},
            "files": {f["name"]: digest(f) for f in self.public["files"]},
            "checks": self.public["checks"],
        }
        total = len(inventory["clauses"]) * len(inventory["files"])
        coverage = dict.fromkeys(ROLES)
        for role, response in self.replies.items():
            basis, pairs = inspected_pairs(role, response, found)
            coverage[role] = dict(basis=basis, total_pairs=total,
                                  checked_pairs=total if pairs is None else len(pairs))
        reliability = None
        if reference is not None and not self.version_gap and not evidence_gaps:
            reliability = assess(reference, self.public, found, self.replies)
            # Disclosing a reviewer in a historical slate invalidates the
            # blind follow-up without altering earlier, independent readings.
            if self.slate_gaps:
                reliability["adjudication"] = None
        return {
            "format": "review-report-1", "material": self.material_id,
            **({"audit_binding": self.audit_binding} if self.audit_binding else {}),
            "protocol": self.protocol, "legacy_gaps": gaps,
            **({"evidence_gaps": evidence_gaps} if evidence_gaps else {}),
            "delivery": self.public["delivery"], "version": self.public["version"],
            "version_gap": self.version_gap,
            "requirements": self.public["requirements"], "rules": self.public["rules"],
            "limitations": self.public["limitations"],
            "allow_external": self.external and not self.version_gap and
                              not self.disclosure_gap and not evidence_gaps,
            "roles": self.roles, "exports": self.exports, "events": self.events,
            "inventory": inventory, "coverage": coverage,
            "followup": self._followup(found, evidence_gaps),
            "anonymous_candidates": self.anonymous, "comparisons": list(comparisons(self.replies)),
            "latest_adjudication": self.latest,
            "findings": list(found.values()), "notes": self.notes, "dissent": dissent,
            "unresolved": unresolved, "automatic_downgrades": False,
            "isolation": "Packet boundaries checked locally. Reviewer isolation is self-reported.",
            "reliability": reliability,
        }


def _apply(stream, state, event, data, *, existing=None):
    index = len(state.events) if state else 0
    previous = state.events[-1]["digest"] if state else None
    at = existing["at"] if existing is not None else datetime.now(timezone.utc).isoformat()
    row = {"index": index, "previous": previous, "at": at, "event": event, "data": data}
    row["digest"] = digest(row)
    if existing is not None:
        # JSON false and 0.0 compare equal to index 0 in Python, but cannot
        # stand in for the integer covered by this receipt.
        require(type(existing["index"]) is int and existing == row,
                "altered, missing or reordered review ledger record")
    if state is None:
        require(event == "init", "missing initial review case")
        keys = "case nonce protocol" if isinstance(data, dict) and "protocol" in data else "case nonce"
        if isinstance(data, dict) and "audit_binding" in data:
            keys += " audit_binding"
            require(isinstance(data["audit_binding"], str)
                    and re.fullmatch(r"sha256:[0-9a-f]{64}", data["audit_binding"]),
                    "invalid audit binding")
        fields(data, keys, "initial record")
        state = _Round(data["case"], data["nonce"], data.get("protocol", 1),
                       replay=existing is not None)
        state.audit_binding = data.get("audit_binding")
    else:
        state.accept(event, data, at, replay=existing is not None)
    if existing is None:
        stream.write(encoded(row) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())
    state.events.append({k: row[k] for k in ("index", "event", "at", "digest")})
    return state


@contextmanager
def _session(store, new=None, *, audit_binding=None, write=False):
    """Replay under a shared read lock or an exclusive lock held through append."""
    try:
        import fcntl
    except ImportError as exc:
        raise ValueError("review stores require Linux or WSL file locking") from exc
    if new is not None:
        screen_disclosure(material(new))
        store.mkdir(mode=0o700)
        write = True
    directory = os.open(store, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(directory)
        require(info.st_uid == os.getuid() and not info.st_mode & 0o077,
                "select an owner-only review directory")
        flags = os.O_NOFOLLOW | os.O_NONBLOCK
        flags |= (os.O_RDWR | os.O_APPEND) if write else os.O_RDONLY
        if new is not None:
            flags |= os.O_CREAT | os.O_EXCL
        fd = os.open("ledger.jsonl", flags, 0o600, dir_fd=directory)
    finally:
        os.close(directory)
    with os.fdopen(fd, "a+b" if write else "rb") as stream:
        info = os.fstat(fd)
        require(info.st_uid == os.getuid() and stat.S_ISREG(info.st_mode) and
                info.st_nlink == 1 and not info.st_mode & 0o077, "select a private regular ledger")
        fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
        stream.seek(0)
        state = None
        for line in stream:
            require(line.endswith(b"\n"), "incomplete review ledger write")
            row = loads(line)
            fields(row, "index previous at event data digest", "ledger")
            state = _apply(stream, state, row["event"], row["data"], existing=row)
        if new is not None:
            first = {"case": new, "nonce": secrets.token_hex(24), "protocol": CURRENT_PROTOCOL}
            if audit_binding:
                first["audit_binding"] = audit_binding
            state = _apply(stream, None, "init", first)
        require(state is not None, "empty review ledger")
        yield state, stream


def group2_preview(store: Path) -> dict:
    """Return only the currently authorized, already exported external packet."""
    with _session(store) as (state, _):
        return state.issued("G2")


def screen_group2(store: Path, raw: dict) -> None:
    """Check the full external reply before replacing adapter-owned fields."""
    with _session(store) as (state, _):
        state.issued("G2")
        require(isinstance(raw, dict), "expected a G2 response object")
        screen_process(state.case, raw, strict=True)
        # A host can supply missing metadata but cannot erase a disclosed
        # shared context or session collision by assigning its own alias.
        reviewer = raw.get("reviewer", {})
        require(isinstance(reviewer, dict) and
                reviewer.keys() <= {"session", "provider", "model", "tools", "isolation"} and
                all(isinstance(v, str) for k, v in reviewer.items() if k != "isolation"),
                "unexpected reviewer metadata")
        isolation = reviewer.get("isolation", {})
        require(isinstance(isolation, dict) and isolation.get("context", "unknown")
                in ("unknown", "isolated"), "blind context unavailable")
        require(isolation.keys() <= set(DIMENSIONS) and
                all(v in ("unknown", "isolated", "shared") for v in isolation.values()),
                "unexpected reviewer isolation declaration")
        if "session" in reviewer:
            check_session(reviewer["session"], state.replies, optional=True)


def validate_group2(store: Path, result: dict) -> dict:
    """Validate without importing. The operator can inspect the returned reply first."""
    with _session(store) as (state, _):
        state.check_reply("G2", result)
    return result


def _decision_lines(author, d):
    detail = d["severity"] or d["duplicate_of"]
    outcome = d["outcome"] + (f"  {detail}" if detail else "")
    yield f"{author}  {d['id']}  {outcome}  {d['reason']}"
    if d["evidence"]:
        yield f"  Evidence  {d['evidence']}"
    for item in d["counterevidence"]:
        yield f"  Counterevidence  {item}"


def _render(data):
    if data["format"] != "review-report-1":
        return json.dumps(data, ensure_ascii=False, indent=2)
    lines = [f"{data['delivery']}  {data['version']}  {data['material']}",
             f"Requirements  {data['requirements']}  Rules  {data['rules']}", data["isolation"]]
    if data.get("audit_binding"):
        lines.append(f"Private audit binding  {data['audit_binding']}")
    if data.get("version_gap"):
        lines.append(data["version_gap"])
    if not data["allow_external"] or data["roles"]["G2"]["status"] != "missing":
        lines.append("External G2 handoff unavailable.")
    elif "G2" in data["exports"]:
        lines.append("Only the confirmed G2 packet is eligible for external handoff.")
    else:
        lines.append("External handoff requires preview and confirmed export of G2 only.")
    for role, record in data["roles"].items():
        result = record.get("result", {})
        detail = result.get("summary", record.get("reason", ""))
        lines.append(f"{role}  {record['status']}  {detail}")
        if coverage := data["coverage"][role]:
            lines.append(f"  Clause/file pairs  {coverage['checked_pairs']}/{coverage['total_pairs']}  "
                         f"{coverage['basis']}")
            isolation = result["reviewer"]["isolation"]
            lines.append("  Declared isolation  " + "  ".join(f"{k}={isolation[k]}" for k in DIMENSIONS))
        for check in result.get("process_checks", []):
            lines.append(f"  Process  {check['clause']}  {check['status']}  {check['reason']}")
            if check["sources"]:
                lines.append("    Sources  " + ", ".join(check["sources"]))
        for row in result.get("understanding", []):
            lines.append(f"  Interpretation  {row['clause']}  {row['interpretation']}")
            lines.append(f"    Observed  {row['observed']}")
        if record["status"] == "partial":
            pairs = result["inspected"].get("pairs")
            if pairs is not None:
                lines.append(f"  Inspected pairs  {len(pairs)}")
                lines.extend(f"    {p['clause']}  {p['file']}" for p in pairs)
            elif role in INITIAL:
                lines.append("  Only pairs with findings count as inspected without explicit pairs.")
        for group, missing in record.get("unchecked", {}).items():
            if missing:
                lines.append(f"  Unchecked {group}  {', '.join(missing)}")
    gate = data["followup"]
    lines.append(f"G3-check  {gate['stage']}  {gate['candidate_count']} candidates, "
                 f"{gate['independent_count']} separate G3 findings")
    if gate["reason"]:
        lines.append(f"  {gate['reason']}")
    for item in data["findings"]:
        lines.append(f"{item['id']}  {item['role']}  {item['severity']}  "
                     f"{item['clause']}  {item['file']}  {item['claim']}")
        lines.extend([f"  Evidence  {item['evidence']}", f"  Reproduce  {item['reproduce']}"])
    followup = data["roles"]["G3-check"].get("result", {})
    for d in followup.get("decisions", []):
        lines.extend(_decision_lines("G3", d))
    for entry in data["notes"]:
        note = entry["note"]
        label = "G3 amendment" if note["format"] == "review-amendment-1" else "Local note"
        lines.extend(_decision_lines(f"{label}  {note['author']}", note["decision"]))
    if data["dissent"]:
        lines.append("Dissent  " + ", ".join(data["dissent"]))
    lines.append("Open after review (includes retained disagreements)  " +
                 (", ".join(data["unresolved"]) or "none"))
    if data["limitations"]:
        lines.append("Limitations  " + ", ".join(data["limitations"]))
    for ident, gap in data["legacy_gaps"].items():
        kind = "session" if ident in INITIAL else "note"
        lines.append(f"Legacy {kind} needs review  {ident}  {gap}")
    lines.append("No automatic suppression or downgrades.")
    if data.get("version_gap"):
        lines.append("Reliability unavailable without an exact delivery version.")
    elif data.get("evidence_gaps"):
        for field, gap in data["evidence_gaps"].items():
            lines.append(f"Incomplete evidence  {field}  {gap}")
        lines.append("Reliability unavailable. Start a new review round.")
    elif data["reliability"] is None:
        lines.append("Reliability unknown without an independent reference.")
    else:
        metrics = data["reliability"]
        lines.append(f"Reference  {metrics['source']}  {metrics['version']}  Grader  {metrics['grader']}")
        for role, initial in metrics["initial"].items():
            if initial:
                lines.append(f"{role}  Hits  {initial['hits']}  Misses  {initial['misses']}  "
                             f"False alarms  {initial['false_alarms']}  "
                             f"Unchecked issues  {initial['not_inspected']}  "
                             f"Uncertain issues  {initial['uncertain_issues']}")
                lines.append(f"  Clean inspected  {initial['clean_inspected']}  "
                             f"Clean with alert  {initial['clean_with_alert']}  "
                             f"Clean unchecked  {initial['clean_not_inspected']}  "
                             f"Unlabeled  {initial['unlabeled']}")
        judge = metrics["adjudication"]
        if not judge and followup:
            lines.append("Blind adjudication score unavailable. Check the slate for reviewer aliases.")
        if judge:
            lines.append(f"First adjudication only  {judge['candidates']} candidates, before amendments")
            for field, count in judge.items():
                if field not in ("candidates", "error_ids"):
                    lines.append(f"  {field.replace('_', ' ').capitalize()}  {count}")
    return "\n".join(map(safe, lines))


def _run(args):
    action = args.review_command
    if action == "prepare":
        return review_link.prepare(args), _render
    new = binding = None
    if action == "init":
        new = _read(args.input)
        if new.get("format") == review_link.FORMAT:
            new, binding = review_link.verify(args, new)
        elif any(v is not None for v in (args.audit, args.entry, args.repo, args.index,
                                          args.file, args.snapshot, args.reword)):
            raise ValueError("audit selection requires a linked draft from review prepare")
    write = action in ("export", "import", "append", "absent", "revoke")
    with _session(args.store, new, audit_binding=binding, write=write) as (state, stream):
        if action == "report":
            return state.report(_read(args.reference) if args.reference else None), _render
        if action in ("preview", "export"):
            slate = _read(args.slate) if args.slate else None
            view = state.preview(args.role, slate)
            if action == "preview":
                return view, _render
            require(args.confirm == view["id"], "preview changed or wrong confirmation ID")
            _write_new(args.out, view)
            _apply(stream, state, action, dict(role=args.role, packet=view["id"], slate=slate))
        elif action == "draft":
            if args.kind == "slate":
                template = slate_template(state.material_id, state.candidates())
            else:
                template = reference_template(state.material_id, state.found)
            _write_new(args.out, template)
        elif action in ("append", "import"):
            _apply(stream, state, action, _read(args.input))
        elif action == "absent":
            _apply(stream, state, action, dict(role=args.role, status=args.status, reason=args.reason))
        elif action == "revoke":
            _apply(stream, state, action, {})
        return {"format": "review-receipt-1", "action": action, "material": state.material_id,
                **({"audit_binding": binding} if binding else {}),
                "ledger_head": state.events[-1]["digest"]}, _render


def register(sub):
    from .html_report import output_format
    parser = sub.add_parser("review", help="Prepare independent reviews and append adjudications.")
    commands = parser.add_subparsers(dest="review_command", required=True)
    prepare = commands.add_parser("prepare", help="Draft a private review from an approved audit.",
                                  description="Copy selected B and D text and active requirements "
                                              "to a private, unapproved draft. No external sharing.")
    prepare.set_defaults(handler=_run)
    review_link.options(prepare, required=True)
    prepare.add_argument("--out", required=True, type=Path, help="New private file outside the checkout")
    output_format(prepare)
    for name, description in (
        ("init", "Freeze one explicitly approved case in a new private directory."),
        ("preview", "Inspect the complete role packet before export."),
        ("export", "Confirm the preview ID and save a new private packet."),
        ("import", "Retain one version-bound response to an exported packet."),
        ("absent", "Record an unavailable review without inventing approval."),
        ("draft", "Save a private candidate or independent reference template."),
        ("append", "Add a reasoned correction or dissent without erasing prior findings."),
        ("revoke", "Stop further G2 exports and adapter access."),
        ("report", "Inspect retained observations and optional reference counts."),
    ):
        command = commands.add_parser(name, help=description, description=description)
        command.set_defaults(handler=_run)
        command.add_argument("--store", required=True, type=Path, help="Private local review directory")
        output_format(command, html=name == "report")
        if name in ("init", "import", "append"):
            command.add_argument("--input", type=Path, required=True)
        if name == "init":
            review_link.options(command, required=False)
        if name in ("preview", "export", "absent"):
            command.add_argument("--role", choices=ROLES, required=True)
        if name in ("preview", "export"):
            command.add_argument("--slate", type=Path, help="Approved G3-check restatements")
        if name in ("export", "draft"):
            command.add_argument("--out", type=Path, required=True)
        if name == "export":
            command.add_argument("--confirm", required=True, help="Exact packet ID from preview")
        if name == "absent":
            command.add_argument("--status", choices=ABSENCES, required=True)
            command.add_argument("--reason", required=True)
        if name == "draft":
            command.add_argument("--kind", choices=("slate", "reference"), required=True)
        if name == "report":
            command.add_argument("--reference", type=Path, help="Private independent labels")
