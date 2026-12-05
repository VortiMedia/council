# Contributing

## Run the tests

```sh
python3 -m unittest discover -s tests
```

The tests use the standard library only and call no model. The seats are a stand-in program named in a real seats file, so the seat layer runs as it does for a model. They never touch `~/.council` or your skill folders. [CI](.github/workflows/ci.yml) runs them on macOS with Python 3.9 and 3.13, and on Ubuntu with Python 3.13.

## Report a bug

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md). A good report has:

- The command you ran, with the options.
- The JSON it printed, or the error and the exit code.
- Which seat or model was wrong, from `ballots`.
- What you expected instead, and why.

Remove private text first: names, paths, hosts, emails and client details. A receipt holds your question and context in plain text, so read it before you paste it.

## Propose a change

The skill is `skills/council/SKILL.md`. It stays at 120 lines or fewer, and `tests/test_skill.py` checks that.

1. Say which run showed the problem: the command, what the council did, and what it should have done.
2. Change the fewest words that fix it. Replace words. Do not add a paragraph.
3. If a verdict field or an exit code changes, change `council.py`, `SKILL.md` and the README together, and add a test.
4. Run the tests.

A change to the count (mean position, then first-place votes, then a named tie), to the quorum, or to the fallback rule needs a reason from a real run or a source. See [docs/design.md](docs/design.md).

To add a seat to `seats.example.json`, run `council.py --check` with it and say which CLI version you used.

## Status words

Use these words, and only for what ran:

- **proven**: it ran for real.
- **tested**: automated tests only.
- **not run**: neither.

Say in the pull request which one your change has.
