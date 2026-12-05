# Things that will look like bugs

**Two runs of the same question chose different things.** A rerun can return different ballots, because models are not deterministic. The count is exact: the same ballots always give the same verdict. One run is the council's answer. A second run made to get a different winner is not a council.

**The open run and the options run disagree.** With no options, each seat writes its own answer, and only those answers can win. The question never put "split the README" on the table as an equal option, so no seat wrote it. Pass the candidates with `--option` when you have them.

**`winner` is `null`.** That is a tie. The options are level on mean position and on first-place votes. `tied` names them, and the ballots hold each seat's reason. Give both sides' reasons to whoever decides. council does not break a tie with a coin or a chair.

**A seat has `error` and no `ranking`.** Every model of that seat failed, or the seat timed out. The `error` text has the output of each. The other seats still count. The run stops with exit code 3 only when fewer than two ballots came back.

**The agreement line counts fewer ballots than there are seats.** In the open mode a seat's ballot leaves out its own answer, so an answer is on one ballot fewer than there are seats. `2 of 3 ballots put D first` is four seats, and D was on three ballots.

**A seat answered from a model you did not list first.** Look at `fallback_from`. The first model failed or returned a ballot that did not rank each id exactly once.

**The same options appear in a different order in each seat's prompt.** That is the rotation, and it is on purpose.

**A seat's reason ends mid-sentence.** A reason is cut at 600 characters in the output.

**The winning answer is longer than 250 words.** The limit is in the prompt. Code does not cut an answer.

**`no seats file`.** Copy `seats.example.json` to `~/.council/seats.json` first. See [Quick start](../README.md#quick-start).

**Nothing happened after install.** Start a new session. A tool loads skills when it starts.

**`install.sh` printed `REFUSED`.** A real file, folder, or other link is already at that path. Another skill may be named `council`. The script overwrote nothing. Look at the path before you decide.

**`receipt` is `null`.** The receipts folder could not be written, and `receipt_error` says why. The verdict still stands.
