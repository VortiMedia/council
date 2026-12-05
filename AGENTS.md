# AGENTS.md

council is one agent skill, `skills/council`, and two small scripts that ask several models one question and count their rankings. The seat layer and the count ran for real with four model CLIs on macOS, and the skill ran once in Claude Code. It has not run in Codex.

Pick one branch:

- **The user wants this installed:** go to [Install](#install).
- **The user wants this repo changed:** go to [Change the repo](#change-the-repo).
- **The user wants a council run:** use the `council` skill, and read [`SKILL.md`](skills/council/SKILL.md) first. If the skill is absent, install first.

## Install

Run [Quick start](README.md#quick-start) in order, with these gates:

| Step | Gate |
|---|---|
| Clone | Put the repo at `~/council`. The commands in the README use that path. |
| `scripts/install.sh` prints `REFUSED` | Show the user the path and the line. Stop. The script overwrites nothing, and the user decides. |
| Seats file | Do not write `~/.council/seats.json` from memory. Copy `seats.example.json`, then ask the user which model CLIs they have and are signed in to. Delete the seats they lack, or edit the commands. Two seats is the minimum. |
| `--check` | Run it after the seats file is set. A model that does not print `"ok": true` is a command or a model name to fix, or a CLI that is not signed in. Do not sign in for the user. |
| A real run | It sends the question and the context to every seat's provider, and each call may take up to 240 seconds. Ask the user before you send anything private. |
| Codex | The install link follows Codex's skill folder shape. It has not run. Say so. |

Install is done when all of these hold:

- `scripts/install.sh` printed `linked` or `ok` for each tool the user has, and no `REFUSED`.
- `python3 -m unittest discover -s ~/council/tests` passes.
- `council.py --check` shows at least two seats with an answering model.
- The user knows to start a new session. A skill loads when the tool starts.

Report what ran and what did not.

## Change the repo

- Run `python3 -m unittest discover -s tests` before each push. A change that breaks a test is not done.
- `skills/council/SKILL.md` stays at 120 lines or fewer. `tests/test_skill.py` checks it. Cut a line before you add one.
- The verdict fields and the exit codes are named in `SKILL.md`, the README and `council.py`. Change them together, and add a test.
- Standard library only. Python 3.9 must keep working.
- The tests call no model. A seat in a test is a stand-in program named in a real seats file. Do not call a model CLI from a test.
- No private names, home paths, hostnames or emails in any file. Write `~` for a home folder.
- Commit with a GitHub noreply email.
- Status words are *proven* (it ran for real), *tested* (automated tests only), and *not run*. Use the word that matches what ran. A test that fakes the model proves only the test.
- A change to the README's commands or output needs a run of those commands. Copy real output.
