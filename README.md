# OutageLine

Safety-first voice agent for utility outage hotlines, built for **Twilio ConversationRelay**.

A caller says "my power is out" and a zip code. OutageLine looks up the outage, gives cause and restoration ETA, offers a text-back ticket, and **instantly escalates any gas / sparks / downed-wire mention to 911 guidance plus a P1 human handoff**, in any dialogue state. Callers can barge in (`interrupt`), use the keypad (`dtmf`), or press 0 for a person.

- Live browser demo (same engine, no install): https://wuge-xu.github.io/outageline/
- Hackathon track: Utility Hotline (Voice AI Agent)

## Why it is different
Voice agents that route everything through an LLM can be slow, can hallucinate ETAs, and can treat "I smell gas" like any other turn. OutageLine keeps a deterministic, tested core (<1 ms/turn) for status, safety and handoff, and speaks via ConversationRelay's STT/TTS. An LLM can be added later for free-form phrasing without touching the safety path.

## Architecture
```
Phone -> Twilio -> POST /voice (TwiML <Connect><ConversationRelay url=wss://HOST/ws>)
                -> WS /ws : setup | prompt | dtmf | interrupt  ->  text | end(handoffData)
outageline/engine.py  pure dialogue logic (zip parsing incl. spoken digits, outage lookup, tickets, safety)
outageline/server.py  FastAPI: TwiML + ConversationRelay WebSocket + /health metrics
docs/engine.js        identical engine for the GitHub Pages demo (verified against the same scenarios)
```

## Run
```bash
pip install -e ".[dev]"
pytest                          # 17 tests: scenarios, zip parsing, TwiML, full WebSocket call
node tests/run_js_scenarios.js  # 14/14 browser-engine turns match Python
uvicorn outageline.server:app --port 8000
ngrok http 8000                 # then set PUBLIC_HOST=<ngrok host>, point your Twilio number's voice webhook to https://<host>/voice
```

## Honest status
- Verified locally: protocol tests over a real FastAPI WebSocket, TwiML output, browser demo.
- Not included: a live Twilio phone number (needs the team's own Twilio account); outage data is a small fixture in `engine.py` to be replaced by the utility's outage API.

License: Apache-2.0
