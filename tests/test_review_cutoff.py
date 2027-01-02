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

    def test_possible_followup_after_handoff_cannot_move_the_reply_boundary(self):
        # A second reply in the handoff second can also be a later update.
        # It cannot make an instruction after the first answer retroactive.
        for damaged, end in ((False, 8000), (True, None)):
            for timing, pending, confirmed in (
                    ({"completedAtMs": 6001}, True, not damaged),
                    ({"completedAt": 6}, True, False),
                    ({"startedAtMs": 5900}, True, False),
                    ({"completedAtMs": 6000}, False, not damaged)):
                with self.subTest(damaged=damaged, timing=timing):
                    self.cross_turn_request(end=end, conflict=damaged)
                    self.modify_turn("A", lambda t: t["items"].append(
                        dict(id="extra", type="agentMessage", text="Update", **timing)))
                    row = self.audit()
                    self.assertEqual(row["delivery_confirmed"], confirmed)
                    self.assertEqual(row["pending"], ["items"] if pending else [])
                    self.assertEqual(row["active"], [] if pending else ["items"])
                    self.assertEqual(row["verdicts"]["N"], "UNKNOWN" if pending else "FAIL")
                    self.assertEqual(row["action"], "RECOVER" if pending else "FIX")

    def test_possible_followup_preserves_only_independently_ordered_requests(self):
        for local in (False, True):
            for when in (4700, 5500):
                with self.subTest(local=local, when=when):
                    self.cross_turn_request(when, end=8000, conflict=False)

                    def append(turn):
                        prompt = turn["items"][0]
                        if local:
                            self.entry["requirements"][0]["from"] = "A"
                            prompt.update(completedAtMs=when, content=[dict(type="text", text="items=3")])
                            if when > 4800:
                                turn["items"].reverse()
                        turn["items"].append(dict(id="extra", type="agentMessage", text="Update",
                                                  completedAt=6))

                    self.modify_turn("A", append)
                    row = self.audit()
                    self.assertFalse(row["delivery_confirmed"])
                    self.assertEqual(row["pending"], ["items"] if when > 4800 else [])
                    self.assertEqual(row["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when < 4800 else "UNKNOWN"})

    def test_possible_followups_with_only_start_times_share_the_earliest_bound(self):
        for when in (4400, 4500, 5500):
            for starts in ((4500, 5900), (5900, 4500)):
                with self.subTest(when=when, starts=starts):
                    self.cross_turn_request(when, end=7000, conflict=False)

                    def straddling(turn):
                        turn["items"][1:] = [
                            dict(id=f"reply-{start}", type="agentMessage", text="Done", startedAtMs=start)
                            for start in starts]

                    self.modify_turn("A", straddling)
                    row = self.audit()
                    self.assertFalse(row["delivery_confirmed"])
                    self.assertEqual(row["pending"], [] if when < 4500 else ["items"])
                    self.assertEqual(row["action"], "FIX" if when < 4500 else "RECOVER")

    def test_possible_followup_keeps_the_last_proven_local_reply_as_a_witness(self):
        # A prior answer has already been superseded by the reply at 5.5 s.
        # A further update with uncertain availability cannot undo that order.
        for request_first in (False, True):
            with self.subTest(request_first=request_first):
                self.cross_turn_request(end=8000, conflict=False)
                self.entry["requirements"][0]["from"] = "A"

                def replies(turn):
                    prompt, answer = turn["items"]
                    prompt.update(completedAtMs=5500, content=[dict(type="text", text="items=3")])
                    latest = dict(answer, id="later", completedAtMs=5500)
                    tied = [prompt, latest] if request_first else [latest, prompt]
                    turn["items"] = [answer, *tied, dict(id="extra", type="agentMessage",
                                                        text="Update", completedAt=6)]

                self.modify_turn("A", replies)
                row = self.audit()
                self.assertFalse(row["delivery_confirmed"])
                self.assertEqual(row["pending"], [] if request_first else ["items"])
                self.assertEqual(row["action"], "FIX" if request_first else "RECOVER")

    def test_possible_followup_does_not_reverse_a_proven_local_waiver(self):
        self.cross_turn_request(when=2400, end=8000, conflict=False)
        self.entry["requirements"][0]["until"] = "A"
        for known_reply in (False, True):
            with self.subTest(known_reply=known_reply):
                self.page("A", "withdraw items", 6000, answer=6000 if known_reply else None, end=8000)
                self.modify_turn("A", lambda t: t["items"].append(
                    dict(id="extra", type="agentMessage", text="Update", completedAt=6)))
                row = self.audit()
                self.assertFalse(row["delivery_confirmed"])
                self.assertEqual([r["id"] for r in row["withdrawn"]], ["items"] if known_reply else [])
                self.assertEqual(row["pending"], [] if known_reply else ["items"])

    def test_possible_followup_in_each_unpinned_source_needs_independent_order(self):
        self.cross_turn_request(end=8000, conflict=False)
        self.modify_turn("A", lambda t: t["items"].append(
            dict(id="extra", type="agentMessage", text="Update", completedAt=6)))
        index = json.loads((self.root / "A.json").read_text())
        another = json.loads((self.root / "A-page.json").read_text())
        another["data"][0]["items"][-1].update(completedAtMs=6000)
        (self.root / "other-page.json").write_text(json.dumps(another))
        index["pages"].append(dict(index["pages"][0], file="other-page.json"))
        (self.root / "A.json").write_text(json.dumps(index))
        row = self.audit()
        self.assertFalse(row["delivery_confirmed"])
        self.assertIsNone(row["turns"][-1]["revision"])
        self.assertEqual(row["pending"], ["items"])
        self.assertEqual(row["action"], "RECOVER")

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
        # No occurrence from 1.0.0 means there is no timing witness at
        # all. It used to activate 'items' and turn N into a false failure.
        for version, pending, confirmed in (("0.172.0-alpha.2", ["size", "items"], False),
                                            ("0.180.0", ["items"], True),
                                            ("1.0.0", ["size", "items"], False)):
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
                    self.assertEqual(case["active"], ["size"] if confirmed else [])
                    self.assertEqual(case["verdicts"], dict.fromkeys("DN", "UNKNOWN"))
                    self.assertEqual(case["action"], "RECOVER")
                    reason = "cannot be ordered" if version == "1.0.0" else "after the delivery response"
                    self.assertIn("items user instruction at B " + reason, " ".join(case["gaps"]))
                    if version == "1.0.0":
                        self.assertNotIn("timing_only", case["turns"][-1])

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

    def cross_turn_request(self, when=5500, *, end=6000, conflict=True):
        self.entry["at"] = "1970-01-01T00:00:06Z"
        self.entry["requirements"] = [
            {"id": "items", "from": "B", "approved": True, "field": "items",
             "check": "integer_equals", "value": 3}]
        self.page("B", "items=3", when, end=when + 100)
        self.page("A", "size=1", 3500, answer=4800, end=end)
        self.modify_turn("A", lambda t: t.update(startedAtMs=3000))
        if conflict:
            self.modify_turn("A", lambda t: t["items"][-1].update(completedAt=3))

    def test_contradictory_reply_cannot_promote_a_later_demand_on_turn_close(self):
        for end in (None, 6000):
            for conflict in (False, True):
                with self.subTest(end=end, conflict=conflict):
                    self.cross_turn_request(end=end, conflict=conflict)
                    case = self.audit()
                    self.assertEqual(case["delivery_confirmed"], not conflict)
                    self.assertEqual((case["active"], case["pending"], case["verdicts"], case["action"]),
                                     ([], ["items"], dict.fromkeys("DN", "UNKNOWN"), "RECOVER"))
                    self.assertFalse(case["checks"])
                    self.assertIn("cannot be ordered" if conflict else "after the delivery response",
                                  " ".join(case["gaps"]))

    def test_turn_start_remains_a_bound_even_with_multiple_inconsistent_replies(self):
        for extra in (False, True):
            for when in (2400, 2999, 3000, 3600, 3750, 5500, 6001):
                with self.subTest(extra=extra, when=when):
                    self.cross_turn_request(when)
                    if extra:
                        self.modify_turn("A", lambda t: t["items"].append(
                            dict(id="revision", type="agentMessage", text="Done", completedAtMs=3600)))
                    case = self.audit()
                    # A second, reliably dated answer also supplies a lower
                    # bound for the last reply, even if its identity is lost.
                    earlier = when < (3600 if extra else 3000)
                    self.assertFalse(case["delivery_confirmed"])
                    self.assertEqual(case["active"], ["items"] if earlier else [])
                    self.assertEqual(case["pending"], [] if earlier else ["items"])
                    self.assertEqual(case["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if earlier else "UNKNOWN"})
                    self.assertEqual(case["action"], "FIX" if earlier else "RECOVER")

    def test_pending_demand_does_not_mask_a_real_failure_or_reverse_a_waiver(self):
        self.cross_turn_request()
        self.modify_turn("A", lambda t: t["items"][0]["content"][0].update(text="size=2 old=1"))
        self.modify_turn("B", lambda t: t["items"][0]["content"][0].update(text="withdraw old. items=3"))
        self.entry["requirements"] += [
            {"id": "actual", "from": "A", "field": "size", "approved": True,
             "check": "integer_equals", "value": 2},
            {"id": "old", "from": "A", "until": "B", "field": "old", "approved": True,
             "check": "integer_equals", "value": 1}]
        observations = self.entry["observations"]
        for stages in ("DN", "N", "D", ""):
            with self.subTest(stages=stages):
                self.entry["observations"] = {s: observations[s] for s in stages}
                row = self.audit()
                self.assertEqual(row["action"], "FIX" if "N" in stages else "RECOVER")
                self.assertEqual(row["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if "N" in stages else "UNCHECKED"})
                self.assertEqual(row["active"], ["actual"])
                self.assertEqual(row["pending"], ["items"])
                self.assertEqual([w["id"] for w in row["withdrawn"]], ["old"])
                self.assertEqual({c["requirement"] for c in row["checks"]}, {"actual"})

    def test_unordered_demand_blocks_preview_and_confirmation(self):
        self.cross_turn_request()
        common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        listing = invoke(self.root, "prepare", "list", *common, "--format", "json")
        self.assertEqual(listing.returncode, 0, listing.stderr)
        support, source = json.loads(listing.stdout)["turns"]
        oid = self.entry["versions"]["D"]["id"]
        draft = invoke(self.root, "prepare", "draft", *common, "--turn", support["token"],
                       "--turn", source["token"], "--expect", "U1", "items", "3",
                       "--map", "D=" + oid, "--map", "N=" + oid, "--out", "draft.json")
        self.assertEqual(draft.returncode, 0, draft.stderr)
        path = self.root / "draft.json"
        before = path.read_bytes()
        self.assertFalse(json.loads(before)["entries"][0]["requirements"][0]["approved"])
        approve = ("prepare", "approve", *common, "--input", path)
        preview = invoke(self.root, *approve, "--format", "json")
        receipt = json.loads(preview.stdout)["confirmation"] if preview.returncode == 0 else "stale"
        confirm = invoke(self.root, *approve, "--confirm", receipt, "--out", "approved.json")
        for stage, result in (("preview", preview), ("confirm", confirm)):
            with self.subTest(stage=stage):
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("clause 1 needs review", result.stderr)
                self.assertNotIn("items=3", result.stderr)
                self.assertFalse(result.stdout)
        self.assertFalse((self.root / "approved.json").exists())
        self.assertEqual(path.read_bytes(), before)

    def test_turn_end_convention_is_visible_before_approving_an_undated_reply(self):
        # An intact legacy export can use a human-confirmed turn end. It
        # cannot tell the operator when the final message was actually sent.
        for when in (2400, 5500):
            with self.subTest(when=when):
                self.cross_turn_request(when, conflict=False)
                self.modify_turn("A", lambda t: t["items"][-1].pop("completedAtMs"))
                case = self.audit()
                self.assertTrue(case["delivery_confirmed"])
                self.assertEqual(case["active"], ["items"])
                self.assertEqual(case["verdicts"], dict.fromkeys("DN", "FAIL"))
                common = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
                draft = f"legacy-{when}.json"
                proposed = invoke(self.root, "prepare", "draft", *common, "--all-turns",
                                  "--expect", "U1", "items", "3", "--out", draft)
                self.assertEqual(proposed.returncode, 0, proposed.stderr)
                preview = invoke(self.root, "prepare", "approve", *common, "--input", draft, "--format", "json")
                self.assertEqual(preview.returncode, 0, preview.stderr)
                for data in (case, json.loads(preview.stdout)):
                    notices = [g for g in data["gaps"] if "turn end" in g]
                    self.assertEqual(len(notices), int(when == 5500))
                    if notices:
                        self.assertIn("verify", notices[0])
                        self.assertNotIn("items=3", notices[0])

    def test_turn_end_convention_requires_a_turn_closed_by_handoff(self):
        for end in (None, 6000, 7000):
            for replies in (0, 1, 2, 3):
                for when in (2400, 5500):
                    with self.subTest(end=end, replies=replies, when=when):
                        self.cross_turn_request(when, end=end, conflict=False)

                        def undated(turn):
                            turn["items"][1:] = [dict(id=f"reply-{n}", type="agentMessage", text="Update")
                                                for n in range(replies)]

                        self.modify_turn("A", undated)
                        row = self.audit()
                        active = when < 3000 or end == 6000
                        self.assertEqual(row["delivery_confirmed"], bool(replies and end == 6000))
                        self.assertEqual(row["active"], ["items"] if active else [])
                        self.assertEqual(row["pending"], [] if active else ["items"])
                        self.assertEqual(row["action"], "FIX" if active else "RECOVER")
                        self.assertEqual(any("relies on the turn end" in g for g in row["gaps"]),
                                         when > 3000 and end == 6000)

    def test_reply_only_after_handoff_cannot_authorize_a_demand_inside_the_turn(self):
        self.cross_turn_request(end=7000, conflict=False)
        self.modify_turn("A", lambda t: t["items"][-1].update(completedAtMs=6200))
        row = self.audit()
        self.assertFalse(row["delivery_confirmed"])
        self.assertEqual(row["pending"], ["items"])
        self.assertEqual(row["action"], "RECOVER")

    def test_undated_replies_spanning_handoff_cannot_ignore_local_order(self):
        for count in (1, 2, 3):
            for position in range(count + 1):
                for end in (None, 6000, 7000):
                    with self.subTest(count=count, position=position, end=end):
                        self.cross_turn_request(end=end, conflict=False)
                        self.entry["requirements"][0]["from"] = "A"

                        def place_request(turn):
                            prompt = turn["items"][0]
                            prompt.update(completedAtMs=5500, content=[dict(type="text", text="items=3")])
                            turn["items"] = [dict(id=f"reply-{n}", type="agentMessage", text="Done")
                                             for n in range(count)]
                            turn["items"].insert(position, prompt)

                        self.modify_turn("A", place_request)
                        row = self.audit()
                        # A closed, intact turn identifies the last reply.
                        # Otherwise the request must precede every candidate.
                        applies = position < count if end == 6000 else position == 0
                        self.assertEqual(row["delivery_confirmed"], end == 6000)
                        self.assertEqual(row["pending"], [] if applies else ["items"])
                        self.assertEqual(row["action"], "FIX" if applies else "RECOVER")

    def test_legacy_turn_end_uses_known_fractions_within_a_coarse_second(self):
        for stamp in (6000, 6001):
            with self.subTest(stamp=stamp):
                self.cross_turn_request(end=None, conflict=False)

                def closed(turn):
                    turn["completedAt"] = 6
                    turn["items"][-1].pop("completedAtMs")
                    turn["items"].append(dict(id="note", type="agentMessage", phase="commentary",
                                              text="Progress", completedAtMs=stamp))

                self.modify_turn("A", closed)
                row = self.audit()
                self.assertEqual(row["delivery_confirmed"], stamp == 6000)
                self.assertEqual(row["pending"], [] if stamp == 6000 else ["items"])
                self.assertEqual(row["action"], "FIX" if stamp == 6000 else "RECOVER")

    def test_removing_future_content_cannot_move_the_candidate_turn_end(self):
        # Listing and approval see the same turn. Omitting the later payload
        # at D must not erase its subsecond constraint on a coarse turn end.
        for item in (dict(type="agentMessage", phase="final_answer", text="Done"),
                     dict(type="agentMessage", phase="commentary", text="Note"),
                     dict(type="fileChange", changes=[dict(path="sample")], status="completed"),
                     dict(type="commandExecution", command="recorded", status="completed", exitCode=0)):
            for when in (2400, 5500):
                with self.subTest(item=item, when=when):
                    self.cross_turn_request(when, end=None, conflict=False)

                    def coarse(turn):
                        turn["completedAt"] = 6
                        turn["items"][-1] = dict(item, id="later", completedAtMs=6500)

                    self.modify_turn("A", coarse)
                    row = self.audit()
                    self.assertFalse(row["delivery_confirmed"])
                    self.assertEqual(row["turns"][-1]["excluded_positions"], [2])
                    self.assertEqual(row["pending"], [] if when < 3000 else ["items"])
                    self.assertEqual(row["action"], "FIX" if when < 3000 else "RECOVER")
                    self.assertNotIn("relies on the turn end", " ".join(row["gaps"]))

    def test_incomplete_or_inconsistent_source_end_is_not_a_reply_time(self):
        for damage in ("end", "turn", "answer", "page"):
            with self.subTest(damage=damage):
                self.cross_turn_request(conflict=False)
                if damage == "end":
                    self.modify_turn("A", lambda t: t.update(completedAt=4))
                elif damage == "answer":
                    self.modify_turn("A", lambda t: t["items"][-1].update(
                        truncated=True, completedAtMs=None))
                else:
                    self.modify_turn("A", lambda t: t["items"].pop())
                    path = self.root / "A-page.json"
                    page = json.loads(path.read_text())
                    target = page if damage == "page" else page["data"][0]
                    target["truncated"] = True
                    path.write_text(json.dumps(page))
                row = self.audit()
                self.assertFalse(row["delivery_confirmed"])
                self.assertEqual(row["pending"], ["items"])
                self.assertEqual(row["action"], "RECOVER")

    def test_last_reply_cannot_precede_an_independently_dated_answer(self):
        for last in ({"completedAt": 5}, {"startedAtMs": 5100}, {}):
            for when in (5500, 5800, 5900):
                with self.subTest(last=last, when=when):
                    self.cross_turn_request(when, conflict=False)
                    def answers(t):
                        t["items"][-1]["completedAtMs"] = 5800
                        t["items"].append(dict(id="last", type="agentMessage", text="Finished", **last))
                    self.modify_turn("A", answers)
                    case = self.audit()
                    self.assertTrue(case["delivery_confirmed"])
                    self.assertEqual(case["pending"], [] if when < 5800 else ["items"])
                    self.assertEqual(case["verdicts"], dict.fromkeys("DN", "FAIL" if when < 5800 else "UNKNOWN"))

    def test_later_local_message_cannot_become_an_instruction_when_reply_clock_breaks(self):
        self.cross_turn_request()
        self.entry["requirements"][0]["from"] = "A"
        def move_request(turn):
            turn["items"].reverse()
            turn["items"][1].update(completedAtMs=5500, content=[dict(type="text", text="items=3")])
        self.modify_turn("A", move_request)
        row = self.audit()
        self.assertEqual(row["pending"], ["items"])
        self.assertEqual(row["verdicts"], dict.fromkeys("DN", "UNKNOWN"))

    def test_old_approval_and_imports_cannot_restore_a_late_rule(self):
        # Recreate the old prepared envelope. The new preview must refuse
        # this clause, but existing receipts must still be readable.
        from stillonpar.prepare_bindings import PREPARED, approval, digest
        self.cross_turn_request()
        manual = self.audit()
        for ref, actual in zip(self.entry["turns"], manual["turns"]):
            ref.update(revision=actual["revision"], branch=actual["branch"],
                       source_version="codex-cli 0.172.0-alpha.2")
        self.entry["observations"] = {}
        self.entry["approval"] = approval(self.entry)
        original = dict(format="review-1", preparation=PREPARED, entries=[self.entry])
        path = self.root / "legacy.json"
        path.write_text(json.dumps(original))
        before = digest(original)
        common = ("--repo", "repo", "--input", path)
        p = invoke(self.root, "prepare", "template", *common, "--out", "requests.json")
        self.assertEqual(p.returncode, 0, p.stderr)
        batch = []
        for stage in "DN":
            raw = self.root / (stage + ".json")
            raw.write_text('{"items":2}')
            batch.extend(("--result", self.entry["id"], stage, self.entry["versions"][stage]["id"], raw))
        p = invoke(self.root, "prepare", "observe", *common, "--observations", "requests.json",
                   *batch, "--checker", "fixture-1", "--environment", "offline", "--out", "ready.json")
        self.assertEqual(p.returncode, 0, p.stderr)
        scope = ("--repo", "repo", "--index", "A.json", "--index", "B.json")
        args = ("audit", *scope, "--input", "ready.json")
        report = invoke(self.root, *args, "--format", "json")
        self.assertEqual(report.returncode, 0, report.stderr)
        case, = json.loads(report.stdout)["cases"]
        for key in ("verdicts", "action", "active", "pending", "delivery_confirmed"):
            self.assertEqual(case[key], manual[key])
        self.assertEqual(case["action"], "RECOVER")
        self.assertEqual(case["pending"], ["items"])
        self.assertIn("N", case["observations"])
        self.assertNotIn("D", case["observations"])
        self.assertIn("RECOVER  delivery  D=UNKNOWN  N=UNKNOWN", invoke(self.root, *args).stdout)
        html = invoke(self.root, *args, "--format", "html")
        for key in ('data-result="RECOVER"', 'data-d="UNKNOWN"', 'data-n="UNKNOWN"'):
            self.assertIn(key, html.stdout)
        link = invoke(self.root, "review", "prepare", *scope, "--audit", "ready.json",
                      "--entry", self.entry["id"], "--file", "sample.txt", "--out", "link.json")
        self.assertEqual(link.returncode, 2)
        self.assertIn("confirmed delivery response", link.stderr)
        self.assertFalse((self.root / "link.json").exists())
        self.assertEqual(digest(json.loads(path.read_text())), before)
        # Changing a pinned page, even to repair its clock, cannot silently
        # authorize the old demand. A fresh selection can use the new copy.
        ready = (self.root / "ready.json").read_bytes()
        old_page = (self.root / "A-page.json").read_bytes()
        index = json.loads((self.root / "A.json").read_text())
        (self.root / "alt.json").write_text(json.dumps(dict(index, source="codex-cli 0.180.0")))
        for name in (None, "alt.json", "A.json"):
            with self.subTest(index=name):
                if name == "A.json":
                    self.modify_turn("A", lambda t: t["items"][-1].pop("completedAt"))
                indices = ("--index", "B.json") + (("--index", name) if name else ())
                summary = invoke(self.root, "audit", "--repo", "repo", "--input", "ready.json",
                                 *indices, "--format", "json")
                self.assertEqual(summary.returncode, 0, summary.stderr)
                unresolved, = json.loads(summary.stdout)["cases"]
                self.assertIsNone(unresolved["turns"][-1]["revision"])
                for key in ("verdicts", "action", "active", "pending", "delivery_confirmed"):
                    self.assertEqual(unresolved[key], case[key])
                self.assertEqual(unresolved["observations"], case["observations"])
                self.assertEqual((self.root / "ready.json").read_bytes(), ready)
        (self.root / "A-page.json").write_bytes(old_page)
        self.assertEqual(invoke(self.root, *args, "--format", "json").stdout, report.stdout)

    def test_explicit_unresolved_source_is_different_from_no_declared_response(self):
        self.cross_turn_request(when=2400)
        self.assertEqual(self.audit()["action"], "FIX")
        self.entry["turns"][-1]["turn"] = "unresolved"
        gap = self.audit()
        self.assertEqual(gap["pending"], ["items"])
        self.assertFalse(gap["active"])
        self.assertIn("cannot be ordered", " ".join(gap["gaps"]))
        self.assertEqual(gap["verdicts"], dict.fromkeys("DN", "UNKNOWN"))
        self.entry.pop("source")
        current = self.audit()
        self.assertEqual(current["active"], ["items"])
        self.assertEqual(current["verdicts"], {"D": "UNKNOWN", "N": "FAIL"})

    def test_bad_rollout_clock_cannot_promote_a_cross_session_demand(self):
        self.cross_turn_request()
        def rollout(thread, times):
            rows = [dict(type="session_meta", payload=dict(id=thread, cli_version="0.180.0"))]
            for time, event in times:
                row = dict(type="event_msg", timestamp=f"1970-01-01T00:00:{time}", payload=event)
                rows.append(row)
            (self.root / f"{thread}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        rollout("B", [("02Z", dict(type="task_started", turn_id="one")),
                      ("05.500001Z", dict(type="user_message", message="items=3")),
                      ("05.601Z", dict(type="task_complete", turn_id="one"))])
        for stamp in ("04.800001Z", "04.8000001Z", "04.800+00:60", "05.500001Z", "05.500002Z"):
            with self.subTest(stamp=stamp):
                rollout("A", [("03Z", dict(type="task_started", turn_id="one")),
                              ("03.5Z", dict(type="user_message", message="Count items.")),
                              (stamp, dict(type="agent_message", message="Done", phase="final_answer")),
                              ("06Z", dict(type="task_complete", turn_id="one"))])
                case = self.audit("jsonl")
                before = stamp == "05.500002Z"
                self.assertEqual(case["delivery_confirmed"], stamp not in ("04.8000001Z", "04.800+00:60"))
                self.assertEqual(case["action"], "FIX" if before else "RECOVER")
                self.assertEqual(case["pending"], [] if before else ["items"])

    def test_a_disputed_source_start_cannot_erase_a_visible_cutoff(self):
        import hashlib
        for copy in ("full", "summary", "truncated"):
            for start in (1000, 6000, 6001):
                with self.subTest(copy=copy, start=start):
                    self.cross_turn_request(end=4900, conflict=False)
                    self.modify_turn("B", lambda t: t.update(startedAtMs=0))
                    self.modify_turn("A", lambda t: t.update(startedAt=1, startedAtMs=start))
                    page = self.root / "A-page.json"
                    raw = json.loads(page.read_text())
                    payload = json.dumps(raw["data"][0], sort_keys=True, separators=(",", ":"))
                    self.entry["turns"][-1].update(revision=hashlib.sha256(payload.encode()).hexdigest(),
                                                   source_version="codex-cli 0.172.0-alpha.2", branch=None)
                    if copy == "summary":
                        path = self.root / "A.json"
                        index = json.loads(path.read_text())
                        index["pages"][0]["params"]["itemsView"] = "summary"
                        path.write_text(json.dumps(index))
                    elif copy == "truncated":
                        page.write_text(json.dumps(dict(raw, truncated=True)))
                    row = self.audit()
                    self.assertEqual(row["delivery_confirmed"], copy == "full" and start == 1000)
                    self.assertEqual(row["pending"], ["items"])
                    self.assertEqual(row["verdicts"], dict.fromkeys("DN", "UNKNOWN"))
                    self.assertEqual(row["action"], "RECOVER")

    def test_broken_end_retains_only_independently_earlier_instructions(self):
        for end in ({"completedAt": 5}, {"completedAtMs": 2700}):
            for when in (2400, 5500):
                with self.subTest(end=end, when=when):
                    self.cross_turn_request(when, conflict=False)
                    self.modify_turn("A", lambda t: t.update(end))
                    row = self.audit()
                    self.assertFalse(row["delivery_confirmed"])
                    self.assertEqual(row["active"], ["items"] if when == 2400 else [])
                    self.assertEqual(row["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when == 2400 else "UNKNOWN"})

    def test_damaged_turn_keeps_all_clock_objections_in_partial_and_ambiguous_copies(self):
        self.cross_turn_request(conflict=False)
        self.entry["turns"][-1]["source_version"] = "codex-cli 0.172.0-alpha.2"
        index = json.loads((self.root / "A.json").read_text())
        for end in (5, 7):
            self.modify_turn("A", lambda t: t.update(completedAt=end))
            self.modify_turn("A", lambda t: t["items"][0].update(completedAtMs=2200))
            page = f"page-{end}.json"
            (self.root / page).write_bytes((self.root / "A-page.json").read_bytes())
            for view in ("summary", "full"):
                index["pages"][0].update(file=page)
                index["pages"][0]["params"]["itemsView"] = view
                (self.root / f"{view}-{end}.json").write_text(json.dumps(index))
        # A user clock at 2.2 s contradicts the disputed turn's 3 s lower
        # bound. The page can constrain time but cannot supply approved text.
        self.entry["requirements"].append(dict(id="size", approved=True, field="size",
                                               check="integer_equals", value=2, **{"from": "A"}))
        (self.root / "review.json").write_text(json.dumps(dict(format="review-1", entries=[self.entry])))
        for when in (2100, 2400, 3200):
            self.page("B", "items=3", when, end=when + 100)
            for copies in (("full-5",), ("full-7",), ("summary-5",), ("full-5", "full-7"),
                           ("full-7", "full-5"), ("summary-5", "full-7")):
                with self.subTest(copies=copies, when=when):
                    indices = [arg for name in copies for arg in ("--index", name + ".json")]
                    result = invoke(self.root, "audit", "--repo", "repo", "--input", "review.json",
                                    "--index", "B.json", *indices, "--format", "json")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    row, = json.loads(result.stdout)["cases"]
                    self.assertFalse(row["delivery_confirmed"])
                    self.assertEqual(row["active"], ["items"] if when < 2200 else [])
                    self.assertEqual(row["pending"], ["size"] if when < 2200 else ["items", "size"])
                    self.assertEqual(row["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if when < 2200 else "UNKNOWN"})
                    self.assertEqual(row["action"], "FIX" if when < 2200 else "RECOVER")

    def test_local_order_cannot_override_contrary_completion_times(self):
        for conflict in (True, False):
            for when in (3500, 5500):
                with self.subTest(conflict=conflict, when=when):
                    self.cross_turn_request(conflict=conflict)
                    self.entry["requirements"][0]["from"] = "A"
                    self.modify_turn("A", lambda t: t["items"][0].update(
                        completedAtMs=when, content=[dict(type="text", text="items=3")]))
                    row = self.audit()
                    self.assertEqual(row["pending"], ["items"] if when > 4800 else [])
                    self.assertEqual(row["action"], "RECOVER" if when > 4800 else "FIX")

    def test_consistent_local_request_before_disputed_final_replies_remains_checkable(self):
        self.cross_turn_request()
        self.entry["requirements"].append({"id": "local", "from": "A", "approved": True,
                                           "field": "size", "check": "integer_equals", "value": 2})
        for times in ((4800,), (4900,), (4800, 4900), (4900, 4800)):
            for position in range(len(times) + 1):
                with self.subTest(times=times, position=position):
                    self.page("A", "size=2", 3500, answer=4800, end=6000)
                    def damage(t):
                        t["startedAtMs"] = 3000
                        user, answer = t["items"]
                        t["items"] = [dict(answer, id=f"reply-{ms}", completedAt=5, completedAtMs=ms)
                                      for ms in times]
                        t["items"].insert(position, user)
                    self.modify_turn("A", damage)
                    row = self.audit()
                    self.assertFalse(row["delivery_confirmed"])
                    self.assertEqual(row["pending"], ["items"] if position == 0 else ["items", "local"])
                    self.assertEqual(row["verdicts"], {"D": "UNKNOWN", "N": "FAIL" if position == 0 else "UNKNOWN"})
                    self.assertEqual(row["action"], "FIX" if position == 0 else "RECOVER")
                    if position == 0:
                        self.entry["requirements"][-1]["until"] = "B"
                        self.modify_turn("B", lambda t: t["items"][0]["content"][0].update(
                            text="withdraw size and request items=3"))
                        waived = self.audit()
                        self.assertEqual([w["id"] for w in waived["withdrawn"]], ["local"])
                        self.assertEqual(waived["pending"], ["items"])
                        self.assertEqual(waived["action"], "RECOVER")
                        self.entry["requirements"][-1].pop("until")

    def test_ambiguous_source_versions_do_not_erase_a_reply_boundary(self):
        self.cross_turn_request(conflict=False)
        pin = self.audit()["turns"][-1]["revision"]
        for view, other in (("full", "full"), ("summary", "summary"), ("full", "summary"), ("summary", "full")):
            self.entry["turns"][-1] = dict(id="A", thread="A", turn="one")
            if "summary" in (view, other):
                self.entry["turns"][-1]["source_version"] = "codex-cli 0.172.0-alpha.2"
            index = json.loads((self.root / "A.json").read_text())
            index["pages"][0]["params"]["itemsView"] = view
            (self.root / "A.json").write_text(json.dumps(index))
            index["pages"][0]["file"] = "other-page.json"
            index["pages"][0]["params"]["itemsView"] = other
            (self.root / "other.json").write_text(json.dumps(index))
            second = json.loads((self.root / "A-page.json").read_text())
            second["data"][0]["items"][-1].update(completedAtMs=4400)
            (self.root / "other-page.json").write_text(json.dumps(second))
            for when in (2400, 4300, 4400, 4650, 5500):
                self.page("B", "items=3", when, end=when + 100)
                data = {"format": "review-1", "entries": [self.entry]}
                for order in (("A", "other"), ("other", "A")):
                    with self.subTest(view=view, other=other, when=when, order=order):
                        (self.root / "review.json").write_text(json.dumps(data))
                        result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                                        "--index", order[0] + ".json", "--index", order[1] + ".json",
                                        "--index", "B.json", "--format", "json")
                        self.assertEqual(result.returncode, 0, result.stderr)
                        case, = json.loads(result.stdout)["cases"]
                        self.assertFalse(case["delivery_confirmed"])
                        self.assertIsNone(case["turns"][-1]["revision"])
                        self.assertEqual(case["pending"], ["items"] if when >= 4400 else [])
                        self.assertEqual(case["verdicts"], {"D": "UNKNOWN",
                                                            "N": "FAIL" if when < 4400 else "UNKNOWN"})
                        self.assertEqual(case["action"], "FIX" if when < 4400 else "RECOVER")
            # Explicitly pinning the later reply restores a definite order.
            self.entry["turns"][-1]["revision"] = pin
            self.page("B", "items=3", 4650, end=4700)
            (self.root / "review.json").write_text(json.dumps(data))
            result = invoke(self.root, "audit", "--input", "review.json", "--repo", "repo",
                            "--index", "A.json", "--index", "other.json", "--index", "B.json", "--format", "json")
            self.assertEqual(result.returncode, 0, result.stderr)
            case, = json.loads(result.stdout)["cases"]
            self.assertEqual(case["verdicts"], {"D": "UNKNOWN" if view == "summary" else "FAIL", "N": "FAIL"})
