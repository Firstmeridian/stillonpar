"""Bind manual observations, anonymized candidates and append-only judgments."""

import re
import unicodedata
from itertools import combinations
from uuid import UUID

from .labels import missing_evidence
from .panel_material import (DIMENSIONS, INITIAL, SEVERITY, digest, fields, inventory, items,
                             require, screen_process, slug, text, unique)


def _covered(row, inspected, pairs=None):
    clause, name = row["clause"], row["file"]
    return (clause in inspected["clauses"] and name in inspected["files"]
            and (pairs is None or (clause, name) in pairs))


def inspected_pairs(role, result, found):
    """Use the same scope for reporting, reference scoring and later G3 corrections."""
    inspected = result["inspected"]
    if "pairs" in inspected:
        basis, rows = "declared_pairs", inspected["pairs"]
    elif result["status"] == "complete":
        return "complete", None
    elif role == "G3-check":
        # A deferral alone does not establish inspection. A duplicate's
        # confirmed target has its own substantive decision.
        basis = "decisions_only"
        rows = (found[d["id"]] for d in result["decisions"]
                if d["outcome"] not in ("conflict", "request"))
    else:
        basis = "findings_only"
        rows = (f for f in found.values() if f["role"] == role)
    return basis, {(row["clause"], row["file"]) for row in rows}


def amendment_covered(entry, candidates, first):
    """A correction cannot enlarge the inventory of the sealed G3 check."""
    if entry["outcome"] in ("conflict", "request"):
        return True
    inspected = first["inspected"]
    _, pairs = inspected_pairs("G3-check", first, candidates)
    return all(_covered(candidates[k], inspected, pairs)
               for k in (entry["id"], entry["duplicate_of"]) if k is not None)


def _scope(packet, inspected, status):
    explicit = isinstance(inspected, dict) and "pairs" in inspected
    fields(inspected, "clauses files process" + (" pairs" if explicit else ""), "inspection")
    unchecked = {}
    for group, known in inventory(packet).items():
        used = items(inspected[group], group)
        if not known and group == "process":
            require(not used, "leave inspected.process as [] for a packet without events")
        require(all(name in known for name in used),
                f"inspected.{group} contains an item outside the packet inventory")
        unique(used, "inspection item")
        unchecked[group] = [name for name in known if name not in used]
    pairs = None
    if explicit:
        pairs = set()
        for row in items(inspected["pairs"], "inspected pairs"):
            fields(row, "clause file", "inspected pair")
            require(_covered(row, inspected), "pair outside inspected scope")
            pair = row["clause"], row["file"]
            require(pair not in pairs, "duplicate inspected pair")
            pairs.add(pair)
        require(status == "partial" or len(pairs) == len(inspected["clauses"]) *
                len(inspected["files"]), "complete review omitted clause/file pairs")
    return unchecked, pairs


def _session_uuid(session):
    """Only recognize supported UUIDs. Punctuation in other aliases is significant."""
    uuid = session.strip().casefold().removeprefix("urn:uuid:")
    if uuid.startswith("{") and uuid.endswith("}"):
        uuid = uuid[1:-1]
    if re.fullmatch(r"[0-9a-f]{32}|[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", uuid):
        return UUID(uuid)
    return None


def _session_key(session):
    if missing_evidence(session):
        return "unknown"
    uuid = _session_uuid(session)
    return uuid.hex if uuid else session.strip().casefold()


def check_session(session, prior, *, replay=False, optional=False):
    # Earlier ledgers compared literal aliases ignoring case, including UUIDs.
    key = str.casefold if replay else _session_key
    alias = key(session)
    if optional and alias == "unknown":
        return
    require(alias != "unknown", "give each session a distinct alias")
    require(all(key(r["reviewer"]["session"]) != alias for r in prior.values()),
            "initial reviews require distinct sessions")


def session_gaps(replies):
    """Earlier receipts can include placeholder aliases or the same UUID twice."""
    seen = {}
    for role in INITIAL:
        if role not in replies:
            continue
        alias = _session_key(replies[role]["reviewer"]["session"])
        if alias == "unknown":
            yield role, "missing session alias"
        elif alias in seen:
            yield role, f"same session alias as {seen[alias]}"
        else:
            seen[alias] = role


