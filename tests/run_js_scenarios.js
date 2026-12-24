// node tests/run_js_scenarios.js  -> verifies the browser engine matches the Python scenarios
const fs = require("fs"), path = require("path");
const E = require("../docs/engine.js");
const sc = JSON.parse(fs.readFileSync(path.join(__dirname, "scenarios.json"), "utf8"));
let n = 0, bad = 0;
for (const s of sc) {
  const sess = E.newSession("CAtest");
  for (const t of s.turns) {
    n++;
    const r = E.respond(sess, t.say || "", t.dtmf);
    const ok = r.intent === t.intent && r.end === !!t.end && (!t.has || r.text.includes(t.has)) &&
      (!t.has2 || r.text.includes(t.has2)) && (!t.priority || r.handoff.priority === t.priority);
    if (!ok) { bad++; console.log("FAIL", s.name, t, r); }
  }
}
console.log(`${n - bad}/${n} JS turns match`);
process.exit(bad ? 1 : 0);
