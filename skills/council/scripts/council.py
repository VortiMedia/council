#!/usr/bin/env python3
"""The council: one question to every seat, each seat alone, and the vote counted in code.

`rank(question, options, seats)`: every seat ranks the caller's options, best first. One call a seat.
`answer(question, seats)`: every seat answers, then every seat ranks the other seats' answers (not its own, when three or more
answered). Two calls a seat. The answer ranked best is returned word for word.
No chair writes a final text and no seat reads another's answer before it gives its own. The count (`tally`) is the mean
position of each option over the ballots; first-place votes break a tie; options still level are returned as `tied` with no
winner. Each seat sees the options in its own order (`shown`, a rotation by the seat's place in the list), so no option leads on
every ballot. A ballot that is not each shown id exactly once is refused and the seat's next model is asked (`seats.py`). A seat
with no model left is listed with its error and the rest still count; fewer than two ballots is a CouncilError.
The answer and peer-rank stages come from karpathy/llm-council; its chair call is dropped. Why: `docs/design.md`.
"""
import argparse
import hashlib
import json
import os
import string
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import seats as seat_layer  # noqa: E402
from seats import ConfigError, CouncilError  # noqa: E402

TIMEOUT = seat_layer.TIMEOUT
WORDS = 250  # the length a seat's own answer is held to in `answer`
QUORUM = 2
LETTERS = string.ascii_uppercase  # the ids of the seats' answers in `answer`
INTRO = ("You are one seat on a council of different AI models. Every seat answers alone and code counts the votes, so say what "
         "you think is right, not what you expect the others to say. Judge only from the text below.")
CHECK_PROMPT = 'Answer with only this JSON: {"ok": true}'


def receipt_dir():
    return Path(os.environ.get("COUNCIL_RECEIPTS_DIR") or Path.home() / ".council" / "receipts").expanduser()


def shown(ids, place):
    """The order one seat sees the options in: `ids` rotated by the seat's place in the seat list."""
    turn = place % len(ids)
    return ids[turn:] + ids[:turn]


def rank_prompt(question, context, options, order, noun="option"):
    """One seat's ranking prompt: the question, the context when there is one, and the options in `order`."""
    blocks = "\n\n".join(f"[{name}]\n{options[name]}" for name in order)
    return (f"{INTRO}\n\nQUESTION\n{question}\n\n" + (f"CONTEXT\n{context}\n\n" if context else "")
            + f"{noun.upper()}S (shown in no order of merit)\n{blocks}\n\n"
            f"Rank every {noun} from best to worst for the question.\n"
            'Answer with only this JSON: {"ranking": ["<id of the best>", "..."], "reason": "<at most two sentences: why your '
            'first beats your second>"}\n'
            f"Use each of these ids exactly once: {', '.join(order)}")


def answer_prompt(question, context, words=WORDS):
    return (f"{INTRO}\n\nQUESTION\n{question}\n\n" + (f"CONTEXT\n{context}\n\n" if context else "")
            + f"Answer the question. Commit to one answer and give the reason that decides it, in at most {words} words.\n"
            'Answer with only this JSON: {"answer": "<your answer>"}')


def ballot_problem(order):
    """A `check` for one ballot: None when the answer ranks each id of `order` exactly once, else what is wrong."""
    def check(answer):
        ranking = answer.get("ranking") if isinstance(answer, dict) else None
        if not isinstance(ranking, list) or sorted(map(str, ranking)) != sorted(order):
            return f"ranking {ranking!r} is not each of {', '.join(order)} exactly once"
        return None
    return check


def answer_problem(answer):
    text = answer.get("answer") if isinstance(answer, dict) else None
    return None if isinstance(text, str) and text.strip() else "no `answer` text"


def tally(ballots, ids):
    """(rows, winner, tied) from `ballots` ({seat: ids best first}; a ballot may leave ids out). A row is {"id", "mean_position",
    "first", "ballots"}. Rows go by mean position (lower is better), then by first-place votes, then in the caller's order; an id on
    no ballot goes last. `winner` is the first row's id when no other row has its mean position and its first-place votes;
    otherwise None, and `tied` names the level ids."""
    places, firsts = {name: [] for name in ids}, {name: 0 for name in ids}
    for ranking in ballots.values():
        for place, name in enumerate(ranking, 1):
            places[name].append(place)
        firsts[ranking[0]] += 1
    mean = {name: Fraction(sum(found), len(found)) if found else None for name, found in places.items()}

    def key(name):
        return (mean[name] is None, mean[name] or 0, -firsts[name], ids.index(name))
    order = sorted(ids, key=key)
    rows = [{"id": name, "mean_position": None if mean[name] is None else round(float(mean[name]), 3), "first": firsts[name],
             "ballots": len(places[name])} for name in order]
    level = [name for name in order if key(name)[:3] == key(order[0])[:3]]
    return rows, (order[0] if len(level) == 1 else None), (level if len(level) > 1 else [])


