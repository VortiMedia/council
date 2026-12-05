---
name: council
description: Ask several different AI models one question, each alone, and let code count their rankings. Use when the user asks for a council or an llm-council run, or to pick between candidate answers that one model should not settle alone.
---

# Council

`scripts/council.py` in this skill's folder is the council. Each seat is a different model, set in the seats file (`~/.council/seats.json`). Every seat reads the same text alone, and code counts the ballots: mean position, then first-place votes. No seat reads another's answer before its own, and no chair writes a final text.

A seat judges only the question and the context you write. It has no memory of this chat, and the example seats run with no tools and no web.

## 1. Pick the tool

| The question | Use |
| --- | --- |
| A fixed rule over exact fields | Plain code |
| A fact someone has published | A search |
| A choice between candidate answers, plans or wordings where a single model's taste would decide | **The council** |

## 2. Write the question and the context

- **Question**: one or two sentences that end in the decision, in a file.
- **Context**: every fact a stranger needs, in a second file: numbers, constraints, what the user said, what was tried. Facts only, with no hint of which answer you prefer.
- **Options**, when you already hold the candidates: two or more, each with a short id (letters, digits, `_ . -`) and its full text. Word them to the same length and detail, because a thin option loses on wording.

Check: a person who has never seen this chat could answer from the two files.

## 3. Run it

`COUNCIL` below is `python3 <this skill's folder>/scripts/council.py`. If it prints `no seats file`, stop and show the user the README's quick start: the seats are theirs to choose.

Candidates in hand (one call a seat, about a minute):

```sh
$COUNCIL --question-file q.txt --context-file facts.txt \
  --option cron="A cron line on the server" --option queue="A job on the existing queue"
```

No candidates (each seat answers in at most 250 words, then ranks the other seats' answers; two calls a seat, one to three minutes):

```sh
$COUNCIL --question-file q.txt --context-file facts.txt
```

`--question-file -` reads standard input. `--options-file options.json` takes the options as one JSON object, id to text. `--seats a,b,c` asks only those seats. Give the command a 10-minute limit: each model call may run 240 seconds, and a seat may fall back to its next model.

## 4. Read the verdict

Standard output is one JSON object; the same object with the question is saved at `receipt`.

- `winner`: the option id (or the answer's letter) with the best mean position. `null` means a tie, and `tied` names the level ids.
- `agreement`: for example `3 of 4 ballots put queue first`.
- `order`: every option with `mean_position`, `first` and `ballots`.
- `ballots`: per seat, its `model`, `ranking`, `reason` and `fallback_from` (the errors of the models asked before the one that answered), or its `error`.
- `answer`, `winner_seat`, `answers`: with no options, the winning text word for word and who wrote it.
- `receipt`: `null` with a `receipt_error` when the file could not be written; the verdict still stands.

Exit 2 is a request or a seats file the council cannot use; fix it. Exit 3 means fewer than two seats returned a ballot: report the errors it printed and stop.

## 5. Report it

Give the user the winner in their words, the `agreement` line, the reason of each seat that ranked another option first, any seat that failed, and the receipt path. Quote the winning answer; a rewrite is your text, not the council's.

On a tie, say it is a tie and give both sides' reasons. One run is the council's answer: a second run made to get a different winner is not a council.

Check: every claim in your reply is a field of the JSON.

## Limits

- With no options, keep three or more seats: two seats each rank their own answer too, and usually tie.
- The count is exact; the ballots are not. The same ballots always give the same verdict, and a rerun can return different ballots.
- A seat moves to its next model when a call fails or returns a ballot that is not each id exactly once. A seat that timed out is not asked again.
- The verdict is advice. Spending money, sending a message and changing production still need the user's yes.
