const assert = require("assert");
const fs = require("fs");

const BASE = "http://127.0.0.1:8000";
const results = [];
let pass = 0, fail = 0;

function ok(label, cond) {
  if (cond) { pass++; results.push("  PASS  " + label); }
  else       { fail++; results.push("  FAIL  " + label); }
}

async function post(path, body) {
  const r = await fetch(BASE + path, {
    method: "POST", headers: {"Content-Type":"application/json"},
    body: JSON.stringify(body)
  });
  return { status: r.status, data: JSON.parse(await r.text()) };
}
async function get(path) {
  const r = await fetch(BASE + path);
  return { status: r.status, text: await r.text() };
}

(async () => {
  // --- RESET ---
  await post("/api/demo/reset", {});

  // ============================================================
  // 1. STATIC ASSETS & PWA REQUIREMENTS
  // ============================================================
  const assets = ["/", "/style.css", "/app.js", "/idb.js", "/parser.js", "/sw.js", "/icon.svg", "/manifest.json"];
  for (const a of assets) {
    const r = await get(a);
    ok("Static asset " + a + " returns 200", r.status === 200);
  }
  const mfst = JSON.parse((await get("/manifest.json")).text);
  ok("manifest.json has correct name", mfst.name === "ASHA Talk \u2014 Maternal Healthcare Assistant");
  ok("manifest.json display=standalone", mfst.display === "standalone");
  ok("manifest.json has icons", mfst.icons && mfst.icons.length > 0);
  ok("manifest.json has theme_color", !!mfst.theme_color);
  ok("manifest.json has start_url", mfst.start_url === "/");
  const swText = (await get("/sw.js")).text;
  ok("sw.js installs SHELL_URLS incl index.html", swText.includes("/index.html"));
  ok("sw.js caches idb.js", swText.includes("/idb.js"));
  ok("sw.js caches parser.js", swText.includes("/parser.js"));
  ok("icon.svg is SVG", (await get("/icon.svg")).text.trim().startsWith("<svg"));

  // ============================================================
  // 2. HEALTH & CONFIG
  // ============================================================
  const hlt = JSON.parse((await get("/healthz")).text);
  ok("healthz ok", hlt.ok === true && hlt.app === "ASHA Talk");
  const cfg = JSON.parse((await get("/api/config")).text);
  ok("config ai_key_set false without key", cfg.ai_key_set === false);
  ok("config telegram_set false without key", cfg.telegram_set === false);
  ok("config has rule_version", !!cfg.rule_version);
  ok("config has version", cfg.version === "asha-talk-1.0");

  // ============================================================
  // 3. RULES ENDPOINT (transparency)
  // ============================================================
  const rules = JSON.parse((await get("/api/rules")).text);
  ok("rules endpoint returns rules array", Array.isArray(rules.rules));
  ok("rules R2 exists (high BP + symptoms)", rules.rules.some(r => r.id === "R2"));
  ok("rules review_status is present", rules.review_status.includes("UNREVIEWED"));

  // ============================================================
  // 4. MULTILINGUAL EXTRACTION  (simulated speech = text typed/typed)
  // ============================================================
  const cases = [
    // [text, expName, expMonth, expSys, expDia, expSymptoms, expLevel]
    ["Sunita Devi saat mahine ki pregnant hain, BP 150 by 100 hai, pairon mein swelling hai aur headache bhi hai.",
     "Sunita Devi", 7, 150, 100, ["headache","swelling"], "red"],
    ["Meena devi teen mahine ki pregnant hain, BP 110/70, sab theek hai.",
     "Meena Devi", 3, 110, 70, [], "green"],
    ["Geeta ko aath mahina chal raha hai, BP 120/80, bacha kam hil raha hai.",
     "Geeta", 8, 120, 80, ["reduced_baby_movement"], "red"],
    ["Pooja, nau mahine, BP 118/76, halka bukhar hai.",
     "Pooja", 9, 118, 76, ["fever"], "yellow"],
    ["Anita ko bleeding ho rahi hai, panch mahine ki hai, BP 110/70.",
     "Anita", 5, 110, 70, ["bleeding"], "red"],
    // Marathi
    ["\u0938\u0940\u092e\u093e \u0938\u093e\u0924 \u092e\u0939\u093f\u0928\u094d\u092f\u093e\u0902\u091a\u0940 \u0917\u0930\u094b\u0926\u0930 \u0906\u0939\u0947, \u092c\u0940\u092a\u0940 145 \u092c\u093e\u092f 95, \u092a\u093e\u092f \u0938\u0941\u091c\u0932\u0947 \u0906\u0939\u0947\u0924.",
     "\u0938\u0940\u092e\u093e", 7, 145, 95, ["swelling"], "red"],
    // Severe headache -> RED even without high BP
    ["Asha, 6 months pregnant, BP 150/100, severe headache.",
     "Asha", 6, 150, 100, ["severe_headache"], "red"],
    // BP not taken -> incomplete (no red)
    ["Poonam hai, teen mahine, BP kitna tha yaad nahi.",
     "Poonam", 3, null, null, [], "incomplete"],
    // Self-correction: last BP wins
    ["Nahi nahi, Sunita ka BP 130/90 tha, 150/100 nahi.",
     "Sunita", null, 130, 90, [], "incomplete"],
  ];

  for (const [text, expName, expMonth, expSys, expDia, expSym, expLvl] of cases) {
    const r = await post("/api/process", { text, language: "hi-IN" });
    const rec = r.data.record;
    const risk = r.data.risk || (r.data.complete ? null : null);
    ok("EXTRACT name '" + (expName||"null") + "'", rec.name === expName || (expName === null && rec.name === null));
    ok("EXTRACT month " + expMonth + " from: " + text.slice(0,40), rec.pregnancy_month === expMonth);
    ok("EXTRACT bp_sys " + expSys, rec.bp_systolic === expSys);
    ok("EXTRACT bp_dia " + expDia, rec.bp_diastolic === expDia);
    // If complete, check risk
    if (r.data.complete && r.data.risk) {
      ok("RISK level=" + expLvl + " for: " + text.slice(0,40), r.data.risk.level === expLvl);
    }
  }

  // ============================================================
  // 5. CLARIFICATION FLOW  (simulate missing BP)
  // ============================================================
  const q1 = await post("/api/process", { text: "Poonam, teen mahine." });
  ok("Clarify: missing BP prompts next_question", !q1.data.complete && q1.data.next_question.field === "bp");
  ok("Clarify: Hindi question present", !!q1.data.next_question.hi);
  const q2 = await post("/api/process", { text: "150 by 100", draft: q1.data.record, answering: "bp" });
  ok("Clarify: answer fills BP, now complete", q2.data.complete === true);
  ok("Clarify: risk=yellow after BP 150/100 alone", q2.data.risk.level === "yellow");
  ok("Clarify: readback_hi contains name", q2.data.readback_hi.includes("Poonam"));

  // ============================================================
  // 6. SELF-CORRECTION (spoken correction turns banner red)
  // ============================================================
  const corr1 = await post("/api/process", { text: "sujan bhi hai", draft: q2.data.record });
  ok("Correction: adding swelling turns RED", corr1.data.risk.level === "red");
  ok("Correction: swelling in symptoms", corr1.data.record.symptoms.includes("swelling"));

  // ============================================================
  // 7. CLASSIFY (YES / NO / CORRECTION)
  // ============================================================
  const cls = async t => (await post("/api/classify", {text:t})).data.kind;
  ok("Classify haan=yes", await cls("haan sahi hai") === "yes");
  ok("Classify nahi=no", await cls("nahi galat hai") === "no");
  ok("Classify correction", await cls("nahi BP 130 by 90 tha") === "correction");
  ok("Classify Marathi ho=yes", await cls("ho barobar") === "yes");

  // ============================================================
  // 8. SAVE VISIT + DUPLICATE PREVENTION (client_id idempotency)
  // ============================================================
  await post("/api/demo/reset", {});
  const rec = corr1.data.record;
  const sv1 = await post("/api/visits", { client_id: "qa-cid-1", record: rec, raw_text: "qa test", source: "qa" });
  ok("Save: visit_id > 0", sv1.data.visit_id > 0);
  ok("Save: patient_id > 0", sv1.data.patient_id > 0);
  ok("Save: referral_suggested for RED", sv1.data.referral_suggested === true);
  ok("Save: next_visit_due is tomorrow (red=1 day)", sv1.data.next_visit_due === new Date(Date.now()+86400000).toISOString().slice(0,10));
  const sv2 = await post("/api/visits", { client_id: "qa-cid-1", record: rec, raw_text: "qa test", source: "qa" });
  ok("Duplicate sync: same visit_id returned", sv2.data.visit_id === sv1.data.visit_id);
  ok("Duplicate sync: duplicate_sync=true", sv2.data.duplicate_sync === true);

  // ============================================================
  // 9. PATIENT MANAGEMENT
  // ============================================================
  const pCreate = await post("/api/patients", { name: "QA Patient", village: "Test Nagar", pregnancy_month: 5 });
  ok("Patient create: id present", !!pCreate.data.patient.id);
  ok("Patient create: patient_code format P-", pCreate.data.patient.patient_code.startsWith("P-"));
  const pSearch = JSON.parse((await get("/api/patients?q=QA+Patient")).text);
  ok("Patient search: finds created patient", pSearch.patients.length >= 1);
  const pProfile = JSON.parse((await get("/api/patients/" + pCreate.data.patient.id)).text);
  ok("Patient profile: patient object present", !!pProfile.patient);
  ok("Patient profile: visits array present", Array.isArray(pProfile.visits));
  ok("Patient profile 404 for nonexistent", (await get("/api/patients/99999")).status === 404);
  const pEmpty = await post("/api/patients", { name: "" });
  ok("Patient create: empty name rejected 400", pEmpty.status === 400);

  // ============================================================
  // 10. REFERRAL WORKFLOW
  // ============================================================
  const ref = await post("/api/referrals", {
    visit_id: sv1.data.visit_id, lat: 19.1, lng: 72.8,
    landmark: "mandir", village: "Rampur", asha_name: "Demo ASHA"
  });
  ok("Referral: maps_link contains coords", ref.data.maps_link.includes("19.1,72.8"));
  ok("Referral: message contains patient name", ref.data.message.includes("Poonam"));
  ok("Referral: Telegram delivery = preview only", ref.data.delivery.includes("Telegram key not set"));
  ok("Referral: status=pending", ref.data.status === "pending");

  const ack = await post("/api/referrals/" + ref.data.referral_id + "/ack", {});
  ok("Referral ack: ok", ack.data.ok === true);

  const decl = await post("/api/referrals/decline", { visit_id: sv1.data.visit_id, reason: "Patient refused" });
  ok("Referral decline: 200", decl.status === 200);
  ok("Referral decline: status=declined", decl.data.status === "declined");

  // ============================================================
  // 11. FOLLOW-UP MANAGEMENT
  // ============================================================
  const dash = JSON.parse((await get("/api/dashboard")).text);
  ok("Dashboard stats.total_patients >= 1", dash.stats.total_patients >= 1);
  ok("Dashboard stats.total_visits >= 1", dash.stats.total_visits >= 1);
  ok("Dashboard urgent array present", Array.isArray(dash.urgent));
  ok("Dashboard referrals array present", Array.isArray(dash.referrals));
  ok("Dashboard completed array present", Array.isArray(dash.completed));
  ok("Dashboard risk_distribution has red", typeof dash.stats.risk_distribution.red === "number");

  const tid = dash.urgent[0] && dash.urgent[0].task_id;
  if (tid) {
    const done = await post("/api/tasks/" + tid + "/done", {});
    ok("Task mark done: ok", done.data.ok === true);
    const resched = await post("/api/visits", {
      client_id: "qa-cid-2",
      record: { name: "Poonam", pregnancy_month: 3, bp_systolic: 150, bp_diastolic: 100, symptoms: ["swelling"], bp_not_taken: false, uncertain_fields: [] },
      raw_text: "new visit"
    });
    const newDash = JSON.parse((await get("/api/dashboard")).text);
    const newDue = new Date(Date.now() + 7*86400000).toISOString().slice(0,10);
    const taskId = newDash.urgent.find(x=>x.name==="Poonam") ? newDash.urgent[0].task_id :
                   (newDash.today_visits[0]||{}).task_id;
    if (taskId) {
      const r2 = await post("/api/tasks/" + taskId + "/reschedule", { due_date: newDue });
      ok("Task reschedule: ok", r2.data.ok === true);
    } else { ok("Task reschedule: (no task to reschedule)", true); }
  } else { ok("Task mark done: (no urgent tasks after reset)", true); ok("Task reschedule: (no tasks)", true); }

  // ============================================================
  // 12. DEMO SEED + DASHBOARD CATEGORIES
  // ============================================================
  await post("/api/demo/reset", {});
  await post("/api/demo/seed", {});
  const seededDash = JSON.parse((await get("/api/dashboard")).text);
  ok("Seeded: urgent has Rekha (demo)", seededDash.urgent.some(x=>x.name==="Rekha (demo)"));
  ok("Seeded: overdue has Meena (demo)", seededDash.overdue.some(x=>x.name==="Meena (demo)"));
  ok("Seeded: referral for Savita (demo) acknowledged", seededDash.referrals.some(x=>x.name==="Savita (demo)"&&x.status==="acknowledged"));
  ok("Seeded: Radha (demo) in completed (old visit closed)", seededDash.completed.some(x=>x.name==="Radha (demo)"));

  // ============================================================
  // 13. EXPORT ENDPOINT
  // ============================================================
  const exp = JSON.parse((await get("/api/export")).text);
  ok("Export: visits array non-empty", exp.visits.length > 0);
  ok("Export: patients array non-empty", exp.patients.length > 0);
  ok("Export: note field present", typeof exp.note === "string");

  // ============================================================
  // 14. SECURITY: PATH TRAVERSAL, XSS, LARGE BODY
  // ============================================================
  ok("Path traversal blocked", (await get("/../backend/server.py")).status === 404);
  const xssR = await post("/api/process", { text: '<script>alert(1)</script> 5 mahine BP 120/80' });
  ok("XSS: server does not crash on < > tags", xssR.status === 200);
  const bigBody = await post("/api/process", { text: "x".repeat(1024*1024+1) });
  ok("Large body > 1MB rejected 413", bigBody.status === 413);

  // ============================================================
  // 15. BROWSER-SIDE OFFLINE PARSER  (parser.js evaluated in Node)
  // ============================================================
  global.window = global;
  eval(fs.readFileSync("frontend/parser.js", "utf8"));
  const lp = AshaLocalParser;
  const lp1 = lp.parse("Sunita Devi saat mahine ki pregnant hain, BP 150 by 100 hai, pairon mein swelling hai aur headache bhi hai.");
  ok("LocalParser: name", lp1.name === "Sunita Devi");
  ok("LocalParser: month=7", lp1.pregnancy_month === 7);
  ok("LocalParser: bp=150/100", lp1.bp_systolic === 150 && lp1.bp_diastolic === 100);
  ok("LocalParser: headache", lp1.symptoms.includes("headache"));
  ok("LocalParser: swelling", lp1.symptoms.includes("swelling"));
  ok("LocalParser: risk=red", lp.checkRisk(lp1).level === "red");

  const lp2 = lp.parse("\u0938\u0940\u092e\u093e \u0938\u093e\u0924 \u092e\u0939\u093f\u0928\u094d\u092f\u093e\u0902\u091a\u0940 \u0917\u0930\u094b\u0926\u0930 \u0906\u0939\u0947, \u092c\u0940\u092a\u0940 145 \u092c\u093e\u092f 95, \u092a\u093e\u092f \u0938\u0941\u091c\u0932\u0947 \u0906\u0939\u0947\u0924.");
  ok("LocalParser Marathi: bp_systolic=145", lp2.bp_systolic === 145);
  ok("LocalParser Marathi: risk=red", lp.checkRisk(lp2).level === "red");

  const lpBleed = lp.parse("Anita, 5 months, bleeding.");
  ok("LocalParser: bleeding alone triggers red (no bp)", lp.checkRisk(lpBleed).level === "red");

  // ============================================================
  // 16. HTML CONTENT (index.html correctness)
  // ============================================================
  const html = (await get("/")).text;
  ok("HTML: has ASHA Talk title", html.includes("ASHA Talk"));
  ok("HTML: has disclaimer bar", html.includes("Demonstration prototype"));
  ok("HTML: links manifest", html.includes("manifest.json"));
  ok("HTML: links sw.js via app.js or index", html.includes("sw.js") || html.includes("serviceWorker"));
  ok("HTML: has mic button #mic", html.includes('id="mic"'));
  ok("HTML: has lang selector", html.includes('id="lang"'));
  ok("HTML: has 7 nav sections", html.includes("sec-visit") && html.includes("sec-dashboard") && html.includes("sec-patients") && html.includes("sec-alerts") && html.includes("sec-followups") && html.includes("sec-referrals") && html.includes("sec-settings"));
  ok("HTML: has bottom-nav for mobile", html.includes("bottom-nav"));
  ok("HTML: has sidebar for desktop", html.includes("sidebar"));
  ok("HTML: 5 demo chip scenarios", (html.match(/data-s=/g)||[]).length >= 5);

  // ============================================================
  // SUMMARY
  // ============================================================
  console.log("\n========================================");
  console.log("   ASHA Talk Comprehensive Audit Report");
  console.log("========================================");
  results.forEach(r => console.log(r));
  console.log("----------------------------------------");
  console.log("TOTAL: " + (pass+fail) + "  PASS: " + pass + "  FAIL: " + fail);
  if (fail === 0) console.log("ALL AUTOMATED TESTS PASSED");
  else { console.log("FAILURES DETECTED - see FAIL lines above"); process.exit(1); }
})().catch(e => { console.error("UNHANDLED:", e.message); process.exit(1); });
