/**
 * ASHA Talk — UI/UX Features, Tablet Responsiveness & Launcher Audit
 * Runs against live server at http://127.0.0.1:8000 using real Google Chrome CDP.
 */
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const CDP_PORT = 9232;
const BASE_URL = 'http://127.0.0.1:8000';
const ROOT = path.resolve(__dirname, '..');
const SCREENSHOT_DIR = path.join(ROOT, 'docs', 'screenshots');

let pass = 0, fail = 0;
const failures = [];
function ok(label, cond, detail = '') {
  if (cond) { pass++; console.log(`  PASS  ${label}${detail ? ' (' + detail + ')' : ''}`); }
  else { fail++; failures.push(label + (detail ? ': ' + detail : '')); console.log(`  FAIL  ${label}${detail ? ' (' + detail : ''}`); }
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
  async screenshot(filePath) {
    const r = await this.send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(filePath, Buffer.from(r.data, 'base64'));
  }
  close() { try { this.ws.close(); } catch (_) {} }
}

async function main() {
  console.log('\n============================================================');
  console.log('  ASHA Talk — UI/UX, Tablet & Launcher Audit (Chrome CDP)');
  console.log('============================================================\n');

  if (!fs.existsSync(SCREENSHOT_DIR)) fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const tempProfile = path.join(process.env.TEMP || 'C:\\temp', `chrome_ui_${Date.now()}`);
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
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
    await sleep(1200);

    console.log('--- 0. Login Page, Password Toggle & Header Controls ---');
    const loginVisible = await cdp.evalJS("getComputedStyle(document.getElementById('login-view')).display !== 'none' && getComputedStyle(document.getElementById('app-shell')).display === 'none'");
    ok('Initial load shows Login View and hides App Shell', loginVisible === true);
    await cdp.evalJS("document.getElementById('btn-toggle-pw').click()");
    const pwShown = await cdp.evalJS("document.getElementById('login-pass').type === 'text'");
    await cdp.evalJS("document.getElementById('btn-toggle-pw').click()");
    const pwHidden = await cdp.evalJS("document.getElementById('login-pass').type === 'password'");
    ok('Password visibility toggle switches type text/password', pwShown && pwHidden);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'login_desktop.png'));
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 360, height: 640, deviceScaleFactor: 2, mobile: true });
    await sleep(200);
    const loginMobOverflow = await cdp.evalJS("document.documentElement.scrollWidth <= window.innerWidth");
    ok('Mobile 360px Login View has zero horizontal overflow', loginMobOverflow === true);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'login_mobile_360px.png'));
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });
    await cdp.evalJS("document.getElementById('btn-explore-demo').click()");
    await sleep(600);
    const appEntered = await cdp.evalJS("getComputedStyle(document.getElementById('login-view')).display === 'none' && getComputedStyle(document.getElementById('app-shell')).display !== 'none'");
    ok('Explore Demo enters App Shell without credentials', appEntered === true);

    // Seed demo data
    await cdp.evalJS("fetch('/api/demo/seed', {method:'POST', body:'{}'}).then(r=>r.json())");
    await cdp.evalJS("document.getElementById('btn-notif-bell').click()");
    await sleep(400);
    const notifOpen = await cdp.evalJS("getComputedStyle(document.getElementById('notif-drawer')).display !== 'none'");
    ok('Header Notification Bell opens Notification Centre drawer', notifOpen === true);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'notif_drawer.png'));
    await cdp.evalJS("document.getElementById('btn-notif-close').click()");
    await cdp.evalJS("document.getElementById('btn-account-menu').click()");
    await sleep(200);
    const acctOpen = await cdp.evalJS("getComputedStyle(document.getElementById('account-dropdown')).display !== 'none'");
    ok('Header Account Avatar opens Account Menu dropdown', acctOpen === true);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'account_menu.png'));
    await cdp.evalJS("document.body.click()");

    console.log('--- 1. Voice Visit UI States & Edit Validation ---');
    const readyHidden = await cdp.evalJS("document.getElementById('state-pill')?.hidden === true && document.getElementById('btn-stop')?.hidden === true");
    ok('Ready state hides unnecessary state-pill and stop button', readyHidden === true);

    // Click RED demo chip -> confirm state -> open edit -> test validation
    await cdp.evalJS("document.querySelector('.chip[data-s]').click()");
    await sleep(600);
    const confirmState = await cdp.evalJS("document.getElementById('state-pill')?.textContent");
    ok('State pill updates in Confirmation state', Boolean(confirmState), confirmState);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'desktop_1280px_visit.png'));
    ok('Captured desktop_1280px_visit.png', fs.existsSync(path.join(SCREENSHOT_DIR, 'desktop_1280px_visit.png')));

    await cdp.evalJS("document.getElementById('no').click()");
    const symCount = await cdp.evalJS("document.querySelectorAll('#edit-symptoms input').length");
    ok('Manual edit renders symptom checkboxes', symCount === 12, `count=${symCount}`);
    await cdp.evalJS("document.getElementById('edit-month').value='11'; document.getElementById('edit-apply').click()");
    const errMsg = await cdp.evalJS("document.getElementById('edit-err').textContent");
    ok('Manual edit rejects invalid month 11', errMsg.includes('1 से 9') || errMsg.includes('1 and 9'), errMsg);
    await cdp.evalJS("document.getElementById('edit-cancel').click(); document.getElementById('btn-discard').click()");

    console.log('\n--- 2. Dashboard Quick Actions & Tablet 800px ---');
    await cdp.evalJS("document.querySelector('[data-nav=\"dashboard\"]').click()");
    await sleep(400);
    const qaCount = await cdp.evalJS("document.querySelectorAll('.quick-actions button').length");
    ok('Dashboard has 4 quick action buttons', qaCount === 4);
    const rvHtml = await cdp.evalJS("document.getElementById('activity-list').innerHTML");
    ok('Recent activity shows rich visit cards', rvHtml.includes('Risk:') && rvHtml.includes('Follow-up:'));

    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 800, height: 1024, deviceScaleFactor: 1, mobile: false });
    await sleep(300);
    const tabletOverflow = await cdp.evalJS("document.documentElement.scrollWidth <= 800");
    ok('Tablet 800px has zero horizontal overflow', tabletOverflow === true);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'tablet_800px_dashboard.png'));
    ok('Captured tablet_800px_dashboard.png', fs.existsSync(path.join(SCREENSHOT_DIR, 'tablet_800px_dashboard.png')));

    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });

    console.log('\n--- 3. Patients Filters & Timeline ---');
    await cdp.evalJS("document.getElementById('qa-patients').click()");
    await sleep(500);
    await cdp.evalJS("document.getElementById('p-filter-risk').value='red'; document.getElementById('p-filter-risk').dispatchEvent(new Event('change'))");
    await sleep(200);
    const redCount = await cdp.evalJS("document.querySelectorAll('#patients-list .item.red').length");
    ok('Patient risk filter shows red patients', redCount >= 1, `red=${redCount}`);
    await cdp.evalJS("document.querySelector('[data-view-pid]')?.click()");
    await sleep(400);
    const profHtml = await cdp.evalJS("document.getElementById('patient-profile').innerHTML");
    ok('Patient profile renders Patient Timeline & BP SVG chart', profHtml.includes('Patient Timeline') && profHtml.includes('<svg'));
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'desktop_1280px_patients.png'));
    ok('Captured desktop_1280px_patients.png', fs.existsSync(path.join(SCREENSHOT_DIR, 'desktop_1280px_patients.png')));

    console.log('\n--- 4. Follow-ups, Referrals & Settings ---');
    await cdp.evalJS("document.querySelector('[data-nav=\"followups\"]').click()");
    await sleep(300);
    ok('Follow-up search & priority filter present', await cdp.evalJS("Boolean(document.getElementById('fu-search') && document.getElementById('fu-filter-risk'))"));
    await cdp.evalJS("document.querySelector('[data-nav=\"referrals\"]').click()");
    await sleep(300);
    ok('Referral status filter present', await cdp.evalJS("Boolean(document.getElementById('ref-filter-status'))"));
    await cdp.evalJS("document.querySelector('[data-nav=\"settings\"]').click()");
    await sleep(300);
    const settingsHtml = await cdp.evalJS("document.getElementById('sec-settings').innerHTML");
    ok('Settings shows Bengali/Gujarati supported status', settingsHtml.includes('Bengali (bn-IN)') && settingsHtml.includes('Gujarati (gu-IN)') && settingsHtml.includes('Supported &amp; tested'));
    ok('Zero uncaught browser console exceptions', cdp.errs.length === 0, `errs=${cdp.errs.length}`);

    console.log('\n--- 5. Docker One-Click Launchers ---');
    const startDocker = fs.readFileSync(path.join(ROOT, 'start-docker.bat'), 'utf8');
    const stopDocker = fs.readFileSync(path.join(ROOT, 'stop-docker.bat'), 'utf8');
    ok('start-docker.bat switches to %~dp0', startDocker.includes('cd /d "%~dp0"'));
    ok('start-docker.bat runs docker compose build --no-cache & up --force-recreate -d', startDocker.includes('docker compose build --no-cache') && startDocker.includes('docker compose up --force-recreate -d'));
    ok('start-docker.bat checks /healthz before opening browser', startDocker.includes('/healthz') && startDocker.includes('http://localhost:8000'));
    ok('stop-docker.bat preserves volumes (never uses -v)', stopDocker.includes('docker compose down') && !stopDocker.includes('down -v'));

    console.log('\n--- 6. State-Dependent Computed CSS Visibility Audit ---');
    await cdp.send('Page.navigate', { url: BASE_URL });
    await sleep(800);
    const visHelper = `(ids) => ids.reduce((acc, id) => { const el = document.getElementById(id); acc[id] = el ? getComputedStyle(el).display : 'missing'; return acc; }, {})`;

    const readyVis = await cdp.evalJS(`(${visHelper})(['mic','auto','typed','go','btn-stop','btn-pause','btn-cancel-visit','btn-retry','clarify-actions','btn-not-measured','btn-no-symptoms','btn-sym-unknown','confirm','refcard','cmd-help'])`);
    const readyDemoOpen = await cdp.evalJS("Boolean(document.getElementById('demo-details')?.open)");
    ok('READY state: mic, auto, typed, go visible via computed CSS', readyVis.mic !== 'none' && readyVis.typed !== 'none' && readyVis.go !== 'none');
    ok('READY state: demo-details and cmd-help collapsed by default', !readyDemoOpen && readyVis['cmd-help'] === 'none');
    ok('READY state: all irrelevant controls have computed display:none',
      ['btn-stop','btn-pause','btn-cancel-visit','btn-retry','clarify-actions','btn-not-measured','btn-no-symptoms','btn-sym-unknown','confirm','refcard'].every(k => readyVis[k] === 'none'),
      JSON.stringify(readyVis));
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'desktop_ready_clean.png'));
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'sidebar_after.png'));
    const sidebarClean = await cdp.evalJS("document.querySelector('#sidebar .sidebar-footer') === null && document.querySelectorAll('#sidebar .nav-btn').length === 7 && !document.getElementById('system-status-details')?.open && getComputedStyle(document.getElementById('conn-pill')).display !== 'none'");
    ok('Sidebar footer removed, 7 nav items & header conn-pill kept, Settings System Status collapsed', sidebarClean === true);

    // Mobile 360px ready screenshot
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 360, height: 640, deviceScaleFactor: 2, mobile: true });
    await sleep(200);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'mobile_ready_clean.png'));
    const mobOverflow = await cdp.evalJS("document.documentElement.scrollWidth <= window.innerWidth");
    ok('Mobile 360px READY state has zero horizontal overflow', mobOverflow === true);
    await cdp.send('Emulation.setDeviceMetricsOverride', { width: 1280, height: 800, deviceScaleFactor: 1, mobile: false });

    // BP CLARIFICATION state
    await cdp.evalJS("window.__asha.handle('Sunita saat mahine ki pregnant hai.');");
    await sleep(450);
    const bpVis = await cdp.evalJS(`(${visHelper})(['question','clarify-actions','btn-speak-answer','btn-repeat-q','btn-not-measured','btn-no-symptoms','btn-sym-unknown','btn-stop','btn-retry','btn-cancel-visit','confirm-btns'])`);
    ok('BP CLARIFY state: question, Speak Answer, Repeat, Not Measured, Cancel visible',
      bpVis.question !== 'none' && bpVis['clarify-actions'] !== 'none' && bpVis['btn-not-measured'] !== 'none' && bpVis['btn-cancel-visit'] !== 'none');
    ok('BP CLARIFY state: symptom buttons, Stop, Retry, Confirm hidden (display:none)',
      bpVis['btn-no-symptoms'] === 'none' && bpVis['btn-sym-unknown'] === 'none' && bpVis['btn-stop'] === 'none' && bpVis['btn-retry'] === 'none' && bpVis['confirm-btns'] === 'none');
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'state_bp_clarify.png'));

    // SYMPTOM CLARIFICATION state
    await cdp.evalJS("window.__asha.handle('150 by 100.');");
    await sleep(450);
    const symVis = await cdp.evalJS(`(${visHelper})(['question','clarify-actions','btn-not-measured','btn-no-symptoms','btn-sym-unknown','btn-stop','btn-retry','btn-cancel-visit','confirm-btns'])`);
    ok('SYMPTOM CLARIFY state: No Symptoms and Not Assessed visible, Not Measured hidden',
      symVis['btn-no-symptoms'] !== 'none' && symVis['btn-sym-unknown'] !== 'none' && symVis['btn-not-measured'] === 'none' && symVis['btn-stop'] === 'none');
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'state_symptom_clarify.png'));

    // CONFIRMATION state
    await cdp.evalJS("window.__asha.handle('Pairon mein sujan hai.');");
    await sleep(450);
    const confVis = await cdp.evalJS(`(${visHelper})(['confirm','confirm-btns','yes','no','btn-readback','evidence-details','visit-summary-box','clarify-actions','btn-stop','btn-retry','saved-actions'])`);
    ok('CONFIRM state: summary, evidence, 3 confirm buttons visible; clarify & saved hidden',
      confVis.confirm !== 'none' && confVis['confirm-btns'] !== 'none' && confVis['evidence-details'] !== 'none' && confVis['clarify-actions'] === 'none' && confVis['saved-actions'] === 'none');
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'state_confirm_clean.png'));

    // COMPLETED / REFERRAL state
    await cdp.evalJS("document.getElementById('yes').click();");
    await sleep(600);
    const savedVis = await cdp.evalJS(`(${visHelper})(['saved-actions','btn-next-visit','refcard','confirm-btns','clarify-actions','btn-stop','btn-pause','btn-cancel-visit','btn-retry'])`);
    ok('COMPLETED state: Start Next Visit & Referral visible; confirm/clarify/mic-session buttons hidden',
      savedVis['saved-actions'] !== 'none' && savedVis.refcard !== 'none' && savedVis['confirm-btns'] === 'none' && savedVis['btn-stop'] === 'none' && savedVis['btn-pause'] === 'none' && savedVis['btn-cancel-visit'] === 'none');

    // SPEECH RECOGNITION LIFECYCLE AUDIT (Mocked SpeechRecognition)
    await cdp.evalJS("document.getElementById('btn-next-visit').click();");
    await sleep(250);
    const srAudit = await cdp.evalJS(`(function(){
      var instances = [];
      var handled = [];
      var origHandle = window.__asha.handle;
      window.SpeechRecognition = function() {
        var inst = {
          lang: '', interimResults: false, continuous: false, maxAlternatives: 1,
          aborted: false, stopped: false,
          start: function(){ instances.push(this); if(this.onstart) this.onstart(); },
          stop: function(){ this.stopped = true; if(this.onend) this.onend(); },
          abort: function(){ this.aborted = true; if(this.onend) this.onend(); }
        };
        return inst;
      };
      window.webkitSpeechRecognition = window.SpeechRecognition;

      // 1. Check all 6 locales + Hinglish en-IN toggle
      var locales = {};
      ['en-IN','hi-IN','hinglish','mr-IN','bn-IN','gu-IN'].forEach(function(code){
        var sel = document.getElementById('lang');
        sel.value = code;
        sel.dispatchEvent(new Event('change'));
        window.__asha.listen(true);
        locales[code] = instances[instances.length - 1].lang;
        window.__asha.abortListening();
      });
      document.getElementById('lang').value = 'hinglish';
      document.getElementById('lang').dispatchEvent(new Event('change'));
      var hSel = document.getElementById('hinglish-sr-locale');
      var hinglishToggleOk = false;
      if (hSel) {
        hSel.value = 'en-IN';
        hSel.dispatchEvent(new Event('change'));
        window.__asha.listen(true);
        hinglishToggleOk = instances[instances.length - 1].lang === 'en-IN';
        window.__asha.abortListening();
        hSel.value = 'hi-IN';
        hSel.dispatchEvent(new Event('change'));
      }

      // 2. Single submission on multi-chunk isFinal & stale-session guard
      document.getElementById('lang').value = 'en-IN';
      document.getElementById('lang').dispatchEvent(new Event('change'));
      window.__asha.listen(true);
      var r1 = instances[instances.length - 1];
      var fakeEv = { resultIndex: 0, results: [
        Object.assign([{ transcript: 'Sunita 7 months' }], { isFinal: true }),
        Object.assign([{ transcript: 'BP 120 by 80' }], { isFinal: true })
      ] };
      fakeEv.results.length = 2;
      r1.onresult(fakeEv);
      var stoppedOnFinal = r1.stopped === true;
      // Stale result after abortListening should not throw or overwrite
      window.__asha.listen(true);
      var r2 = instances[instances.length - 1];
      window.__asha.abortListening();
      var abortedOnClear = r2.aborted === true;

      // 3. Interim promotion on onend
      window.__asha.listen(true);
      var r3 = instances[instances.length - 1];
      r3.onresult({ resultIndex: 0, results: [ Object.assign([{ transcript: 'interim test' }], { isFinal: false }) ] });
      var interimCaptured = (document.getElementById('diag-interim').textContent || '').indexOf('interim test') !== -1;
      r3.onend();

      // 4. Transcript edit button visibility & voice-diag-details collapsed by default
      var diagCollapsed = !document.getElementById('voice-diag-details').open;
      var editBtnExists = !!document.getElementById('btn-edit-transcript');
      var srTestBtnExists = !!document.getElementById('btn-diag-sr-test');

      return {
        locales: locales,
        hinglishToggleOk: hinglishToggleOk,
        stoppedOnFinal: stoppedOnFinal,
        abortedOnClear: abortedOnClear,
        interimCaptured: interimCaptured,
        diagCollapsed: diagCollapsed,
        editBtnExists: editBtnExists,
        srTestBtnExists: srTestBtnExists
      };
    })()`);
    ok('SpeechRecognition sets exact 6-language locales',
      srAudit.locales['en-IN'] === 'en-IN' && srAudit.locales['hi-IN'] === 'hi-IN' &&
      srAudit.locales.hinglish === 'hi-IN' && srAudit.locales['mr-IN'] === 'mr-IN' &&
      srAudit.locales['bn-IN'] === 'bn-IN' && srAudit.locales['gu-IN'] === 'gu-IN');
    ok('Hinglish SpeechRecognition locale toggle switches to en-IN', srAudit.hinglishToggleOk);
    ok('SpeechRecognition stops immediately on isFinal & aborts stale sessions', srAudit.stoppedOnFinal && srAudit.abortedOnClear);
    ok('SpeechRecognition captures interim transcript & keeps Voice Diagnostics collapsed by default',
      srAudit.interimCaptured && srAudit.diagCollapsed && srAudit.editBtnExists && srAudit.srTestBtnExists);

    // 5. no-speech during active clarify preserves clarify state (no ERROR_RECOVERY overwrite)
    await cdp.evalJS("window.__asha.handle('Meena 6 months pregnant');");
    await sleep(450);
    const noSpeechAudit = await cdp.evalJS(`(function(){
      var lastInst = null;
      window.SpeechRecognition = function() {
        lastInst = {
          lang: '', interimResults: false, continuous: false, maxAlternatives: 1,
          start: function(){ if(this.onstart) this.onstart(); },
          stop: function(){ if(this.onend) this.onend(); },
          abort: function(){ if(this.onend) this.onend(); }
        };
        return lastInst;
      };
      window.webkitSpeechRecognition = window.SpeechRecognition;
      window.__asha.listen(true);
      lastInst.onerror({ error: 'no-speech' });
      return {
        mode: window.__asha.S.mode,
        answering: window.__asha.S.answering,
        errText: document.getElementById('diag-err').textContent
      };
    })()`);
    ok('no-speech during active clarify preserves clarify state and answering field',
      noSpeechAudit.mode === 'clarify' && noSpeechAudit.answering === 'bp');

    // --- 7. End-to-End ANM Referral Report Workflow & 6-Language Confirmation ---
    await cdp.evalJS("document.getElementById('lang').value='en-IN'; document.getElementById('lang').dispatchEvent(new Event('change')); document.getElementById('btn-cancel-visit') && document.getElementById('btn-cancel-visit').click();");
    await sleep(300);
    await cdp.evalJS("window.__asha.handle('Sunita saat mahine ki pregnant hai.');");
    await sleep(450);
    await cdp.evalJS("window.__asha.handle('BP 150 by 100 hai.');");
    await sleep(450);
    await cdp.evalJS("window.__asha.handle('Pairon mein sujan hai aur sir mein dard hai.');");
    await sleep(450);
    await cdp.evalJS("window.__asha.handle('Haan');");
    await sleep(600);
    const refOffer = await cdp.evalJS(`(${visHelper})(['refcard','refask','ref-yes','ref-no','refmsg'])`);
    const refOfferMode = await cdp.evalJS("window.__asha.S.mode");
    ok('First Haan saves visit and offers ANM referral',
      refOfferMode === 'referral' && refOffer.refcard !== 'none' && refOffer.refask !== 'none' && refOffer['ref-yes'] !== 'none');

    // Second Haan triggers referral report generation (even without GPS/Telegram)
    await cdp.evalJS("window.__asha.handle('Haan');");
    await sleep(900);
    const refDone = await cdp.evalJS(`(function(){
      var vis = (${visHelper})(['refcard','refmsg','refstatus','ref-controls','ref-copy','ref-print','ref-view-patient','ref-view-referrals','ref-next-visit','refask']);
      return {
        mode: window.__asha.S.mode,
        refId: window.__asha.S.lastReferralId,
        msg: document.getElementById('refmsg').textContent,
        status: document.getElementById('refstatus').textContent,
        vis: vis
      };
    })()`);
    ok('Second Haan generates ANM referral report and keeps #refcard + #refmsg visible (referral_done)',
      refDone.mode === 'referral_done' && !!refDone.refId &&
      refDone.vis.refcard !== 'none' && refDone.vis.refmsg !== 'none' &&
      refDone.vis['ref-controls'] !== 'none' && refDone.vis['ref-view-referrals'] !== 'none' &&
      refDone.vis['ref-next-visit'] !== 'none' && refDone.vis.refask === 'none');
    ok('ANM referral report includes Sunita, 150/100, swelling, headache, ANM / PHC',
      refDone.msg.includes('Sunita') && refDone.msg.includes('150/100') &&
      refDone.msg.includes('swelling') && refDone.msg.includes('headache') &&
      refDone.msg.includes('ANM / PHC'));
    await cdp.evalJS("document.getElementById('refcard').scrollIntoView({block:'center'});");
    await sleep(150);
    await cdp.screenshot(path.join(SCREENSHOT_DIR, 'anm_referral_report.png'));

    // Click View Referrals and verify Sunita appears in Referrals section
    await cdp.evalJS("document.getElementById('ref-view-referrals').click();");
    await sleep(450);
    const refHist = await cdp.evalJS("document.getElementById('ref-list').textContent");
    ok('Referrals section displays newly created Sunita ANM referral', refHist.includes('Sunita'));

    // 6-language confirmation & decline classification check
    const sixLangConf = await cdp.evalJS(`(function(){
      var P = window.AshaLocalParser;
      var pos = ['yes', 'हाँ', 'haan', 'हो', 'হ্যাঁ', 'હા'];
      var neg = ['no', 'नहीं', 'nahi', 'नाही', 'না', 'ના'];
      return {
        posOk: pos.every(function(w){ return P.classifyConfirmation(w) === 'yes'; }),
        negOk: neg.every(function(w){ return P.classifyConfirmation(w) === 'no'; })
      };
    })()`);
    ok('6-language referral confirmation and decline phrases classify accurately', sixLangConf.posOk && sixLangConf.negOk);
  } finally {
    if (cdp) cdp.close();
    chrome.kill('SIGKILL');
  }

  console.log('\n============================================================');
  console.log(`  TOTAL: ${pass + fail}  PASS: ${pass}  FAIL: ${fail}`);
  console.log('============================================================\n');
  process.exit(fail === 0 ? 0 : 1);
}

main().catch(e => { console.error(e); process.exit(1); });