def collect_ballots(question, context, options, seats, timeout, own=None, noun="option"):
    """One ballot row per seat, in seat order: {"seat", "model", "ranking", "reason", "fallback_from"} or {"seat", "error"}. `own`
    ({seat: id}) is each seat's own option, left off its ballot when three or more options are on the table."""
    ids = list(options)
    own = own if own and len(ids) > 2 else {}

    def one(place_name):
        place, name = place_name
        order = shown([option for option in ids if option != own.get(name)], place)
        try:
            reply = seat_layer.seat_reply(name, seats[name], rank_prompt(question, context, options, order, noun), timeout,
                                          check=ballot_problem(order))
        except CouncilError as exc:
            return {"seat": name, "error": str(exc)}
        return {"seat": name, "model": reply["model"], "ranking": [str(option) for option in reply["answer"]["ranking"]],
                "reason": " ".join(str(reply["answer"].get("reason") or "").split())[:600], "fallback_from": reply["failed"]}
    with ThreadPoolExecutor(max_workers=len(seats)) as pool:
        return list(pool.map(one, enumerate(seats)))


def errors(rows):
    """One line naming each seat that failed, with its error."""
    return "; ".join(f"{row['seat']}: {row['error']}" for row in rows if "error" in row)


def counted(rows, ids):
    """The verdict fields from the seats' ballot rows: winner, tied, order, ballots, agreement. `agreement` counts only the
    ballots the winner was on. CouncilError under QUORUM ballots."""
    ballots = {row["seat"]: row["ranking"] for row in rows if "ranking" in row}
    if len(ballots) < QUORUM:
        raise CouncilError(f"fewer than {QUORUM} seats returned a ballot ({errors(rows)})")
    order, winner, tied = tally(ballots, ids)
    held = [ranking for ranking in ballots.values() if winner in ranking]  # a seat's ballot leaves its own answer out
    firsts = sum(1 for ranking in held if ranking[0] == winner)
    return {"winner": winner, "tied": tied, "order": order, "ballots": rows,
            "agreement": f"{firsts} of {len(held)} ballots put {winner} first" if winner else f"no winner: {', '.join(tied)} are level"}


def check_input(question, options, seats):
    """ValueError for a request the council cannot count."""
    if not question.strip():
        raise ValueError("the question is empty")
    if not QUORUM <= len(seats) <= len(LETTERS):
        raise ValueError(f"a council needs {QUORUM} to {len(LETTERS)} seats; this one has {len(seats)}")
    if options is not None:
        if len(options) < 2:
            raise ValueError("a ranking needs at least two options")
        bad = [name for name, text in options.items() if not seat_layer.NAME.fullmatch(name) or not str(text).strip()]
        if bad:
            raise ValueError(f"option ids are 1 to 40 letters, digits, `_`, `.` or `-`, each with text: {', '.join(map(repr, bad))}")


def save(result, question, context):
    """Write the result with its question to the receipt folder; the result gains `receipt`, the file's path. A folder that
    cannot be written costs the receipt and not the verdict: `receipt` is None and `receipt_error` says why."""
    now = datetime.now(timezone.utc)
    path = receipt_dir() / f"{now.strftime('%Y-%m-%dT%H%M%SZ')}-{hashlib.sha256(question.encode()).hexdigest()[:8]}.json"
    result["receipt"] = str(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"asked_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "question": question, "context": context,
                                    **result}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError as exc:
        result.update(receipt=None, receipt_error=f"{type(exc).__name__}: {str(exc)[:200]}")
    return result


def rank(question, options, seats, context="", timeout=TIMEOUT):
    """The council's ranking of `options` ({id: text}) for `question`, by `seats` ({name: seat}, as `seats.load` returns them).
    Returns {"mode", "winner", "tied", "order", "ballots", "agreement", "options", "seconds", "receipt"}. ValueError for a bad
    request; CouncilError under two ballots."""
    check_input(question, options, seats)
    started = time.monotonic()
    rows = collect_ballots(question, context, options, seats, timeout)
    result = {"mode": "rank", **counted(rows, list(options)), "options": options, "seconds": round(time.monotonic() - started, 1)}
    return save(result, question, context)


