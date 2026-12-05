# Design

Why council is built the way it is. The steps themselves are in [`SKILL.md`](../skills/council/SKILL.md), and the rules and the run are in the [README](../README.md). Terms (seat, ballot, receipt, seats file) are defined there.

## The problem

A single model's answer to "which of these should we do" carries its own taste. A person who asks three models by hand gets three answers and no rule for combining them. The first question is whether to combine them at all. The second is how: let the models talk, let one model write the summary, or count.

council counts. The sources below are why. They are weaker evidence than they look, and the last section says how.

## Where it starts

[Karpathy's llm-council](https://github.com/karpathy/llm-council) has three stages: every model answers, every model ranks all the answers, and a chair model writes the final text. Read from its `backend/council.py` on 2026-12-04: it makes 2N+1 calls (N answers, N rankings, 1 chair). Every model ranks all answers, its own included, labelled `Response A`, `B` in a fixed order with no shuffle. The count is the mean position, with no tie rule. A model that fails is dropped, with no retry. The seats are OpenRouter models. Its README calls the project "99% vibe coded".

council keeps the answer stage and the peer-rank stage. It drops the chair call, fixes the option order per seat, keeps a seat from ranking its own answer, and names a tie. The credit is Karpathy's: the shape is his.

## No chair, no debate

Three sources point the same way.

**Choi, Zhu and Li, "Debate or Vote", NeurIPS 2025** ([arXiv 2508.17536](https://arxiv.org/abs/2508.17536)). Their abstract says "Majority Voting alone accounts for most of the performance gains typically attributed to MAD" (multi-agent debate), and that debate "does not improve expected correctness". Their Table 1 averages seven benchmarks with Qwen2.5-7B:

| Method | Mean accuracy |
|---|---|
| One model | 0.7205 |
| Vote | 0.7691 |
| Debate | 0.7377 |
| One agent aggregating the others ("centralized"), the nearest thing to a chair | 0.6551 |

More debate rounds lowered accuracy: 0.7377, 0.7112 and 0.7050 at 2, 3 and 5 rounds.

**Lian, 2026-12-02** ([arXiv 2612.04570](https://arxiv.org/abs/2612.04570)). Debate was compared with the same number of independent calls. It "does not beat matched private revision". The paper says that "interaction makes them more dependent and erodes the value of voting". Debate used 7 to 27 times the input tokens. A correct agent kept its answer 99% of the time alone, and 18% of the time when three peers shared one wrong answer. On parsing, the paper found that published results flipped when answers were read properly. Its rules are that an unreadable output casts no vote and that ties are named.

**Zhao et al., "Language Model Council", NAACL 2025** ([ACL Anthology](https://aclanthology.org/2025.naacl-long.617/)). Twenty models acted as judges, with no chair and equal votes. The average consistency of a single judge was 49.2%, against 75.3% for the council's vote. The council's ranking had a Spearman correlation of 0.92 with human rankings. The paper also measures the two biases council has to design around: position bias (30.0% toward the first position) and self-preference (12 of 20 models favoured their own answer).

What council took from them:

- **Each seat answers alone.** A seat never reads another's answer before it gives its own. That keeps the ballots independent, which is what Lian says a vote loses when models interact.
- **No debate round.** There is none to add.
- **No chair.** A model that merges the ballots is one more taste. The "centralized" row above is the evidence against it, and the NAACL council has none.
- **Unreadable output casts no vote, and a tie is named.** These are Lian's two rules. A ballot that is not each id exactly once is refused. A level count returns `winner: null`.
- **Rotation, and no self-ranking.** These answer the two biases the NAACL paper measures.

## Why a seat is a command

A seat is a program with arguments, and not an API client. Three reasons:

- It uses the sign-ins you already have. Nothing to configure for a key, and no key in a file this repository reads.
- Nothing to install. There is no SDK dependency, and the scripts stay on the Python standard library.
- Any CLI or script fits. A seat for a new model is one entry in a JSON file, and a seat for an API is a short script.

The cost is that the example commands follow four CLIs' flags as they are now, and a CLI can rename a flag. `--check` exists to show that early.

Each call runs in an empty folder, and the example seats turn off tools, web and memory. A seat should judge the text it is given. The empty folder is not a sandbox: it is the flags in the seat's command that decide what a model can do.

## Why JSON for the seats file

The scripts run on Python 3.9 with the standard library only. The standard library has `json` on every version. It has a TOML reader (`tomllib`) only from 3.11, and no YAML reader. JSON has no comments, which is the price.

## Why a refused ballot moves to the next model

A ballot must rank each shown id exactly once. A ballot that does not is refused, and the seat's next model is asked. It is not repaired.

Repairing means guessing: a missing id could go last, or first, or a model could have meant another id. Each guess puts council's opinion on a seat's ballot. A refused ballot costs one more call. The error of the model that failed is kept in `fallback_from`, so the receipt shows it happened.

## Why a timed-out seat is not asked again

A call may run 240 seconds. If a seat's first model times out and its second model is asked, one seat costs two timeouts, and a council is as slow as its slowest seat. So a timeout ends that seat's turn, and the others still count. A model that fails quickly is different, and the seat moves to the next.

## Why the quorum is two

With one ballot there is no council, only one model. With two ballots there is a vote that can tie. Fewer than two stops the run with exit code 3 and the errors, because a count of one is not a count. Above two, a seat that fails costs a ballot and the run goes on, and the receipt lists the failure.

With no options the minimum has a second edge. A seat does not rank its own answer when there are three or more answers. With two seats each ranks both answers, its own included, and the two usually tie. So the docs say three or more for an open question.

## Why the receipt keeps the question

A receipt holds the question, the context, every option or answer, every ballot with its reason, and the count. It must be readable alone, a month later, by someone who was not in the chat. A verdict without its question cannot be checked. The cost is that the file holds your text in plain text, which [SECURITY.md](../SECURITY.md) says.

## Why first-place votes break ties and nothing else does

Mean position is the count. When two options share a mean, the one more seats put first has more support at the top. It is a rule you can read in one line and compute by hand.

After that nothing breaks a tie: not the seat order, not a seat's weight, not a call to a chair. A tie that remains is a real result, and the right output is "these are level, here are the reasons". A tie broken by an arbitrary rule would look like a result. The code returns `winner: null` and `tied`, and the agent tells the user.

## Not proven

The sources above are real, and they do not show what the README might seem to claim. Say so:

- **The numbers were read through summaries.** The paper numbers in this note came through summaries of the pages. Only the abstracts were checked against the source. Read the tables before you cite them.
- **The debate papers test small open models on questions with one right answer, and the same model sits in every seat.** Nothing here measures four different frontier models ranking open answers, which is what council does.
- **No source tests a chair against a count on open questions.** Where there are no options, a count cannot write a merged answer: it can only pick one of the answers the seats wrote. A chair can write a merge, and whether the merge is better is not known.
- **Rotation may not be enough.** Whether rotating the order is enough against position bias with four seats is unknown. The NAACL paper's cure is to judge each pair in both orders, which doubles the calls. council does not do that.
- **council has not been measured against one model.** It has run for real on one short question, in three runs. They show that the seat layer, the count and the fallback work. They do not show that the council decides better than one model would.
- **The runs on the README page disagree in substance.** That is explained there, and it is a reminder that the quality of a verdict depends on which options were on the table.

Until someone measures it, use the verdict as advice from several independent readers with a count you can check, and not as a ruling.
