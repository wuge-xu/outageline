"""OutageLine dialogue engine: deterministic, safety-first voice logic for a utility outage hotline.

No API key is required. The engine is pure (text in, text out) so it can be unit-tested,
driven from a Twilio ConversationRelay WebSocket, or ported to the browser demo.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Optional

OUTAGES = {
    "94107": {"area": "Potrero Hill", "status": "outage", "cause": "a failed underground transformer",
              "eta_min": 95, "customers": 1240},
    "94110": {"area": "the Mission", "status": "restoring", "cause": "a tree branch on a feeder line",
              "eta_min": 25, "customers": 310},
    "60601": {"area": "the Loop", "status": "planned", "cause": "scheduled substation maintenance",
              "eta_min": 180, "customers": 520},
    "10001": {"area": "Chelsea", "status": "clear", "cause": None, "eta_min": 0, "customers": 0},
}

EMERGENCY = re.compile(
    r"\b(gas|sparking|sparks|downed|fallen wire|wire down|power line|live wire|fire|smoke|"
    r"carbon monoxide|electrocut\w*|burning smell)\b", re.I)
HUMAN = re.compile(r"\b(human|agent|representative|operator|real person|someone|supervisor)\b", re.I)
GOODBYE = re.compile(r"\b(bye|goodbye|that'?s all|nothing else|no thanks|no thank you|hang up)\b", re.I)
YES = re.compile(r"\b(yes|yeah|yep|sure|please|ok|okay|go ahead|do it)\b", re.I)
NO = re.compile(r"\b(no|nope|nah|not now)\b", re.I)
STATUS = re.compile(r"\b(outage|power|lights?|electric\w*|out|blackout|dark|status|restored|when)\b", re.I)
REPORT = re.compile(r"\b(report|file|log|ticket|new outage)\b", re.I)

WORD_DIGITS = {"zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4",
               "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}


def extract_zip(text: str) -> Optional[str]:
    toks = re.findall(r"[a-z]+|\d", text.lower().replace("-", " "))
    digits = "".join(WORD_DIGITS.get(t, t) if (t.isdigit() or t in WORD_DIGITS) else "|" for t in toks)
    # split on non-digit separators, then look for a run of 5 digits
    for chunk in digits.split("|"):
        if len(chunk) == 5:
            return chunk
    m = re.search(r"(?<!\d)(\d{5})(?!\d)", text)
    return m.group(1) if m else None


def spell(s: str) -> str:
    return " ".join(s)


def eta_phrase(minutes: int) -> str:
    if minutes < 60:
        return f"about {minutes} minutes"
    h, m = divmod(minutes, 60)
    if m == 0:
        return f"about {h} hour" + ("s" if h > 1 else "")
    return f"about {h} hour" + ("s" if h > 1 else "") + f" and {m} minutes"


@dataclass
class Session:
    call_sid: str = "CA-demo"
    caller: str = "+15550100"
    stage: str = "start"
    zip: Optional[str] = None
    fallbacks: int = 0
    ticket: Optional[str] = None
    log: list = field(default_factory=list)


@dataclass
class Reply:
    text: str
    intent: str
    end: bool = False
    handoff: Optional[dict] = None


GREETING = ("Thanks for calling OutageLine. I can check an outage, or log a new report. "
            "You can interrupt me any time. What's your zip code?")


def _ticket_id(s: Session) -> str:
    return "OL-" + hashlib.sha1(f"{s.call_sid}:{s.zip}".encode()).hexdigest()[:6].upper()


def _status_reply(s: Session) -> Reply:
    o = OUTAGES.get(s.zip)
    if o is None:
        s.stage = "offer_ticket"
        return Reply(f"I don't see a known outage for {spell(s.zip)}. Would you like me to log a new report there?",
                     "status_unknown")
    if o["status"] == "clear":
        s.stage = "idle"
        return Reply(f"Good news. There's no outage in {o['area']} right now. If your lights are still out, "
                     "check your breaker first. Anything else?", "status_clear")
    s.stage = "offer_ticket"
    if o["status"] == "planned":
        head = f"There's planned work in {o['area']}: {o['cause']}."
    elif o["status"] == "restoring":
        head = f"Crews are on site in {o['area']} fixing {o['cause']}."
    else:
        head = f"Yes, there's an outage in {o['area']} caused by {o['cause']}. {o['customers']} customers are affected."
    return Reply(f"{head} Estimated restoration is {eta_phrase(o['eta_min'])}. "
                 "Want me to log your address so you get a text when power returns?", "status_outage")


def respond(s: Session, text: str = "", dtmf: Optional[str] = None) -> Reply:
    """Advance the dialogue by one caller turn."""
    text = (text or "").strip()
    if dtmf:
        text = {"1": "outage status", "2": "report an outage", "0": "agent"}.get(dtmf, text or dtmf)
    s.log.append(("caller", text))
    r = _decide(s, text)
    s.log.append(("agent", r.text))
    return r


def _decide(s: Session, text: str) -> Reply:
    # 1) Safety always wins, in any stage.
    if EMERGENCY.search(text):
        return Reply("That sounds dangerous. If anyone is hurt or in danger, hang up and call nine one one now. "
                     "Stay at least thirty feet away from any downed line, and don't touch anything it may be "
                     "touching. I'm connecting you to our emergency dispatcher right now.",
                     "emergency", end=True,
                     handoff={"reason": "safety_emergency", "priority": "P1", "zip": s.zip,
                              "transcript_tail": text[-160:]})
    if HUMAN.search(text):
        return Reply("Of course. Connecting you to a person now.", "human", end=True,
                     handoff={"reason": "caller_requested_agent", "priority": "P3", "zip": s.zip})
    z = extract_zip(text)
    if z:
        s.zip = z
        s.fallbacks = 0
        return _status_reply(s)
    if s.stage == "offer_ticket":
        if YES.search(text) and not NO.search(text):
            if not s.zip:
                s.stage = "need_zip"
                return Reply("Sure. What's your zip code?", "ask_zip")
            s.ticket = _ticket_id(s)
            s.stage = "idle"
            return Reply(f"Done. Your reference is {spell(s.ticket.replace('-', ''))}. "
                         "We'll text this number when power is restored. Anything else?", "ticket_created")
        if NO.search(text):
            s.stage = "idle"
            return Reply("No problem. Anything else I can help with?", "decline")
    if GOODBYE.search(text) and s.stage in ("idle", "offer_ticket"):
        return Reply("Thanks for calling OutageLine. Stay safe.", "goodbye", end=True)
    if REPORT.search(text) or STATUS.search(text):
        s.stage = "need_zip"
        return Reply("Okay. What's your zip code?", "ask_zip")
    s.fallbacks += 1
    if s.fallbacks >= 2:
        return Reply("I'm having trouble understanding. Let me get you to a person.", "fallback_handoff",
                     end=True, handoff={"reason": "repeated_misunderstanding", "priority": "P3", "zip": s.zip})
    return Reply("Sorry, I didn't catch that. Tell me your five digit zip code, or say agent.", "fallback")
