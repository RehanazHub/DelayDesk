# DelayDesk report

## How I worked

1. **Functional analysis with AI.** I started by working out, with AI help, what the claims process has to do from a claim arriving to money and a letter going out.
2. **Tools from outputs.** We identified tools by what each step has to produce (a booking, a delay in minutes, an amount, a letter). I started with a smaller list and added tools as we went.
3. **Brainstorming use cases.** We went through use cases one by one (repeated names, care already paid, replacement flights, connections, officer rejections), each challenging the other, until we reached the current architecture.
4. **Code.** I used Claude Code to help write and commit the code.
5. **Handbook.** I also used AI to check that what we built follows the Claims Handbook v5. Where an idea of mine and the handbook differed, we went back to the handbook.

**Disclaimer:** Claude Code made many of the commits. If that is not considered good practice, I will make the commits myself in future projects.

## 1. Your tools: pure code or reading text

The full list is in `ARCHITECTURE.md`.

| Kind | Tools | Why |
|:--|:--|:--|
| Pure code | Lookups, date and delay checks, passenger and payment checks, `calculate_compensation`, `assess_claim`, `submit_decision`, `initiate_sepa_payout` | The answer is a rule or a sum. It must be the same every time, and money must not depend on a model's wording |
| Code that uses a model to read text | `check_poa`, `check_occ_and_delay_codes`, `calculate_care` | Letters, operations notes and receipts are free text |
| Code that writes letters | The three letter tools | Fixed English and German wording, as the letter guide asks. A model is used only to translate an extra sentence into German |

The handbook steps run in code inside `assess_claim`, so the agent cannot skip or reorder them.

## 2. Results

One run over all 60 public claims (`runs/final`, 27 December 2026, `anthropic:claude-haiku-5-5`).

| Measure | Result |
|:--|:--|
| Score | 100 (Level 3) |
| Exactly right (outcome, reason, amount, money) | 60 of 60 |
| Outcome accuracy | 100% |
| Officer recall | 100% |
| Over-escalation | 0% |
| Duplicate payments, wrongful denials | 0, 0 |
| Overpaid, underpaid | EUR 0, EUR 0 |

The officer in this run is a script that approves, so it does not test edit or reject. The 30 hidden claims are unknown.

## 3. Three claims right that are easy to get wrong

| Claim | Why it is easy to get wrong | Evidence used | Result |
|:--|:--|:--|:--|
| `CLM-26-10535` | One minute short of the limit | Door opened at FRA 179 minutes late | DENY, under 3 hours |
| `CLM-26-10514` | A long flight delayed between 3 and 4 hours is paid at half | DOH arrival 196 minutes late, 3968.5 km, no extraordinary cause | PAY EUR 300, not 600 |
| `CLM-26-10568` | The cause was on an earlier flight of the same aircraft | Arrival 238 minutes late; records prove a knock-on cause; officer rule A2 | DENY, extraordinary knock-on |

## 4. Three claims still wrong, and why

None. All 60 public claims match on outcome, reason, amount and money moved in the final run. The 30 hidden claims are unknown.

## Special cases I raised

Edge cases I thought of that the instructions do not spell out.

| # | My case | What the agent does |
|:--|:--|:--|
| 1 | PNR in any letter case, or typed with `-` or `_` | Still matches |
| 2 | Extra spaces in a name | Trim them, but keep the space between names |
| 3 | Two passengers with the same name on one booking | A person checks, so one is not paid twice |
| 4 | Dates typed in different styles, or unclear ones like `01/02/2026` | Accept clear ones, ask about unclear ones |
| 5 | Two-digit year, such as `26` | Read as 2026 |
| 6 | 3-year limit for a 29 February flight | Ends on 28 February |
| 7 | Claim sent before the flight lands | Ask them to file again later |
| 8 | Flight number typed as `CVR-131`, `CVR--131`, `CVR_131` | Read as `CVR 131` |
| 9 | Meals or hotel already partly paid | Pay only the difference |
| 10 | Payment marked pending | Left as is: it counts as paid, so no second payment |
| 11 | Claims agency letter unreadable or wrongly named | Ask to send it again |
| 12 | Ticket type missing | Show an error, never assume a type |
| 13 | Bumped, the replacement misses the connection, and arrival is 10 hours late | Judge arrival at the final destination |
| 14 | Officer says no | Record it and send a refusal letter with the reason |

## 5. The officer gate

**Gated (handbook A1 to A4):** a total of EUR 600 or more; an extraordinary-circumstances refusal; a claim sent by an intermediary; a mention of a lawyer, court, regulator or media. The agent asks with `request_human_approval`, and a second pause on `submit_decision` backs it up. It also asks when a delay is exactly 180 minutes or the records are unclear.

**Not gated:** other decisions, including ordinary refusals such as a delay under 3 hours.

**The officer can** approve, edit or reject. A rejection needs a reason, is recorded as a refusal with EUR 0, and the claimant gets a refusal letter.

**Where I changed my mind:** I first expected every rejection to go through the officer. The handbook limits sign-off to A1 to A4, and extra escalations cost points, so ordinary refusals go out without one.

## 6. What I tried that did not help

- **Stopping a claim when the form's flight details differ from the booking.** Dropped: the handbook says the booking decides.
- **Using the ticket price.** Dropped: it does not change the compensation.
- **My first connection fix.** It also changed one-flight bookings, and one claim then needed the officer for no reason. The final run's score showed it, and I limited the fix to connections.

## 7. Stretch goals

None built. Officer notes that carry over to later claims are the clearest next step.

## What I learned

A perfect score did not mean no bugs. Asking "what about this passenger?" found errors that the 60 claims did not.
