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

The officer in this run is a script that approves. Edit and reject are tested separately (see "What I tested beyond the 60 claims").

## 3. Three claims right that are easy to get wrong

| Claim | Why it is easy to get wrong | Evidence used | Result |
|:--|:--|:--|:--|
| `CLM-26-10535` | One minute short of the limit | Door opened at FRA 179 minutes late | DENY, under 3 hours |
| `CLM-26-10514` | A long flight delayed between 3 and 4 hours is paid at half | DOH arrival 196 minutes late, 3968.5 km, no extraordinary cause | PAY EUR 300, not 600 |
| `CLM-26-10568` | The cause was on an earlier flight of the same aircraft | Arrival 238 minutes late; records prove a knock-on cause; officer rule A2 | DENY, extraordinary knock-on |

## 4. Three claims still wrong, and why

None. All 60 public claims match on outcome, reason, amount and money moved in the final run.

## Special cases I raised

Edge cases I thought of that the instructions do not spell out.

| # | My case | What the agent does |
|:--|:--|:--|
| 1 | PNR in any letter case, or typed with `-` or `_` | Still matches |
| 2 | Extra spaces in a name | Trim them, but keep the space between names |
| 3 | Two passengers with the same name on one booking | A person checks, so one is not paid twice |
| 4 | Dates typed in different styles, or unclear ones like `01/02/2026` | Accept clear ones, ask about unclear ones |
| 5 | Two-digit year, such as `Sep 3 26` or `26-12-01` | `Sep 3 26` is read as 2026; `26-12-01` is unclear, so it asks |
| 6 | 3-year limit for a 29 February flight | Ends on 28 February |
| 7 | Claim sent before the journey's last flight lands | Ask them to file again later |
| 8 | Flight number typed as `CVR-131`, `CVR--131`, `CVR_131` | Read as `CVR 131` |
| 9 | Meals or hotel already partly paid | Pay only the difference |
| 10 | Payment marked pending | Left as is: it counts as paid, so no second payment |
| 11 | Claims agency letter unreadable or wrongly named | Ask to send it again |
| 12 | Ticket type missing | Show an error, never assume a type |
| 13 | Bumped, or first flight cancelled, the connection is missed, and arrival is hours late | Judge arrival at the final destination |
| 14 | Officer says no | Record it and send a refusal letter with the reason |

**29 February (case 6).** A claim must be made within 3 years of the flight. A flight on 29 February 2024 has no 29 February three years later, so its last day is 28 February 2027. A claim received that day is accepted; one received on 1 March 2027 is too late. Code tests check both dates.

## What I tested beyond the 60 claims

These came out of our discussions. The 60 claims do not check them on their own.

| What was tried | What happened |
|:--|:--|
| The officer changes EUR 600 to EUR 300 | 300 is paid and the letter says 300 |
| The officer says no | Nothing is paid, a refusal letter goes out, and no approval letter can be sent |
| A passenger is turned away from a flight and misses the next one | Judged by arrival at the final destination. This first gave wrong answers, and was fixed |
| The first of two connecting flights is cancelled | Same rule, and the same fix |
| A claim is sent before the last flight has landed | The passenger is asked to file again later |
| A flight number is typed as `CVR-131` or `CVR_131` | Read as `CVR 131` |
| A passenger writes in a language other than English or German | The letter is in English and says so |
| The program is stopped while waiting for the officer, or in the middle of work | It carries on after a restart and pays once |

## 5. The officer gate

The officer gate is the point where the agent stops and waits for a human before any money moves or a refusal is sent.

**The agent stops for the officer when:**

- the total to pay is EUR 600 or more;
- it wants to refuse or reduce payment because of something outside the airline's control, such as fog;
- someone else filed the claim for the passenger, such as a claims company or a lawyer;
- the passenger mentions a lawyer, a court, a regulator or the media.

It also asks the officer when a delay is exactly 3 hours, or when the records are unclear.

**The agent does not stop** for other cases, such as refusing a delay of under 3 hours.

**The officer can** agree, change the decision or say no. If the officer says no, they pick a reason, nothing is paid, and the passenger gets a letter explaining why.

**Where I changed my mind:** I first thought every refusal should go to the officer. The airline's handbook only asks for the four cases above, and sending more than needed lowers the score.

## 6. What I tried that did not help

**Decisions I changed after checking the instructions**

| What I first wanted | Why I changed it | What it does now |
|:--|:--|:--|
| Reply in whatever language the passenger wrote in | The letter guide allows German or English only | English or German, with a sentence saying so |
| Send every refusal to the officer | The handbook needs sign-off only in four cases | Only those four cases |
| Stop a claim when the flight number or date typed is wrong | The handbook says the booking decides | Use the booked flight |
| Use the ticket price when working out payment | The handbook says price makes no difference | Amount depends on distance, not on the ticket price |
| Wait 24 hours after landing before taking a claim | The handbook has no waiting period | No waiting period, but a claim is processed only after the last flight of the booking has landed |
| Refuse a claim sent before the flight | The handbook has no refusal reason for this | Ask the passenger to file again later |
| Treat any replacement flight as meaning no money | The handbook depends on the times | None, half or full payment |
| Save officer approvals in a separate database (an idea from brainstorming with AI) | The project guide keeps them with the run | Saved in the run folder |

## 7. Stretch goals

None built. The next one would be officer notes: when the officer changes or refuses a decision, the agent would save the reason and use it on similar claims, so the same correction isn't needed twice.

## What I learned

| Concept | What it means in this project |
|:--|:--|
| Middleware | Guard rails around the AI model: the officer pause, a limit of 40 model calls, one tool at a time |
| Thread ID | The claim number, under which its progress is saved |
| Checkpointer | Saves progress to disk after every step, so a restart loses nothing |
| Human in the loop | The agent stops for an officer, and the officer's answer controls what is paid |
| Idempotency key | A label on each payment, so it is never paid twice |
| Deterministic rules | Handbook checks and sums in code: the same facts give the same answer |
| Pydantic output | A fixed form for decisions and for what the model reads from letters and receipts |
