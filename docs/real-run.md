# A real run

On 2026-12-04, on macOS, with the four seats of the example file. The question and the context are the two files of the [Quick start](../README.md#quick-start). The command had three options:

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

The two runs disagree in substance. The first chose splitting the README. The second says to move install to the top, and all four of its answers said to move the install steps up. This is not a fault in the count. In the open run no seat was shown "split the README" as an equal option, so it could not win. See [Things that will look like bugs](troubleshooting.md).

**A fallback, real** (three seats' ballots counted, 4.5 seconds, two options, `top` and `split`). The `claude` seat's first model was set to a name that does not exist. It answered from its next model, `claude-sonnet-5-5`, and kept the first model's error in `fallback_from`:

```json
{"seat": "claude", "model": "claude-sonnet-5-5", "ranking": ["split", "top"],
 "fallback_from": ["claude no-such-model-1: exit 1, no JSON in: There's an issue with the selected model (no-such-model-1). It may not exist or you may not have access to it."]}
```

The `grok` seat had only names that do not exist. It is listed with both errors, and has no `ranking`. The count stood at `2 of 3 ballots put split first`.
