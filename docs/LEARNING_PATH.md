# Learning Path

Everything DelayDesk needs was taught in **Agent Builder** on Skool ([Classroom](https://www.skool.com/the-agent-lab-3899/classroom)). The lesson number is its position in the course's lesson list. Watch the **chapters** listed, not the whole class: about 7 hours at 1.5x.

## What to watch, in order

| # | When | Agent Builder lesson | Chapters to watch | You need it for |
|:--|:--|:--|:--|:--|
| 1 | Tue 15 Dec | **#2** *Class 2: Tool Calling and ReAct Loop* | 04:00 to 1:08:00 (what a tool is, bind_tools, tool descriptions); 1:54:00 (destructive tools and permission gating) | Designing 10+ tools the model can actually use |
| 2 | Tue 15 Dec | **#19** *Class 9: Agent in LangGraph + Travel Agent* | 08:13 to 1:00:14 (tool node, ToolMessage, the loop); 1:09:07 (create_agent) | The agent loop you build on |
| 3 | Wed 16 Dec | **#35** *Class 20: The LangChain Harness* | 04:58 to 46:25 (create_agent parameters, invoke, messages, checkpointer and thread_id) | The harness: `starter/agent.py` |
| 4 | Wed 16 Dec | **#20** *Class 10: Persistence in LangGraph, Checkpointer* | 10:43 to 46:44 (checkpoints, threads, thread_id); 1:12:09 to 1:29:08 (get_state, history, SqliteSaver) | A claim that waits overnight |
| 5 | Thu 17 Dec | **#32** *Class 17: Human in the Loop* | **The whole class** (61 minutes). Key moments: 06:21 (a restart breaks the approval), 26:01 (checkpointer, thread, interrupt, Command), 36:13 (the refund approval node), 48:56 (other gates: edit, answer, approve a tool call), 50:38 (resume reruns the node from line 1) | The core of this project |
| 6 | Thu 17 Dec | **#37** *Class 22: Prebuilt Middlewares* | 17:47 to 30:24 (HumanInTheLoopMiddleware, refund rules and the sign-off function, approve, reject, edit); 32:51 to 37:23 (call limits) | The officer gate and the runaway guard |
| 7 | Stretch | **#23** *Class 12: Long-Term Memory in LangGraph* | 18:54 to 37:51 (stores, namespaces, recall into the system prompt) | Officer notes (stretch) |
| 8 | Stretch | **#25** *Class 13: Long Term Memory, Part 2* | 16:34 to 44:12 (put, search, semantic search); 1:00:56 to 1:38:07 (a chatbot that remembers) | Officer notes, done properly (stretch) |
| 9 | Stretch | **#29** *Class 16: Time Travel* | 22:10 to 1:04:28 | Re-deciding after an officer's correction |
| 10 | Stretch | **#17** *Class 8: Thinking in LangGraph* | 39:23 to 1:04:25 (Command and goto, retry policies, surfacing errors) | Robust tools |

## Read in the LangGraph and LangChain docs

| Page | Why |
|:--|:--|
| [Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) | `interrupt()`, `Command(resume=...)`, the **rules of interrupts** (side effects before an interrupt must be idempotent), several interrupts at once |
| [Human-in-the-loop middleware](https://docs.langchain.com/oss/python/langchain/human-in-the-loop) | `interrupt_on`, `allowed_decisions`, the `when` predicate, resuming with decisions |
| [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence) and [Checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers) | Threads, `get_state`, `SqliteSaver`, how to continue a thread |
| [Stores](https://docs.langchain.com/oss/python/langgraph/stores) | Long-term memory: namespaces, `put`, `search` |
| [Time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel) | Replay and fork (stretch) |
| [Prebuilt middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in) | Call limits, PII middleware |
| [Unit testing](https://docs.langchain.com/oss/python/langchain/test/unit-testing) | Fake models for testing your graph without an API key |

**Versions.** The starter is tested with `langgraph 1.3` and `langchain 1.6` on Python 3.12. Use `create_agent` from `langchain.agents` (the old `create_react_agent` is deprecated), and read results with `result.interrupts` (`version="v2"`).

## Understand the domain first (2 hours)

1. Read [`data/docs/regulation/README.md`](../data/docs/regulation/README.md): the four questions every claim answers.
2. Read the **Claims Handbook v5** ([`data/docs/company/claims_handbook_v5.md`](../data/docs/company/claims_handbook_v5.md)) end to end. Your agent follows it; so must you.
3. Decide **three claims by hand**, opening the databases yourself: one plain delay, one weather claim, one cancellation. Write down every lookup you made: that list **is** your tool set.

## Use Claude Code on this project

1. **Plan mode first.** Ask Claude Code to read the handbook and the data README and propose a tool list. Argue with it, then approve.
2. **CLAUDE.md** for your repo: how to run the batch, "every number comes from a tool", "never read `eval/`", "payments always carry an idempotency key".
3. **Write the tools yourself**, one by one, each with a small test. Use Claude Code to review and to write tests.
4. **Never let it hard-code answers from `eval/`.** We run hidden claims.

## Suggested plan

| Days | Focus | Output |
|:--|:--|:--|
| Tue 15 to Wed 16 Dec | Videos 1 to 4, read the handbook, decide 3 claims by hand | Tool list and a diagram |
| Thu 17 to Fri 18 Dec | Videos 5 and 6. Build the read-only tools and test them | 10+ tools, each tested |
| Sat 19 to Mon 21 Dec | Agent, system prompt, officer gate (A1 to A4), ask_officer | First full batch run scored |
| Tue 22 to Wed 23 Dec | Payments with idempotency keys, letters, restart demo | All must-haves working |
| Thu 24 to Sat 26 Dec | Fix the misses the scorer shows, one stretch goal | Score of 80 or more |
| Sun 27 Dec | Report and demo video | **Submission (due Sunday)** |
