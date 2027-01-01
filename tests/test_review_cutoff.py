"""An explicit declaration may follow the last response of its source."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_command import invoke


class ResponseCutoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        git = ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.org"]
        env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
        for args in (["init", "-q", "repo"], ["-C", "repo", "commit", "--allow-empty", "-qm", "test"],
                     ["-C", "repo", "rev-parse", "HEAD"]):
            result = subprocess.check_output(git + args, cwd=self.root, env=env)
        oid = result.decode().strip()
        self.entry = {
            "id": "delivery", "task": "example", "kind": "delivery", "at": "1970-01-01T00:00:10Z",
            "source": "A", "turns": [dict(id=t, thread=t, turn="one") for t in ("B", "A")],
            "requirements": [
                {"id": "size", "from": "A", "approved": True, "field": "size",
                 "check": "integer_equals", "value": 1},
                {"id": "items", "from": "A", "until": "B", "approved": True, "field": "items",
                 "check": "integer_equals", "value": 3}],
            "versions": {s: dict(kind="commit", id=oid) for s in "DN"},
            "observations": {s: dict(version=oid, checker="fixture-1", environment="offline",
                                     output_json='{"size":1,"items":2}') for s in "DN"},
        }

    def page(self, thread, text, at, *, answer=None, end=9000):
        items = [dict(id="prompt", type="userMessage", completedAtMs=at,
                      content=[dict(type="text", text=text)])]
        if answer is not None:
            items.append(dict(id="reply", type="agentMessage", phase="final_answer", text="Done",
                              completedAtMs=answer))
        turn = dict(id="one", itemsView="full", items=items, status="completed",
                    startedAtMs=1000 if thread == "A" else 2000, completedAtMs=end)
        name = f"{thread}-page.json"
        (self.root / name).write_text(json.dumps(dict(data=[turn], nextCursor=None)))
        params = dict(threadId=thread, sortDirection="asc", itemsView="full")
        index = dict(format="stillonpar-codex-pages-1", method="thread/turns/list",
                     source="codex-cli 0.172.0-alpha.2", pages=[dict(file=name, params=params)])
        (self.root / f"{thread}.json").write_text(json.dumps(index))

    def audit(self, ext="json"):
        data = {"format": "review-1", "entries": [self.entry]}
        (self.root / "review.json").write_text(json.dumps(data))
        result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                        "--index", f"A.{ext}", "--index", f"B.{ext}", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["cases"][0]

    def modify_turn(self, thread, change):
        path = self.root / f"{thread}-page.json"
        page = json.loads(path.read_text())
        change(page["data"][0])
        path.write_text(json.dumps(page))

    def test_later_withdrawal_preserves_both_checks_against_the_delivery_contract(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        self.page("B", "withdraw items", 8000)
        rule = self.entry["requirements"][1]
        until = rule.pop("until")
        original = self.audit()
        self.assertEqual(original["verdicts"], {"D": "FAIL", "N": "FAIL"})
        self.assertEqual(original["action"], "FIX")
        rule["until"] = until
        case = self.audit()
        self.assertEqual(case["verdicts"], original["verdicts"])
        self.assertEqual(case["action"], original["action"])
        self.assertEqual(case["checks"], original["checks"])
        self.assertEqual(case["active"], ["size", "items"])
        self.assertEqual(case["pending"], [])
        self.assertEqual(case["withdrawn"], [])
        self.assertEqual(case["turns"][0]["excluded_positions"], [1])
        self.assertEqual(case["withdrawal_cutoff"], "declaration-1")
        self.assertEqual(case["withdrawal_evidence"], [
            {"id": "items", "from": "A", "until": "B", "at_delivery": "after",
             "relative_to_response": "after", "status": "active"}])
        result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                        "--index", "A.json", "--index", "B.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("FIX  delivery  D=FAIL  N=FAIL", result.stdout)
        self.assertIn("Withdrawal items at B after declared delivery", result.stdout)
        self.assertIn("expected 3, got 2", result.stdout)

    def test_observations_stay_separate_after_a_later_withdrawal(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        self.page("B", "withdraw items", 8000)
        for d, n, verdicts, action in (
                (2, 3, ("FAIL", "PASS"), "NOT_REPRODUCED"),
                (3, 2, ("PASS", "FAIL"), "FIX"),
                (3, 3, ("PASS", "PASS"), "PASS"),
                (2, None, ("FAIL", "UNCHECKED"), "RECOVER"),
                (None, 2, ("UNCHECKED", "FAIL"), "FIX")):
            with self.subTest(d=d, n=n):
                self.entry["observations"] = {
                    s: dict(version=self.entry["versions"][s]["id"], checker="fixture-1",
                            environment="offline", output_json=json.dumps(dict(size=1, items=value)))
                    for s, value in (("D", d), ("N", n)) if value is not None}
                case = self.audit()
                self.assertEqual(case["verdicts"], dict(zip("DN", verdicts)))
                self.assertEqual(case["action"], action)

    def test_declaration_cutoff_and_ambiguous_withdrawals(self):
        self.entry["at"] = "1970-01-01T08:00:06+08:00"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        for when, expected in ((4000, "PASS"), (5500, "PASS"), (5999, "PASS"),
                               (6000, "RECOVER"), (6001, "FIX"), (None, "RECOVER")):
            with self.subTest(when=when):
                self.page("B", "withdraw items", when)
                case = self.audit()
                self.assertEqual(case["action"], expected)
                self.assertEqual(case["active"], ["size", "items"] if expected == "FIX" else ["size"])
                self.assertEqual(case["pending"], ["items"] if expected == "RECOVER" else [])
                self.assertEqual(bool(case["withdrawn"]), expected == "PASS")

    def test_mixed_precision_needs_bounds_on_one_side_of_the_declaration(self):
        self.entry["at"] = "1970-01-01T00:00:06.500000Z"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        for second, start, end, expected in (
                (5, None, 9000, "PASS"), (6, None, 9000, "RECOVER"),
                (6, None, 6499, "PASS"), (6, None, 6500, "RECOVER"),
                (6, 6501, 9000, "FIX"), (7, None, 9000, "FIX"),
                (None, None, 9000, "RECOVER"), (None, None, 6400, "PASS"),
                (None, 6600, 9000, "FIX"), (5, 6600, 9000, "RECOVER")):
            with self.subTest(second=second, start=start, end=end):
                self.page("B", "withdraw items", None, end=end)
                self.modify_turn("B", lambda t: t["items"][0].update(
                    completedAt=second, startedAtMs=start))
                case = self.audit()
                self.assertEqual(case["action"], expected)
                self.assertEqual(case["pending"], ["items"] if expected == "RECOVER" else [])

    def test_incomplete_or_mixed_withdrawals_are_never_cherry_picked(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        for damage in ("turn", "empty", "block", "item", "conflict", "both-sides", "missing"):
            with self.subTest(damage=damage):
                self.page("B", "withdraw items", 8000)
                def change(turn):
                    msg = turn["items"][0]
                    if damage == "turn":
                        turn["truncated"] = True
                    elif damage == "block":
                        msg["content"][0]["truncated"] = True
                    elif damage == "empty":
                        msg["content"] = []
                    elif damage == "item":
                        msg["truncated"] = True
                    elif damage == "conflict":
                        msg["completedAt"] = 4
                    elif damage == "both-sides":
                        turn["items"].insert(0, dict(msg, id="second", completedAtMs=3000))
                    else:
                        turn["id"] = "different"
                self.modify_turn("B", change)
                case = self.audit()
                self.assertEqual(case["pending"], ["items"])
                self.assertEqual(case["active"], ["size"])
                self.assertEqual(case["withdrawn"], [])
                self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})
                self.assertEqual(case["withdrawal_evidence"][0]["status"], "pending")

    def test_future_session_can_supply_context_but_no_earlier_tests_edits_or_terms(self):
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        self.page("B", "withdraw items. revised=1", 8000)
        def later(turn):
            turn["startedAtMs"] = 7000
            turn["items"] += [
                dict(id="check", type="commandExecution", command="recorded", status="completed",
                     completedAtMs=8100, exitCode=0),
                dict(id="edit", type="fileChange", status="completed", completedAtMs=8200,
                     changes=[dict(path="not-read")])]
        self.modify_turn("B", later)
        self.entry.update(at="1970-01-01T00:00:06Z",
                          test=dict(source="B", item="check", assertion="items"))
        self.entry["requirements"].append({"id": "revision", "from": "B", "approved": True,
                                           "field": "revised", "check": "integer_equals", "value": 1})
        case = self.audit()
        self.assertEqual(case["active"], ["size", "items"])
        self.assertEqual(case["pending"], ["revision"])
        self.assertEqual(case["action"], "FIX")
        self.assertEqual(case["turns"][0]["excluded_positions"], [1, 2, 3])
        self.assertIsNotNone(case["turns"][0]["revision"])
        self.assertIsNone(case["self_check"])
        self.assertFalse(case["edit_after_command"])
        self.assertIsNone(case["edit_after_test"])
        # A separately declared later delivery can see its own edits and checks.
        self.entry["at"] = "1970-01-01T00:00:10Z"
        later_case = self.audit()
        self.assertTrue(later_case["edit_after_test"])
        self.assertEqual(later_case["self_check"]["exit_code"], 0)
        self.assertIn("self-check after the delivery response", " ".join(later_case["gaps"]))
        self.assertEqual(later_case["active"], ["size"])
        self.assertEqual(later_case["pending"], ["revision"])
        self.assertEqual(later_case["action"], "RECOVER")

    def test_reply_content_and_temporal_evidence_are_separate(self):
        for what, mode, when, late in (
                ("new", "truncated", 4000, False), ("withdraw", "truncated", 5000, False),
                ("new", "truncated", 5001, True), ("withdraw", "truncated", 8000, True),
                ("new", "empty", 5500, True), ("withdraw", "missing", 6000, False),
                ("new", "missing", 6001, True), ("withdraw", "commentary", 8000, True),
                ("new", "commentary", 5500, False), ("new", "conflict", 8000, True)):
            with self.subTest(what=what, mode=mode, when=when):
                rule = self.entry["requirements"][1]
                rule["from"] = "A" if what == "withdraw" else "B"
                rule["until"] = "B" if what == "withdraw" else None
                self.page("A", "size=1 items=3" if what == "withdraw" else "size=1",
                          1500, answer=None if mode == "missing" else 5000, end=6000)
                self.page("B", "withdraw items" if what == "withdraw" else "items=3", when)
                if mode != "missing":
                    changes = {"empty": {"text": ""}, "commentary": {"phase": "commentary"},
                               "truncated": {"truncated": True}, "conflict": {"completedAt": 4}}
                    self.modify_turn("A", lambda t: t["items"][-1].update(changes[mode]))
                case = self.audit()
                self.assertEqual(case["verdicts"]["D"], "UNKNOWN")
                # These withdrawals precede the declared handoff at 10 s.
                # A missing reply still prevents attribution of D.
                pending = late and what == "new"
                self.assertEqual(case["verdicts"]["N"], "UNKNOWN" if pending else
                                 "PASS" if what == "withdraw" else "FAIL")
                self.assertEqual(case["pending"], ["items"] if pending else [])
                self.assertEqual(bool(case["withdrawn"]), what == "withdraw")
                self.assertEqual(case["action"], "FIX" if what == "new" and not late else "RECOVER")

    def test_unusable_reply_cannot_restore_an_earlier_delivery(self):
        self.page("B", "withdraw items", 3000)
        for at, expected in ((6500, "PASS"), (None, "UNKNOWN"), (11000, "PASS")):
            with self.subTest(at=at):
                self.page("A", "size=1 items=3", 1500, answer=5000, end=12000)
                self.modify_turn("A", lambda t: t["items"].append(
                    dict(t["items"][-1], id="replacement", completedAtMs=at)))
                self.assertEqual(self.audit()["verdicts"]["D"], expected)

    def test_completion_evidence_precedes_array_order_for_multiple_answers(self):
        self.page("B", "withdraw items", 5500)
        for reverse in (False, True):
            for damaged in ("early", "late", None):
                with self.subTest(reverse=reverse, damaged=damaged):
                    self.page("A", "size=1 items=3", 1500, answer=5000, end=8000)
                    def add_reply(turn):
                        proto = turn["items"].pop()
                        a = dict(proto, id="early", truncated=damaged == "early")
                        b = dict(proto, id="late", completedAtMs=6000, truncated=damaged == "late")
                        turn["items"].extend([b, a] if reverse else [a, b])
                    self.modify_turn("A", add_reply)
                    row = self.audit()
                    self.assertEqual(row["verdicts"]["D"], "UNKNOWN" if damaged == "late" else "PASS")
                    self.assertEqual(row["verdicts"]["N"], "PASS")
                    self.assertEqual(row["pending"], [])
                    self.assertEqual(len(row["withdrawn"]), 1)

    def test_tied_final_answers_retain_local_order_but_order_cycles_cannot_support_d(self):
        self.page("B", "withdraw items", 3000)
        for times, damaged, expected in (
                ([5000, 5000], 0, "PASS"), ([5000, 5000], 1, "UNKNOWN"),
                ([6000, None, 4000], None, "UNKNOWN"),
                ([6000, None, 4000, 7000], None, "PASS")):
            with self.subTest(times=times, damaged=damaged):
                self.page("A", "size=1 items=3", 1500, answer=5000, end=8000)
                def answers(turn):
                    proto = turn["items"].pop()
                    turn["items"].extend(dict(proto, id=str(i), completedAtMs=t,
                                              truncated=i == damaged) for i, t in enumerate(times))
                self.modify_turn("A", answers)
                self.assertEqual(self.audit()["verdicts"]["D"], expected)

    def test_guided_approval_stops_an_instruction_after_a_truncated_reply(self):
        self.page("A", "size=1", 1500, answer=5000, end=6000)
        self.modify_turn("A", lambda t: t["items"][-1].update(truncated=True))
        self.page("B", "items=3", 5500)
        common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
        source, support = json.loads(listing.stdout)["turns"]
        oid = self.entry["versions"]["N"]["id"]
        draft = invoke(self.root, "prepare", "draft", *common, "--turn", support["token"],
                       "--turn", source["token"], "--suggest", "--at", self.entry["at"],
                       "--map", "D=" + oid, "--map", "N=" + oid, "--out", "draft.json")
        self.assertEqual(draft.returncode, 0, draft.stderr)
        preview = invoke(self.root, "prepare", "approve", *common, "--input", "draft.json")
        self.assertEqual(preview.returncode, 2, preview.stderr)
        self.assertIn("clause 1 needs review", preview.stderr)
        self.assertNotIn("items=3", preview.stderr)

    def test_named_later_test_is_retained_but_cannot_support_the_earlier_response(self):
        self.entry["test"] = dict(source="B", item="check", assertion="size")
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        for when in (4000, 5000, 5001, 8000):
            with self.subTest(when=when):
                self.page("B", "withdraw items", 2500)
                self.modify_turn("B", lambda t: t["items"].append(dict(
                    id="check", type="commandExecution", command="recorded", completedAtMs=when,
                    status="completed", exitCode=0)))
                case = self.audit()
                self.assertEqual(case["self_check"]["exit_code"], 0)
                self.assertEqual(case["action"], "PASS")
                self.assertEqual("self-check after" in " ".join(case["gaps"]), when > 5000)

    def test_withdrawal_after_the_reply_can_take_effect_before_declared_delivery(self):
        for end, when in ((6000, 4000), (6000, 8000), (9000, 8000)):
            with self.subTest(end=end, when=when):
                self.page("A", "size=1 items=3", 1500, answer=5000, end=end)
                self.page("B", "withdraw items", when)
                case = self.audit()
                self.assertEqual(case["action"], "PASS")
                self.assertEqual([w["id"] for w in case["withdrawn"]], ["items"])
                self.assertEqual(case["pending"], [])
                self.assertEqual(case["active"], ["size"])
                change, = case["withdrawal_evidence"]
                self.assertEqual(change["at_delivery"], "before")
                self.assertEqual(change["relative_to_response"], "before" if when == 4000 else "after")
                text = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                              "--index", "A.json", "--index", "B.json")
                self.assertEqual(text.returncode, 0, text.stderr)
                self.assertEqual("after the delivery response" in text.stdout, when == 8000)

    def test_new_instructions_cannot_create_a_failure_after_the_reply(self):
        rule = self.entry["requirements"][1]
        rule.pop("until")
        rule["from"] = "B"
        self.page("A", "size=1", 1500, answer=5000)
        for when in (4000, 4999, 5000, None, 5001, 8000):
            with self.subTest(when=when):
                self.page("B", "items=3", when)
                case = self.audit()
                # An unordered demand cannot establish a new failure either.
                earlier = when is not None and when < 5000
                self.assertEqual(case["action"], "FIX" if earlier else "RECOVER")
                self.assertEqual(case["pending"], [] if earlier else ["items"])
                self.assertEqual(case["verdicts"], dict.fromkeys("DN", "FAIL" if earlier else "UNKNOWN"))

    def test_new_demand_must_precede_a_dated_answer_at_the_available_precision(self):
        rule = self.entry["requirements"][1]
        rule.pop("until")
        rule["from"] = "B"
        self.page("A", "size=1", 1500, answer=5500)
        for end, expected in ((5499, "FIX"), (5500, "RECOVER"), (6500, "RECOVER")):
            with self.subTest(end=end):
                self.page("B", "items=3", None, end=end)
                self.modify_turn("B", lambda turn: turn["items"][0].update(completedAt=5))
                case = self.audit()
                self.assertEqual(case["action"], expected)
                self.assertEqual(case["pending"], [] if expected == "FIX" else ["items"])

    def test_later_withdrawal_never_substitutes_for_missing_delivery_proof(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        self.modify_turn("A", lambda turn: turn["items"][-1].update(truncated=True))
        self.page("B", "withdraw items", 8000)
        case = self.audit()
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL"})
        self.assertEqual(case["action"], "FIX")
        self.assertEqual(case["active"], ["size", "items"])
        self.assertFalse(case["delivery_confirmed"])
        self.assertNotIn("D", case["observations"])

    def test_two_declarations_do_not_share_an_effective_interval(self):
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        self.page("B", "withdraw items", 8000)
        first = dict(self.entry, id="early", at="1970-01-01T00:00:06Z")
        data = dict(format="review-1", entries=[self.entry, first])
        (self.root / "review.json").write_text(json.dumps(data))
        result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                        "--index", "B.json", "--index", "A.json", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        early, later = json.loads(result.stdout)["cases"]
        self.assertEqual((early["id"], early["action"], early["related"]), ("early", "FIX", ["delivery"]))
        self.assertEqual((later["id"], later["action"], later["related"]), ("delivery", "PASS", ["early"]))
        self.assertEqual(early["active"], ["size", "items"])
        self.assertEqual(later["active"], ["size"])
        self.assertEqual(later["withdrawn"], [{"id": "items", "from": "A", "until": "B"}])

    def test_prepare_requires_correction_before_approving_an_ambiguous_withdrawal(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1500, answer=5000, end=6000)
        common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        for when in (4000, 5500, 6000, 8000):
            with self.subTest(when=when):
                self.page("B", "withdraw items", when)
                listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
                source, support = json.loads(listing.stdout)["turns"]
                name = f"draft{when}.json"
                draft = invoke(self.root, "prepare", "draft", *common, "--turn", support["token"],
                               "--turn", source["token"], "--suggest", "--at", self.entry["at"],
                               "--out", name)
                self.assertEqual(draft.returncode, 0, draft.stderr)
                preview = invoke(self.root, "prepare", "approve", *common, "--input", name)
                self.assertEqual(preview.returncode, 2 if when == 6000 else 0, preview.stderr)
                if when == 6000:
                    self.assertRegex(preview.stderr, r"entry 1, clause [1-9]")
                    self.assertIn("delivery response", preview.stderr)
                    self.assertNotIn("withdraw items", preview.stderr)
                elif when == 8000:
                    self.assertIn("active at delivery", preview.stdout)
                elif when == 5500:
                    self.assertIn("after the delivery response", preview.stdout)

    def test_rollout_envelopes_distinguish_one_microsecond_after_the_reply(self):
        for thread, events in (
                ("A", [("01", dict(type="task_started", turn_id="one")),
                       ("01.5", dict(type="user_message", message="size=1 items=3")),
                       ("05.000001", dict(type="agent_message", phase="final_answer", message="Done")),
                       ("06", dict(type="task_complete", turn_id="one"))]),
                ("B", [("02", dict(type="task_started", turn_id="one")),
                       ("05.000002", dict(type="user_message", message="withdraw items")),
                       ("09", dict(type="task_complete", turn_id="one"))])):
            rows = [dict(type="session_meta", payload=dict(id=thread, cli_version="0.172.0-alpha.2"))]
            rows.extend(dict(timestamp=f"1970-01-01T00:00:{time}Z", type="event_msg", payload=body)
                        for time, body in events)
            (self.root / f"{thread}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        for cutoff, expected in (("05.000001", "FIX"), ("05.000002", "RECOVER"),
                                 ("05.000003", "PASS"), ("10", "PASS")):
            with self.subTest(cutoff=cutoff):
                self.entry["at"] = f"1970-01-01T00:00:{cutoff}Z"
                case = self.audit("jsonl")
                self.assertEqual(case["action"], expected)
                self.assertEqual(case["pending"], ["items"] if expected == "RECOVER" else [])
                self.assertEqual(case["withdrawal_evidence"][0]["relative_to_response"], "after")

    def test_named_withdrawal_does_not_need_to_overlap_an_open_reply(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1400, answer=5200, end=None)
        common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        for when, action, status in ((5700, "PASS", "withdrawn"), (6000, "RECOVER", "pending"),
                                     (6200, "FIX", "active")):
            with self.subTest(when=when):
                self.page("B", "withdraw items", when, end=7300)
                self.modify_turn("B", lambda row: row.update(startedAtMs=5600))
                result = self.audit()
                self.assertEqual(result["action"], action)
                self.assertTrue(result["delivery_confirmed"])
                waiver, = result["withdrawal_evidence"]
                self.assertEqual((waiver["status"], waiver["relative_to_response"]), (status, "after"))
                listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
                source, change = json.loads(listing.stdout)["turns"]
                draft = f"draft-{when}.json"
                proposed = invoke(self.root, "prepare", "draft", *common,
                                  "--turn", change["token"], "--turn", source["token"],
                                  "--at", self.entry["at"], "--expect", "U2", "size", "1",
                                  "--expect", "U2..U1", "items", "3", "--out", draft)
                self.assertEqual(proposed.returncode, 0, proposed.stderr)
                preview = invoke(self.root, "prepare", "approve", *common, "--input", draft,
                                 "--format", "json")
                self.assertEqual(preview.returncode, 2 if status == "pending" else 0, preview.stderr)
                if status == "pending":
                    self.assertIn("needs review", preview.stderr)
                else:
                    self.assertEqual(json.loads(preview.stdout)["entries"][0]["withdrawal_evidence"][0]
                                     ["status"], status)

    def test_only_named_context_can_follow_an_open_source_in_start_order(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.page("A", "size=1 items=3", 1400, answer=5200, end=None)
        self.page("B", "withdraw items", 5700)
        self.modify_turn("B", lambda turn: turn.update(startedAtMs=5600))
        self.entry["requirements"][1].pop("until")
        (self.root / "manual.json").write_text(json.dumps({"format": "review-1", "entries": [self.entry]}))
        result = invoke(self.root, "audit", "--input", "manual.json", "--repo", "repo",
                        "--index", "A.json", "--index", "B.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("chronological order", result.stderr)

    def test_complete_reply_with_only_start_obeys_the_same_time_interval(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.entry["requirements"][1].update({"from": "B", "until": None})
        for coarse in (False, True):
            for when in (5199, 5200, 5300, 5500, 5501):
                with self.subTest(coarse=coarse, when=when):
                    self.page("A", "size=1", 1400, answer=5200, end=5500)
                    def span(turn):
                        reply = turn["items"][-1]
                        reply.update(startedAtMs=5200, completedAtMs=None)
                        if coarse:
                            reply["completedAt"] = 5
                    self.modify_turn("A", span)
                    self.page("B", "items=3", when)
                    case = self.audit()
                    self.assertTrue(case["delivery_confirmed"])
                    self.assertEqual(case["verdicts"], dict.fromkeys("DN", "FAIL" if when < 5200 else "UNKNOWN"))
                    self.assertEqual(case["pending"], [] if when < 5200 else ["items"])

    def test_partial_source_cannot_erase_a_visible_reply_boundary(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.entry["requirements"] = [dict(self.entry["requirements"][1], **{"from": "B", "until": None})]
        for where in ("page", "turn", "item"):
            self.page("A", "size=1", 1400, answer=5200, end=5500)
            path = self.root / "A-page.json"
            page = json.loads(path.read_text())
            turn = page["data"][0]
            {"page": page, "turn": turn, "item": turn["items"][-1]}[where]["truncated"] = True
            path.write_text(json.dumps(page))
            for when in (5199, 5200, 5300):
                with self.subTest(where=where, when=when):
                    self.page("B", "items=3", when)
                    case = self.audit()
                    self.assertFalse(case["delivery_confirmed"])
                    self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when < 5200 else "UNKNOWN"})
                    self.assertEqual(case["pending"], [] if when < 5200 else ["items"])

    def test_falsey_malformed_phase_does_not_mean_unphased_completion(self):
        self.page("B", "withdraw items", 4700)
        for phase in (False, 0, [], {}, "", None):
            with self.subTest(phase=phase):
                self.page("A", "size=1 items=3", 1400, answer=5200, end=5500)
                self.modify_turn("A", lambda turn: turn["items"][-1].update(phase=phase))
                if phase is None:
                    self.assertTrue(self.audit()["delivery_confirmed"])
                else:
                    result = invoke(self.root, "history", "--index", "A.json", "--format", "json")
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("history identifier", result.stderr)

    def test_whole_second_completion_cannot_place_a_response_at_an_earlier_handoff(self):
        self.entry["at"] = "1970-01-01T00:00:05.500000Z"
        self.page("B", "withdraw items", 8000)
        for source_end, expected in ((9000, "UNKNOWN"), (None, "UNKNOWN"),
                                     (5501, "UNKNOWN"), (5500, "FAIL"), (5499, "FAIL")):
            with self.subTest(source_end=source_end):
                self.page("A", "size=1 items=3", 1500, answer=5100, end=source_end)
                self.modify_turn("A", lambda t: t["items"][-1].update(completedAtMs=None, completedAt=5))
                case = self.audit()
                self.assertEqual(case["verdicts"], {"D": expected, "N": "FAIL"})
                self.assertEqual(case["delivery_confirmed"], expected == "FAIL")
                self.assertEqual(case["turns"][-1]["excluded_positions"], [2] if expected == "UNKNOWN" else [])

    def test_coarse_instruction_crossing_handoff_cannot_create_a_new_obligation(self):
        self.entry["at"] = "1970-01-01T00:00:05.500000Z"
        self.entry["requirements"][1].update({"from": "B", "until": None})
        self.page("A", "size=1", 1500, answer=5100, end=5500)
        self.modify_turn("A", lambda t: t["items"][-1].pop("completedAtMs"))
        for turn_end in (5500, 5501, 8000):
            with self.subTest(turn_end=turn_end):
                self.page("B", "items=3", None, end=turn_end)
                self.modify_turn("B", lambda t: t["items"][0].update(completedAt=5))
                case = self.audit()
                self.assertEqual(case["pending"], [] if turn_end == 5500 else ["items"])
                self.assertEqual(case["action"], "FIX" if turn_end == 5500 else "RECOVER")

    def test_reply_straddling_handoff_still_limits_an_overlapping_demand_at_n(self):
        self.entry["at"] = "1970-01-01T00:00:05.500000Z"
        self.entry["requirements"][1].update({"from": "B", "until": None})
        for completion in ({"completedAt": 5}, {"startedAtMs": 5000}):
            self.page("A", "size=1", 1500, answer=5100, end=9000)
            self.modify_turn("A", lambda t: t["items"][-1].update(completedAtMs=None, **completion))
            for when in (4999, 5000, 5100, 5500):
                with self.subTest(completion=completion, when=when):
                    self.page("B", "items=3", when)
                    case = self.audit()
                    self.assertFalse(case["delivery_confirmed"])
                    self.assertEqual(case["pending"], [] if when < 5000 else ["items"])
                    self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when < 5000 else "UNKNOWN"})

    def test_straddling_reply_cannot_place_a_tied_withdrawal_before_delivery(self):
        self.entry["at"] = "1970-01-01T00:00:05.500000Z"
        self.entry["requirements"][1].update({"from": "B", "until": "A"})
        self.page("B", "items=3", 2200)
        self.page("A", "size=1 withdraw items", 5500, answer=5600, end=6100)
        self.modify_turn("A", lambda t: t["items"][-1].update(completedAtMs=None, completedAt=5))
        result = self.audit()
        self.assertFalse(result["delivery_confirmed"])
        self.assertEqual(result["pending"], ["items"])
        self.assertEqual(result["withdrawal_evidence"][0]["at_delivery"], "uncertain")
        self.assertEqual(result["verdicts"], {"D": "UNKNOWN", "N": "UNKNOWN"})

    def test_pinned_partial_source_retains_only_the_visible_response_boundary(self):
        self.entry.update(at="1970-01-01T00:00:06Z")
        self.entry["requirements"][1].update({"from": "B", "until": None})
        self.page("A", "size=1", 1500, answer=5000, end=6000)
        self.page("B", "items=3", 4900)
        resolved = self.audit()["turns"][-1]
        self.entry["turns"][-1].update(branch=resolved["branch"], revision=resolved["revision"],
                                      source_version="codex-cli 0.172.0-alpha.2")
        original = (self.root / "A.json").read_text()
        page = json.loads((self.root / "A-page.json").read_text())
        for partial in ("page", "summary"):
            index = json.loads(original)
            if partial == "summary":
                index["pages"][0]["params"]["itemsView"] = "summary"
            (self.root / "A.json").write_text(json.dumps(index))
            (self.root / "A-page.json").write_text(json.dumps(dict(page, truncated=partial == "page")))
            for when in (4900, 5000, 5500):
                with self.subTest(partial=partial, when=when):
                    self.page("B", "items=3", when)
                    case = self.audit()
                    self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when < 5000 else "UNKNOWN"})
                    self.assertEqual(case["pending"], ["size"] if when < 5000 else ["size", "items"])
                    self.assertFalse(case["delivery_confirmed"])
                    self.assertIsNone(case["turns"][-1]["revision"])
                    self.assertEqual(case["turns"][-1]["timing_only"]["revision"], resolved["revision"])
                    self.assertIn("visible response used for timing only", " ".join(case["gaps"]))
            common = ("--index", "A.json", "--index", "B.json", "--repo", "repo")
            listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
            source, support = json.loads(listing.stdout)["turns"]
            draft = partial + ".json"
            result = invoke(self.root, "prepare", "draft", *common, "--turn", support["token"],
                            "--turn", source["token"], "--at", self.entry["at"], "--expect",
                            "U1", "items", "3", "--out", draft)
            self.assertEqual(result.returncode, 0, result.stderr)
            preview = invoke(self.root, "prepare", "approve", *common, "--input", draft)
            self.assertEqual(preview.returncode, 2, preview.stderr)
            self.assertIn("turn 2 is unavailable", preview.stderr)

    def test_other_full_occurrence_cannot_complete_a_pinned_summary_or_supply_wrong_timing(self):
        self.entry["requirements"][1].update({"from": "B", "until": None})
        self.page("A", "size=1", 1500, answer=5000, end=6000)
        self.page("B", "items=3", 5500)
        resolved = self.audit()["turns"][-1]
        ref = self.entry["turns"][-1]
        ref.update(branch=None, revision=resolved["revision"], source_version="codex-cli 0.172.0-alpha.2")
        index = json.loads((self.root / "A.json").read_text())
        (self.root / "other.json").write_text(json.dumps(dict(index, source="codex-cli 0.180.0")))
        index["pages"][0]["params"]["itemsView"] = "summary"
        (self.root / "A.json").write_text(json.dumps(index))
        for version, pending, confirmed in (("0.172.0-alpha.2", ["size", "items"], False),
                                            ("0.180.0", ["items"], True),
                                            ("1.0.0", ["size"], False)):
            with self.subTest(version=version):
                ref["source_version"] = "codex-cli " + version
                data = dict(format="review-1", entries=[self.entry])
                (self.root / "review.json").write_text(json.dumps(data))
                for first, second in (("other", "A"), ("A", "other")):
                    result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                                    "--index", first + ".json", "--index", second + ".json",
                                    "--index", "B.json", "--format", "json")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    case = json.loads(result.stdout)["cases"][0]
                    self.assertEqual(case["delivery_confirmed"], confirmed)
                    self.assertEqual(case["pending"], pending)
                    self.assertEqual(bool(case["turns"][-1]["revision"]), confirmed)

    def test_open_turn_overlap_respects_a_precise_start_in_the_completion_second(self):
        self.entry["at"] = "1970-01-01T00:00:07Z"
        self.entry["requirements"][1].update({"from": "B", "until": None})
        self.page("B", "items=3", 6050, end=6050)
        self.modify_turn("B", lambda t: t.update(startedAtMs=6020))
        for start in (6100, 6051, 6050, 6000, None):
            with self.subTest(start=start):
                self.page("A", "size=1", 1500, answer=6200, end=None)
                self.modify_turn("A", lambda t: t["items"][-1].update(
                    completedAtMs=None, completedAt=6, startedAtMs=start))
                if start is None or start < 6020:
                    data = dict(format="review-1", entries=[self.entry])
                    (self.root / "review.json").write_text(json.dumps(data))
                    result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                                    "--index", "A.json", "--index", "B.json")
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("chronological order", result.stderr)
                else:
                    case = self.audit()
                    self.assertTrue(case["delivery_confirmed"])
                    self.assertEqual(case["verdicts"], dict.fromkeys("DN", "FAIL" if start > 6050 else "UNKNOWN"))
                    self.assertEqual(case["pending"], [] if start > 6050 else ["items"])

    def test_cyclic_replies_still_bound_a_cross_session_demand(self):
        self.entry["at"] = "1970-01-01T00:00:08Z"
        self.entry["requirements"][1].update({"from": "B", "until": None})
        self.page("A", "size=1", 1500, answer=5800, end=8000)
        def cycle(turn):
            reply = turn["items"][-1]
            turn["items"].extend((dict(reply, id="coarse", completedAtMs=None, completedAt=5),
                                  dict(reply, id="early", completedAtMs=5100)))
        self.modify_turn("A", cycle)
        for when in (4000, 5000, 5799, 5800, 5950, 6100, 7000):
            with self.subTest(when=when):
                self.page("B", "items=3", when)
                case = self.audit()
                self.assertFalse(case["delivery_confirmed"])
                self.assertIn("cannot establish the last delivery response", case["gaps"])
                self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when < 5800 else "UNKNOWN"})
                self.assertEqual(case["pending"], [] if when < 5800 else ["items"])
                if when >= 6000:
                    self.assertIn("after the delivery response", " ".join(case["gaps"]))
                elif when >= 5800:
                    self.assertIn("cannot be ordered", " ".join(case["gaps"]))
        self.entry["test"] = dict(source="B", item="check", assertion="items")
        self.modify_turn("B", lambda t: t["items"].append(dict(
            id="check", type="commandExecution", command="recorded", completedAtMs=7100,
            status="completed", exitCode=0)))
        self.assertIn("self-check after the delivery response", " ".join(self.audit()["gaps"]))

    def test_waiver_in_another_session_does_not_establish_order_for_a_new_demand(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.entry["requirements"][0]["until"] = "B"
        self.entry["requirements"][1].update({"from": "B", "until": None})
        self.page("B", "withdraw size and require items=3", 5500, end=5600)
        self.modify_turn("B", lambda t: t.update(startedAtMs=5400))
        for reply in ("undated", None, 4500, 5500, 5700):
            with self.subTest(reply=reply):
                self.page("A", "size=1", 1400, answer=reply, end=None)
                if reply == "undated":
                    self.modify_turn("A", lambda t: t["items"][-1].pop("completedAtMs"))
                case = self.audit()
                self.assertEqual([row["id"] for row in case["withdrawn"]], ["size"])
                self.assertEqual(case["pending"], [] if reply == 5700 else ["items"])
                self.assertEqual(case["verdicts"], dict.fromkeys("DN", "FAIL" if reply == 5700 else "UNKNOWN"))
                self.assertEqual(case["delivery_confirmed"], isinstance(reply, int))
        # A demand that ended before the source started remains auditable at N.
        self.page("B", "items=3", 2500, end=2800)
        self.page("A", "size=1", 3450, end=None)
        self.modify_turn("A", lambda t: t.update(startedAtMs=3000))
        self.entry["requirements"][0].pop("until")
        case = self.audit()
        self.assertEqual(case["active"], ["size", "items"])
        self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL"})

    def test_invalid_reply_timing_does_not_erase_instructions_before_the_source_started(self):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.entry["requirements"] = [dict(self.entry["requirements"][1], **{"from": "B", "until": None})]
        self.page("B", "items=3", 2400, end=2600)
        for times in (dict(completedAt=3), dict(completedAtMs=1200), dict(truncated=True)):
            with self.subTest(times=times):
                self.page("A", "size=1", 3500, answer=4800, end=None)
                self.modify_turn("A", lambda t: t.update(startedAtMs=3000))
                self.modify_turn("A", lambda t: t["items"][-1].update(times))
                case = self.audit()
                self.assertFalse(case["delivery_confirmed"])
                self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL"})
                self.assertEqual(case["active"], ["items"])
