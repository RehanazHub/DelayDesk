import ast
import inspect
import sqlite3
from typing import TypedDict

import pytest
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from harness import officer_bot
from starter import officer_console, tools

EVIDENCE = {"flight": "CVR 131", "delay": "door open +180 min"}


class State(TypedDict, total=False):
    args: dict
    answer: dict


def build(db):
    """A one-step agent around the tool, with a real SQLite checkpointer."""
    graph = StateGraph(State)
    graph.add_node("ask", lambda s: {"answer": tools.ask_officer.invoke(s["args"])})
    graph.add_edge(START, "ask")
    graph.add_edge("ask", END)
    agent = graph.compile(checkpointer=SqliteSaver(sqlite3.connect(db, check_same_thread=False)))
    agent.checkpointer.setup()
    return agent


CONFIG = {"configurable": {"thread_id": "C1"}}
ARGS = {"claim_id": "C1", "delay_min": 180, "evidence": EVIDENCE}


def start(tmp_path, **changes):
    agent = build(str(tmp_path / "checkpoints.sqlite"))
    return agent, agent.invoke({"args": {**ARGS, **changes}}, CONFIG)


@pytest.mark.parametrize("approved", [True, False])
def test_pauses_and_resumes_after_a_restart(tmp_path, approved):
    agent, paused = start(tmp_path)
    assert paused["__interrupt__"][0].value == {
        "type": "ask_officer", "claim_id": "C1", "delay_min": 180, "evidence": EVIDENCE,
        "question": "The arrival delay is exactly 180 minutes. Is compensation due?"}
    later = build(str(tmp_path / "checkpoints.sqlite"))  # a new process would do the same
    done = later.invoke(Command(resume={"type": "answer", "approved": approved, "answer": "checked"}), CONFIG)
    assert done["answer"] == {"status": "OK", "comp_due": approved, "officer_note": "checked", "error": None}


def test_other_question_needs_a_reason(tmp_path):
    _, paused = start(tmp_path, delay_min=None, reason="Boarding record unclear")
    assert paused["__interrupt__"][0].value["question"] == "Boarding record unclear"


@pytest.mark.parametrize("changes,message", [
    ({"delay_min": 181}, "not exactly 180"), ({"delay_min": 179}, "not exactly 180"), ({"delay_min": None}, "not exactly 180"),
    ({"claim_id": " "}, "claim_id and evidence"), ({"evidence": None}, "claim_id and evidence")])
def test_does_not_interrupt_the_officer(tmp_path, changes, message):
    _, done = start(tmp_path, **changes)
    assert "__interrupt__" not in done
    assert (done["answer"]["status"], done["answer"]["comp_due"]) == ("ERROR", None)
    assert message in done["answer"]["error"]


@pytest.mark.parametrize("reply", ["yes", {"answer": "ok"}, {"approved": "no"}])
def test_unclear_reply_is_not_a_ruling(tmp_path, reply):
    agent, _ = start(tmp_path)
    done = agent.invoke(Command(resume=reply), CONFIG)
    assert (done["answer"]["status"], done["answer"]["comp_due"]) == ("ERROR", None)


def test_the_project_test_officer_is_understood(tmp_path, monkeypatch):
    monkeypatch.setattr(officer_bot, "run_dir", lambda: str(tmp_path))
    agent, paused = start(tmp_path)
    reply = officer_bot.OfficerBot().review("C1", paused["__interrupt__"][0].value)
    done = agent.invoke(Command(resume=reply), CONFIG)
    assert (done["answer"]["comp_due"], done["answer"]["officer_note"]) == (True, officer_bot.NO_INFO)


@pytest.mark.parametrize("typed,approved", [(["yes", "fine"], True), (["maybe", "no", "not due"], False)])
def test_console_lets_the_officer_say_no(tmp_path, monkeypatch, typed, approved):
    agent, _ = start(tmp_path)
    answers = iter(typed)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    officer_console.review(agent, "C1")
    answer = agent.get_state(CONFIG).values["answer"]
    assert (answer["comp_due"], answer["officer_note"]) == (approved, typed[-1])


def test_no_try_around_the_interrupt():
    tree = ast.parse(inspect.getsource(tools.ask_officer.func).lstrip("@tool\n"))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Try)]