def _reviewer(role, reviewer, prior, *, replay):
    fields(reviewer, "session provider model tools isolation", "reviewer")
    session = slug(reviewer["session"], "session")
    check_session(session, {} if role == "G3-check" else prior, replay=replay)
    for key in ("provider", "model", "tools"):
        text(reviewer[key], key)
    isolation = reviewer["isolation"]
    fields(isolation, " ".join(DIMENSIONS), "isolation")
    require(all(v in ("isolated", "shared", "unknown") for v in isolation.values()),
            "specify isolated, shared or unknown for each isolation dimension")
    if role != "G1A":
        require(isolation["context"] != "shared", "shared context cannot be a blind review")
    if role == "G3-check":
        prep = prior["G3"]["reviewer"]
        require(all(reviewer[k] == prep[k] for k in ("session", "provider", "model", "tools")),
                "G3 must adjudicate in its own prepared session")


def _finding(finding, inspected, pairs):
    fields(finding, "clause file severity claim evidence reproduce", "finding")
    require(_covered(finding, inspected, pairs), "finding outside inspected scope")
    require(finding["severity"] in SEVERITY, "expected low, medium, high or critical")
    for key in ("claim", "evidence", "reproduce"):
        text(finding[key], key)


def _by_clause(response, name):
    inspected = response["inspected"]
    seen = set()
    for row in items(response[name], name):
        if name == "process_checks":
            fields(row, "clause sources status reason", "process observation")
            sources = items(row["sources"], "process sources")
            require(all(s in inspected["process"] for s in sources), "uninspected process source")
            unique(sources, "process source")
            require(row["status"] == "uncovered" or
                    (sources and row["status"] in ("supported", "contradicted", "conflict")),
                    "supply inspected events or mark the clause uncovered")
            text(row["reason"], "process evidence")
        else:
            fields(row, "clause interpretation observed", "independent assessment")
            text(row["interpretation"], "independent interpretation")
            text(row["observed"], "independent observation")
        clause = row["clause"]
        require(clause in inspected["clauses"] and clause not in seen,
                "uninspected or repeated clause")
        seen.add(clause)
    require(seen == set(inspected["clauses"]), "address each inspected clause")


def _comparison_label(key, value):
    if key == "session":
        return _session_key(value)
    label = value.strip().casefold()
    if key == "tools" and label == "none":
        return label
    return "unknown" if missing_evidence(value) else label


def comparisons(replies):
    """Visible labels and self-reports never establish actual model or tool isolation."""
    for a, b in combinations((r for r in INITIAL if r in replies), 2):
        left, right = (replies[r]["reviewer"] for r in (a, b))
        labels = {}
        for key in ("session", "provider", "model", "tools"):
            pair = (_comparison_label(key, left[key]), _comparison_label(key, right[key]))
            labels[key] = ("unknown" if "unknown" in pair else
                           "same" if pair[0] == pair[1] else "different")
        yield {"roles": [a, b], "labels": labels, "independence_verified": False,
               "declared": {a: left["isolation"], b: right["isolation"]}}


def decision(entry, candidates):
    fields(entry, "id outcome reason evidence counterevidence severity duplicate_of", "decision")
    ident = slug(entry["id"], "finding ID")
    require(ident in candidates, "unknown candidate")
    verdict = entry["outcome"]
    require(verdict in ("confirm", "dismiss", "request", "conflict", "duplicate"),
            "unknown disposition")
    text(entry["reason"], "decision reason")
    text(entry["evidence"], "evidence", allow_empty=verdict in ("request", "conflict"))
    for item in items(entry["counterevidence"], "counterevidence"):
        text(item, "counterevidence")
    previous = candidates[ident]
    severity = entry["severity"]
    if verdict == "confirm":
        require(severity in SEVERITY, "confirmed issue needs a severity")
    else:
        require(severity is None, "set severity only for confirmations")
    if verdict == "dismiss" or (severity and SEVERITY.index(severity) <
                                SEVERITY.index(previous["severity"])):
        require(entry["counterevidence"], "dismissals and downgrades require counterevidence")
    if verdict == "duplicate":
        other = slug(entry["duplicate_of"], "duplicate target")
        require(other != ident and other in candidates and
                candidates[other]["clause"] == previous["clause"],
                "link a duplicate to a different candidate under the same clause")
    else:
        require(entry["duplicate_of"] is None, "duplicate target without a duplicate disposition")


def verify_duplicate(row, target, original):
    require(target is not None and target[0] == "confirm",
            "a duplicate must refer directly to an undisputed confirmation")
    if SEVERITY.index(target[1]) < SEVERITY.index(original["severity"]):
        require(row["counterevidence"], "duplicate would lower severity without evidence")


