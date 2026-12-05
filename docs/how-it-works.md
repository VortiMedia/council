# How it works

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
