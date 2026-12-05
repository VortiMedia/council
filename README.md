<p align="center">
  <img src="docs/council-mark.svg" alt="council: every model votes alone, code counts" width="900">
</p>

<p align="center"><strong>Ask several different AI models one question, each alone, and let code count their rankings.</strong></p>

<p align="center">
  <a href="https://github.com/VortiMedia/council/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/VortiMedia/council/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-242321"></a>
  <a href="#status"><img alt="Status: four model CLIs proven on macOS, Linux not run" src="https://img.shields.io/badge/status-four%20model%20CLIs%20proven%20on%20macOS%2C%20Linux%20not%20run-D85A2A"></a>
</p>

council is one agent skill for [Claude Code](https://code.claude.com/docs/en/skills) and Codex, with two small Python scripts behind it. You ask a question. Each model in the council reads it alone and ranks the candidate answers best to worst. Code counts the rankings. No model writes a final answer, and the models do not debate.

A **seat** is one model's place on the council: a name, a command that runs a model CLI, and a list of models to try in order. A **ballot** is one seat's ranking, with a one-line reason. A **receipt** is the JSON file saved for each run, with the question, the context, every ballot and the count. The **seats file** is the JSON file that lists your seats. It is `~/.council/seats.json` by default.

There are two modes:

- **With options.** You hold the candidates and pass each one as `--option ID=TEXT`. Each seat ranks them. One call a seat.
- **With no options.** Each seat first answers in at most 250 words. Then each seat ranks the other seats' answers. The best answer comes back word for word. Two calls a seat.

## Why council

Asking one model to choose means its taste decides. Asking several and trusting the most confident one means the loudest wording decides. council asks several and counts.

It starts from Andrej Karpathy's [llm-council](https://github.com/karpathy/llm-council). That project showed the shape: models answer, models rank each other's answers, and the rankings are combined. council keeps those two stages and changes the rest. The left column is what its `backend/council.py` did when read on 2026-12-04:

| | llm-council | council |
|---|---|---|
| Calls | 2N+1: N answers, N rankings, and 1 chair that writes the final text | N rankings with options, 2N with none. No chair |
| Order | Every model sees the answers as `Response A`, `B` in the same order | Each seat sees the options in its own rotation of the order |
| Own answer | Every model ranks all answers, including its own | With no options, a seat does not rank its own answer when there are three or more |
| Ties | Mean position, with no tie rule | Mean position, then first-place votes. A tie that remains is returned as a tie |
| A failed model | Dropped | Retried on the seat's next model. A seat that still fails is listed with its errors |
| Seats | OpenRouter models | Any command: the CLIs you are already signed in to, or a script |

Its README says it "was 99% vibe coded as a fun Saturday hack". council is the same idea made small enough to run on a real decision, with a count you can check by hand.

The reasons for each choice, and what the research behind them does and does not show, are in [docs/design.md](docs/design.md).

## How it works

```mermaid
flowchart LR
    Q["Question,<br/>context, options"] --> S1["Seat 1<br/>sees options in order 1"]
    Q --> S2["Seat 2<br/>sees a rotation"]
    Q --> S3["Seat 3<br/>sees a rotation"]
    S1 --> B["Ballots<br/>one ranking each"]
    S2 --> B
    S3 --> B
    B --> C["Code counts:<br/>mean position, then first places"]
    C --> V["Winner, or a tie<br/>+ every reason"]
    V --> R["Receipt on disk"]
```

With no options, an answer stage comes first: each seat writes its answer, the answers get letters in seat order, and the seats then rank them.

**The count.** For each option, code takes the mean of the positions it got on the ballots. The lowest mean wins. If two options have the same mean, the one with more first-place votes wins. If they are still level, there is no winner: the run returns `winner: null` and lists the level ids in `tied`. Nothing else breaks a tie. The same ballots always give the same verdict. A rerun can return different ballots.

**The fallback.** A seat lists its models in order. If a model fails, or returns a ballot that is not each shown id exactly once, the seat moves to its next model. The error of each model asked before the one that answered is kept in `fallback_from`. A ballot is refused, not repaired. A seat with no model left is listed with its errors, and the rest still count. A seat that times out is not asked again, so one seat costs at most one timeout (240 seconds by default). Fewer than two ballots stops the run with exit code 3.

**The rotation.** Seat number `i` in the list sees the options rotated by `i` places. No option leads on every ballot.

**No seat ranks its own answer.** In the no-options mode, a seat's ballot leaves out its own answer when three or more answers are on the table. With two seats each ranks both, and they usually tie, so use three or more.

Every seat runs in an empty folder and never reads another seat's answer before it gives its own.

## Quick start

You need Python 3.9 or later (standard library only, nothing to install) and at least two model CLIs that are signed in.

```sh
git clone https://github.com/VortiMedia/council ~/council
~/council/scripts/install.sh
python3 -m unittest discover -s ~/council/tests
mkdir -p ~/.council && cp ~/council/skills/council/seats.example.json ~/.council/seats.json
python3 ~/council/skills/council/scripts/council.py --check
```

`install.sh` links `skills/council` into each skill folder whose tool is present:

- `~/.claude` exists: it links `~/.claude/skills/council`.
- `~/.codex` exists: it links `~/.agents/skills/council`.

It refuses to overwrite anything it did not make, and prints a `REFUSED` line when it does. `~/council/scripts/install.sh --uninstall` removes only its own links. It never touches `~/.council`.

The example seats file names four CLIs: `claude`, `codex`, `agy` (the Gemini seat) and `grok`. Delete the seats whose CLI you do not have, or edit their commands and model names. Two seats is the minimum. Use three or more for an open question. `--check` asks every model of every seat one fixed line and prints one JSON line a model. It exits 3 when a seat has no model that answered. Fix that before a real run.

Then make a first run. Write the question and the context in two files, and give two or three options:

```sh
cd "$(mktemp -d)"
echo "A small team's README has grown to 900 lines. Which one change should they make first?" > q.txt
cat > facts.txt <<'FACTS'
The project is a command-line tool with about 40 contributors and 3 maintainers.
The README holds the install steps, a full command reference (500 lines), a changelog (200 lines) and a FAQ.
New users open issues asking how to install, although the install steps are in the README, 300 lines down.
The maintainers have about two hours for this.
FACTS
python3 ~/council/skills/council/scripts/council.py --question-file q.txt --context-file facts.txt \
  --option top="Move the install steps to the top of the README, above everything else, and leave the rest as it is." \
  --option split="Move the command reference and the changelog into docs/ and link to them, so the README is about 200 lines."
```

It prints one JSON object on standard output and saves the same object, with the question, as a receipt. Four seats took about a minute.

To use it from an agent, start a new session after `install.sh`, because a tool loads skills when it starts. Then ask for a council. The agent follows [`SKILL.md`](skills/council/SKILL.md), which is kept to 120 lines or fewer, and `tests/test_skill.py` checks that.

## A real run

On 2026-12-04, on macOS, with the four seats of the example file. The question and the context are the two files above. The command had three options:

```sh
python3 ~/council/skills/council/scripts/council.py --question-file q.txt --context-file facts.txt \
  --option top="Move the install steps to the top of the README, above everything else, and leave the rest as it is." \
  --option split="Move the command reference and the changelog into docs/ and link to them, so the README is about 200 lines." \
  --option faq="Add an FAQ entry at the top that answers 'how do I install' with a link to the install section."
```

It took 51.3 seconds. The real output is one line. This is it, reformatted and trimmed (`...` marks what was cut):

```json
{
  "mode": "rank",
  "winner": "split",
  "tied": [],
  "order": [
    {"id": "split", "mean_position": 1.5, "first": 3, "ballots": 4},
    {"id": "top", "mean_position": 1.75, "first": 1, "ballots": 4},
    {"id": "faq", "mean_position": 2.75, "first": 0, "ballots": 4}
  ],
  "agreement": "3 of 4 ballots put split first",
  "ballots": [
    {"seat": "claude", "model": "claude-sonnet-5-5", "ranking": ["split", "top", "faq"],
     "reason": "Splitting out the command reference and changelog fixes the root cause (a 900-line README) so install is naturally visible near the top, and it's doable in two hours. ..."},
    {"seat": "codex", "model": "gpt-6.2-sol", "ranking": ["top", "faq", "split"],
     "reason": "Moving the install steps to the top puts the answer where new users will see it immediately. The FAQ link still requires an extra click."},
    {"seat": "gemini", "model": "Gemini 4 Hydrogen (Low)", "ranking": ["split", "top", "faq"], "reason": "..."},
    {"seat": "grok", "model": "grok-4.7-build-fast", "ranking": ["split", "top", "faq"], "reason": "..."}
  ],
  "seconds": 51.3
}
```

The full receipt is `~/.council/receipts/2026-12-05T001946Z-424b14f3.json`. The file name is real: the time is UTC, and the last part is the start of the sha256 of the question. The run wrote it to a scratch folder set with `COUNCIL_RECEIPTS_DIR`, shown here at the default path. It holds the three option texts, the question and the context too.

Three of four seats put `split` first. The fourth, the `codex` seat, put it last and said why. Its reason is in the receipt, next to the others.

**The same question with no options** (four seats, 31.3 seconds): the winner was answer D, written by the `grok` seat, "2 of 3 ballots put D first". The `grok` seat's own ballot left D out, as the rule says, so D was on three ballots. The winning text, word for word:

> Put the install steps at the top of the README. New users open install issues because those steps sit 300 lines down, so the first screen fails the task that is already costing maintainer time. With about two hours, the change that stops that is moving the install section above the command reference, changelog, and FAQ. A later pass can move the 500-line command reference and the 200-line changelog into their own files; the urgent fix is making install the first thing a new reader sees.

The two runs disagree in substance. The first chose splitting the README. The second says to move install to the top, and all four of its answers said to move the install steps up. This is not a fault in the count. In the open run no seat was shown "split the README" as an equal option, so it could not win. See [Things that will look like bugs](#things-that-will-look-like-bugs).

**A fallback, real** (three seats' ballots counted, 4.5 seconds, two options, `top` and `split`). The `claude` seat's first model was set to a name that does not exist. It answered from its next model, `claude-sonnet-5-5`, and kept the first model's error in `fallback_from`:

```json
{"seat": "claude", "model": "claude-sonnet-5-5", "ranking": ["split", "top"],
 "fallback_from": ["claude no-such-model-1: exit 1, no JSON in: There's an issue with the selected model (no-such-model-1). It may not exist or you may not have access to it."]}
```

The `grok` seat had only names that do not exist. It is listed with both errors, and has no `ranking`. The count stood at `2 of 3 ballots put split first`.

## The seats file

One JSON object with a `seats` object. The key of each seat is its name: 1 to 40 letters, digits, `_`, `.` or `-`. A council has 2 to 26 seats, and the order of the seats in the file is the order used for the rotation.

```json
{
  "seats": {
    "claude": {
      "command": ["claude", "-p", "--model", "{model}", "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--system-prompt", "You are one seat on a council. You have no tools. Answer the prompt with one JSON object and nothing else."],
      "stdin": true,
      "models": ["claude-sonnet-5-5", "claude-haiku-5-5"]
    },
    "grok": {
      "command": ["grok", "--prompt-file", "{prompt_file}", "-m", "{model}", "--disable-web-search", "--no-memory", "--no-subagents", "--max-turns", "1"],
      "models": ["grok-4.7-build-fast", "grok-4.7"]
    }
  }
}
```

| Field | Meaning |
|---|---|
| `command` | The program and its arguments, as a list. The first item is the program (`~` is expanded). Nothing goes through a shell |
| `models` | One or more model names. They are asked in this order: the next only when the one before failed or returned a refused ballot |
| `stdin` | `true` when the program reads the prompt on standard input. Default `false` |

The prompt must reach the command one way. Either `"stdin": true`, or `{prompt}` or `{prompt_file}` appears in `command`. Not both, and not neither. The loader refuses the file and says which seat is wrong.

These five placeholders are filled in for each call, in every item of `command`:

| Placeholder | Filled with |
|---|---|
| `{model}` | The model name from `models` |
| `{prompt}` | The whole prompt, as text |
| `{prompt_file}` | The path of a file that holds the prompt |
| `{answer_file}` | The path of a file the program may write its answer to |
| `{timeout}` | The call's time limit in seconds |

The answer is read from `{answer_file}` when the program wrote one, otherwise from standard output. council takes the first JSON object it finds in that text, so a code fence or a sentence around it is fine. A call that exits nonzero, or has no JSON, counts as a failed model.

**To add a seat for another CLI**, find the flags that make it read a prompt, answer once, use no tools and exit. Then write the entry:

1. Pick how the prompt arrives: `stdin`, `{prompt}` or `{prompt_file}`.
2. Put `{model}` where the CLI takes a model name, and list the names in `models`.
3. Turn off tools, web and memory if the CLI has flags for that. The seat should judge only the text it is given.
4. Run `council.py --check`. Every model should print `"ok": true`.

**To add a seat that calls an API**, write a script that reads the prompt, calls the API and prints one JSON object. Then point a seat at it:

```json
"api": {
  "command": ["~/bin/ask_api.py", "--model", "{model}"],
  "stdin": true,
  "models": ["some-model"]
}
```

`~/bin/ask_api.py` is yours to write, and it must be executable. The `~` in the first item is expanded. One inside a later argument is not. The program runs in an empty folder, with your normal environment.

A file with the wrong shape is refused with exit code 2 and a message that names the seat. The example file's command lines follow the current flags of four CLIs, and a CLI can change a flag. When one does, `--check` is how you find out.

## Status

**Proven** means it ran for real. **Tested** means automated tests only. **Not run** means neither.

| Part | Status | What ran |
|---|---|---|
| `--check` with the example seats | proven | 2026-12-04, macOS. All eight models answered `{"ok": true}` in 11 seconds: claude-sonnet-5-5, claude-haiku-5-5, gpt-6.2-sol, gpt-6-luna, Gemini 4 Hydrogen (Low), Gemini 4 Carbon (Low), grok-4.7-build-fast, grok-4.7 |
| A run with options, four seats | proven | The run above: 51.3 seconds, 3 of 4 ballots put `split` first. The `claude` seat's program was a local wrapper that supplies the sign-in token to `claude`, with the same arguments as the example file. This holds for every real run on this page |
| A run with no options, four seats | proven | 31.3 seconds. The winning answer came back word for word |
| The fallback | proven | One seat answered from its next model, one seat with only missing model names was listed with both errors, and the other three ballots were counted |
| `council.py`, `seats.py`, `scripts/install.sh`, the skill file | tested | 31 tests pass on macOS with Python 3.9.6 and 3.14.5. The tests call no model. The seats are a stand-in program named in a real seats file, so the seat layer runs as it does for a model |
| Quick start from a fresh clone | proven | 2026-12-04, macOS, in a clean home folder that held only the model CLIs' sign-ins. `install.sh` linked both skill folders and the 31 tests passed. The first `--check` exited 3: the plain `claude` binary was not signed in there, and neither was `agy`. With the `claude` seat pointed at the wrapper, the first run counted three ballots in 120.6 seconds, `2 of 3 ballots put split first`, and listed the `gemini` seat with its sign-in error. With the `gemini` seat deleted, `--check` exited 0 |
| The skill in Claude Code | proven | Claude Code 2.1.334, Sonnet, the same clean home with three seats. Asked in plain words for a council on two options, the agent wrote the question and option files, ran `council.py`, and reported the winner, the agreement line, each seat's reason word for word and the receipt path. One run |
| Any seat through the plain `claude` binary, without the wrapper | not run | |
| Linux with real models | not run | CI runs the tests on Ubuntu |
| The skill invoked from inside Codex | not run | `install.sh` links the Codex skill folder, and nothing has used it |
| A council of more than four seats | not run | |
| A timeout with a real model | not run | The tests cover it with the stand-in |
| A council choosing better than one model | not run | Not measured. See [docs/design.md](docs/design.md#not-proven) |

[CI](.github/workflows/ci.yml) runs the same tests on macOS with Python 3.9 and 3.13, and on Ubuntu with Python 3.13. It cannot run a council, which needs signed-in model CLIs.

## Things that will look like bugs

**Two runs of the same question chose different things.** A rerun can return different ballots, because models are not deterministic. The count is exact: the same ballots always give the same verdict. One run is the council's answer. A second run made to get a different winner is not a council.

**The open run and the options run disagree.** With no options, each seat writes its own answer, and only those answers can win. The question never put "split the README" on the table as an equal option, so no seat wrote it. Pass the candidates with `--option` when you have them.

**`winner` is `null`.** That is a tie. The options are level on mean position and on first-place votes. `tied` names them, and the ballots hold each seat's reason. Give both sides' reasons to whoever decides. council does not break a tie with a coin or a chair.

**A seat has `error` and no `ranking`.** Every model of that seat failed, or the seat timed out. The `error` text has the output of each. The other seats still count. The run stops with exit code 3 only when fewer than two ballots came back.

**The agreement line counts fewer ballots than there are seats.** In the open mode a seat's ballot leaves out its own answer, so an answer is on one ballot fewer than there are seats. `2 of 3 ballots put D first` is four seats, and D was on three ballots.

**A seat answered from a model you did not list first.** Look at `fallback_from`. The first model failed or returned a ballot that did not rank each id exactly once.

**The same options appear in a different order in each seat's prompt.** That is the rotation, and it is on purpose.

**A seat's reason ends mid-sentence.** A reason is cut at 600 characters in the output.

**The winning answer is longer than 250 words.** The limit is in the prompt. Code does not cut an answer.

**`no seats file`.** Copy `seats.example.json` to `~/.council/seats.json` first. See [Quick start](#quick-start).

**Nothing happened after install.** Start a new session. A tool loads skills when it starts.

**`install.sh` printed `REFUSED`.** A real file, folder, or other link is already at that path. Another skill may be named `council`. The script overwrote nothing. Look at the path before you decide.

**`receipt` is `null`.** The receipts folder could not be written, and `receipt_error` says why. The verdict still stands.

## Repository map

| Path | What it is |
|---|---|
| [`skills/council/SKILL.md`](skills/council/SKILL.md) | The skill: the steps the agent follows. 120 lines or fewer |
| [`skills/council/scripts/council.py`](skills/council/scripts/council.py) | The prompts, the count, the receipt, and the command line |
| [`skills/council/scripts/seats.py`](skills/council/scripts/seats.py) | The seats file, one call to one model, and the fallback |
| [`skills/council/seats.example.json`](skills/council/seats.example.json) | Four example seats: `claude`, `codex`, `agy`, `grok` |
| [`scripts/install.sh`](scripts/install.sh) | Links the skill into each tool found, or removes the links |
| [`tests/`](tests) | The 31 tests |
| [`docs/design.md`](docs/design.md) | Why it is built this way, and what is not proven |
| [`AGENTS.md`](AGENTS.md) | Steps for an agent asked to install, change or run this repository |
| [`CONTRIBUTING.md`](CONTRIBUTING.md), [`SECURITY.md`](SECURITY.md) | Contributing and security |

## Environment

| Variable | Default | What it does |
|---|---|---|
| `COUNCIL_SEATS_FILE` | `~/.council/seats.json` | The seats file. `--seats-file PATH` overrides it |
| `COUNCIL_RECEIPTS_DIR` | `~/.council/receipts` | Where receipts are written |

Command line, from `council.py --help`: `--question-file PATH|-`, `--context-file PATH`, `--option ID=TEXT` (repeat), `--options-file PATH` (one JSON object, id to text), `--seats a,b,c`, `--seats-file PATH`, `--timeout SECONDS` (per model call, default 240), `--check`. Exit codes: 0 done, 2 a request or seats file the council cannot use, 3 fewer than two ballots (or, with `--check`, a seat with no model that answered).

## Current limitations

- It has not been measured against a single model on real decisions. See [docs/design.md](docs/design.md#not-proven).
- With no options, a count cannot write a merged answer. It can only pick the best of the answers the seats wrote.
- A seat sees only the question and the context you write. It has no memory of your chat, and the example seats have no tools and no web.
- The example commands follow four CLIs' flags as they were on 2026-12-04.
- A prompt goes to every seat's provider. See [SECURITY.md](SECURITY.md).
- Each call may run for 240 seconds, and a seat may try its next model, so give a run a 10-minute limit.
- Linux with real models, a council of more than four seats, and the Codex skill folder have not run.
- The skill has run once in Claude Code. A seat whose CLI waits for a sign-in costs the run that wait: `agy` waited 60 seconds per model before it failed.
- The verdict is advice. Spending money, sending a message and changing production still need a person's yes.

## License

[MIT](LICENSE).
