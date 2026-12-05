"""The count (council.py) on plain ballots, and whole runs of the command line through seats that are a stand-in program.

The stand-in is a real command in a real seats file, so the seat layer runs as it does for a model: it reads the prompt the way
its seat is configured (standard input, an argument, or a file), logs the call, and answers, fails or sleeps as a plan file
says. A plan key is `<seat>:<model>:<stage>` or `<seat>:<stage>`; a seat with no key fails. No model is called here.
"""
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "council" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import council  # noqa: E402
import seats as seat_layer  # noqa: E402

STAND_IN = '''import json, os, sys, time
from pathlib import Path
seat, model, how, where = sys.argv[1:5]
prompt = sys.stdin.read() if how == "stdin" else Path(where).read_text() if how == "file" else where
stage = "rank" if "Rank every" in prompt else "answer" if "Answer the question" in prompt else "check"
with open(os.environ["STAND_IN_LOG"], "a") as log:
    log.write(json.dumps({"seat": seat, "model": model, "stage": stage, "prompt": prompt, "empty_folder": os.listdir(".") == []}) + "\\n")
plan = json.loads(Path(os.environ["STAND_IN_PLAN"]).read_text())
reply = plan.get(f"{seat}:{model}:{stage}", plan.get(f"{seat}:{stage}"))
if reply is None:
    sys.exit("usage limit reached")
if isinstance(reply, dict) and "sleep" in reply:
    time.sleep(reply["sleep"])
text = json.dumps(reply)
if len(sys.argv) > 5:
    Path(sys.argv[5]).write_text(text)
else:
    print("Here is my answer:\\n```json\\n" + text + "\\n```")
'''
OPTIONS = {"cron": "A cron line", "queue": "A job on the queue", "timer": "A systemd timer"}


def ballot(*ranking):
    return {"ranking": list(ranking), "reason": "because"}


class TallyTest(unittest.TestCase):
    def test_rows_go_by_mean_position_and_the_first_is_the_winner(self):
        rows, winner, tied = council.tally({"a": ["x", "y", "z"], "b": ["x", "z", "y"], "c": ["y", "x", "z"]}, ["x", "y", "z"])
        self.assertEqual([row["id"] for row in rows], ["x", "y", "z"])
        self.assertEqual(rows[0], {"id": "x", "mean_position": 1.333, "first": 2, "ballots": 3})
        self.assertEqual((winner, tied), ("x", []))

    def test_first_place_votes_break_a_level_mean(self):
        ballots = {"a": ["x", "z", "y"], "b": ["x", "y", "z"], "c": ["y", "z", "x"], "d": ["z", "y", "x"]}
        rows, winner, tied = council.tally(ballots, ["y", "x", "z"])
        self.assertEqual([(row["id"], row["mean_position"], row["first"]) for row in rows], [("x", 2.0, 2), ("y", 2.0, 1), ("z", 2.0, 1)])
        self.assertEqual((winner, tied), ("x", []))

    def test_options_level_on_both_counts_have_no_winner(self):
        rows, winner, tied = council.tally({"a": ["x", "y"], "b": ["y", "x"]}, ["y", "x"])
        self.assertIsNone(winner)
        self.assertEqual(tied, ["y", "x"])  # the caller's order, never a pick
        self.assertEqual([row["id"] for row in rows], ["y", "x"])

    def test_a_ballot_may_leave_an_id_out_and_an_unranked_id_goes_last(self):
        rows, winner, _ = council.tally({"a": ["B", "C"], "b": ["C", "A"], "c": ["A", "B"]}, ["A", "B", "C", "D"])
        self.assertEqual([row["ballots"] for row in rows], [2, 2, 2, 0])
        self.assertEqual(rows[-1], {"id": "D", "mean_position": None, "first": 0, "ballots": 0})
        self.assertIsNone(winner)

    def test_each_seat_sees_its_own_rotation(self):
        ids = ["x", "y", "z"]
        self.assertEqual([council.shown(ids, place) for place in range(4)],
                         [["x", "y", "z"], ["y", "z", "x"], ["z", "x", "y"], ["x", "y", "z"]])

    def test_a_ballot_is_each_shown_id_exactly_once(self):
        check = council.ballot_problem(["x", "y"])
        self.assertIsNone(check(ballot("y", "x")))
        for bad in (ballot("x"), ballot("x", "x"), ballot("x", "y", "z"), {"ranking": "x, y"}, ["x", "y"]):
            self.assertIn("exactly once", check(bad))


