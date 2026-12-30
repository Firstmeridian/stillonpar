"""Score fixed first reviews and adjudication against a separate local reference."""

from .labels import unreported
from .panel_material import (INITIAL, SEVERITY, digest, fields, items, require,
                             require_explanation, slug, text)


def reference_template(material_id, found):
    return {
        "format": "review-reference-1", "material": material_id,
        "version": "", "independent": False, "source": "",
        "issues": [], "clean": [],
        "labels": [{"id": ident, "match": "unknown", "basis": ""} for ident in found],
    }


def _pair(row):
    return row["clause"], row["file"]


def _locations(row, multiple, clauses, names):
    if multiple:
        fields(row, "clause id severity locations", "reference issue")
        locations = items(row["locations"], "issue locations")
        require(locations, "each issue needs an evidenced location")
    else:
        fields(row, "clause id severity file evidence", "reference issue")
        locations = [dict(file=row["file"], evidence=row["evidence"])]
    sites = set()
    for loc in locations:
        fields(loc, "file evidence", "issue location")
        require(row["clause"] in clauses and loc["file"] in names,
                "reference outside material scope")
        text(loc["evidence"], "reference evidence")
        pair = row["clause"], loc["file"]
        require(pair not in sites, "duplicate issue location")
        sites.add(pair)
    return sites


def _reference(oracle, material, found):
    fields(oracle, "format material version independent source issues clean labels", "reference")
    multiple = oracle["format"] == "review-reference-2"
    require((multiple or oracle["format"] == "review-reference-1")
            and oracle["material"] == digest(material),
            "wrong reference material or format")
    require(oracle["independent"] is True, "reference independence must be explicitly attested")
    text(oracle["version"], "reference version")
    require(not unreported(oracle["version"]) and
            oracle["version"].strip().casefold() not in ("head", "latest"),
            "supply a fixed reference version")
    text(oracle["source"], "reference source")
    clauses = [c["id"] for c in material["clauses"]]
    names = [f["name"] for f in material["files"]]
    issues, clean, matches = {}, set(), {}
    occupied = set()
    for row in items(oracle["issues"], "issues"):
        sites = _locations(row, multiple, clauses, names)
        ident = slug(row["id"], "issue")
        require(ident not in issues and ident not in ("false_alarm", "unknown")
                and row["severity"] in SEVERITY, "invalid issue ID or severity")
        issues[ident] = {"sites": sites, "severity": row["severity"]}
        occupied.update(sites)
    for row in items(oracle["clean"], "clean"):
        fields(row, "clause file evidence", "clean reference")
        require(row["clause"] in clauses and row["file"] in names,
                "reference outside material scope")
        text(row["evidence"], "reference evidence")
        pair = _pair(row)
        require(pair not in clean and pair not in occupied, "conflicting or repeated clean reference")
        clean.add(pair)
    require(issues or clean, "an empty reference cannot measure reliability")
    for label in items(oracle["labels"], "labels"):
        fields(label, "id match basis", "reference label")
        ident = slug(label["id"], "candidate")
        require(ident in found and ident not in matches, "unknown or repeated reference candidate")
        text(label["basis"], "reference basis")
        match = slug(label["match"], "match")
        require(match in ("unknown", "false_alarm") or
                (match in issues and _pair(found[ident]) in issues[match]["sites"]),
                "reference match outside finding scope")
        require(not (match == "unknown" and _pair(found[ident]) in clean),
                "resolve labels in known clean controls")
        matches[ident] = match
    require(matches.keys() == found.keys(), "reference needs one label per finding")
    require_explanation(oracle)
    return issues, clean, matches


def _initial(role, result, found, issues, clean, matches):
    if not result:
        return None
    inspected = result["inspected"]
    relevant = {ident: _pair(f) for ident, f in found.items() if f["role"] == role}
    # Independent lists of clauses and files do not establish which combinations
    # a partial review checked. Older replies only evidence the pairs they flagged.
    if "pairs" in inspected:
        pairs = {_pair(p) for p in inspected["pairs"]}
        coverage = "declared_pairs"
    elif result["status"] == "partial":
        pairs = set(relevant.values())
        coverage = "findings_only"
    else:
        pairs = None
        coverage = "complete"

    def covered(pair):
        return pairs is None or pair in pairs

    hits = {matches[ident] for ident in relevant if matches[ident] in issues}
    unknown = [p for ident, p in relevant.items() if matches[ident] == "unknown"]
    # A verified match at any site finds the issue. Without a match, a partial
    # review can miss it only after checking all associated sites.
    inspected_issues = hits | {ident for ident, issue in issues.items()
                               if all(covered(pair) for pair in issue["sites"])}
    unsure = {ident for ident in inspected_issues - hits
              if not issues[ident]["sites"].isdisjoint(unknown)}
    inspected_clean = {p for p in clean if covered(p)}
    return {
        "coverage": coverage,
        "hits": len(hits), "misses": len(inspected_issues - hits - unsure),
        "uncertain_issues": len(unsure), "not_inspected": len(issues) - len(inspected_issues),
        "false_alarms": sum(matches[ident] == "false_alarm" for ident in relevant),
        "unlabeled": len(unknown), "clean_inspected": len(inspected_clean),
        "clean_with_alert": len(inspected_clean.intersection(relevant.values())),
        "clean_not_inspected": len(clean - inspected_clean),
    }


def _judge(result, issues, matches):
    if not result:
        return None
    counts = dict(mistaken_dismissals=0, serious_dismissals=0, false_confirmations=0,
                  severity_reductions=0, mistaken_duplicates=0, unresolved=0, unlabeled=0)
    errors = []
    decisions = {d["id"]: d for d in result["decisions"]}
    for ident, row in decisions.items():
        verdict, match = row["outcome"], matches[ident]
        counts["unlabeled"] += match == "unknown"
        if verdict in ("request", "conflict"):
            counts["unresolved"] += 1
            continue
        if match == "unknown" and verdict != "duplicate":
            continue
        issue = issues.get(match)
        severity = row["severity"]
        if verdict == "duplicate":
            other = row["duplicate_of"]
            # Two false alarms may be different claims. Unlike issue IDs the
            # generic false_alarm label cannot establish their equivalence.
            if "unknown" in (match, matches[other]) or match == matches[other] == "false_alarm":
                counts["unresolved"] += 1
                continue
            if match != matches[other]:
                counts["mistaken_duplicates"] += 1
                errors.append(ident)
                if not issue:
                    continue
                verdict = "dismiss"
            else:
                severity = decisions[other]["severity"]
        if verdict == "dismiss":
            if issue:
                counts["mistaken_dismissals"] += 1
                counts["serious_dismissals"] += issue["severity"] in ("high", "critical")
                errors.append(ident)
        elif not issue:
            counts["false_confirmations"] += 1
            errors.append(ident)
        elif SEVERITY.index(severity) < SEVERITY.index(issue["severity"]):
            counts["severity_reductions"] += 1
            errors.append(ident)
    return {**counts, "candidates": len(decisions), "error_ids": sorted(set(errors))}


def assess(oracle, material, found, replies):
    issues, clean, matches = _reference(oracle, material, found)
    return {
        "reference": digest(oracle), "source": oracle["source"], "version": oracle["version"],
        "grader": ("panel-accuracy-4" if oracle["format"] == "review-reference-2"
                   else "panel-accuracy-3"),
        "issues": len(issues), "clean": len(clean), "independence": "declared",
        "initial": {role: _initial(role, replies.get(role), found, issues, clean, matches)
                    for role in INITIAL},
        "adjudication": _judge(replies.get("G3-check"), issues, matches),
    }
