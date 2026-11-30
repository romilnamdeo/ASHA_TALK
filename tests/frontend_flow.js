// Drives frontend/app.js against the REAL server using a minimal fake DOM.
// Usage: node tests/frontend_flow.js <port>
const fs = require("fs"), path = require("path");
const port = process.argv[2];
const els = {};
function El(id) {
  return {
    id, value: "", hidden: false, textContent: "", className: "", _html: "",
    classList: { add() {}, remove() {}, toggle() {} },
    addEventListener() {}, getAttribute() { return null; }, focus() {}, checked: true,
    set innerHTML(v) { this._html = v; }, get innerHTML() { return this._html; }
  };
}
global.document = { getElementById: id => (els[id] = els[id] || El(id)), querySelectorAll: () => [] };
global.window = global;
global.addEventListener = () => {};
global.navigator = { onLine: true };
global.localStorage = { _d: {}, getItem(k) { return this._d[k] || null; }, setItem(k, v) { this._d[k] = v; } };
const spoken = [];
global.speechSynthesis = { cancel() {}, speak(u) { spoken.push(u.text); setTimeout(() => u.onend && u.onend(), 1); } };
global.SpeechSynthesisUtterance = function (t) { this.text = t; };
const realFetch = fetch;
global.fetch = (p, o) => realFetch("http://127.0.0.1:" + port + p, o);
els.lang = Object.assign(El("lang"), { value: "hi-IN" });

eval(fs.readFileSync(path.join(__dirname, "..", "frontend", "idb.js"), "utf8"));
eval(fs.readFileSync(path.join(__dirname, "..", "frontend", "parser.js"), "utf8"));
eval(fs.readFileSync(path.join(__dirname, "..", "frontend", "i18n.js"), "utf8"));
eval(fs.readFileSync(path.join(__dirname, "..", "frontend", "commands.js"), "utf8"));
eval(fs.readFileSync(path.join(__dirname, "..", "frontend", "charts.js"), "utf8"));
eval(fs.readFileSync(path.join(__dirname, "..", "frontend", "app.js"), "utf8"));

const A = window.__asha, sleep = ms => new Promise(r => setTimeout(r, ms));
const ok = (c, m) => { if (!c) { console.error("FAIL:", m); process.exit(1); } console.log("ok -", m); };

(async () => {
  await sleep(350);
  ok(els["b-ai"].textContent.includes("Built-in Parser Active"), "badge shows 'Built-in Parser Active' without a key");
  await fetch("/api/demo/reset", { method: "POST", body: "{}" });

  A.handle("Poonam hai, teen mahine."); await sleep(400);
  ok(A.S.mode === "clarify" && A.S.answering === "bp", "missing BP -> clarify mode asks for bp");
  ok(spoken.some(s => s.includes("बीपी कितना")), "question was spoken aloud");

  A.handle("150 by 100"); await sleep(400);
  ok(A.S.mode === "clarify" && A.S.answering === "symptoms", "answer BP -> clarify mode asks for symptoms");
  ok(spoken.some(s => s.includes("लक्षण") || s.includes("symptoms")), "symptom question was spoken aloud");

  A.handle("nahi"); await sleep(400);
  ok(A.S.mode === "confirm", "no symptoms -> confirm mode with read-back");
  ok(spoken.some(s => s.includes("सही है?")), "read-back was spoken");
  ok(els.banner.className.includes("yellow"), "banner is yellow for BP 150/100");

  A.handle("sujan bhi hai"); await sleep(500);
  ok(els.banner.className.includes("red"), "spoken correction turned banner red");

  A.handle("haan sahi hai"); await sleep(600);
  ok(A.S.mode === "referral" && A.S.visitId, "'haan' saved the visit and offered a referral");
  ok(/^<div class="frow"><span>नाम \(Name\)<\/span><b>Poonam<\/b>/.test(els.fields.innerHTML), "name stays Poonam after correction");

  A.handle("haan"); await sleep(800);
  ok(els.refmsg.textContent.includes("Poonam") && els.refstatus.textContent.includes("Telegram key not set"), "referral preview built, Telegram preview-only status shown");
  ok(A.esc("<img onerror=x>") === "&lt;img onerror=x&gt;", "esc() escapes HTML");

  // Offline multi-turn symptom clarification test
  A.S.draft = null; A.S.mode = "idle"; A.S.answering = null;
  A.offlineProcess("Sita 6 months BP 120/80");
  ok(A.S.mode === "clarify" && A.S.answering === "symptoms", "offline mode asks for symptoms when not_asked");
  ok(!els["btn-no-symptoms"].hidden && !els["btn-sym-unknown"].hidden, "offline symptom clarification shows No Symptoms and Not Assessed buttons");
  A.offlineProcess("No symptoms");
  ok(A.S.mode === "confirm" && A.S.draft.symptom_status === "none_confirmed", "offline mode completes after No symptoms");

  console.log("FRONTEND FLOW OK");
  process.exit(0);
})();
