<p align="center">
  <img src="docs/council-mark.svg" alt="council: every model votes alone, code counts" width="900">
</p>

<p align="center"><strong>Ask several different AI models one question, each alone, and let code count their rankings.</strong></p>

<p align="center">
  <a href="https://github.com/VortiMedia/council/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/VortiMedia/council/actions/workflows/ci.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-242321"></a>
  <a href="docs/status.md"><img alt="Status: four model CLIs proven on macOS, Linux not run" src="https://img.shields.io/badge/status-four%20model%20CLIs%20proven%20on%20macOS%2C%20Linux%20not%20run-D85A2A"></a>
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

## Repository map

| Path | What it is |
|---|---|
| [`skills/council/SKILL.md`](skills/council/SKILL.md) | The skill: the steps the agent follows. 120 lines or fewer |
| [`skills/council/scripts/council.py`](skills/council/scripts/council.py) | The prompts, the count, the receipt, and the command line |
| [`skills/council/scripts/seats.py`](skills/council/scripts/seats.py) | The seats file, one call to one model, and the fallback |
| [`skills/council/seats.example.json`](skills/council/seats.example.json) | Four example seats: `claude`, `codex`, `agy`, `grok` |
| [`scripts/install.sh`](scripts/install.sh) | Links the skill into each tool found, or removes the links |
| [`tests/`](tests) | The 31 tests |
| [`docs/how-it-works.md`](docs/how-it-works.md) | The count, the fallback and the rotation |
| [`docs/real-run.md`](docs/real-run.md) | Real runs with their output: options, no options, a fallback |
| [`docs/seats.md`](docs/seats.md) | Every field of the seats file, and how to add a seat |
| [`docs/status.md`](docs/status.md) | What is proven, tested and not run |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | Results that look like bugs and are not |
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
