# Status

**Proven** means it ran for real. **Tested** means automated tests only. **Not run** means neither.

| Part | Status | What ran |
|---|---|---|
| `--check` with the example seats | proven | 2026-12-04, macOS. All eight models answered `{"ok": true}` in 11 seconds: claude-sonnet-5-5, claude-haiku-5-5, gpt-6.2-sol, gpt-6-luna, Gemini 4 Hydrogen (Low), Gemini 4 Carbon (Low), grok-4.7-build-fast, grok-4.7 |
| A run with options, four seats | proven | The run in [real-run.md](real-run.md): 51.3 seconds, 3 of 4 ballots put `split` first. The `claude` seat's program was a local wrapper that supplies the sign-in token to `claude`, with the same arguments as the example file. This holds for every real run in these docs |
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
| A council choosing better than one model | not run | Not measured. See [docs/design.md](design.md#not-proven) |

[CI](../.github/workflows/ci.yml) runs the same tests on macOS with Python 3.9 and 3.13, and on Ubuntu with Python 3.13. It cannot run a council, which needs signed-in model CLIs.
