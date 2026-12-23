# DelayDesk: Problem Statement

**Project 2 · `P2-DELAYDESK` · Intermediate · Tue 15 Dec to Sun 27 Dec 2026**

## 1. The situation

Corvia Airways is a Vienna-based EU airline: 40 routes, 28 aircraft, about 60 flights a day to Europe, the Gulf, India and North America. This autumn was rough. Fog closed Vienna on 1 December, French air traffic controllers walked out in September, our own cabin crew struck in October, and a run of technical faults hit the A320 fleet.

Every disrupted passenger can claim money under **EU Regulation 261/2004**: EUR 250, 400 or 600 each, plus meals and hotels. The Passenger Claims Unit has thousands of claims in its inbox. A handler needs about 25 minutes per claim, because the answer is spread across four systems and a shelf of rules:

- Was the flight really 3 hours late at the **door**, or did it only land late?
- Was the "weather" code true, or did the operations log say it was a broken starter valve?
- Was the inbound aircraft late because of a bird strike (no compensation) or a hydraulic leak (compensation)?
- Did the passenger even board? Were they paid already? Is the claims company allowed to act for them?

Leadership wants an agent to do the legwork. Legal and Finance agreed on **one condition**:

> **No money moves and no refusal goes out without a human officer when the rules say so. A pending approval must survive a restart. And nobody is ever paid twice.**

## 2. What you build

**DelayDesk**: a tool-calling agent that takes a claim from the inbox and, for each one:

1. **Gathers the facts with tools** across reservations, flight operations, finance, external feeds (ATFM regulations, METAR weather) and documents (Claims Handbook, OCC duty logs, EU261 law).
2. **Decides** by the Claims Handbook v5: outcome, reason code, compensation and care, with the evidence it used.
3. **Stops for a Claims Officer** whenever the approval matrix requires it (Handbook section 8). The officer can **approve, edit or reject**. The agent can also **ask the officer a question** when the records disagree.
4. **Waits durably.** The paused claim lives in a checkpointer database. Kill the process, come back tomorrow, and resume exactly where it stopped.
5. **Acts safely.** It pays with an **idempotency key**, so a re-run or a resume never pays twice, and sends the decision letter.
6. **Learns from the officer (stretch).** When an officer edits a decision and leaves a note, the note goes into long-term memory and is used on similar claims.

Sprint 1 (RuleSmith) built an agent that learns from **tests**. Sprint 2 builds one that works for, and learns from, **a person**.

```mermaid
flowchart LR
    C["Claim<br/>(inbox)"] --> A["DelayDesk agent<br/>create_agent + tools"]
    A <--> T["Tools<br/>reservations · ops · finance<br/>ATFM · METAR · docs"]
    A --> G{"Approval matrix<br/>A1 to A4?"}
    G -->|"no"| P["Pay (idempotent)<br/>+ letter"]
    G -->|"yes"| I["interrupt()<br/>state saved in SQLite"]
    I -.->|"hours later"| O["Claims Officer<br/>approve · edit · reject"]
    O -->|"Command(resume)"| P
    O -->|"note"| M[("Officer notes<br/>long-term store")]
    M --> A
```

## 3. The catch (this is the real project)

**The data argues with itself, on purpose.** These are the situations a real claims desk meets:

| Trap | What a careless agent does |
|:--|:--|
| Passenger says "over 3 hours", door opened at +2h57 | Pays on the passenger's word |
| Flight tracker says landed +2h52, door opened at +3h03 | Refuses on touchdown time |
| Station coded "weather", OCC log says starter valve failure, METAR says CAVOK | Accepts the weather defence |
| Code 93 "late inbound": the inbound was a bird strike (excused) or a hydraulic leak (not excused) | Never follows the aircraft back |
| Tenerife is 3,613 km from Vienna | Pays EUR 600 (it is EUR 400: intra-EU) |
| CVR 7402 to Delhi was operated by Tejaswi Airlines | Pays for another airline's flight |
| Fog cancellation, passenger paid a hotel | Refuses everything (compensation no, **care yes**) |
| Handbook v4.2 is still in the folder | Uses the old EUR 400 sign-off limit |
| Claims company without a power of attorney | Pays a stranger's account |

**Human in the loop is a design problem, not a checkbox:**

- **What to gate?** Gate too little and the agent moves money it should not. Gate everything and the officers drown. The scorer measures both.
- **How to wait?** An `input()` dies with a restart. A paused graph in a checkpointer does not (Class 17, 06:21 to 26:01).
- **What happens on resume?** The paused node **runs again from its first line** ([LangGraph docs, Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts); Class 17, 50:38). Any payment made before the pause in that node fires twice, unless it is idempotent.

## 4. Rules of the game

| Rule | Why |
|:--|:--|
| One small model for the whole run (for example `gpt-4.1-mini`, `claude-haiku`, or a local model) | We grade the agent design, not the model's size |
| Every number (delay minutes, distance, amounts) comes from a **tool**, not from the model's head | Class 2 (56:00) and Class 7: determinism where it matters |
| Your agent must **never read** `eval/` | That is your honest measuring stick |
| No claim-specific code (`if claim_id == ...`) | We run your agent on **30 hidden claims** |
| Money moves only through `corvia.services.send_payment` | So the scorer sees what really happened |

## 5. What is in the data

