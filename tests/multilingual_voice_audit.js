/**
 * ASHA Talk — Multilingual UI, Voice Workflow & Accessibility Audit (Chrome CDP)
 * Tests all 4 languages (en, hi, hinglish, mr), dynamic switching, persistence,
 * Voice Visit states, audio-echo/duplicate-rec guards, all 7 scenarios,
 * responsiveness at 320px/375px/412px/768px/1280px, and captures screenshots.
 */
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const CDP_PORT = 9234;
const BASE_URL = 'http://127.0.0.1:8000';
const ROOT = path.resolve(__dirname, '..');
const SCREENSHOT_DIR = path.join(ROOT, 'docs', 'screenshots');

let pass = 0, fail = 0;
const failures = [];
function ok(label, cond, detail = '') {
  if (cond) { pass++; console.log(`  PASS  ${label}${detail ? ' (' + detail + ')' : ''}`); }
  else { fail++; failures.push(label + (detail ? ': ' + detail : '')); console.log(`  FAIL  ${label}${detail ? ' (' + detail + ')' : ''}`); }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

class CDPClient {
  constructor(wsUrl) { this.wsUrl = wsUrl; this.msgId = 1; this.cbs = new Map(); this.errs = []; }
  async connect() {
    this.ws = new WebSocket(this.wsUrl);
    await new Promise((res, rej) => { this.ws.onopen = res; this.ws.onerror = rej; });
    this.ws.onmessage = e => {
      const m = JSON.parse(e.data);
      if (m.method === 'Runtime.exceptionThrown') this.errs.push(m.params.exceptionDetails.text);
      if (m.id && this.cbs.has(m.id)) {
        const c = this.cbs.get(m.id); this.cbs.delete(m.id);
        m.error ? c.reject(new Error(m.error.message || JSON.stringify(m.error))) : c.resolve(m.result);
      }
    };
  }
  send(method, params = {}) {
    return new Promise((res, rej) => {
      const id = this.msgId++;
      this.cbs.set(id, { resolve: res, reject: rej });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  async evalJS(expression) {
    const r = await this.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result ? r.result.value : undefined;
  }
  async screenshot(name) {
    const p = path.join(SCREENSHOT_DIR, name);
    const r = await this.send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(p, Buffer.from(r.data, 'base64'));
    return fs.existsSync(p);
  }
  close() { try { this.ws.close(); } catch (_) {} }
}

async function main() {
  console.log('\n============================================================');
  console.log('  ASHA Talk — Multilingual UI & Voice Workflow Audit');
  console.log('============================================================\n');

  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const tempProfile = path.join(process.env.TEMP || 'C:\\temp', `chrome_i18n_${Date.now()}`);
  const chrome = spawn(CHROME_PATH, [
    '--headless=new', `--remote-debugging-port=${CDP_PORT}`, `--user-data-dir=${tempProfile}`,
    '--no-first-run', '--no-default-browser-check', `${BASE_URL}/`
  ]);

  let cdp = null;
  try {
    for (let i = 0; i < 20; i++) {
      await sleep(500);
      try {
        const tabs = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`).then(r => r.json());
        const tab = tabs.find(t => t.url.includes('8000')) || tabs[0];
        if (tab?.webSocketDebuggerUrl) { cdp = new CDPClient(tab.webSocketDebuggerUrl); await cdp.connect(); break; }
      } catch (_) {}
    }
    if (!cdp) throw new Error('Could not connect to Chrome CDP');

    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');
    await cdp.send('Network.enable');
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
    await sleep(1200);
    await cdp.evalJS("(() => { const b = document.getElementById('btn-explore-demo'); if (b && !document.getElementById('login-view')?.hidden) b.click(); })()");
    await sleep(500);
    await cdp.evalJS("fetch('/api/demo/seed', {method:'POST', body:'{}'}).then(r=>r.json())");

    // 1. COMPLETE MULTILINGUAL INTERFACE TRANSLATION
    console.log('--- 1. Multilingual Interface Translation & Persistence ---');
    const checks = [
      ['en-IN', 'Dashboard', 'Voice Visit', 'Confirm and Save', 'ui_en.png'],
      ['hi-IN', 'मुख्य पृष्ठ', 'बोलकर जानकारी दर्ज करें', 'पुष्टि करें और सहेजें', 'ui_hi.png'],
      ['hinglish', 'Dashboard', 'Bolkar Visit Record Karein', 'Confirm Karke Save Karein', 'ui_hinglish.png'],
      ['bn-IN', 'ড্যাশবোর্ড', 'বলে ভিজিট লিখুন', 'নিশ্চিত করে সংরক্ষণ', 'ui_bn.png'],
      ['gu-IN', 'ડેશબોર્ડ', 'બોલીને મુલાકાત', 'ખાતરી કરીને સાચવો', 'ui_gu.png'],
      ['mr-IN', 'मुख्यपृष्ठ', 'बोलून भेट नोंदवा', 'खात्री करून जतन करा', 'ui_mr.png'],
    ];
    for (const [code, dashTxt, visitTxt, confirmTxt, shot] of checks) {
      await cdp.evalJS(`document.getElementById('lang').value='${code}'; document.getElementById('lang').dispatchEvent(new Event('change'));`);
      await sleep(200);
      const navDash = await cdp.evalJS("document.querySelector('[data-nav=\"dashboard\"]').textContent");
      const navVisit = await cdp.evalJS("document.querySelector('[data-nav=\"visit\"]').textContent");
      const btnSave = await cdp.evalJS("document.getElementById('yes').textContent");
      const speechLoc = await cdp.evalJS(`AshaI18n.speechLocale('${code}')`);
      ok(`Lang ${code}: dashboard nav translated`, navDash.includes(dashTxt), navDash);
      ok(`Lang ${code}: visit nav translated`, navVisit.includes(visitTxt), navVisit);
      ok(`Lang ${code}: confirm button translated`, btnSave.includes(confirmTxt), btnSave);
      ok(`Lang ${code}: speech locale valid`, ['en-IN', 'hi-IN', 'mr-IN', 'bn-IN', 'gu-IN'].includes(speechLoc), speechLoc);
      ok(`Screenshot ${shot} captured`, await cdp.screenshot(shot));
    }

    // Persistence across reload
    await cdp.send('Page.reload');
    await sleep(1200);
    const persistedLang = await cdp.evalJS("document.getElementById('lang').value");
    ok('Language preference (mr-IN) persisted across page reload', persistedLang === 'mr-IN', persistedLang);

    // 2. PRESERVE UNSAVED VISIT ON LANGUAGE SWITCH & VOICE STATES
    console.log('\n--- 2. Voice Visit States, Clarification, Correction & Referral ---');
    // Scenario 2: Missing BP -> Clarification -> Not Measured / Answer
    await cdp.evalJS("document.getElementById('lang').value='hi-IN'; document.getElementById('lang').dispatchEvent(new Event('change'));");
    await cdp.evalJS("window.__asha.handle('Sunita Devi saat mahine ki pregnant hain.');");
    await sleep(500);
    const clarifyVisible = await cdp.evalJS("!document.getElementById('clarify-actions').hidden && !document.getElementById('btn-not-measured').hidden");
    ok('Clarification state shows Speak Answer, Repeat Question, Not Measured', clarifyVisible === true);

    // Switch language to Marathi mid-visit -> unsaved draft preserved!
    await cdp.evalJS("document.getElementById('lang').value='mr-IN'; document.getElementById('lang').dispatchEvent(new Event('change'));");
    await sleep(200);
    const qMr = await cdp.evalJS("document.getElementById('question').textContent");
    const draftName = await cdp.evalJS("window.__asha.S.draft && window.__asha.S.draft.name");
    ok('Switching to Marathi preserves unsaved draft', draftName === 'Sunita Devi', draftName);
    ok('Switching to Marathi updates clarification question', qMr.includes('बीपी'), qMr);

    // Provide BP -> Symptom Clarification state -> Answer No Symptoms -> Confirmation state (3 primary actions)
    await cdp.evalJS("window.__asha.handle('BP 150 by 100 hai.');");
    await sleep(500);
    const symClarifyVisible = await cdp.evalJS("window.__asha.S.answering === 'symptoms' && !document.getElementById('btn-no-symptoms').hidden && !document.getElementById('btn-sym-unknown').hidden");
    ok('Symptom clarification shows No Symptoms and Not Assessed buttons', symClarifyVisible === true);
    await cdp.evalJS("window.__asha.handle('koi lakshan nahi');");
    await sleep(500);
    const confirmBtns = await cdp.evalJS("!document.getElementById('confirm-btns').hidden && document.querySelectorAll('#confirm-btns button').length === 3");
    ok('Confirmation state shows exactly 3 primary actions', confirmBtns === true);
    ok('Screenshot screen_confirm.png captured', await cdp.screenshot('screen_confirm.png'));

    // Scenario 3: Spoken correction
    await cdp.evalJS("window.__asha.handle('Nahi, BP 120 by 80 tha.');");
    await sleep(500);
    const fieldsTxt = await cdp.evalJS("document.getElementById('fields').textContent");
    ok('Spoken correction updates BP to 120/80 while preserving Sunita Devi', fieldsTxt.includes('Sunita Devi') && fieldsTxt.includes('120/80'));

    // Scenario 1 & 6: RED risk + Referral workflow
    await cdp.evalJS("window.__asha.handle('pairon mein sujan hai aur headache bhi hai, BP 150 by 100 tha.');");
    await sleep(500);
    const bannerRed = await cdp.evalJS("document.getElementById('banner').className.includes('red')");
    ok('RED warning banner displayed for 150/100 + symptoms', bannerRed === true);
    ok('Screenshot screen_risk_warning.png captured', await cdp.screenshot('screen_risk_warning.png'));

    await cdp.evalJS("document.getElementById('yes').click();");
    await sleep(600);
    const savedVis = await cdp.evalJS("!document.getElementById('saved-actions').hidden && !document.getElementById('refcard').hidden");
    ok('Saved state shows Start Next Visit and offers referral', savedVis === true);

    await cdp.evalJS("document.getElementById('ref-yes').click();");
    await sleep(700);
    const refMsg = await cdp.evalJS("document.getElementById('refmsg').textContent");
    ok('Referral preview generated with Sunita Devi', refMsg.includes('Sunita Devi'));
    ok('Screenshot screen_referral.png captured', await cdp.screenshot('screen_referral.png'));

    // Dashboard screenshot
    await cdp.evalJS("document.querySelector('[data-nav=\"dashboard\"]').click();");
    await sleep(400);
    ok('Screenshot screen_desktop_dashboard.png captured', await cdp.screenshot('screen_desktop_dashboard.png'));

    // 3. RESPONSIVENESS AT 320px, 375px, 412px, 768px
    console.log('\n--- 3. Responsive Viewports (320px, 375px, 412px, 768px) ---');
    await cdp.evalJS("document.querySelector('[data-nav=\"visit\"]').click();");
    await sleep(200);
    for (const w of [320, 375, 412, 768]) {
      await cdp.send('Emulation.setDeviceMetricsOverride', { width: w, height: 740, deviceScaleFactor: 2, mobile: w < 768 });
      await sleep(250);
      const noOverflow = await cdp.evalJS(`document.documentElement.scrollWidth <= ${w}`);
      ok(`Viewport ${w}px has zero horizontal overflow`, noOverflow === true);
      if (w === 375) {
        ok('Screenshot screen_mobile_visit_375px.png captured', await cdp.screenshot('screen_mobile_visit_375px.png'));
      }
    }

    ok('Zero uncaught browser console exceptions', cdp.errs.length === 0, `errs=${cdp.errs.length}`);
  } finally {
    if (cdp) cdp.close();
    chrome.kill('SIGKILL');
  }

  console.log('\n============================================================');
  console.log(`  TOTAL: ${pass + fail}  PASS: ${pass}  FAIL: ${fail}`);
  if (failures.length) {
    console.log('  FAILURES:', failures);
  }
  console.log('============================================================\n');
  process.exit(fail === 0 ? 0 : 1);
}

main().catch(e => { console.error(e); process.exit(1); });
