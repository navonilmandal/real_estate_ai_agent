import pytest
from app.agent.intent import detect_user_intents
from app.agent.state import StructuredLeadState
from app.tools.lead import update_lead
from app.agent.agent import SalesAgentOrchestrator


def test_intent_detection():
    intent1 = detect_user_intents("Saturday ko 11 baje site visit book karna hai")
    assert intent1["site_visit_intent"] is True

    intent2 = detect_user_intents("Mujhe sales agent se baat karni hai")
    assert intent2["human_escalation"] is True

    intent3 = detect_user_intents("Don't contact me again, remove my number")
    assert intent3["opt_out"] is True


def test_opt_out_workflow():
    session_id = "test-optout-session"
    update_lead.invoke({"session_id": session_id, "opted_out": True})

    orchestrator = SalesAgentOrchestrator()
    res = orchestrator.process_message(session_id, "Tell me about 3 BHK price")
    assert "opted out" in res["message"].lower()
    assert res["actions"][0]["status"] == "blocked"
