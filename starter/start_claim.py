"""Run one claim and stop when it needs an officer. Nobody answers automatically.

    python -m starter.start_claim CLM-26-10544
    python -m starter.officer_console CLM-26-10544    # then you answer
"""
import sys

from starter.agent import build_agent

claim_id = sys.argv[1]
config = {"configurable": {"thread_id": claim_id}, "recursion_limit": 80}
agent = build_agent()
if agent.get_state(config).values:
    sys.exit(f"{claim_id} was already started in this run. Use another DELAYDESK_RUN name.")
result = agent.invoke({"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]}, config, version="v2")
print("WAITING FOR AN OFFICER" if result.interrupts else "Finished without needing an officer.")
