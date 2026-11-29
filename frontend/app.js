/* ASHA Talk front-end controller.
   Voice in: browser Web Speech API. Voice out: speechSynthesis.
   Offline queue: IndexedDB (AshaIDB) + local deterministic parser (AshaLocalParser). */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var S = {
    mode: "idle",
    draft: null,
    answering: null,
    parts: [],
    source: "",
    visitId: null,
    tab: "urgent",
    fuTab: "urgent",
    listening: false,
    failCount: 0,
    recObj: null,
    lastReadback: "",
    lastQuestion: "",
    saving: false
  };
  var DASH = null;
  var RULES_CACHE = null;
  var PATIENTS_CACHE = [];
  var TABS = [
    ["urgent", "Urgent"],
    ["today_visits", "Today's Visits"],
    ["overdue", "Overdue"],
    ["referrals", "Referrals"],
    ["completed", "Completed"]
  ];
  var SYM_HI = {
    swelling: "सूजन (Swelling)",
    headache: "सिर दर्द (Headache)",
    severe_headache: "तेज़ सिर दर्द (Severe Headache)",
    blurred_vision: "धुंधला दिखना (Blurred Vision)",
    bleeding: "ब्लीडिंग (Bleeding)",
    fever: "बुखार (Fever)",
    convulsions: "दौरे (Convulsions)",
    reduced_baby_movement: "बच्चा कम हिल रहा (Reduced Baby Movement)",
    severe_abdominal_pain: "तेज़ पेट दर्द (Severe Abdominal Pain)",
    water_break: "पानी की थैली फटी (Water Break)",
    breathlessness: "साँस फूलना (Breathlessness)",
    pallor: "पीलापन (Pallor)"
  };
  var LANG_LABELS = {
    "hi-IN": "हिन्दी / Hinglish",
    "mr-IN": "मराठी / Marathi",
    "en-IN": "English"
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function store(k, v) {
    try {
      if (v === undefined) { return JSON.parse(localStorage.getItem(k) || "null"); }
      localStorage.setItem(k, JSON.stringify(v));
    } catch (e) { return null; }
  }

  function api(path, body) {
    var opt = body === undefined
      ? {}
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    return fetch(path, opt).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, status: r.status, data: j }; });
    });
  }

  function lang() { return ($("lang") && $("lang").value) || "hi-IN"; }
  function setStatus(t) { if ($("status")) { $("status").textContent = t; } }

  function setVoiceState(code, label) {
    var el = $("state-pill");
    if (!el) { return; }
    var cls = {
      ready: "pill ok-pill",
      listening: "pill err-pill",
      processing: "pill warn-pill",
      missing: "pill warn-pill",
      confirm: "pill warn-pill",
      saved: "pill ok-pill",
      denied: "pill err-pill",
      offline: "pill err-pill",
      error: "pill err-pill"
    }[code] || "pill neutral";
    el.className = cls;
    el.textContent = "State: " + label;
  }

  function updateLangUI() {
    var l = lang();
    if ($("lang-active-pill")) {
      $("lang-active-pill").textContent = "Language: " + (LANG_LABELS[l] || l);
    }
    if ($("s-lang") && $("s-lang").value !== l) { $("s-lang").value = l; }
    if ($("lang") && $("lang").value !== l) { $("lang").value = l; }
  }

  function checkMicPermission() {
    var pill = $("mic-perm-pill");
    if (!pill) { return; }
    if (!SR) {
      pill.className = "pill err-pill";
      pill.textContent = "Mic: Unsupported";
      return;
    }
    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions.query({ name: "microphone" }).then(function (res) {
        var apply = function (state) {
          if (state === "granted") {
            pill.className = "pill ok-pill";
            pill.textContent = "Mic: Allowed";
          } else if (state === "denied") {
            pill.className = "pill err-pill";
            pill.textContent = "Mic: Denied";
          } else {
            pill.className = "pill neutral";
            pill.textContent = "Mic: Ask on tap";
          }
        };
        apply(res.state);
        res.onchange = function () { apply(res.state); };
      }, function () {});
    }
  }

  /* ---------- navigation ---------- */
  function showSection(name) {
    document.querySelectorAll(".view").forEach(function (el) {
      el.hidden = el.id !== "sec-" + name;
    });
    document.querySelectorAll("[data-nav]").forEach(function (btn) {
      btn.classList.toggle("active", btn.getAttribute("data-nav") === name);
    });
    if (name === "dashboard" || name === "alerts" || name === "followups" || name === "referrals") {
      refreshDash();
    }
    if (name === "patients") { loadPatients(); }
    if (name === "alerts" && !RULES_CACHE) { loadRules(); }
  }

  /* ---------- voice out ---------- */
  function speak(text, then) {
    var done = false;
    var finish = function () {
      if (!done) {
        done = true;
        if (then) { setTimeout(then, 350); }
      }
    };
    var ttsOn = !$("s-tts-enabled") || $("s-tts-enabled").checked;
    try {
      if (!ttsOn || !window.speechSynthesis) { return finish(); }
      speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = lang();
      u.rate = parseFloat(($("s-tts-rate") && $("s-tts-rate").value) || "0.95") || 0.95;
      u.onend = finish;
      u.onerror = finish;
      speechSynthesis.speak(u);
      setTimeout(finish, Math.max(4000, text.length * 120));
    } catch (e) { finish(); }
  }

  function ask(text) {
    S.lastQuestion = text;
    if ($("btn-repeat-q")) { $("btn-repeat-q").hidden = !text; }
    speak(text, function () {
      var micDenied = $("mic-perm-pill") && $("mic-perm-pill").textContent.indexOf("Denied") >= 0;
      if ($("auto").checked && S.mode !== "idle" && !micDenied) { listen(); }
    });
  }

  /* ---------- voice in ---------- */
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;

  function stopListening() {
    if (S.recObj) {
      try { S.recObj.stop(); } catch (e) {}
    }
    S.listening = false;
    $("mic").classList.remove("rec");
    $("btn-stop").hidden = true;
    setVoiceState("ready", "Ready to listen");
  }

  function listen() {
    if (!SR) {
      $("support").hidden = false;
      setVoiceState("error", "Voice unsupported — type below");
      return;
    }
    if (S.listening) { return; }
    var r = new SR();
    S.recObj = r;
    r.lang = lang();
    r.interimResults = true;
    r.maxAlternatives = 1;
    S.listening = true;
    $("mic").classList.add("rec");
    $("btn-stop").hidden = false;
    $("btn-retry").hidden = true;
    setVoiceState("listening", S.mode === "confirm" ? "Confirmation required (Listening…)" : (S.mode === "clarify" ? "Missing info (Listening…)" : "Listening…"));
    setStatus("सुन रहे हैं… बोलिए (Listening…)");

    var finalTranscript = "";
    var got = false;
    r.onresult = function (e) {
      var interim = "";
      for (var i = e.resultIndex; i < e.results.length; i++) {
        var tr = e.results[i][0].transcript;
        if (e.results[i].isFinal) { finalTranscript += tr + " "; }
        else { interim += tr; }
      }
      if (interim) { $("said").textContent = interim; }
      if (finalTranscript.trim()) {
        got = true;
        S.failCount = 0;
        handle(finalTranscript.trim());
      }
    };
    r.onerror = function (e) {
      S.failCount += 1;
      if (e.error === "not-allowed" || e.error === "service-not-allowed") {
        if (S.mode === "idle") { setVoiceState("denied", "Mic permission denied"); }
        if ($("mic-perm-pill")) {
          $("mic-perm-pill").className = "pill err-pill";
          $("mic-perm-pill").textContent = "Mic: Denied";
        }
        setStatus("Mic permission denied. Enable mic in Chrome settings or type below.");
        $("typed").focus();
      } else {
        setVoiceState("error", "Mic error — retry or type");
        setStatus(
          S.failCount >= 2
            ? "Awaaz samajh nahi aayi (2 attempts). Kripya neeche type karein."
            : "Awaaz saaf nahi aayi, phir se bolein."
        );
        $("btn-retry").hidden = false;
      }
    };
    r.onend = function () {
      S.listening = false;
      $("mic").classList.remove("rec");
      $("btn-stop").hidden = true;
      if (!got && $("status").textContent.indexOf("सुन रहे") === 0) {
        S.failCount += 1;
        if (S.mode === "confirm") { setVoiceState("confirm", "Confirmation required"); }
        else if (S.mode === "clarify") { setVoiceState("missing", "Missing information"); }
        else { setVoiceState("ready", "Ready to listen"); }
        setStatus(
          S.failCount >= 2
            ? "Kuch sunai nahi diya. Kripya neeche type karein."
            : "Kuch sunai nahi diya. Mic dabayein ya type karein."
        );
        $("btn-retry").hidden = false;
      }
    };
    try { r.start(); } catch (e) {
      S.listening = false;
      $("mic").classList.remove("rec");
      $("btn-stop").hidden = true;
      setVoiceState("error", "Mic start failed");
    }
  }

  /* ---------- conversation & extraction ---------- */
  function handle(text) {
    text = (text || "").trim();
    if (!text) { return; }
    $("said").textContent = text;
    setVoiceState("processing", "Processing…");
    setStatus("समझ रहे हैं… (Processing…)");

    if (S.mode === "confirm") {
      return api("/api/classify", { text: text }).then(
        function (r) { onConfirmWord(r.data.kind, text); },
        function () {
          if (/^(haan|han|yes|sahi|ok)/i.test(text)) { return save(); }
          offlineProcess(text);
        }
      );
    }
    if (S.mode === "referral") {
      return api("/api/classify", { text: text }).then(
        function (r) {
          if (r.data.kind === "yes") { sendReferral(); }
          else if (r.data.kind === "no") { skipReferral(); }
          else { ask("हाँ या नहीं बोलें।"); }
        },
        function () {
          setVoiceState("offline", "Network unavailable");
          setStatus("Offline: referral requires connection or can be queued.");
        }
      );
    }
    S.parts.push(text);
    process(text, S.mode === "clarify" ? S.answering : null);
  }

  function onConfirmWord(kind, text) {
    if (kind === "yes") { return save(); }
    if (kind === "no") {
      var q = "क्या बदलना है? बोलें, जैसे बीपी 130 बाय 90, या नीचे Correct Information दबाएँ।";
      setVoiceState("confirm", "Confirmation required");
      showQuestion(q);
      return ask(q);
    }
    if (kind === "correction") {
      S.parts.push(text);
      return process(text, null);
    }
    ask("समझ नहीं आया। हाँ या नहीं बोलें, या सही जानकारी बोलें।");
  }

  function offlineProcess(text) {
    if (typeof AshaLocalParser === "undefined") {
      setVoiceState("offline", "Network unavailable");
      setStatus("Offline: cannot reach server.");
      return;
    }
    var rec = AshaLocalParser.parse(text);
    S.draft = rec;
    S.source = "offline browser parser";
    if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(rec); }
    renderFields(rec, []);
    var risk = AshaLocalParser.checkRisk(rec);
    S.mode = "confirm";
    $("confirm").hidden = false;
    $("confirm-btns").hidden = false;
    $("extract-src").textContent = S.source;
    showBanner(risk);
    showQuestion("Offline mode: review details and click Confirm & Save to queue locally.");
    setVoiceState("offline", "Offline — ready to queue");
    setStatus("Offline parsed — review & save to phone queue.");
  }

  function process(text, answering) {
    api("/api/process", { text: text, language: lang(), draft: S.draft, answering: answering }).then(
      function (r) {
        if (!r.ok) {
          setVoiceState("error", "Processing error");
          return setStatus("Error: " + (r.data.error || "kuch galat hua"));
        }
        var d = r.data;
        S.draft = d.record;
        S.source = d.source;
        if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(S.draft); }
        $("extract-src").textContent = d.source || "";
        renderFields(d.record, d.notes);
        renderDuplicates(d.duplicate_patients || []);

        if (!d.complete) {
          S.mode = "clarify";
          S.answering = d.next_question.field;
          $("confirm").hidden = false;
          $("confirm-btns").hidden = true;
          $("banner").hidden = true;
          showQuestion(d.next_question.hi + " / " + d.next_question.en);
          setVoiceState("missing", "Missing information");
          setStatus("Clarification needed");
          ask(lang() === "en-IN" ? d.next_question.en : d.next_question.hi);
        } else {
          S.mode = "confirm";
          S.answering = null;
          $("confirm-btns").hidden = false;
          $("confirm").hidden = false;
          showBanner(d.risk);
          S.lastReadback = lang() === "en-IN" ? d.readback_en : d.readback_hi;
          showQuestion(d.readback_hi + " / " + d.readback_en);
          setVoiceState("confirm", "Confirmation required");
          setStatus("Kya yeh sahi hai? Haan / Nahi bolein");
          ask(S.lastReadback);
        }
      },
      function () { offlineProcess(text); }
    );
  }

  function renderDuplicates(list) {
    var box = $("dup-picker");
    if (!box) { return; }
    if (!list || !list.length) { box.hidden = true; return; }
    box.hidden = false;
    $("dup-list").innerHTML = list.map(function (p) {
      return '<button class="chip" data-pick-pid="' + p.id + '">' + esc(p.name) + " (" + esc(p.patient_code) + ", " + esc(p.village || "no village") + ")</button>";
    }).join(" ") + ' <button class="chip" data-pick-pid="new">+ New Patient</button>';
  }

  function showQuestion(t) { $("question").hidden = false; $("question").textContent = t; }

  function showBanner(risk) {
    var b = $("banner");
    b.hidden = false;
    b.className = "banner " + risk.level;
    var prefix = { green: "🟢 GREEN: ", yellow: "🟡 YELLOW: ", red: "🔴 RED (Urgent Review Required): ", incomplete: "⚪ INCOMPLETE: " }[risk.level] || "";
    var msg = (risk.alerts && risk.alerts.length)
      ? risk.alerts.map(function (a) { return a.message_hi + (a.rule_id ? " [" + a.rule_id + "]" : ""); }).join(" ")
      : (risk.incomplete_reason || "कोई ख़तरे का संकेत नहीं मिला (not proof of medical safety).");
    b.textContent = prefix + msg;
  }

  function renderFields(rec, notes) {
    var sy = (rec.symptoms || []).map(function (s) { return SYM_HI[s] || s; }).join(", ") || "None recorded";
    var bpTxt = rec.bp_not_taken ? "Not taken (याद नहीं/नहीं लिया)" : (rec.bp_systolic ? rec.bp_systolic + "/" + rec.bp_diastolic + " mmHg" : "—");
    var rows = [
      ["नाम (Name)", rec.name],
      ["Pregnancy Duration", rec.pregnancy_month != null ? rec.pregnancy_month + " months" : "—"],
      ["Blood Pressure", bpTxt],
      ["Symptoms", sy]
    ];
    $("fields").innerHTML = rows.map(function (r) {
      return '<div class="frow"><span>' + r[0] + "</span><b>" + esc(r[1] == null ? "—" : r[1]) + "</b></div>";
    }).join("");
    $("notes").textContent = (notes || []).indexOf("bp_changed") >= 0
      ? "BP was spoken twice; the latest corrected reading was kept."
      : "";
  }

  function save() {
    if (S.saving || !S.draft) { return; }
    S.saving = true;
    setVoiceState("processing", "Saving visit…");
    var settings = store("asha") || {};
    var cid = "cid-" + Date.now() + "-" + Math.random().toString(36).slice(2, 7);
    var payload = {
      client_id: cid,
      record: S.draft,
      raw_text: S.parts.join(" | "),
      language: lang(),
      source: S.source,
      asha_name: settings.name,
      village: settings.village
    };

    api("/api/visits", payload).then(
      function (r) {
        S.saving = false;
        if (!r.ok) {
          setVoiceState("error", "Save failed");
          return setStatus("Save nahi hua: " + (r.data.error || ""));
        }
        var d = r.data;
        S.visitId = d.visit_id;
        setVoiceState("saved", "Successfully saved");
        setStatus("Save ho gaya ✅  Agli visit: " + d.next_visit_due);
        showBanner(d.risk);
        $("confirm-btns").hidden = true;
        if ($("btn-repeat-q")) { $("btn-repeat-q").hidden = true; }
        if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(null); }
        refreshDash();

        if (d.referral_suggested) {
          S.mode = "referral";
          $("refcard").hidden = false;
          $("refmsg").hidden = true;
          $("refask").hidden = false;
          $("refstatus").textContent = "";
          var q = "ख़तरे का संकेत है। Referral alert bhejein?";
          showQuestion(q);
          ask(q);
        } else {
          finish();
          speak("सेव हो गया।");
        }
      },
      function () {
        S.saving = false;
        if (typeof AshaIDB !== "undefined") {
          AshaIDB.addPending(payload).then(function () {
            renderNet(false);
            setVoiceState("offline", "Queued offline in IndexedDB");
            setStatus("Offline: confirmed visit queued safely in IndexedDB. Click Sync when online.");
            finish();
          });
        } else {
          setVoiceState("offline", "Network unavailable");
          setStatus("Server nahi mila, save nahi hua.");
        }
      }
    );
  }

  function finish() {
    S.mode = "idle";
    S.draft = null;
    S.answering = null;
    S.parts = [];
    S.lastQuestion = "";
    if ($("dup-picker")) { $("dup-picker").hidden = true; }
    if ($("btn-repeat-q")) { $("btn-repeat-q").hidden = true; }
  }

  function discardVisit() {
    finish();
    $("confirm").hidden = true;
    $("refcard").hidden = true;
    $("question").hidden = true;
    if ($("manual-edit")) { $("manual-edit").hidden = true; }
    $("said").textContent = "—";
    setVoiceState("ready", "Ready to listen");
    setStatus("Draft discarded. Mic dabayein aur bolein.");
    if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(null); }
  }

  function skipReferral() {
    api("/api/referrals/decline", { visit_id: S.visitId, reason: "Worker declined referral" }).then(refreshDash, function () {});
    $("refstatus").textContent = "Referral declined and logged.";
    $("refask").hidden = true;
    finish();
    speak("ठीक है।");
  }

  function getPos() {
    return new Promise(function (res) {
      if (!navigator.geolocation) { return res(null); }
      navigator.geolocation.getCurrentPosition(
        function (p) { res({ lat: p.coords.latitude, lng: p.coords.longitude }); },
        function () { res(null); },
        { timeout: 5000 }
      );
    });
  }

  function sendReferral() {
    var st = store("asha") || {};
    $("refask").hidden = true;
    $("refstatus").textContent = "Preparing referral & checking GPS location…";
    getPos().then(function (pos) {
      return api("/api/referrals", {
        visit_id: S.visitId,
        lat: pos && pos.lat,
        lng: pos && pos.lng,
        landmark: st.landmark,
        village: st.village,
        asha_name: st.name,
        asha_phone: st.phone
      });
    }).then(
      function (r) {
        $("refmsg").hidden = false;
        $("refmsg").textContent = r.data.message || r.data.error;
        $("refstatus").textContent = "Status: " + (r.data.delivery || "") +
          (r.data.maps_link ? "" : " (GPS unavailable: village/landmark included in message)");
        finish();
        refreshDash();
        speak("रेफ़रल अलर्ट तैयार है।");
      },
      function () { $("refstatus").textContent = "Server unavailable; referral could not be prepared."; }
    );
  }

  /* ---------- dashboard, alerts, followups, referrals ---------- */
  function refreshDash() {
    api("/api/dashboard").then(
      function (r) {
        DASH = r.data;
        renderDash();
        renderAlertsSection();
        renderFollowupsSection();
        renderReferralsSection();
      },
      function () {
        if ($("list")) { $("list").textContent = "Dashboard could not load (offline)."; }
      }
    );
  }

  function renderDash() {
    if (!DASH) { return; }
    var st = DASH.stats || {};
    var qn = $("qn") ? $("qn").textContent : "0";
    $("kpi-grid").innerHTML = [
      ["Total Patients", st.total_patients || 0, ""],
      ["Total Visits", st.total_visits || 0, ""],
      ["Urgent Cases", st.urgent_count || 0, "red"],
      ["Due Today", st.today_count || 0, "yellow"],
      ["Overdue Follow-ups", st.overdue_count || 0, "red"],
      ["Pending Referrals", st.pending_referrals || 0, "yellow"],
      ["Completed Tasks", st.completed_count || 0, "green"],
      ["Offline Queue", qn, ""]
    ].map(function (k) {
      return '<div class="kpi ' + k[2] + '"><div class="val">' + esc(k[1]) + '</div><div class="lbl">' + esc(k[0]) + "</div></div>";
    }).join("");

    var dist = st.risk_distribution || {};
    $("risk-dist").innerHTML = [
      ["🔴 RED", dist.red || 0, "var(--red)"],
      ["🟡 YELLOW", dist.yellow || 0, "var(--yellow)"],
      ["🟢 GREEN", dist.green || 0, "var(--green)"],
      ["⚪ INCOMPLETE", dist.incomplete || 0, "var(--incomplete)"]
    ].map(function (d) {
      return '<span class="dist-pill" style="background:' + d[2] + '">' + d[0] + ": " + d[1] + "</span>";
    }).join("");

    $("tabs").innerHTML = TABS.map(function (t) {
      var n = (DASH[t[0]] || []).length;
      return '<button class="tab' + (S.tab === t[0] ? " active" : "") + '" data-t="' + t[0] + '">' + t[1] + " (" + n + ")</button>";
    }).join("");

    var items = DASH[S.tab] || [];
    $("list").innerHTML = items.length
      ? items.map(S.tab === "referrals" ? refItem : taskItem).join("")
      : '<p class="muted">No items in this category.</p>';

    var rv = DASH.recent_visits || [];
    if (rv.length) {
      $("activity-list").innerHTML = rv.map(function (v) {
        var bp = v.bp_not_taken ? "not taken" : (v.bp_systolic ? v.bp_systolic + "/" + v.bp_diastolic : "—");
        return '<div class="item ' + esc(v.risk) + '"><b>' + esc(v.name) + "</b> (" + esc(v.patient_code || "ID #" + v.patient_id) + ") · " +
          esc(v.pregnancy_month != null ? v.pregnancy_month + "m" : "—") +
          "<small>Visit: " + esc(v.created_at) + " · BP: " + esc(bp) + " · Risk: " + esc(v.risk.toUpperCase()) +
          " · Follow-up: " + esc(v.followup_status || "none") + "</small></div>";
      }).join("");
    } else {
      var act = DASH.activity || [];
      $("activity-list").innerHTML = act.length
        ? act.map(function (a) { return "<div>• " + esc(a.summary) + " <small>(" + esc(a.created_at) + ")</small></div>"; }).join("")
        : '<p class="muted">No recent activity.</p>';
    }
  }

  function taskItem(t) {
    var bp = t.bp_not_taken ? "not taken" : (t.bp_systolic ? t.bp_systolic + "/" + t.bp_diastolic : "—");
    var prio = { red: "Urgent", yellow: "Caution", green: "Routine", incomplete: "Incomplete" }[t.risk] || t.risk;
    return '<div class="item ' + esc(t.risk) + '"><b>' + esc(t.name) + "</b> · " + esc(t.pregnancy_month || "—") +
      " months · <span>[" + esc(prio) + "]</span>" +
      "<small>BP: " + bp + " · Previous visit: " + esc(t.visit_date || "—") + " · Due: " + esc(t.due_date) + " · Status: " + esc(t.status) + "</small>" +
      '<div class="row row-start">' +
      (t.status === "open"
        ? '<button class="chip" data-done="' + t.task_id + '">✅ Mark Completed</button>' +
          '<button class="chip" data-resched="' + t.task_id + '">📅 +7 Days</button>'
        : "") +
      (t.patient_id ? '<button class="chip" data-jump-pid="' + t.patient_id + '">👩 View Patient</button>' : "") +
      "</div></div>";
  }

  function formatRefStatus(r) {
    if (r.status === "pending") { return "Prepared (Awaiting Confirmation)"; }
    if (r.status === "sent") { return "Sent (Confirmed)"; }
    if (r.status === "acknowledged") { return "Acknowledged"; }
    if (r.status === "completed") { return "Completed"; }
    if (r.status === "declined") { return "Declined"; }
    return r.status || "Draft";
  }

  function refItem(r) {
    var stLabel = formatRefStatus(r);
    var isDeclined = r.status === "declined";
    return '<div class="item ' + (isDeclined ? "incomplete" : "red") + '"><b>' + esc(r.name) + "</b> · <strong>" + esc(stLabel) + "</strong>" +
      "<small>Delivery: " + esc(r.delivery || "preview only") + " · " + esc(r.created_at || "") + "</small>" +
      (r.maps_link ? '<small><a href="' + esc(r.maps_link) + '" target="_blank" rel="noopener">📍 Open Google Maps</a></small>' : "") +
      (r.message ? '<pre class="pre">' + esc(r.message) + "</pre>" : "") +
      '<div class="row row-start">' +
      (r.status === "pending" || r.status === "sent" ? '<button class="chip" data-ack="' + r.id + '">Acknowledge</button>' : "") +
      (r.status === "acknowledged" ? '<button class="chip" data-ref-done="' + r.id + '">Mark Completed</button>' : "") +
      (r.patient_id ? '<button class="chip" data-jump-pid="' + r.patient_id + '">👩 View Patient</button>' : "") +
      "</div></div>";
  }

  function renderAlertsSection() {
    if (!DASH || !$("alerts-list")) { return; }
    var alerts = DASH.alerts || [];
    $("alerts-list").innerHTML = alerts.length
      ? alerts.map(function (a) {
          var lbl = a.level === "red" ? "URGENT REVIEW REQUIRED" : (a.level === "yellow" ? "CAUTION" : a.level.toUpperCase());
          return '<div class="item ' + esc(a.level) + '"><b>' + esc(a.name) + "</b> · <strong>" + esc(lbl) + "</strong> [" + esc(a.rule_id || "") + "]" +
            "<small>Reason: " + esc(a.reason_en) + " | BP: " + esc(a.bp_systolic || "—") + "/" + esc(a.bp_diastolic || "—") +
            " | Recorded: " + esc(a.created_at || "—") + "</small>" +
            "<small>Recommended action: " + esc(a.message_hi) + "</small></div>";
        }).join("")
      : '<p class="muted">No risk alerts recorded yet.</p>';
  }

  function loadRules() {
    api("/api/rules").then(function (r) {
      RULES_CACHE = r.data;
      $("rule-ver").textContent = (r.data.version || "") + " — " + (r.data.review_status || "");
      $("rules-list").innerHTML = (r.data.rules || []).map(function (ru) {
        return '<div class="item ' + esc(ru.level) + '"><b>' + esc(ru.id) + " (" + esc(ru.level.toUpperCase()) + ")</b>: " +
          esc(ru.reason_en) + "<small>" + esc(ru.message_en) + "</small></div>";
      }).join("");
    }, function () {});
  }

  function renderFollowupsSection() {
    if (!DASH || !$("fu-list")) { return; }
    var items = DASH[S.fuTab] || [];
    var q = ($("fu-search") && $("fu-search").value || "").trim().toLowerCase();
    var rf = ($("fu-filter-risk") && $("fu-filter-risk").value) || "";
    items = items.filter(function (t) {
      if (rf && t.risk !== rf) { return false; }
      if (q && (t.name || "").toLowerCase().indexOf(q) === -1 && (t.village || "").toLowerCase().indexOf(q) === -1) { return false; }
      return true;
    });
    $("fu-list").innerHTML = items.length
      ? items.map(taskItem).join("")
      : '<p class="muted">No tasks match the selected filters.</p>';
  }

  function renderReferralsSection() {
    if (!DASH || !$("ref-list")) { return; }
    var refs = DASH.referrals || [];
    var sf = ($("ref-filter-status") && $("ref-filter-status").value) || "";
    if (sf) {
      refs = refs.filter(function (r) { return r.status === sf; });
    }
    $("ref-list").innerHTML = refs.length
      ? refs.map(refItem).join("")
      : '<p class="muted">No referrals match the selected filter.</p>';
  }

  /* ---------- patients ---------- */
  function renderPatientsList() {
    var list = PATIENTS_CACHE || [];
    var rf = ($("p-filter-risk") && $("p-filter-risk").value) || "";
    var ff = ($("p-filter-fu") && $("p-filter-fu").value) || "";
    var today = new Date().toISOString().slice(0, 10);

    var filtered = list.filter(function (p) {
      if (rf && (p.latest_risk || "incomplete") !== rf) { return false; }
      if (ff === "open" && !p.next_due_date) { return false; }
      if (ff === "overdue" && (!p.next_due_date || p.next_due_date >= today)) { return false; }
      return true;
    });

    $("patients-list").innerHTML = filtered.length
      ? filtered.map(function (p) {
          var bp = p.latest_bp_not_taken ? "not taken" : (p.latest_bp_sys ? p.latest_bp_sys + "/" + p.latest_bp_dia : "—");
          var syms = (p.latest_symptoms || []).join(", ") || "none";
          return '<div class="item ' + esc(p.latest_risk || "incomplete") + '"><b>' + esc(p.name) + "</b> (" + esc(p.patient_code) + ")" +
            "<small>Village: " + esc(p.village || "—") + " · Duration: " + esc(p.pregnancy_month || "—") + "m · Latest BP: " + esc(bp) + "</small>" +
            "<small>Symptoms: " + esc(syms) + " · Next Follow-up: " + esc(p.next_due_date || "none") + " · Visits: " + esc(p.visit_count || 0) + "</small>" +
            '<div class="row row-start"><button class="chip" data-view-pid="' + p.id + '">View Profile &amp; Timeline</button></div></div>';
        }).join("")
      : '<p class="muted">No matching patients found.</p>';
  }

  function loadPatients(q) {
    var url = "/api/patients" + (q ? "?q=" + encodeURIComponent(q) : "");
    api(url).then(function (r) {
      PATIENTS_CACHE = r.data.patients || [];
      renderPatientsList();
    }, function () {});
  }

  function viewPatient(pid) {
    api("/api/patients/" + pid).then(function (r) {
      if (!r.ok) { return; }
      var prof = $("patient-profile");
      prof.hidden = false;
      var p = r.data.patient;
      var visits = r.data.visits || [];
      var tasks = r.data.tasks || [];
      var refs = r.data.referrals || [];

      var timeline = [];
      visits.forEach(function (v) {
        var bp = v.bp_not_taken ? "not taken" : esc(v.bp_systolic) + "/" + esc(v.bp_diastolic);
        timeline.push({ ts: v.created_at, kind: v.risk, title: "Visit (" + v.risk.toUpperCase() + ")", detail: "Month " + v.pregnancy_month + " · BP " + bp + " · Symptoms: " + ((v.symptoms || []).join(", ") || "none") });
      });
      tasks.forEach(function (t) {
        timeline.push({ ts: t.due_date, kind: t.risk || "green", title: "Follow-up (" + t.status + ")", detail: "Due: " + t.due_date });
      });
      refs.forEach(function (rf) {
        timeline.push({ ts: rf.created_at, kind: rf.status === "declined" ? "incomplete" : "red", title: "Referral (" + formatRefStatus(rf) + ")", detail: rf.delivery || "" });
      });
      timeline.sort(function (a, b) { return String(b.ts).localeCompare(String(a.ts)); });

      prof.innerHTML =
        '<div class="row"><h3>' + esc(p.name) + " (" + esc(p.patient_code) + ")</h3>" +
        '<button class="btn btn-sm btn-outline" id="btn-close-prof">Close</button></div>' +
        '<p class="muted">Village: ' + esc(p.village || "—") + " · Age: " + esc(p.age || "—") + " · Registered: " + esc(p.created_at) + "</p>" +
        "<h4>Visit &amp; BP History (" + visits.length + ")</h4>" +
        (visits.length
          ? visits.map(function (v) {
              return '<div class="item ' + esc(v.risk) + '"><b>Month ' + esc(v.pregnancy_month) + "</b> · BP: " +
                (v.bp_not_taken ? "not taken" : esc(v.bp_systolic) + "/" + esc(v.bp_diastolic)) +
                "<small>Symptoms: " + esc((v.symptoms || []).join(", ") || "none") + " · " + esc(v.created_at) + "</small></div>";
            }).join("")
          : '<p class="muted">No visits recorded yet.</p>') +
        "<h4>Referral History (" + refs.length + ")</h4>" +
        (refs.length
          ? refs.map(function (rf) {
              return '<div class="item red"><b>' + esc(formatRefStatus(rf)) + "</b><small>" + esc(rf.delivery || "") + " · " + esc(rf.created_at) + "</small></div>";
            }).join("")
          : '<p class="muted">No referrals recorded.</p>') +
        "<h4>Patient Timeline (" + timeline.length + ")</h4>" +
        (timeline.length
          ? timeline.map(function (ev) {
              return '<div class="item ' + esc(ev.kind) + '"><b>' + esc(ev.title) + "</b><small>" + esc(ev.detail) + " · " + esc(ev.ts) + "</small></div>";
            }).join("")
          : '<p class="muted">No timeline events yet.</p>');

      if ($("btn-close-prof")) {
        $("btn-close-prof").onclick = function () { prof.hidden = true; };
      }
    });
  }

  /* ---------- offline queue + sync ---------- */
  function renderNet(force) {
    var online = (typeof force === "boolean") ? force : navigator.onLine;
    $("b-net").textContent = online ? "online" : "offline";
    $("b-net").className = "badge " + (online ? "on" : "off");
    if ($("conn-pill")) {
      $("conn-pill").textContent = online ? "Online" : "Offline";
      $("conn-pill").className = "pill " + (online ? "online" : "offline");
    }
    if (typeof AshaIDB !== "undefined") {
      AshaIDB.getPending().then(function (q) {
        if ($("qn")) { $("qn").textContent = String(q.length); }
      });
    }
  }

  function syncQueue() {
    if (typeof AshaIDB === "undefined") { return; }
    AshaIDB.getPending().then(function (items) {
      if (!items.length) { return setStatus("Sync ke liye kuch nahi (Queue empty)."); }
      setStatus("Syncing " + items.length + " offline record(s)…");
      var chain = Promise.resolve();
      items.forEach(function (item) {
        chain = chain.then(function () {
          return api("/api/visits", item).then(function (r) {
            if (r.ok) { return AshaIDB.removePending(item.client_id); }
          });
        });
      });
      chain.then(function () {
        renderNet();
        refreshDash();
        setStatus("Offline records synced ✅");
      });
    });
  }

  /* ---------- init ---------- */
  function init() {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).then(function (reg) {
        if (reg && reg.update) { reg.update().catch(function () {}); }
      }).catch(function () {});
    }

    document.querySelectorAll("[data-nav]").forEach(function (btn) {
      btn.onclick = function () { showSection(btn.getAttribute("data-nav")); };
    });

    var st = store("asha") || {};
    ["name", "phone", "village", "landmark"].forEach(function (k) {
      var el = $("s-" + k);
      if (el) {
        el.value = st[k] || "";
        el.addEventListener("change", function () {
          var o = store("asha") || {};
          o[k] = el.value;
          store("asha", o);
        });
      }
    });

    if ($("lang")) { $("lang").addEventListener("change", updateLangUI); }
    if ($("s-lang")) {
      $("s-lang").addEventListener("change", function () {
        if ($("lang")) { $("lang").value = $("s-lang").value; }
        updateLangUI();
      });
    }
    if ($("s-auto-listen") && $("auto")) {
      $("s-auto-listen").checked = $("auto").checked;
      $("s-auto-listen").addEventListener("change", function () { $("auto").checked = $("s-auto-listen").checked; });
      $("auto").addEventListener("change", function () { $("s-auto-listen").checked = $("auto").checked; });
    }
    updateLangUI();
    checkMicPermission();

    if (!SR && $("support")) { $("support").hidden = false; }
    $("mic").onclick = function () { listen(); };
    $("btn-stop").onclick = stopListening;
    $("btn-retry").onclick = listen;
    if ($("btn-repeat-q")) {
      $("btn-repeat-q").onclick = function () { if (S.lastQuestion) { speak(S.lastQuestion); } };
    }
    if ($("btn-speak-again")) {
      $("btn-speak-again").onclick = function () { discardVisit(); listen(); };
    }
    $("go").onclick = function () { var v = $("typed").value; $("typed").value = ""; handle(v); };
    $("typed").addEventListener("keydown", function (e) { if (e.key === "Enter") { $("go").onclick(); } });

    $("yes").onclick = save;
    $("no").onclick = function () {
      if (!S.draft) { return; }
      $("manual-edit").hidden = false;
      if ($("edit-err")) { $("edit-err").hidden = true; }
      $("edit-name").value = S.draft.name || "";
      $("edit-month").value = S.draft.pregnancy_month || "";
      $("edit-sys").value = S.draft.bp_systolic || "";
      $("edit-dia").value = S.draft.bp_diastolic || "";
      if ($("edit-symptoms")) {
        var cur = S.draft.symptoms || [];
        $("edit-symptoms").innerHTML = Object.keys(SYM_HI).map(function (code) {
          var chk = cur.indexOf(code) >= 0 ? " checked" : "";
          return '<label><input type="checkbox" value="' + code + '"' + chk + "> " + esc(SYM_HI[code]) + "</label>";
        }).join("");
      }
    };
    $("edit-cancel").onclick = function () { $("manual-edit").hidden = true; };
    $("edit-apply").onclick = function () {
      if (!S.draft) { return; }
      var errEl = $("edit-err");
      var nm = $("edit-name").value.trim();
      var mo = $("edit-month").value ? parseInt($("edit-month").value, 10) : null;
      var sys = $("edit-sys").value ? parseInt($("edit-sys").value, 10) : null;
      var dia = $("edit-dia").value ? parseInt($("edit-dia").value, 10) : null;

      var errs = [];
      if (!nm) { errs.push("Patient name is required."); }
      if (mo !== null && (mo < 1 || mo > 9)) { errs.push("Pregnancy duration must be between 1 and 9 months."); }
      if ((sys !== null && dia === null) || (sys === null && dia !== null)) { errs.push("Enter both Systolic and Diastolic BP, or leave both blank."); }
      if (sys !== null && dia !== null) {
        if (sys < 40 || sys > 280 || dia < 20 || dia > 180) { errs.push("BP out of valid range (Systolic 40-280, Diastolic 20-180)."); }
        else if (sys <= dia) { errs.push("Systolic BP must be higher than Diastolic BP."); }
      }
      if (errs.length) {
        if (errEl) { errEl.hidden = false; errEl.textContent = errs.join(" "); }
        return;
      }
      if (errEl) { errEl.hidden = true; }

      S.draft.name = nm;
      S.draft.pregnancy_month = mo;
      S.draft.bp_systolic = sys;
      S.draft.bp_diastolic = dia;
      S.draft.bp_not_taken = !(sys && dia);
      if ($("edit-symptoms")) {
        var picked = [];
        document.querySelectorAll("#edit-symptoms input:checked").forEach(function (cb) { picked.push(cb.value); });
        S.draft.symptoms = picked;
      }
      $("manual-edit").hidden = true;
      renderFields(S.draft, []);
      var risk = typeof AshaLocalParser !== "undefined" ? AshaLocalParser.checkRisk(S.draft) : { level: "incomplete", alerts: [] };
      showBanner(risk);
    };
    $("btn-readback").onclick = function () { if (S.lastReadback) { speak(S.lastReadback); } };
    $("btn-discard").onclick = discardVisit;

    $("ref-yes").onclick = sendReferral;
    $("ref-no").onclick = skipReferral;

    $("dup-list").onclick = function (e) {
      var pid = e.target.getAttribute && e.target.getAttribute("data-pick-pid");
      if (!pid || !S.draft) { return; }
      S.draft.patient_id = pid === "new" ? null : parseInt(pid, 10);
      $("dup-picker").hidden = true;
    };

    document.querySelectorAll(".chip[data-s]").forEach(function (b) {
      b.onclick = function () {
        finish();
        $("refcard").hidden = true;
        handle(b.getAttribute("data-s"));
      };
    });

    $("tabs").onclick = function (e) {
      var t = e.target.getAttribute && e.target.getAttribute("data-t");
      if (t) { S.tab = t; renderDash(); }
    };
    $("fu-tabs").onclick = function (e) {
      var t = e.target.getAttribute && e.target.getAttribute("data-fu");
      if (t) {
        S.fuTab = t;
        document.querySelectorAll("[data-fu]").forEach(function (x) { x.classList.toggle("active", x.getAttribute("data-fu") === t); });
        renderFollowupsSection();
      }
    };
    if ($("fu-search")) { $("fu-search").addEventListener("input", renderFollowupsSection); }
    if ($("fu-filter-risk")) { $("fu-filter-risk").addEventListener("change", renderFollowupsSection); }
    if ($("ref-filter-status")) { $("ref-filter-status").addEventListener("change", renderReferralsSection); }

    var handleListClick = function (e) {
      var a = e.target.getAttribute && e.target.getAttribute("data-ack");
      var d = e.target.getAttribute && e.target.getAttribute("data-done");
      var rc = e.target.getAttribute && e.target.getAttribute("data-ref-done");
      var rs = e.target.getAttribute && e.target.getAttribute("data-resched");
      var jp = e.target.getAttribute && e.target.getAttribute("data-jump-pid");
      if (a) { api("/api/referrals/" + a + "/ack", {}).then(refreshDash); }
      if (rc) { api("/api/referrals/" + rc + "/complete", {}).then(refreshDash); }
      if (d) { api("/api/tasks/" + d + "/done", {}).then(refreshDash); }
      if (rs) {
        var next = new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10);
        api("/api/tasks/" + rs + "/reschedule", { due_date: next }).then(refreshDash);
      }
      if (jp) {
        showSection("patients");
        viewPatient(jp);
      }
    };
    $("list").onclick = handleListClick;
    $("fu-list").onclick = handleListClick;
    $("ref-list").onclick = handleListClick;

    $("btn-add-patient").onclick = function () {
      $("add-patient-box").hidden = false;
      if ($("p-err")) { $("p-err").hidden = true; }
    };
    $("p-cancel").onclick = function () { $("add-patient-box").hidden = true; };
    $("p-save").onclick = function () {
      var name = $("p-name").value.trim();
      var mo = $("p-month").value ? parseInt($("p-month").value, 10) : null;
      var age = $("p-age").value ? parseInt($("p-age").value, 10) : null;
      var errEl = $("p-err");
      if (!name) {
        if (errEl) { errEl.hidden = false; errEl.textContent = "Patient name is required."; }
        return;
      }
      if (mo !== null && (mo < 1 || mo > 9)) {
        if (errEl) { errEl.hidden = false; errEl.textContent = "Pregnancy duration must be 1–9 months."; }
        return;
      }
      if (age !== null && (age < 15 || age > 55)) {
        if (errEl) { errEl.hidden = false; errEl.textContent = "Age must be between 15 and 55."; }
        return;
      }
      if (errEl) { errEl.hidden = true; }
      api("/api/patients", {
        name: name,
        village: $("p-village").value.trim() || null,
        pregnancy_month: mo,
        age: age
      }).then(function () {
        $("add-patient-box").hidden = true;
        $("p-name").value = "";
        $("p-village").value = "";
        $("p-month").value = "";
        $("p-age").value = "";
        loadPatients();
      });
    };
    $("p-search-btn").onclick = function () { loadPatients($("p-search").value); };
    if ($("p-filter-risk")) { $("p-filter-risk").addEventListener("change", renderPatientsList); }
    if ($("p-filter-fu")) { $("p-filter-fu").addEventListener("change", renderPatientsList); }
    $("patients-list").onclick = function (e) {
      var pid = e.target.getAttribute && e.target.getAttribute("data-view-pid");
      if (pid) { viewPatient(pid); }
    };

    $("qa-new-visit").onclick = function () { showSection("visit"); };
    if ($("qa-patients")) { $("qa-patients").onclick = function () { showSection("patients"); }; }
    if ($("qa-followups")) { $("qa-followups").onclick = function () { showSection("followups"); }; }
    if ($("qa-referrals")) { $("qa-referrals").onclick = function () { showSection("referrals"); }; }
    $("qa-seed").onclick = function () { api("/api/demo/seed", {}).then(refreshDash); };
    $("sync").onclick = syncQueue;
    window.syncQueue = syncQueue;
    $("seed").onclick = function () { api("/api/demo/seed", {}).then(refreshDash); };
    $("btn-export").onclick = function () { window.open("/api/export", "_blank"); };
    $("reset").onclick = function () {
      if (typeof confirm === "undefined" || confirm("Reset all synthetic demo records?")) {
        api("/api/demo/reset", {}).then(refreshDash);
      }
    };

    addEventListener("online", function () { renderNet(true); syncQueue(); });
    addEventListener("offline", function () { renderNet(false); });
    window.renderNet = renderNet;

    api("/api/config").then(
      function (r) {
        $("b-ai").textContent = r.data.ai_key_set ? "AI: on" : "AI key not set (built-in parser)";
        $("b-ai").className = "badge " + (r.data.ai_key_set ? "on" : "off");
        $("b-tg").textContent = r.data.telegram_set ? "Telegram: on" : "Telegram key not set (preview only)";
        $("b-tg").className = "badge " + (r.data.telegram_set ? "on" : "off");
        if ($("sys-status")) {
          $("sys-status").innerHTML =
            '<div class="frow"><span>Application Version</span><b>' + esc(r.data.version) + "</b></div>" +
            '<div class="frow"><span>Clinical Rule Set</span><b>' + esc(r.data.rule_version) + " (" + esc(r.data.review_status) + ")</b></div>" +
            '<div class="frow"><span>Speech Recognition</span><b>' + esc(r.data.stt) + "</b></div>" +
            '<div class="frow"><span>AI Provider (Anthropic)</span><b>' + (r.data.ai_key_set ? "Configured (" + esc(r.data.model) + ")" : "Not configured — using built-in deterministic parser") + "</b></div>" +
            '<div class="frow"><span>Telegram Referral Bot</span><b>' + (r.data.telegram_set ? "Configured" : "Not configured — preview mode only") + "</b></div>" +
            '<div class="frow"><span>Maps Integration</span><b>Browser Geolocation + Google Maps Links</b></div>';
        }
      },
      function () { $("b-ai").textContent = "Server not reachable"; }
    );

    renderNet();
    refreshDash();
  }

  window.__asha = { S: S, handle: handle, save: save, esc: esc };
  init();
})();