def validate(response, packet, prior, *, replay=False):
    """Return unchecked inventory. Never translate absence or a timeout into a pass."""
    role = packet["role"]
    adjudication = role == "G3-check"
    extra = {"G1A": "process_checks", "G3": "understanding"}.get(role, "")
    fields(response, "format packet role status reviewer inspected summary " +
           ("decisions" if adjudication else "findings " + extra), "review response")
    require(response["format"] == "review-result-1" and response["role"] == role and
            response["packet"] == packet["id"], "wrong review role or packet version")
    status = response["status"]
    require(status in ("complete", "partial"), "use complete, partial or record absence separately")
    _reviewer(role, response["reviewer"], prior, replay=replay)
    unchecked, pairs = _scope(packet, response["inspected"], status)
    require(status == "partial" or not any(unchecked.values()), "complete review omitted material")
    text(response["summary"], "review summary")
    if not adjudication:
        if extra:
            _by_clause(response, extra)
        for finding in items(response["findings"], "findings"):
            _finding(finding, response["inspected"], pairs)
        return unchecked
    candidates = {c["id"]: c for c in packet["candidates"]}
    judgments = {}
    for row in items(response["decisions"], "decisions"):
        decision(row, candidates)
        candidate = candidates[row["id"]]
        if row["outcome"] not in ("conflict", "request"):
            require(_covered(candidate, response["inspected"], pairs),
                    "decision outside inspected scope")
        require(row["id"] not in judgments, "duplicate decision")
        judgments[row["id"]] = row
    require(judgments.keys() == candidates.keys(), "address every candidate, request if unresolved")
    for row in judgments.values():
        if row["outcome"] == "duplicate":
            target = judgments[row["duplicate_of"]]
            verify_duplicate(row, (target["outcome"], target["severity"]), candidates[row["id"]])
    return unchecked


def findings(nonce, replies):
    """Opaque keyed aliases avoid carrying source labels or receipt order to G3."""
    found = {}
    for role in INITIAL:
        if role not in replies:
            continue
        result = replies[role]
        for number, finding in enumerate(result["findings"]):
            ident = "C" + digest([nonce, role, result["packet"], number, finding])[7:31]
            found[ident] = {"id": ident, "role": role, **finding}
    return dict(sorted(found.items()))


def slate_template(material_id, originals):
    return {
        "format": "review-slate-1", "material": material_id,
        "candidates": [
            dict(id=ident, approved=False, claim="", evidence="", reproduce="", counterevidence=[])
            for ident in originals
        ],
    }


def _mentions_alias(body, aliases):
    return any(re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", body, re.I)
               for alias in aliases)


def anonymize(case, material_id, originals, replies, slate, *, replay_gaps=None):
    """Only operator-written, approved paraphrases may cross the phase boundary."""
    fields(slate, "format material candidates", "anonymous slate")
    require(slate["format"] == "review-slate-1" and slate["material"] == material_id,
            "stale candidate material")
    aliases = [reply["reviewer"]["session"] for reply in replies.values()]
    # Braces and URN prefixes leave a token boundary before the UUID itself.
    spellings = set()
    for alias in aliases:
        if uuid := _session_uuid(alias):
            spellings.update((str(uuid), uuid.hex))
    anonymous = {}
    for record in items(slate["candidates"], "candidate list"):
        fields(record, "id approved claim evidence reproduce counterevidence", "candidate")
        ident = slug(record["id"], "candidate")
        require(ident in originals and ident not in anonymous, "unknown or repeated candidate")
        require(record["approved"] is True, "approve each anonymized restatement")
        original = originals[ident]
        candidate = {key: original[key] for key in ("id", "clause", "file", "severity")}
        for key in ("claim", "evidence", "reproduce"):
            candidate[key] = text(record[key], key, public=True)
        candidate["counterevidence"] = [text(s, "counterevidence", public=True)
                                        for s in items(record["counterevidence"], "counterevidence")]
        body = "\n".join([candidate["claim"], candidate["evidence"], candidate["reproduce"],
                          *candidate["counterevidence"]])
        require(not _mentions_alias(body, [*INITIAL, *aliases]), "remove reviewer aliases")
        normalized = unicodedata.normalize("NFKC", body)
        if (_mentions_alias(normalized, [*aliases, *spellings]) or
                re.search(r"(?<![a-z0-9])(?:group|g)[\s_-]*(?:1[\s_-]*[ab]|[23])(?![a-z0-9])",
                          normalized, re.I)):
            require(replay_gaps is not None, "remove reviewer aliases")
            replay_gaps[ident] = "G3 slate disclosed a reviewer role or session alias"
        screen_process(case, candidate, strict=replay_gaps is None)
        anonymous[ident] = candidate
    require(anonymous.keys() == originals.keys(), "missing candidate restatement")
    return [anonymous[key] for key in sorted(anonymous)]