def answer(question, seats, context="", timeout=TIMEOUT, words=WORDS):
    """The council's answer to an open `question`: each seat answers, then the seats rank the answers (lettered A, B, ... in
    seat order). Returns the `rank` fields plus "answer" (the winning text, None on a tie), "winner_seat" and "answers"."""
    check_input(question, None, seats)
    started = time.monotonic()
    prompt = answer_prompt(question, context, words)

    def one(name):
        try:
            reply = seat_layer.seat_reply(name, seats[name], prompt, timeout, check=answer_problem)
        except CouncilError as exc:
            return {"seat": name, "error": str(exc)}
        return {"seat": name, "model": reply["model"], "answer": reply["answer"]["answer"].strip(), "fallback_from": reply["failed"]}
    with ThreadPoolExecutor(max_workers=len(seats)) as pool:
        answers = list(pool.map(one, seats))
    written = [row for row in answers if "answer" in row]
    if len(written) < QUORUM:
        raise CouncilError(f"fewer than {QUORUM} seats answered ({errors(answers)})")
    for letter, row in zip(LETTERS, written):
        row["id"] = letter
    options = {row["id"]: row["answer"] for row in written}
    rows = collect_ballots(question, context, options, seats, timeout, own={row["seat"]: row["id"] for row in written}, noun="answer")
    verdict = counted(rows, list(options))
    best = next((row for row in written if row["id"] == verdict["winner"]), None)
    result = {"mode": "answer", **verdict, "answer": best and best["answer"], "winner_seat": best and best["seat"],
              "answers": answers, "seconds": round(time.monotonic() - started, 1)}
    return save(result, question, context)


def check_seats(seats, timeout=TIMEOUT):
    """Ask every model of every seat for one fixed JSON object. Returns [{"seat", "model", "ok", "error"?}], in file order."""
    def one(pair):
        name, model = pair
        try:
            seat_layer.ask_model(name, seats[name], model, CHECK_PROMPT, timeout,
                                 check=lambda found: None if found == {"ok": True} else f"answered {found!r}")
        except CouncilError as exc:
            return {"seat": name, "model": model, "ok": False, "error": str(exc)}
        return {"seat": name, "model": model, "ok": True}
    pairs = [(name, model) for name, seat in seats.items() for model in seat["models"]]
    with ThreadPoolExecutor(max_workers=len(pairs)) as pool:
        return list(pool.map(one, pairs))


def read_text(path):
    return sys.stdin.read() if path == "-" else Path(path).expanduser().read_text(encoding="utf-8")


def read_options(options_file, pairs):
    """The options of one request, {id: text}: the JSON object of `options_file`, then each `ID=TEXT` pair. ValueError when an
    id is given twice or a pair has no `=`."""
    options = json.loads(read_text(options_file)) if options_file else {}
    if not isinstance(options, dict):
        raise ValueError("--options-file must hold one JSON object, id to text")
    for pair in pairs:
        name, equals, text = pair.partition("=")
        if not equals or name in options:
            raise ValueError(f"--option {pair[:60]!r}: " + (f"the id {name!r} is given twice" if equals else "write it as ID=TEXT"))
        options[name] = text
    return options


def picked(seats, names):
    """The seats named in the comma-separated `names`, in that order; every seat when `names` is empty."""
    if not names:
        return seats
    chosen = [name.strip() for name in names.split(",") if name.strip()]
    unknown = [name for name in chosen if name not in seats]
    if unknown or len(set(chosen)) != len(chosen):
        raise ValueError(f"--seats must be distinct names from the seats file ({', '.join(seats)})")
    return {name: seats[name] for name in chosen}


def main(argv=None):
    parser = argparse.ArgumentParser(description="One question to every seat, each alone; code counts their rankings (no chair).")
    parser.add_argument("--question-file", metavar="PATH|-")
    parser.add_argument("--context-file", metavar="PATH", help="facts every seat reads with the question")
    parser.add_argument("--option", action="append", default=[], metavar="ID=TEXT",
                        help="one option to rank (repeat); with no option the seats answer, then rank each other's answers")
    parser.add_argument("--options-file", metavar="PATH", help="the options as one JSON object, id to text")
    parser.add_argument("--seats", default="", help="comma-separated seat names; default: every seat in the seats file")
    parser.add_argument("--seats-file", metavar="PATH", help="default: $COUNCIL_SEATS_FILE, then ~/.council/seats.json")
    parser.add_argument("--timeout", type=int, default=TIMEOUT, help=f"seconds one model call may run (default {TIMEOUT})")
    parser.add_argument("--check", action="store_true", help="ask every model of every seat one fixed line, and print who answered")
    args = parser.parse_args(argv)
    try:
        seats = picked(seat_layer.load(args.seats_file), args.seats)
        if args.check:
            rows = check_seats(seats, args.timeout)
            for row in rows:
                print(json.dumps(row, ensure_ascii=False))
            return 0 if all(any(row["ok"] for row in rows if row["seat"] == name) for name in seats) else 3
        if not args.question_file:
            raise ValueError("give --question-file, or --check")
        options = read_options(args.options_file, args.option)
        question = read_text(args.question_file).strip()
        context = read_text(args.context_file).strip() if args.context_file else ""
        result = rank(question, options, seats, context, args.timeout) if options else answer(question, seats, context, args.timeout)
    except (ValueError, OSError) as exc:  # ConfigError is a ValueError: a file that cannot be read, or a request that cannot be counted
        print(f"council: {exc}", file=sys.stderr)
        return 2
    except CouncilError as exc:
        print(f"council: {exc}", file=sys.stderr)
        return 3
    print(json.dumps(result, separators=(",", ":"), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
