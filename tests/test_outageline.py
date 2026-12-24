import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from outageline.engine import Session, extract_zip, respond
from outageline.server import app

SCEN = json.loads((Path(__file__).parent / "scenarios.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("sc", SCEN, ids=[s["name"] for s in SCEN])
def test_scenarios(sc):
    s = Session(call_sid="CAtest")
    for t in sc["turns"]:
        r = respond(s, t.get("say", ""), dtmf=t.get("dtmf"))
        assert r.intent == t["intent"], (t, r)
        for k in ("has", "has2"):
            if k in t:
                assert t[k] in r.text, (t[k], r.text)
        assert r.end == t.get("end", False)
        if "priority" in t:
            assert r.handoff["priority"] == t["priority"]


@pytest.mark.parametrize("text,zip_", [
    ("my zip is 94107", "94107"), ("nine four one oh seven", "94107"),
    ("9 4 1 0 7", "94107"), ("one two three", None), ("order 1234567", None)])
def test_zip_extraction(text, zip_):
    assert extract_zip(text) == zip_


def test_twiml_connects_conversation_relay():
    c = TestClient(app)
    r = c.post("/voice", headers={"host": "demo.example.com"})
    assert r.status_code == 200 and "<ConversationRelay" in r.text
    assert 'url="wss://demo.example.com/ws"' in r.text and "interruptible" in r.text


def test_websocket_protocol_full_call():
    c = TestClient(app)
    with c.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"type": "setup", "callSid": "CA123", "from": "+15551234567"}))
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "power is out", "lang": "en-US", "last": True}))
        m = json.loads(ws.receive_text())
        assert m == {"type": "text", "token": m["token"], "last": True} and "zip" in m["token"]
        ws.send_text(json.dumps({"type": "interrupt", "utteranceUntilInterrupt": "Okay. What's"}))
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "9 4 1 0 7", "last": True}))
        assert "transformer" in json.loads(ws.receive_text())["token"]
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "I smell gas", "last": True}))
        assert "nine one one" in json.loads(ws.receive_text())["token"]
        end = json.loads(ws.receive_text())
        assert end["type"] == "end"
        data = json.loads(end["handoffData"])
        assert data["priority"] == "P1" and data["callSid"] == "CA123" and data["zip"] == "94107"
    assert c.get("/health").json()["interrupts"] >= 1


def test_dtmf_and_partial_prompts_ignored():
    c = TestClient(app)
    with c.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "par", "last": False}))
        ws.send_text(json.dumps({"type": "dtmf", "digit": "1"}))
        assert "zip" in json.loads(ws.receive_text())["token"]


def test_turn_latency_is_tiny():
    c = TestClient(app)
    c.get("/health")
    assert c.get("/health").json()["max_turn_ms"] < 50
