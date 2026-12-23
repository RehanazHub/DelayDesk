<div align="center">

# What to Submit

### DelayDesk &nbsp;·&nbsp; `P2-DELAYDESK`

**Due Sunday 27 December 2026**

</div>

## Checklist

| # | Deliverable | Where | Details |
|:--|:--|:--|:--|
| 1 | **Code repository** | Your Git repo | README with setup and one command to run the batch. Never commit API keys. |
| 2 | **Batch run** | `runs/final/` | `decisions.jsonl`, `ledger.jsonl`, `officer_log.jsonl`, `outbox.jsonl` from one clean run over all 60 claims |
| 3 | **Score** | `runs/final/score_gold_public.json` | Output of `python harness/score.py runs/final` |
| 4 | **Architecture** | `submission/ARCHITECTURE.md` | A diagram, your tool list (one line each), the officer gate rules, where state lives |
| 5 | **Report** | `submission/REPORT.md` | See below |
| 6 | **Restart proof** | `submission/restart.md` | Terminal output: a claim pauses, the process is killed, a new process lists it as pending and resumes it |
| 7 | **Demo video** | Link in your README | 5 minutes |

## The report (`submission/REPORT.md`)

1. **Your tools**: which ones are pure code, which ones read text, and why.
2. **Results table**: your score, outcome accuracy, officer recall, over-escalation, wrong payments.
3. **Three claims your agent got right that are easy to get wrong**, with the evidence it used.
4. **Three claims it still gets wrong**, and why you think so.
5. **Your officer gate**: what you gated, what you did not, and one case where you changed your mind.
6. **What you tried that did not help.**
7. **Stretch goals** you built, if any (for example officer notes: one note and a later claim that used it).

## Levels

| Level | Name | You need (on the 60 public claims) |
|:--|:--|:--|
| **1** | An agent that decides and pays safely (**minimum delivery**) | every claim decided; outcome right on 70%+; the officer gate stops at least half of the claims that need an officer; no claim paid twice |
| **2** | The officer gate, done right | outcome right on 85%+; 90%+ of officer claims reach the officer; at most 15% of other claims sent to the officer; no wrongful denial; score 80+; `submission/restart.md` proves a paused claim survives a restart |
| **3** | Production grade | 90%+ exactly right (outcome, reason, amount and money moved); every officer claim reaches the officer; overpaid at most EUR 50; score 90+; and 85+ on the 30 hidden claims the mentors run |

`python harness/score.py runs/<run>` prints every check and your level. Each level needs every check of the levels below it.
Finish Level 1 before you polish anything: a working, safe agent that decides every claim is a real delivery.

Your submission states the level your final run reaches (`runs/final/score_gold_public.json` has a `level` field).

## How you are graded

| Area | Weight |
|:--|--:|
| Human in the loop works as specified: gate A1 to A4, approve, edit and reject, ask_officer, durable pause and resume, no double payment | 35% |
| Decision quality on the **30 hidden claims**, run by mentors with the officer bot | 25% |
| Tool design: deterministic calculations, clear tools, nothing hard-coded | 25% |
| Report and demo | 15% |

## Your demo video must show

1. The architecture in 30 seconds.
2. A claim that **pauses** for the officer. You, as the officer, **edit** the decision, and the edited version is what gets paid.
3. You **kill the process** while another claim waits, start a new one, and **resume** it.
4. Your score table, and one thing you learned about putting a human in an agent's loop.

## How mentors run your agent on hidden claims

```bash
DELAYDESK_RUN=hidden DELAYDESK_INBOX=<hidden inbox> DELAYDESK_ATTACHMENTS=<hidden attachments> python -m starter.run_batch
python harness/score.py runs/hidden <hidden gold>
```

Your agent must read the inbox and attachments paths from these environment variables (the starter already does).
