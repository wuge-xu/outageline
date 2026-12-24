/* Browser/Node port of outageline/engine.py. Verified against tests/scenarios.json by tests/run_js_scenarios.js */
(function (root) {
  const OUTAGES = {
    "94107": { area: "Potrero Hill", status: "outage", cause: "a failed underground transformer", eta_min: 95, customers: 1240 },
    "94110": { area: "the Mission", status: "restoring", cause: "a tree branch on a feeder line", eta_min: 25, customers: 310 },
    "60601": { area: "the Loop", status: "planned", cause: "scheduled substation maintenance", eta_min: 180, customers: 520 },
    "10001": { area: "Chelsea", status: "clear", cause: null, eta_min: 0, customers: 0 },
  };
  const EMERGENCY = /\b(gas|sparking|sparks|downed|fallen wire|wire down|power line|live wire|fire|smoke|carbon monoxide|electrocut\w*|burning smell)\b/i;
  const HUMAN = /\b(human|agent|representative|operator|real person|someone|supervisor)\b/i;
  const GOODBYE = /\b(bye|goodbye|that'?s all|nothing else|no thanks|no thank you|hang up)\b/i;
  const YES = /\b(yes|yeah|yep|sure|please|ok|okay|go ahead|do it)\b/i;
  const NO = /\b(no|nope|nah|not now)\b/i;
  const STATUS = /\b(outage|power|lights?|electric\w*|out|blackout|dark|status|restored|when)\b/i;
  const REPORT = /\b(report|file|log|ticket|new outage)\b/i;
  const WD = { zero: "0", oh: "0", o: "0", one: "1", two: "2", three: "3", four: "4", five: "5", six: "6", seven: "7", eight: "8", nine: "9" };
  const GREETING = "Thanks for calling OutageLine. I can check an outage, or log a new report. You can interrupt me any time. What's your zip code?";

  function extractZip(text) {
    const toks = text.toLowerCase().replace(/-/g, " ").match(/[a-z]+|\d/g) || [];
    const digits = toks.map(t => (/^\d$/.test(t) || t in WD) ? (WD[t] || t) : "|").join("");
    for (const c of digits.split("|")) if (c.length === 5) return c;
    const m = text.match(/(?<!\d)(\d{5})(?!\d)/);
    return m ? m[1] : null;
  }
  const spell = s => s.split("").join(" ");
  function eta(m) {
    if (m < 60) return `about ${m} minutes`;
    const h = Math.floor(m / 60), r = m % 60;
    return `about ${h} hour${h > 1 ? "s" : ""}` + (r ? ` and ${r} minutes` : "");
  }
  function newSession(sid) { return { call_sid: sid || "CA-demo", stage: "start", zip: null, fallbacks: 0, ticket: null, log: [] }; }
  function ticketId(s) {
    let h = 5381; const str = s.call_sid + ":" + s.zip;
    for (const ch of str) h = ((h << 5) + h + ch.charCodeAt(0)) >>> 0;
    return "OL-" + h.toString(16).toUpperCase().padStart(6, "0").slice(0, 6);
  }
  function statusReply(s) {
    const o = OUTAGES[s.zip];
    if (!o) { s.stage = "offer_ticket"; return { text: `I don't see a known outage for ${spell(s.zip)}. Would you like me to log a new report there?`, intent: "status_unknown" }; }
    if (o.status === "clear") { s.stage = "idle"; return { text: `Good news. There's no outage in ${o.area} right now. If your lights are still out, check your breaker first. Anything else?`, intent: "status_clear" }; }
    s.stage = "offer_ticket";
    let head;
    if (o.status === "planned") head = `There's planned work in ${o.area}: ${o.cause}.`;
    else if (o.status === "restoring") head = `Crews are on site in ${o.area} fixing ${o.cause}.`;
    else head = `Yes, there's an outage in ${o.area} caused by ${o.cause}. ${o.customers} customers are affected.`;
    return { text: `${head} Estimated restoration is ${eta(o.eta_min)}. Want me to log your address so you get a text when power returns?`, intent: "status_outage" };
  }
  function decide(s, text) {
    if (EMERGENCY.test(text)) return { text: "That sounds dangerous. If anyone is hurt or in danger, hang up and call nine one one now. Stay at least thirty feet away from any downed line, and don't touch anything it may be touching. I'm connecting you to our emergency dispatcher right now.", intent: "emergency", end: true, handoff: { reason: "safety_emergency", priority: "P1", zip: s.zip } };
    if (HUMAN.test(text)) return { text: "Of course. Connecting you to a person now.", intent: "human", end: true, handoff: { reason: "caller_requested_agent", priority: "P3", zip: s.zip } };
    const z = extractZip(text);
    if (z) { s.zip = z; s.fallbacks = 0; return statusReply(s); }
    if (s.stage === "offer_ticket") {
      if (YES.test(text) && !NO.test(text)) {
        if (!s.zip) { s.stage = "need_zip"; return { text: "Sure. What's your zip code?", intent: "ask_zip" }; }
        s.ticket = ticketId(s); s.stage = "idle";
        return { text: `Done. Your reference is ${spell(s.ticket.replace("-", ""))}. We'll text this number when power is restored. Anything else?`, intent: "ticket_created" };
      }
      if (NO.test(text)) { s.stage = "idle"; return { text: "No problem. Anything else I can help with?", intent: "decline" }; }
    }
    if (GOODBYE.test(text) && (s.stage === "idle" || s.stage === "offer_ticket")) return { text: "Thanks for calling OutageLine. Stay safe.", intent: "goodbye", end: true };
    if (REPORT.test(text) || STATUS.test(text)) { s.stage = "need_zip"; return { text: "Okay. What's your zip code?", intent: "ask_zip" }; }
    s.fallbacks += 1;
    if (s.fallbacks >= 2) return { text: "I'm having trouble understanding. Let me get you to a person.", intent: "fallback_handoff", end: true, handoff: { reason: "repeated_misunderstanding", priority: "P3", zip: s.zip } };
    return { text: "Sorry, I didn't catch that. Tell me your five digit zip code, or say agent.", intent: "fallback" };
  }
  function respond(s, text, dtmf) {
    text = (text || "").trim();
    if (dtmf) text = ({ "1": "outage status", "2": "report an outage", "0": "agent" })[dtmf] || text || dtmf;
    const r = decide(s, text); r.end = !!r.end; return r;
  }
  const api = { respond, newSession, extractZip, GREETING, OUTAGES };
  if (typeof module !== "undefined") module.exports = api; else root.OutageLine = api;
})(typeof window !== "undefined" ? window : globalThis);
