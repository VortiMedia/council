"""Seats: one prompt to one model through a command you configure, answered with JSON.

A seat is a name, a command and a list of models, read from the seats file (`COUNCIL_SEATS_FILE`, default
`~/.council/seats.json`). The command is an argument list; these placeholders are filled in for each call:
`{model}`, `{prompt}`, `{prompt_file}`, `{answer_file}` and `{timeout}` (seconds). A seat with `"stdin": true` reads the prompt on
standard input. The answer is the text of `{answer_file}` when the command wrote one, otherwise its standard output.
Each call runs in an empty folder. The next model of a seat is asked only when the one before failed or gave an answer the
caller's `check` refused. A seat that timed out is not asked again, so one seat costs at most one timeout.
"""
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

TIMEOUT = 240
NAME = re.compile(r"[A-Za-z0-9_.-]{1,40}")
PLACEHOLDER = re.compile(r"\{(model|prompt|prompt_file|answer_file|timeout)\}")


class CouncilError(RuntimeError):
    """No seat, or no model of a seat, returned an answer that parsed."""


class SeatTimeout(CouncilError):
    """A seat's call ran past its time limit. Its other models are not asked."""


class ConfigError(ValueError):
    """The seats file is missing or does not describe seats."""


def seats_file(path=None):
    return Path(path or os.environ.get("COUNCIL_SEATS_FILE") or Path.home() / ".council" / "seats.json").expanduser()


def seat_problem(seat):
    """What is wrong with one seat's entry, or None."""
    if not isinstance(seat, dict):
        return "is not an object"
    command, models = seat.get("command"), seat.get("models")
    if not isinstance(command, list) or not command or not command[0] or not all(isinstance(part, str) for part in command):
        return "`command` must be a list of strings, the program first"
    if not isinstance(models, list) or not models or not all(isinstance(model, str) and model for model in models):
        return "`models` must be a list of one or more model names"
    if not isinstance(seat.get("stdin", False), bool):
        return "`stdin` must be true or false"
    takes_prompt = any("{prompt}" in part or "{prompt_file}" in part for part in command)
    if takes_prompt == seat.get("stdin", False):
        return "the prompt must reach the command one way: `\"stdin\": true`, or `{prompt}` or `{prompt_file}` in `command`"
    return None


def load(path=None):
    """The seats of the seats file, in file order: {name: {"command", "models", "stdin"}}. ConfigError when it cannot be used."""
    source = seats_file(path)
    try:
        seats = json.loads(source.read_text(encoding="utf-8")).get("seats")
    except OSError as exc:
        raise ConfigError(f"no seats file at {source} ({type(exc).__name__}); copy seats.example.json there and edit it") from exc
    except (ValueError, AttributeError) as exc:
        raise ConfigError(f"{source} is not a JSON object with `seats`: {exc}") from exc
    if not isinstance(seats, dict) or not seats:
        raise ConfigError(f"{source} has no `seats` object")
    for name, seat in seats.items():
        problem = None if NAME.fullmatch(name) else "the name must be 1 to 40 letters, digits, `_`, `.` or `-`"
        problem = problem or seat_problem(seat)
        if problem:
            raise ConfigError(f"{source}: seat {name!r}: {problem}")
    return seats


def first_json(text):
    """The first JSON object or array in `text` (a model may wrap it in a code fence or a sentence), or None."""
    decoder = json.JSONDecoder()
    for start, char in enumerate(text):
        if char in "{[":
            try:
                return decoder.raw_decode(text[start:])[0]
            except ValueError:
                continue
    return None


def ask_model(name, seat, model, prompt, timeout=TIMEOUT, check=None):
    """One model's parsed JSON answer. `check(answer)` returns what is wrong with it, or None. Raises CouncilError on a failed
    call, an answer with no JSON or an answer `check` refused; SeatTimeout when the call ran past `timeout`."""
    with tempfile.TemporaryDirectory(prefix="council-") as folder:
        prompt_file, answer_file, workdir = Path(folder) / "prompt.txt", Path(folder) / "answer.txt", Path(folder) / "empty"
        prompt_file.write_text(prompt, encoding="utf-8")
        workdir.mkdir()
        values = {"model": model, "prompt": prompt, "prompt_file": str(prompt_file), "answer_file": str(answer_file),
                  "timeout": str(timeout)}
        argv = [PLACEHOLDER.sub(lambda found: values[found.group(1)], part) for part in seat["command"]]
        argv[0] = os.path.expanduser(argv[0])
        try:
            with open(prompt_file if seat.get("stdin") else os.devnull, encoding="utf-8") as stdin:
                done = subprocess.run(argv, cwd=workdir, capture_output=True, text=True, stdin=stdin, timeout=timeout, check=False)
        except subprocess.TimeoutExpired as exc:
            raise SeatTimeout(f"{name} {model}: no answer in {timeout}s") from exc
        except OSError as exc:
            raise CouncilError(f"{name} {model}: {type(exc).__name__}: {str(exc)[:200]}") from exc
        text = answer_file.read_text(encoding="utf-8") if answer_file.exists() else done.stdout
    answer = first_json(text)
    if done.returncode or answer is None:
        raise CouncilError(f"{name} {model}: exit {done.returncode}, no JSON in: {(text or done.stderr or done.stdout).strip()[-300:]}")
    problem = check(answer) if check else None
    if problem:
        raise CouncilError(f"{name} {model}: {problem}")
    return answer


def seat_reply(name, seat, prompt, timeout=TIMEOUT, check=None):
    """{"answer", "model", "failed"}: the answer of the first of the seat's models that gave one, the model's name, and the error of
    each model asked before it. Raises CouncilError with every model's error when none answered or the seat timed out."""
    failed = []
    for model in seat["models"]:
        try:
            return {"answer": ask_model(name, seat, model, prompt, timeout, check), "model": model, "failed": failed}
        except SeatTimeout as exc:
            raise CouncilError("; ".join([*failed, str(exc)])) from exc
        except CouncilError as exc:
            failed.append(str(exc))
    raise CouncilError("; ".join(failed))