class RunTest(unittest.TestCase):
    """Whole runs of `council.main` with three stand-in seats: `one` reads standard input, `two` takes the prompt as an argument,
    `three` reads a prompt file and writes an answer file. Each has a first model `m1` and a fallback `m2`."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        stand_in = self.root / "stand_in.py"
        stand_in.write_text(STAND_IN, encoding="utf-8")
        base = [sys.executable, str(stand_in)]
        self.seats_file = self.root / "seats.json"
        self.write_seats({
            "one": {"command": [*base, "one", "{model}", "stdin", "-"], "stdin": True, "models": ["m1", "m2"]},
            "two": {"command": [*base, "two", "{model}", "arg", "{prompt}"], "models": ["m1", "m2"]},
            "three": {"command": [*base, "three", "{model}", "file", "{prompt_file}", "{answer_file}"], "models": ["m1", "m2"]}})
        self.plan, self.log, self.receipts = self.root / "plan.json", self.root / "calls.jsonl", self.root / "receipts"
        self.log.write_text("")
        (self.root / "q.txt").write_text("How should the nightly job be scheduled?\n", encoding="utf-8")
        patch = mock.patch.dict(os.environ, {"STAND_IN_PLAN": str(self.plan), "STAND_IN_LOG": str(self.log),
                                             "COUNCIL_SEATS_FILE": str(self.seats_file), "COUNCIL_RECEIPTS_DIR": str(self.receipts)})
        patch.start()
        self.addCleanup(patch.stop)

    def write_seats(self, seats):
        self.seats_file.write_text(json.dumps({"seats": seats}), encoding="utf-8")

    def play(self, **plan):
        self.plan.write_text(json.dumps({key.replace("__", ":"): value for key, value in plan.items()}))

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def run_council(self, *arguments, options=OPTIONS):
        out, err = io.StringIO(), io.StringIO()
        pairs = [part for name, text in (options or {}).items() for part in ("--option", f"{name}={text}")]
        with redirect_stdout(out), redirect_stderr(err):
            code = council.main(["--question-file", str(self.root / "q.txt"), *pairs, *arguments])
        return code, (json.loads(out.getvalue()) if code == 0 else None), err.getvalue()

    def test_every_seat_ranks_alone_in_an_empty_folder_and_the_count_names_the_winner(self):
        self.play(one__rank=ballot("queue", "cron", "timer"), two__rank=ballot("queue", "timer", "cron"),
                  three__rank=ballot("cron", "queue", "timer"))
        code, result, _ = self.run_council()
        self.assertEqual(code, 0)
        self.assertEqual((result["mode"], result["winner"], result["tied"]), ("rank", "queue", []))
        self.assertEqual(result["agreement"], "2 of 3 ballots put queue first")
        self.assertEqual([row["id"] for row in result["order"]], ["queue", "cron", "timer"])
        self.assertEqual([(row["seat"], row["model"], row["fallback_from"]) for row in result["ballots"]],
                         [("one", "m1", []), ("two", "m1", []), ("three", "m1", [])])
        calls = self.calls()
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call["empty_folder"] for call in calls))
        self.assertTrue(all("How should the nightly job be scheduled?" in call["prompt"] for call in calls))

    def test_each_seat_is_shown_the_options_in_its_own_order(self):
        self.play(one__rank=ballot("queue", "cron", "timer"), two__rank=ballot("queue", "timer", "cron"),
                  three__rank=ballot("cron", "queue", "timer"))
        self.run_council()
        tails = {call["seat"]: call["prompt"].rsplit("exactly once: ", 1)[1] for call in self.calls()}
        self.assertEqual(tails, {"one": "cron, queue, timer", "two": "queue, timer, cron", "three": "timer, cron, queue"})

    def test_the_context_reaches_every_seat(self):
        (self.root / "facts.txt").write_text("The job takes 40 minutes.\n", encoding="utf-8")
        self.play(one__rank=ballot("queue", "cron", "timer"), two__rank=ballot("queue", "timer", "cron"),
                  three__rank=ballot("cron", "queue", "timer"))
        self.run_council("--context-file", str(self.root / "facts.txt"))
        self.assertTrue(all("CONTEXT\nThe job takes 40 minutes." in call["prompt"] for call in self.calls()))

    def test_a_failed_model_and_a_bad_ballot_move_the_seat_to_its_next_model(self):
        self.play(one__m2__rank=ballot("queue", "cron", "timer"),  # m1 has no plan: it fails
                  two__m1__rank=ballot("queue", "queue", "cron"), two__m2__rank=ballot("queue", "timer", "cron"),
                  three__rank=ballot("cron", "queue", "timer"))
        code, result, _ = self.run_council()
        self.assertEqual(code, 0)
        rows = {row["seat"]: row for row in result["ballots"]}
        self.assertEqual((rows["one"]["model"], rows["two"]["model"], rows["three"]["model"]), ("m2", "m2", "m1"))
        self.assertIn("usage limit reached", rows["one"]["fallback_from"][0])
        self.assertIn("exactly once", rows["two"]["fallback_from"][0])

    def test_a_seat_with_no_model_left_is_listed_and_the_rest_still_count(self):
        self.play(two__rank=ballot("queue", "timer", "cron"), three__rank=ballot("queue", "cron", "timer"))
        code, result, _ = self.run_council()
        self.assertEqual(code, 0)
        self.assertIn("one m1", result["ballots"][0]["error"])
        self.assertIn("one m2", result["ballots"][0]["error"])
        self.assertEqual(result["agreement"], "2 of 2 ballots put queue first")

    def test_a_seat_that_timed_out_is_not_asked_again(self):
        self.play(one__rank={"sleep": 5}, two__rank=ballot("queue", "timer", "cron"), three__rank=ballot("queue", "cron", "timer"))
        code, result, _ = self.run_council("--timeout", "1")
        self.assertEqual(code, 0)
        self.assertIn("no answer in 1s", result["ballots"][0]["error"])
        self.assertEqual([call["model"] for call in self.calls() if call["seat"] == "one"], ["m1"])

    def test_fewer_than_two_ballots_is_exit_3_with_each_error(self):
        self.play(three__rank=ballot("queue", "cron", "timer"))
        code, _, err = self.run_council()
        self.assertEqual(code, 3)
        self.assertIn("fewer than 2 seats returned a ballot", err)
        self.assertIn("one m1", err)
        self.assertIn("two m2", err)

    def test_level_options_are_a_tie_with_no_winner(self):
        self.play(one__rank=ballot("cron", "queue"), two__rank=ballot("queue", "cron"))
        code, result, _ = self.run_council("--seats", "one,two", options={"cron": "A cron line", "queue": "A job"})
        self.assertEqual(code, 0)
        self.assertIsNone(result["winner"])
        self.assertEqual(result["tied"], ["cron", "queue"])
        self.assertEqual(result["agreement"], "no winner: cron, queue are level")

    def test_with_no_options_each_seat_answers_and_ranks_the_other_answers(self):
        self.play(one__answer={"answer": "Use the queue."}, two__answer={"answer": "Use cron."}, three__answer={"answer": "Use a timer."},
                  one__rank=ballot("B", "C"), two__rank=ballot("A", "C"), three__rank=ballot("A", "B"))
        code, result, _ = self.run_council(options=None)
        self.assertEqual(code, 0)
        self.assertEqual((result["mode"], result["winner"], result["winner_seat"], result["answer"]), ("answer", "A", "one", "Use the queue."))
        self.assertEqual(result["agreement"], "2 of 2 ballots put A first")  # seat one was not shown A, its own
        ranked = {call["seat"]: call["prompt"].rsplit("exactly once: ", 1)[1] for call in self.calls() if call["stage"] == "rank"}
        self.assertEqual(ranked, {"one": "B, C", "two": "C, A", "three": "A, B"})  # no seat is shown its own answer
        self.assertEqual(len(self.calls()), 6)

    def test_the_receipt_holds_the_question_and_the_verdict(self):
        self.play(one__rank=ballot("queue", "cron", "timer"), two__rank=ballot("queue", "timer", "cron"),
                  three__rank=ballot("cron", "queue", "timer"))
        _, result, _ = self.run_council()
        saved = json.loads(Path(result["receipt"]).read_text(encoding="utf-8"))
        self.assertEqual(Path(result["receipt"]).parent, self.receipts)
        self.assertEqual(saved["question"], "How should the nightly job be scheduled?")
        self.assertEqual((saved["winner"], saved["ballots"]), (result["winner"], result["ballots"]))

    def test_a_receipt_folder_that_cannot_be_written_keeps_the_verdict(self):
        self.receipts.write_text("a file where the folder should be")
        self.play(one__rank=ballot("queue", "cron", "timer"), two__rank=ballot("queue", "timer", "cron"),
                  three__rank=ballot("cron", "queue", "timer"))
        code, result, _ = self.run_council()
        self.assertEqual((code, result["winner"], result["receipt"]), (0, "queue", None))
        self.assertIn("Error", result["receipt_error"])

    def test_a_request_that_cannot_be_counted_is_exit_2_and_asks_no_seat(self):
        for arguments, options, message in (
                (["--option", "cron=again"], OPTIONS, "given twice"),
                (["--option", "no-equals-sign"], OPTIONS, "ID=TEXT"),
                ([], {"only": "one option"}, "at least two options"),
                ([], {"bad id": "text", "ok": "text"}, "option ids"),
                (["--seats", "one"], OPTIONS, "2 to 26 seats"),
                (["--seats", "one,nobody"], OPTIONS, "names from the seats file"),
                (["--seats-file", str(self.root / "missing.json")], OPTIONS, "no seats file")):
            code, _, err = self.run_council(*arguments, options=options)
            self.assertEqual(code, 2, arguments)
            self.assertIn(message, err)
        self.assertEqual(self.calls(), [])

    def test_check_asks_every_model_and_fails_when_a_seat_has_none(self):
        self.play(one__check={"ok": True}, two__m2__check={"ok": True}, three__check={"ok": True})
        out = io.StringIO()
        with redirect_stdout(out):
            code = council.main(["--check"])
        rows = [json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(code, 0)
        self.assertEqual([(row["seat"], row["model"], row["ok"]) for row in rows],
                         [("one", "m1", True), ("one", "m2", True), ("two", "m1", False), ("two", "m2", True),
                          ("three", "m1", True), ("three", "m2", True)])
        self.play(one__check={"ok": True}, three__check={"ok": True})
        with redirect_stdout(io.StringIO()):
            self.assertEqual(council.main(["--check"]), 3)


class SeatsFileTest(unittest.TestCase):
    def load(self, content):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "seats.json"
            path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
            return seat_layer.load(path)

    def test_a_seats_file_that_cannot_be_used_says_why(self):
        good = {"command": ["model-cli", "{prompt}"], "models": ["m"]}
        for content, message in (
                ("not json", "not a JSON object"),
                ({"seats": {}}, "no `seats` object"),
                ({"seats": {"bad name": good}}, "the name must be"),
                ({"seats": {"a": {**good, "command": "model-cli {prompt}"}}}, "`command` must be a list"),
                ({"seats": {"a": {**good, "models": []}}}, "`models` must be a list"),
                ({"seats": {"a": {"command": ["model-cli"], "models": ["m"]}}}, "one way"),
                ({"seats": {"a": {**good, "stdin": True}}}, "one way")):
            with self.assertRaises(seat_layer.ConfigError) as caught:
                self.load(content)
            self.assertIn(message, str(caught.exception))

    def test_a_command_that_does_not_exist_is_a_seat_error_not_a_crash(self):
        seat = {"command": ["no-such-model-cli", "{prompt}"], "models": ["m1", "m2"]}
        with self.assertRaises(seat_layer.CouncilError) as caught:
            seat_layer.seat_reply("ghost", seat, "hello", timeout=5)
        self.assertIn("ghost m1: FileNotFoundError", str(caught.exception))
        self.assertIn("ghost m2", str(caught.exception))

    def test_a_placeholder_inside_the_prompt_is_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "echo.py"
            script.write_text('import json, sys\nprint(json.dumps({"got": sys.argv[1]}))\n', encoding="utf-8")
            seat = {"command": [sys.executable, str(script), "{prompt}"], "models": ["m"]}
            reply = seat_layer.seat_reply("echo", seat, "keep {model} and {prompt_file} as written")
        self.assertEqual(reply["answer"], {"got": "keep {model} and {prompt_file} as written"})


if __name__ == "__main__":
    unittest.main()
