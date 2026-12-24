"""FastAPI server for Twilio ConversationRelay.

POST /voice  -> TwiML that connects the call to wss://<host>/ws via <ConversationRelay>
WS   /ws     -> ConversationRelay protocol: setup / prompt / dtmf / interrupt  ->  text / end
"""
from __future__ import annotations

import json
import os
import time
from xml.sax.saxutils import quoteattr

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response

from .engine import GREETING, Session, respond

app = FastAPI(title="OutageLine")
METRICS = {"calls": 0, "turns": 0, "handoffs": 0, "interrupts": 0, "max_turn_ms": 0.0}


def twiml(ws_url: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<Response>\n  <Connect>\n'
        f"    <ConversationRelay url={quoteattr(ws_url)} welcomeGreeting={quoteattr(GREETING)} "
        'voice="en-US-Journey-O" ttsProvider="Google" transcriptionProvider="Deepgram" '
        'dtmfDetection="true" interruptible="true"/>\n  </Connect>\n</Response>\n'
    )


@app.get("/health")
def health():
    return {"ok": True, **METRICS}


@app.api_route("/voice", methods=["GET", "POST"])
async def voice(request: Request):
    host = os.environ.get("PUBLIC_HOST") or request.headers.get("host", "localhost:8000")
    scheme = "ws" if host.startswith(("localhost", "127.")) else "wss"
    return Response(twiml(f"{scheme}://{host}/ws"), media_type="text/xml")


@app.get("/", response_class=HTMLResponse)
def index():
    return "<h1>OutageLine</h1><p>POST /voice for TwiML, WebSocket at /ws. Browser demo: docs/index.html</p>"


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    sess = Session()
    METRICS["calls"] += 1
    try:
        while True:
            msg = json.loads(await sock.receive_text())
            kind = msg.get("type")
            if kind == "setup":
                sess = Session(call_sid=msg.get("callSid", "CA-unknown"), caller=msg.get("from", ""))
                continue  # welcomeGreeting is spoken by ConversationRelay from TwiML
            if kind == "interrupt":
                METRICS["interrupts"] += 1
                sess.log.append(("interrupt", msg.get("utteranceUntilInterrupt", "")))
                continue
            if kind not in ("prompt", "dtmf"):
                continue
            t0 = time.perf_counter()
            if kind == "dtmf":
                r = respond(sess, "", dtmf=(msg.get("digit") or {}).get("digit") if isinstance(msg.get("digit"), dict) else msg.get("digit"))
            else:
                if msg.get("last") is False:
                    continue
                r = respond(sess, msg.get("voicePrompt", ""))
            METRICS["turns"] += 1
            METRICS["max_turn_ms"] = max(METRICS["max_turn_ms"], (time.perf_counter() - t0) * 1000)
            await sock.send_text(json.dumps({"type": "text", "token": r.text, "last": True}))
            if r.end:
                if r.handoff:
                    METRICS["handoffs"] += 1
                payload = {"type": "end"}
                if r.handoff:
                    payload["handoffData"] = json.dumps({**r.handoff, "callSid": sess.call_sid})
                await sock.send_text(json.dumps(payload))
    except WebSocketDisconnect:
        pass
