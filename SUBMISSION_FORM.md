# SUBMISSION_FORM - Twilio Voice AI Hackathon (https://twilio.devpost.com/)

Track: **The Voice AI Agent / Utility Hotline**
Submit at: https://twilio.devpost.com/ -> "Enter a Submission" (deadline Jan 25, 2027, 5:00 PM PST)

## Project name
OutageLine

## Elevator pitch (tagline)
A safety-first voice agent for utility outage hotlines on Twilio ConversationRelay: instant outage status, text-back tickets, and an unconditional gas/downed-wire override that hands off to a human in one turn.

## Inspiration
During storms, utility hotlines are flooded with "is my power out?" calls, while the rare "I smell gas" call is the one that cannot wait. Generic LLM voice bots treat both the same.

## What it does
- Answers a call through Twilio ConversationRelay, asks for a zip code (understands spoken digits like "nine four one oh seven"), and reports cause, customers affected, and restoration ETA.
- Offers a text-back ticket with a spoken reference code.
- Any mention of gas, sparks, fire, or downed lines overrides every state: tells the caller to dial 911, keeps distance, and ends the call with a P1 handoff payload (`handoffData`) for the dispatcher.
- Supports barge-in (`interrupt`), keypad (`dtmf`: 1 status, 2 report, 0 person), and hands off after two failed turns.

## How we built it
Python FastAPI. `POST /voice` returns `<Connect><ConversationRelay>` TwiML; `WS /ws` implements the ConversationRelay protocol (setup, prompt, dtmf, interrupt -> text, end). The dialogue core is deterministic and unit tested (<1 ms/turn), identical logic ships as JavaScript for the live browser demo.

## Challenges
Keeping safety logic unambiguous (one regex gate checked before all other intents, tested after every state), and making zip parsing robust to how speech-to-text transcribes digits.

## Accomplishments
17 pytest tests incl. a full WebSocket call, and 14/14 matching turns between the Python and browser engines (CI runs both).

## What we learned
In voice, latency and safety belong in code you can test; an LLM should only be the phrasing layer.

## What's next
Plug in a real outage API, optional LLM phrasing behind the safety gate, SMS via Twilio Messaging for the ticket text-back, multilingual voices.

## Built with
Twilio ConversationRelay, Python, FastAPI, WebSockets, JavaScript, GitHub Pages

## Links
- Code repository (Apache-2.0): https://github.com/wuge-xu/outageline
- Live interactive demo: https://wuge-xu.github.io/outageline/
- Demo video (upload to YouTube/Vimeo, then paste URL): file `demo-outageline.mp4` (~85 s, 1080p, English narration)
- Live phone number: **to be added by submitter** (see README: run `uvicorn`, expose with ngrok, point a Twilio number's voice webhook to `/voice`). Needs the submitter's own Twilio account.