| System | Where | What it holds |
|:--|:--|:--|
| Claims inbox | `data/claims/inbox/*.json` | 60 claims: form fields, the claimant's message (10 languages), payout details, attachment names |
| Attachments | `data/claims/attachments/` | Receipt scans, powers of attorney, boarding passes |
| Flight operations | `data/ops/corvia_ops.sqlite` | 46,500 flights (Jan 2025 to Dec 2026): scheduled and actual times to the door, delay codes, aircraft, OCC remarks |
| Reservations | `data/reservations/corvia_reservations.sqlite` | 11,800 bookings, 19,600 passengers, boarding, denied boarding, rebookings, cancellation notices, refunds |
| Finance | `data/finance/corvia_finance.sqlite` | 1,370 past compensation payments, Treasury FX rates |
| External feeds | `data/external/` | ATFM regulations (airport and en-route), METAR weather archive |
| Company documents | `data/docs/company/` | **Claims Handbook v5** (in force), v4.2 (superseded), delay code guide, letter templates |
| Operations documents | `data/docs/ops/` | 56 OCC duty logs, en-route airspace by route |
| Law | `data/docs/regulation/` | EU261 full text, 24 Court of Justice judgments, the Commission's 2024 guidelines |

Every table and field is described in [`data/README.md`](data/README.md).

## 6. Must-haves

Each item names the class where it was taught. Rewatch that part before you build it.

- [ ] **A tool-calling agent** (`create_agent` or your own LangGraph graph) with **at least 10 tools**, each doing one job with a clear docstring. *Class 2 (04:00 to 1:08:00), Class 9 (08:13 to 1:15:07), Class 20 (04:58 to 14:25)*
- [ ] **Deterministic tools for every calculation**: delay minutes from door times, great-circle distance, compensation band, care caps, FX, IBAN check. *Class 7 (31:34), Class 8 (03:35)*
- [ ] **The officer gate**: the approval matrix A1 to A4 implemented as a sign-off function on the tool that commits a decision, with **approve, edit and reject** handled. *Class 22 (17:47 to 30:24), Class 17 (48:56)*
- [ ] **An `ask_officer` tool** that pauses with `interrupt()` and uses the answer. *Class 17 (34:47 to 44:52); [docs: review tool calls](https://docs.langchain.com/oss/python/langgraph/interrupts)*
- [ ] **A durable checkpointer** (`SqliteSaver`), one `thread_id` per claim, and a demo that **kills the process while a claim waits for an officer and resumes it from a new process**. *Class 10 (37:35 to 1:21:38), Class 17 (06:21, 26:01)*
- [ ] **Idempotent payments**: every `send_payment` call carries a key built from claim, passenger and kind. Show that a resume or re-run does not pay twice. *Class 17 (50:38); [docs: rules of interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)*
- [ ] **A runaway guard**: a model call limit or tool call limit. *Class 22 (32:51 to 37:23)*
- [ ] **All 60 claims run** with `starter/run_batch.py` and are scored with `harness/score.py`.

## 7. Stretch goals

- [ ] **Officer notes in long-term memory**: when the officer edits or rejects, save a one-line note in a LangGraph store and give relevant notes to the agent on later claims. *Class 12 (18:54 to 54:11), Class 13 (16:34 to 1:35:08)*
- [ ] **Time travel after a correction**: an officer changes one fact; fork the claim's thread from the checkpoint before the decision and re-run only from there. *Class 16 (53:21 to 59:34); [docs: time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel)*
- [ ] **PII middleware**: keep IBANs and emails away from the model while tools still use them. *Class 22 (38:25), Class 28 (35:26 to 53:43)*
- [ ] **Serve your tools from a FastMCP server** and load them with `MultiServerMCPClient`. *Class 9 (1:33:01), Class 15 (44:54 to 1:00:39)*
- [ ] **An officer web page** (FastAPI or Streamlit) that lists paused claims and resumes them.
- [ ] **Streaming**: show tool steps live while a claim is decided. *Class 20 (46:25)*
- [ ] **Tracing** with LangSmith or Langfuse.

## 8. Baselines and your target

We scored three strawman agents on the 60 public claims:

| Approach | Exact decisions | Score / 100 | What went wrong |
|:--|--:|--:|:--|
| Believe the passenger: pay the distance band to everyone | 20 / 60 | 39.0 | Overpaid **EUR 10,119**, no officer ever asked |
| Perfect decisions, but **never** asks an officer | 60 / 60 | 75.0 | 19 claims moved money or refused without sign-off |
| Perfect decisions, officer on **every** claim | 60 / 60 | 85.0 | Officers reviewed 41 claims that did not need them |

We also built two real agents with `gpt-4.1-mini`, the same model, the same officer gate and the same payment rules:

| Mentor agent (`gpt-4.1-mini`) | Exact decisions | Score / 100 | What made the difference |
|:--|--:|--:|:--|
| Lookup tools only; every handbook rule written in the system prompt | 38 / 60 | 72.6 | Found the right facts, then misapplied the rules: paid a proven fog delay, mixed up the long-haul 3 to 4 hour rule and the re-routing limits; 4 claims crashed on a zero payment |
| The handbook's rules written as tools; the model runs the process | 59 / 60 | 99.0 | The model reads messages, spots lawyers and claims companies, talks to the officer and pays; code applies the rules |

**The lesson is the design, not the model.** A small model is good at reading, choosing the next step and talking to people. It is unreliable at applying a dozen numeric rules in the right order. Put the rules where they can be tested (Class 7, 31:34: control and determinism), and let the agent do what only an agent can.

**Your target is a level, not just a score.** Level 1 (the minimum delivery) is an agent that decides every claim and pays safely; Level 2 gets the officer gate right and survives a restart (score 80+); Level 3 is production grade (score 90+, and 85+ on the 30 hidden claims). `harness/score.py` prints your level; the exact checks are in the [README](README.md#three-levels).

## 9. Out of scope

Real payments, real emails, a production deployment, multi-agent systems (that is the advanced track). This is a two-week build about **one agent that does real work and knows when to stop and ask a human**.
