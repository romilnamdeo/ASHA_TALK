/* ASHA Talk front-end controller.
   Voice in: browser Web Speech API. Voice out: speechSynthesis.
   Offline queue: IndexedDB (AshaIDB) + local deterministic parser (AshaLocalParser).
   Multilingual UI: AshaI18n (en, hi, hinglish, mr). */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var I18N = typeof AshaI18n !== "undefined" ? AshaI18n : null;
  var CMD = typeof AshaCommands !== "undefined" ? AshaCommands : null;
  var CHARTS = typeof AshaCharts !== "undefined" ? AshaCharts : null;

  var CONV_STATES = {
    IDLE: "IDLE",
    LISTENING: "LISTENING",
    PROCESSING: "PROCESSING",
    CLARIFYING: "CLARIFYING",
    READING_BACK: "READING_BACK",
    WAITING_FOR_VISIT_CONFIRMATION: "WAITING_FOR_VISIT_CONFIRMATION",
    CONFIRMING: "WAITING_FOR_VISIT_CONFIRMATION",
    CORRECTING: "CORRECTING",
    SAVING: "SAVING",
    RISK_EVALUATION: "RISK_EVALUATION",
    WAITING_FOR_REFERRAL_CONFIRMATION: "WAITING_FOR_REFERRAL_CONFIRMATION",
    GPS_RETRIEVAL: "GPS_RETRIEVAL",
    REFERRAL_PREPARATION: "REFERRAL_PREPARATION",
    WAITING_FOR_DELIVERY_CONFIRMATION: "WAITING_FOR_DELIVERY_CONFIRMATION",
    COMPLETED: "COMPLETED",
    PAUSED: "PAUSED",
    ERROR_RECOVERY: "ERROR_RECOVERY"
  };

  var S = {
    mode: "idle",
    convState: CONV_STATES.IDLE,
    paused: false,
    pausedReturnState: null,
    selectedPatient: null,
    idleTimer: null,
    lastBriefing: null,
    referring: false,
    lastPatientId: null,
    lastReferralId: null,
    gps: null,
    publicDemo: false,
    draft: null,
    answering: null,
    parts: [],
    source: "",
    visitId: null,
    tab: "urgent",
    fuTab: "urgent",
    listening: false,
    speaking: false,
    failCount: 0,
    recObj: null,
    recSessionId: 0,
    hinglishLocale: "hi-IN",
    lastReadback: "",
    lastQuestion: "",
    lastRisk: null,
    lastNotes: [],
    lastQuestionObj: null,
    lastReadbackObj: null,
    lastDue: null,
    saving: false
  };
  var DASH = null;
  var RULES_CACHE = null;
  var PATIENTS_CACHE = [];
  var TABS = [
    ["urgent", "tab_urgent"],
    ["today_visits", "tab_today"],
    ["overdue", "tab_overdue"],
    ["referrals", "tab_referrals"],
    ["completed", "tab_completed"]
  ];
  var SYM_CODES = [
    "swelling", "headache", "severe_headache", "blurred_vision", "bleeding",
    "fever", "convulsions", "reduced_baby_movement", "severe_abdominal_pain",
    "water_break", "breathlessness", "pallor"
  ];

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
    var hdrs = { "Content-Type": "application/json" };
    if (S.csrfToken) { hdrs["X-CSRF-Token"] = S.csrfToken; }
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    var tid = ctrl ? setTimeout(function () { try { ctrl.abort(); } catch (e) {} }, 15000) : null;
    var opt = body === undefined
      ? (ctrl ? { signal: ctrl.signal } : {})
      : { method: "POST", headers: hdrs, body: JSON.stringify(body) };
    if (body !== undefined && ctrl) { opt.signal = ctrl.signal; }
    return fetch(path, opt).then(function (r) {
      if (tid) { clearTimeout(tid); }
      return r.json().then(function (j) { return { ok: r.ok, status: r.status, data: j }; });
    }, function (err) {
      if (tid) { clearTimeout(tid); }
      throw err;
    });
  }

  function lang() { return ($("lang") && $("lang").value) || "hi-IN"; }
  function langKey() { return I18N ? I18N.keyFor(lang()) : "hi"; }
  function speechLocale() {
    var l = lang();
    if (l === "hinglish") { return S.hinglishLocale || "hi-IN"; }
    return I18N ? I18N.speechLocale(l) : "hi-IN";
  }
  function t(key, vars) { return I18N ? I18N.t(lang(), key, vars) : key; }
  function symName(code) { return I18N ? I18N.symLabel(lang(), code) : code; }
  function setStatus(txt) { if ($("status")) { $("status").textContent = txt; } }

  function renderControls(code) {
    var isErr = code === "error" || code === "denied" || S.convState === CONV_STATES.ERROR_RECOVERY;
    var isListen = Boolean(S.listening || code === "listening");
    var isProc = code === "processing";
    var isClarify = S.mode === "clarify";
    var isConfirm = S.mode === "confirm" && !isErr;
    var isSaved = (S.mode === "saved" || S.mode === "referral" || S.mode === "referral_done") && !isErr;
    var activeFlow = isListen || S.paused || isClarify || isConfirm;

    if ($("btn-stop")) { $("btn-stop").hidden = !isListen; }
    if ($("btn-pause")) {
      $("btn-pause").hidden = isErr || isSaved || !activeFlow;
      $("btn-pause").textContent = S.paused ? t("btn_resume") : t("btn_pause");
    }
    if ($("btn-cancel-visit")) {
      $("btn-cancel-visit").hidden = isErr || isSaved || !(activeFlow || Boolean(S.draft));
    }
    if ($("btn-retry")) { $("btn-retry").hidden = !isErr; }
    if ($("clarify-actions")) { $("clarify-actions").hidden = !isClarify || isListen || isProc; }
    if ($("btn-not-measured")) { $("btn-not-measured").hidden = !(isClarify && S.answering === "bp"); }
    if ($("btn-no-symptoms")) { $("btn-no-symptoms").hidden = !(isClarify && S.answering === "symptoms"); }
    if ($("btn-sym-unknown")) { $("btn-sym-unknown").hidden = !(isClarify && S.answering === "symptoms"); }
    if ($("confirm")) { $("confirm").hidden = !(isClarify || isConfirm || isSaved); }
    if ($("confirm-btns")) { $("confirm-btns").hidden = !isConfirm; }
    if ($("saved-actions")) { $("saved-actions").hidden = !isSaved; }
    if ($("refcard")) { $("refcard").hidden = S.mode !== "referral" && S.mode !== "referral_done"; }
    if ($("go")) { $("go").disabled = isProc; }
  }

  function setVoiceState(code, label) {
    var stateMap = {
      ready: CONV_STATES.IDLE,
      listening: CONV_STATES.LISTENING,
      processing: CONV_STATES.PROCESSING,
      missing: CONV_STATES.CLARIFYING,
      confirm: CONV_STATES.CONFIRMING,
      saved: CONV_STATES.COMPLETED,
      paused: CONV_STATES.PAUSED,
      error: CONV_STATES.ERROR_RECOVERY,
      denied: CONV_STATES.ERROR_RECOVERY
    };
    var stateLabels = {
      IDLE: "ready_status",
      LISTENING: "state_listening",
      PROCESSING: "state_processing",
      CLARIFYING: "state_clarifying",
      WAITING_FOR_VISIT_CONFIRMATION: "state_confirming",
      PAUSED: "state_paused",
      COMPLETED: "state_completed",
      ERROR_RECOVERY: "state_error_recovery"
    };
    if (stateMap[code]) { S.convState = stateMap[code]; }
    var cb = $("conv-state-badge");
    if (cb) {
      if (S.convState === CONV_STATES.IDLE) { cb.hidden = true; }
      else {
        cb.hidden = false;
        var lblKey = stateLabels[S.convState];
        cb.textContent = lblKey ? t(lblKey) : S.convState;
      }
    }
    if ($("btn-stop") && !S.listening && code !== "listening") {
      $("btn-stop").hidden = true;
    }
    renderControls(code);

    var el = $("state-pill");
    if (!el) { return; }
    if (code === "ready") { el.hidden = true; return; }
    el.hidden = false;
    var cls = {
      listening: "pill err-pill",
      processing: "pill warn-pill",
      missing: "pill warn-pill",
      confirm: "pill warn-pill",
      saved: "pill ok-pill",
      paused: "pill neutral",
      denied: "pill err-pill",
      offline: "pill err-pill",
      error: "pill err-pill"
    }[code] || "pill neutral";
    el.className = cls;
    el.textContent = label;
  }

  function pickLocalized(obj, prefix) {
    if (!obj) { return ""; }
    var k = langKey();
    if (prefix) {
      return obj[prefix + "_" + k] || obj[prefix + "_hi"] || obj[prefix + "_en"] || "";
    }
    return obj[k] || obj.hi || obj.en || "";
  }

  function applyI18n() {
    var l = lang();
    store("asha_lang", l);
    if (typeof document !== "undefined" && document.documentElement) {
      var lk = langKey();
      document.documentElement.lang = lk === "hinglish" ? "hi" : lk;
    }
    if ($("s-lang") && $("s-lang").value !== l) { $("s-lang").value = l; }
    if ($("lang") && $("lang").value !== l) { $("lang").value = l; }

    document.querySelectorAll("[data-i18n]").forEach(function (el) {
      el.textContent = t(el.getAttribute("data-i18n"));
    });
    document.querySelectorAll("[data-i18n-ph]").forEach(function (el) {
      el.placeholder = t(el.getAttribute("data-i18n-ph"));
    });

    if (S.mode === "idle" && $("confirm") && $("confirm").hidden) {
      setStatus(t("ready_status"));
    } else if (S.mode === "clarify" && S.lastQuestionObj) {
      var qTxt = pickLocalized(S.lastQuestionObj);
      S.lastQuestion = qTxt;
      showQuestion(qTxt);
      setStatus(t("clarify_status"));
      setVoiceState("missing", t("clarify_status"));
    } else if (S.mode === "confirm" && S.lastReadbackObj) {
      var rbTxt = pickLocalized(S.lastReadbackObj, "readback");
      S.lastReadback = rbTxt;
      showQuestion(rbTxt);
      setStatus(t("confirm_status"));
      setVoiceState("confirm", t("confirm_status"));
    }

    if (S.draft && $("fields")) { renderFields(S.draft, S.lastNotes); }
    if (S.lastRisk && $("banner") && !$("banner").hidden) { showBanner(S.lastRisk); }
    renderNet();
    if (DASH) {
      renderDash();
      renderAlertsSection();
      renderFollowupsSection();
      renderReferralsSection();
    }
    if (PATIENTS_CACHE.length) { renderPatientsList(); }
  }

  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var DIAG = {
    perm: "unknown",
    state: "idle",
    lastError: "none",
    interim: "—",
    finalTxt: "—",
    normTxt: "—",
    parserTxt: "—",
    logs: [],
    stream: null,
    audioCtx: null,
    rafId: null
  };

  function updateMicDiagUI() {
    if ($("diag-app-lang")) { $("diag-app-lang").textContent = lang(); }
    if ($("diag-sr")) {
      $("diag-sr").textContent = SR
        ? (window.SpeechRecognition ? "SpeechRecognition (available)" : "webkitSpeechRecognition (available)")
        : "Not supported in this browser";
    }
    if ($("diag-perm")) { $("diag-perm").textContent = DIAG.perm; }
    if ($("diag-state")) { $("diag-state").textContent = DIAG.state; }
    if ($("diag-locale")) { $("diag-locale").textContent = speechLocale(); }
    if ($("diag-err")) { $("diag-err").textContent = DIAG.lastError || "none"; }
    if ($("diag-interim")) { $("diag-interim").textContent = DIAG.interim || "—"; }
    if ($("diag-final")) { $("diag-final").textContent = DIAG.finalTxt || "—"; }
    if ($("diag-norm")) { $("diag-norm").textContent = DIAG.normTxt || "—"; }
    if ($("diag-field")) { $("diag-field").textContent = S.answering || S.mode || "idle"; }
    if ($("diag-parser")) { $("diag-parser").textContent = DIAG.parserTxt || "—"; }
    if ($("diag-tts")) { $("diag-tts").textContent = S.speaking ? "speaking" : "idle"; }
    if ($("diag-log")) {
      $("diag-log").textContent = DIAG.logs.length ? DIAG.logs.join("\n") : "No recognition events logged yet.";
    }
  }

  function logMicEvent(evName, detail) {
    var ts = new Date().toTimeString().slice(0, 8);
    var line = "[" + ts + "] " + evName + (detail ? ": " + detail : "");
    DIAG.logs.push(line);
    if (DIAG.logs.length > 30) { DIAG.logs.shift(); }
    if (typeof console !== "undefined" && console.debug) {
      console.debug("[ASHA Mic]", line);
    }
    updateMicDiagUI();
  }

  function stopMicDiag() {
    if (DIAG.rafId) { cancelAnimationFrame(DIAG.rafId); DIAG.rafId = null; }
    if (DIAG.stream) {
      DIAG.stream.getTracks().forEach(function (tr) { tr.stop(); });
      DIAG.stream = null;
    }
    if (DIAG.audioCtx) {
      try { DIAG.audioCtx.close(); } catch (e) {}
      DIAG.audioCtx = null;
    }
    if ($("diag-level")) { $("diag-level").value = 0; }
    if ($("btn-diag-mic")) { $("btn-diag-mic").hidden = false; }
    if ($("btn-diag-stop")) { $("btn-diag-stop").hidden = true; }
  }

  function startMicDiag() {
    stopMicDiag();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      DIAG.lastError = "getUserMedia unavailable (needs localhost or HTTPS)";
      logMicEvent("diag_error", DIAG.lastError);
      return;
    }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      DIAG.stream = stream;
      DIAG.perm = "granted";
      DIAG.lastError = "none";
      if ($("btn-diag-mic")) { $("btn-diag-mic").hidden = true; }
      if ($("btn-diag-stop")) { $("btn-diag-stop").hidden = false; }
      logMicEvent("getUserMedia", "audio stream active");
      var AC = window.AudioContext || window.webkitAudioContext;
      if (AC) {
        var ctx = new AC();
        DIAG.audioCtx = ctx;
        var src = ctx.createMediaStreamSource(stream);
        var analyser = ctx.createAnalyser();
        analyser.fftSize = 256;
        src.connect(analyser);
        var data = new Uint8Array(analyser.frequencyBinCount);
        var tick = function () {
          if (!DIAG.stream) { return; }
          analyser.getByteTimeDomainData(data);
          var sum = 0;
          for (var i = 0; i < data.length; i++) {
            var v = (data[i] - 128) / 128;
            sum += v * v;
          }
          var rms = Math.min(100, Math.round(Math.sqrt(sum / data.length) * 300));
          if ($("diag-level")) { $("diag-level").value = rms; }
          DIAG.rafId = requestAnimationFrame(tick);
        };
        tick();
      }
      checkMicPermission();
    }).catch(function (err) {
      DIAG.lastError = (err && (err.name + ": " + err.message)) || "getUserMedia failed";
      logMicEvent("getUserMedia_error", DIAG.lastError);
      checkMicPermission();
    });
  }

  function checkMicPermission() {
    var pill = $("mic-perm-pill");
    if (!SR) {
      DIAG.perm = "unsupported";
      if (pill) {
        pill.hidden = false;
        pill.className = "pill err-pill";
        pill.textContent = t("mic_unsupported");
      }
      updateMicDiagUI();
      return;
    }
    if (navigator.permissions && navigator.permissions.query) {
      navigator.permissions.query({ name: "microphone" }).then(function (res) {
        var apply = function (state) {
          DIAG.perm = state;
          if (pill) {
            if (state === "granted") {
              pill.hidden = false;
              pill.className = "pill ok-pill";
              pill.textContent = t("mic_allowed");
            } else if (state === "denied") {
              pill.hidden = false;
              pill.className = "pill err-pill";
              pill.textContent = t("mic_denied");
            } else {
              pill.hidden = true;
            }
          }
          updateMicDiagUI();
        };
        apply(res.state);
        res.onchange = function () { apply(res.state); };
      }, function () { updateMicDiagUI(); });
    } else {
      updateMicDiagUI();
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
    if (name === "settings") { checkMicPermission(); updateMicDiagUI(); }
  }

  /* ---------- voice out (prevents mic echo) ---------- */
  function speak(text, then) {
    var done = false;
    var finish = function () {
      if (!done) {
        done = true;
        try {
          if (window.speechSynthesis && speechSynthesis.speaking) {
            speechSynthesis.cancel();
          }
        } catch (ex) {}
        S.speaking = false;
        updateMicDiagUI();
        if (then) { setTimeout(then, 350); }
      }
    };
    var ttsOn = !$("s-tts-enabled") || $("s-tts-enabled").checked;
    try {
      if (!ttsOn || !window.speechSynthesis || !text) { return finish(); }
      if (S.listening) { abortListening(); }
      S.speaking = true;
      updateMicDiagUI();
      speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = speechLocale();
      u.rate = parseFloat(($("s-tts-rate") && $("s-tts-rate").value) || "0.95") || 0.95;
      u.onend = finish;
      u.onerror = finish;
      speechSynthesis.speak(u);
      setTimeout(finish, Math.max(4000, text.length * 120));
    } catch (e) { finish(); }
  }

  function ask(text) {
    S.lastQuestion = text;
    speak(text, function () {
      var pillDenied = $("mic-perm-pill") && !$("mic-perm-pill").hidden && $("mic-perm-pill").className.indexOf("err-pill") >= 0;
      if ($("auto").checked && S.mode !== "idle" && !S.paused && !S.autoBlocked && !pillDenied && !S.speaking && S.failCount < 2) {
        listen(false);
      }
    });
  }

  /* ---------- voice in ---------- */
  function formatMicError(errCode) {
    var code = errCode || "unknown";
    if (code === "not-allowed") { return t("android_mic_help") + " [not-allowed]"; }
    if (code === "service-not-allowed") { return t("service_not_allowed_msg"); }
    if (code === "insecure-context") { return "Microphone requires HTTPS or localhost. Open the HTTPS link or type below."; }
    if (code === "audio-capture") { return "No microphone detected or mic is in use [audio-capture]. Check device mic permissions or type below."; }
    if (code === "network") { return "Voice recognition could not connect [network]. Please retry or type your answer."; }
    if (code === "language-not-supported") { return "Selected speech language not supported by this browser [" + speechLocale() + "]. Try English/Hindi or type below."; }
    if (code === "aborted") { return "Speech recognition aborted [aborted]. Tap Retry Microphone or type below."; }
    if (code === "no-speech") { return t("mic_unclear_status") + " [no-speech]"; }
    return t("mic_unclear_status") + " [" + code + "]";
  }

  function abortListening() {
    S.recSessionId += 1;
    if (S.recObj) {
      try { S.recObj.abort(); } catch (e) {}
      S.recObj = null;
    }
    S.listening = false;
    DIAG.state = "idle";
    if ($("mic")) { $("mic").classList.remove("rec"); }
    if ($("btn-stop")) { $("btn-stop").hidden = true; }
    updateMicDiagUI();
  }

  function stopListening() {
    logMicEvent("stopListening", "user requested stop");
    if (S.recObj) {
      try { S.recObj.stop(); } catch (e) {}
    }
    S.listening = false;
    DIAG.state = "stopping";
    if ($("mic")) { $("mic").classList.remove("rec"); }
    if ($("btn-stop")) { $("btn-stop").hidden = true; }
    updateMicDiagUI();
  }

  function testSpeechRecognitionDiag() {
    var SRClass = window.SpeechRecognition || window.webkitSpeechRecognition || SR;
    if (!SRClass) {
      DIAG.lastError = "SpeechRecognition unavailable";
      logMicEvent("diag_sr_unavailable", DIAG.lastError);
      return;
    }
    abortListening();
    var r = new SRClass();
    r.lang = speechLocale();
    r.continuous = false;
    r.interimResults = true;
    DIAG.state = "diag_listening";
    DIAG.interim = "—";
    DIAG.finalTxt = "—";
    logMicEvent("diag_sr_start", "lang=" + r.lang);
    r.onresult = function (e) {
      var fin = "", intr = "";
      for (var i = e.resultIndex; i < e.results.length; i++) {
        var tr = e.results[i][0].transcript;
        if (e.results[i].isFinal) { fin += tr + " "; }
        else { intr += tr; }
      }
      if (intr) { DIAG.interim = intr.trim(); }
      if (fin.trim()) {
        DIAG.finalTxt = fin.trim();
        if (typeof AshaLocalParser !== "undefined") {
          var parsed = AshaLocalParser.parse(DIAG.finalTxt);
          DIAG.normTxt = DIAG.finalTxt;
          DIAG.parserTxt = JSON.stringify({ name: parsed.name, month: parsed.pregnancy_month, bp: parsed.bp_systolic ? parsed.bp_systolic + "/" + parsed.bp_diastolic : null, symptoms: parsed.symptoms });
        }
        try { r.stop(); } catch (ex) {}
      }
      updateMicDiagUI();
    };
    r.onerror = function (e) {
      DIAG.lastError = (e && e.error) || "unknown";
      DIAG.state = "error";
      logMicEvent("diag_sr_error", DIAG.lastError);
    };
    r.onend = function () {
      DIAG.state = "idle";
      logMicEvent("diag_sr_end", "final=" + DIAG.finalTxt);
    };
    try { r.start(); } catch (e) {
      DIAG.lastError = (e && e.message) || "start_exception";
      logMicEvent("diag_sr_exception", DIAG.lastError);
    }
  }

  function listen(fromUser) {
    var SRClass = window.SpeechRecognition || window.webkitSpeechRecognition || SR;
    if (typeof window !== "undefined" && window.isSecureContext === false && location.hostname !== "localhost" && location.hostname !== "127.0.0.1") {
      DIAG.lastError = "insecure-context";
      logMicEvent("insecure_context", location.protocol);
      setVoiceState("error", t("mic_unsupported"));
      setStatus(formatMicError("insecure-context"));
      if ($("btn-retry")) { $("btn-retry").hidden = false; }
      return;
    }
    if (!SRClass) {
      if ($("support")) { $("support").hidden = false; }
      DIAG.lastError = "SpeechRecognition unavailable";
      logMicEvent("unavailable", DIAG.lastError);
      setVoiceState("error", t("mic_unsupported"));
      return;
    }
    if (!fromUser && S.autoBlocked) { return; }
    if (S.listening) {
      if (fromUser) { stopListening(); }
      return;
    }
    if (S.speaking) {
      if (!fromUser) { return; }
      try { window.speechSynthesis && speechSynthesis.cancel(); } catch (e) {}
      S.speaking = false;
    }
    stopMicDiag();
    if (fromUser) {
      S.failCount = 0;
      S.autoBlocked = false;
    }

    var sid = ++S.recSessionId;
    var r = new SRClass();
    S.recObj = r;
    r.lang = speechLocale();
    r.continuous = false;
    r.interimResults = true;
    r.maxAlternatives = 1;
    S.listening = true;
    DIAG.state = "starting";
    DIAG.lastError = "none";
    DIAG.interim = "—";
    logMicEvent("start_call", "sid=" + sid + " lang=" + r.lang);

    if ($("mic")) { $("mic").classList.add("rec"); }
    if ($("btn-stop")) { $("btn-stop").hidden = false; }
    if ($("btn-retry")) { $("btn-retry").hidden = true; }
    setVoiceState("listening", t("listening_status"));
    setStatus(t("listening_status"));

    var finalTranscript = "";
    var lastInterim = "";
    var submitted = false;
    var hadError = false;

    r.onstart = function () {
      if (sid !== S.recSessionId) { return; }
      DIAG.state = "listening (onstart)";
      logMicEvent("onstart", "lang=" + r.lang);
    };
    r.onaudiostart = function () {
      if (sid !== S.recSessionId) { return; }
      DIAG.state = "capturing audio";
      logMicEvent("onaudiostart", "microphone audio capture started");
    };
    r.onspeechstart = function () {
      if (sid !== S.recSessionId) { return; }
      DIAG.state = "speech detected";
      logMicEvent("onspeechstart", "speech detected");
    };
    r.onresult = function (e) {
      if (sid !== S.recSessionId || submitted) { return; }
      var interim = "";
      var finChunk = "";
      for (var i = e.resultIndex; i < e.results.length; i++) {
        var tr = e.results[i][0].transcript;
        if (e.results[i].isFinal) { finChunk += tr + " "; }
        else { interim += tr; }
      }
      if (finChunk) { finalTranscript += finChunk; }
      if (interim) { lastInterim = interim; }
      DIAG.interim = interim ? interim.trim() : "—";
      var preview = (finalTranscript + interim).trim();
      if (preview) {
        if ($("transcript-box")) { $("transcript-box").hidden = false; }
        if ($("said")) { $("said").textContent = preview; }
      }
      logMicEvent("onresult", (finalTranscript.trim() ? "FINAL=" + finalTranscript.trim() : "INTERIM=" + interim));
      if (finalTranscript.trim()) {
        submitted = true;
        S.failCount = 0;
        S.listening = false;
        DIAG.finalTxt = finalTranscript.trim();
        if ($("mic")) { $("mic").classList.remove("rec"); }
        try { r.stop(); } catch (ex) {}
        handle(finalTranscript.trim(), "voice");
      } else {
        updateMicDiagUI();
      }
    };
    r.onerror = function (e) {
      if (sid !== S.recSessionId) { return; }
      hadError = true;
      S.listening = false;
      S.speaking = false;
      S.recObj = null;
      var code = (e && e.error) || "unknown";
      DIAG.state = "error";
      DIAG.lastError = code;
      logMicEvent("onerror", code + (e && e.message ? " (" + e.message + ")" : ""));
      S.failCount += 1;
      if ($("mic")) { $("mic").classList.remove("rec"); }
      if ($("btn-stop")) { $("btn-stop").hidden = true; }
      if ($("btn-retry")) { $("btn-retry").hidden = false; }

      if (code === "not-allowed" || code === "service-not-allowed") {
        S.autoBlocked = true;
        setVoiceState("denied", t("mic_denied"));
        if ($("mic-perm-pill")) {
          $("mic-perm-pill").hidden = false;
          $("mic-perm-pill").className = "pill err-pill";
          $("mic-perm-pill").textContent = t("mic_denied");
        }
        setStatus(formatMicError(code));
        if ($("typed")) { $("typed").focus(); }
      } else if ((code === "no-speech" || code === "aborted") && S.mode !== "idle") {
        // Preserve active clarification/confirmation state cleanly on transient no-speech
        if (S.mode === "confirm") { setVoiceState("confirm", t("confirm_status")); }
        else if (S.mode === "clarify") { setVoiceState("missing", t("clarify_status")); }
        setStatus(formatMicError(code));
        if ($("btn-retry")) { $("btn-retry").hidden = false; }
      } else {
        var msg = formatMicError(code);
        setVoiceState("error", msg);
        setStatus(S.failCount >= 2 ? t("mic_twice_status") + " [" + code + "]" : msg);
        if (S.failCount >= 2 && $("typed")) { $("typed").focus(); }
      }
      updateMicDiagUI();
    };
    r.onend = function () {
      if (sid !== S.recSessionId) { return; }
      S.listening = false;
      S.recObj = null;
      DIAG.state = "idle";
      logMicEvent("onend", "submitted=" + submitted + " hadError=" + hadError);
      if ($("mic")) { $("mic").classList.remove("rec"); }
      if ($("btn-stop")) { $("btn-stop").hidden = true; }

      var fallbackText = (finalTranscript || lastInterim || "").trim();
      if (!submitted && fallbackText) {
        submitted = true;
        S.failCount = 0;
        DIAG.finalTxt = fallbackText;
        logMicEvent("promote_interim", fallbackText);
        handle(fallbackText, "voice");
        return;
      }

      if (!submitted && !hadError) {
        S.failCount += 1;
        if (S.mode === "confirm") { setVoiceState("confirm", t("confirm_status")); }
        else if (S.mode === "clarify") { setVoiceState("missing", t("clarify_status")); }
        else { setVoiceState("ready"); }
        if (S.mode === "idle") {
          setStatus(S.failCount >= 2 ? t("mic_twice_status") : t("mic_unclear_status"));
        }
        if ($("btn-retry")) { $("btn-retry").hidden = false; }
        if (S.failCount >= 2 && $("typed")) { $("typed").focus(); }
      }
      updateMicDiagUI();
    };
    try {
      r.start();
    } catch (e) {
      S.listening = false;
      S.recObj = null;
      DIAG.state = "start_exception";
      DIAG.lastError = (e && e.message) || "start() threw exception";
      logMicEvent("start_exception", DIAG.lastError);
      if ($("mic")) { $("mic").classList.remove("rec"); }
      if ($("btn-stop")) { $("btn-stop").hidden = true; }
      setVoiceState("error", formatMicError("start-failed"));
      setStatus(formatMicError("start-failed"));
    }
  }

  function resetIdleTimer() {
    if (S.idleTimer) { clearTimeout(S.idleTimer); S.idleTimer = null; }
    if (S.mode !== "idle" && !S.paused) {
      S.idleTimer = setTimeout(function () {
        if (S.mode !== "idle" && !S.paused && !S.listening && !S.speaking) {
          setStatus(t("idle_timeout_msg"));
        }
      }, 30000);
    }
  }

  function pauseConversation() {
    if (S.paused) { return; }
    S.paused = true;
    S.pausedReturnState = S.mode;
    stopListening();
    try { window.speechSynthesis && speechSynthesis.cancel(); } catch (e) {}
    S.speaking = false;
    setVoiceState("paused", t("paused_status"));
    setStatus(t("paused_status"));
  }

  function resumeConversation() {
    if (!S.paused) { return; }
    S.paused = false;
    var ret = S.pausedReturnState || S.mode || "idle";
    S.pausedReturnState = null;
    if (ret === "clarify" && S.lastQuestion) {
      setVoiceState("missing", t("clarify_status"));
      setStatus(t("clarify_status"));
      ask(S.lastQuestion);
    } else if (ret === "confirm" && S.lastReadback) {
      setVoiceState("confirm", t("confirm_status"));
      setStatus(t("confirm_status"));
      ask(S.lastReadback);
    } else {
      setVoiceState("ready");
      setStatus(t("ready_status"));
    }
  }

  function execVoiceCommand(cmd, rawText) {
    if (!cmd) { return false; }
    if (cmd.intent === "pause") { pauseConversation(); return true; }
    if (cmd.intent === "continue") { resumeConversation(); return true; }
    if (cmd.intent === "cancel_visit") { discardVisit(); return true; }
    if (cmd.intent === "new_visit") { discardVisit(); showSection("visit"); return true; }
    if (cmd.intent === "repeat_last") {
      var toSay = S.lastQuestion || S.lastReadback || (S.lastBriefing && S.lastBriefing.text) || t("ready_status");
      speak(toSay);
      return true;
    }
    if (cmd.intent === "change_lang" && cmd.lang) {
      if ($("lang")) { $("lang").value = cmd.lang; }
      if ($("s-lang")) { $("s-lang").value = cmd.lang; }
      applyI18n();
      speak(t("lang_switched_msg"));
      return true;
    }
    if (cmd.intent === "open_dashboard") { showSection("dashboard"); return true; }
    if (cmd.intent === "open_patients") { showSection("patients"); return true; }
    if (cmd.intent === "open_followups") { showSection("followups"); return true; }
    if (cmd.intent === "open_overdue") {
      showSection("followups");
      S.fuTab = "overdue";
      if (typeof document !== "undefined" && document.querySelectorAll) {
        document.querySelectorAll("[data-fu]").forEach(function (x) { x.classList.toggle("active", x.getAttribute("data-fu") === "overdue"); });
      }
      renderFollowupsSection();
      return true;
    }
    if (cmd.intent === "open_alerts") { showSection("alerts"); return true; }
    if (cmd.intent === "open_referrals") { showSection("referrals"); return true; }
    if (cmd.intent === "open_settings") { showSection("settings"); return true; }
    if (cmd.intent === "read_briefing") {
      showSection("dashboard");
      speakBriefing();
      return true;
    }
    if (cmd.intent === "read_today_visits") {
      var st = (DASH && DASH.stats) || {};
      var msg = t("today_visits_spoken", { n: st.today_visits || 0, due: st.due_today || 0 });
      setStatus(msg);
      speak(msg);
      return true;
    }
    if (cmd.intent === "read_prev_bp" || cmd.intent === "read_patient_bp") {
      readSelectedPatientBP();
      return true;
    }
    if (cmd.intent === "search_patient" && cmd.query) {
      showSection("patients");
      if ($("p-search")) { $("p-search").value = cmd.query; }
      loadPatients(cmd.query);
      return true;
    }
    return false;
  }

  /* ---------- conversation & extraction ---------- */
  function handle(text, inputMode) {
    text = (text || "").trim();
    if (!text) { return; }
    S.lastInputMode = inputMode || "voice";
    DIAG.normTxt = text;
    resetIdleTimer();
    if ($("transcript-box")) { $("transcript-box").hidden = false; }
    if ($("said")) { $("said").textContent = text; }
    if ($("btn-retry")) { $("btn-retry").hidden = true; }

    var cmd = CMD ? CMD.parseCommand(text) : null;
    if (cmd) {
      var alwaysCmd = ["pause", "continue", "cancel_visit", "repeat_last", "change_lang", "open_dashboard", "open_patients", "open_followups", "open_overdue", "open_alerts", "open_referrals", "open_settings", "read_briefing", "read_today_visits", "read_prev_bp", "read_patient_bp", "search_patient", "new_visit"];
      if (alwaysCmd.indexOf(cmd.intent) >= 0) {
        if (execVoiceCommand(cmd, text)) { return; }
      }
    }
    if (S.paused) {
      setStatus(t("paused_status"));
      return;
    }

    setVoiceState("processing", t("processing_status"));
    setStatus(t("processing_status"));

    if (S.mode === "confirm") {
      return api("/api/classify", { text: text }).then(
        function (r) {
          var k = (r && r.ok && r.data && r.data.kind)
            ? r.data.kind
            : (typeof AshaLocalParser !== "undefined" && AshaLocalParser.classifyConfirmation ? AshaLocalParser.classifyConfirmation(text) : "unknown");
          onConfirmWord(k, text);
        },
        function () {
          var k = (typeof AshaLocalParser !== "undefined" && AshaLocalParser.classifyConfirmation)
            ? AshaLocalParser.classifyConfirmation(text)
            : (/^(haan|han|yes|sahi|ok|हो|हाँ|হ্যাঁ|હા)/i.test(text) ? "yes" : "unknown");
          if (k === "yes") { return save(); }
          if (k === "no") { return onConfirmWord("no", text); }
          offlineProcess(text);
        }
      );
    }
    if (S.mode === "referral") {
      return api("/api/classify", { text: text }).then(
        function (r) {
          var k = (r && r.ok && r.data && r.data.kind)
            ? r.data.kind
            : (typeof AshaLocalParser !== "undefined" && AshaLocalParser.classifyConfirmation ? AshaLocalParser.classifyConfirmation(text) : "unknown");
          if (k === "yes") { sendReferral(); }
          else if (k === "no") { skipReferral(); }
          else { ask(pickLocalized({ hi: "हाँ या नहीं बोलें।", en: "Please say yes or no.", hinglish: "Haan ya nahi bolein.", mr: "हो किंवा नाही म्हणा.", bn: "হ্যাঁ বা না বলুন।", gu: "હા અથવા ના બોલો." })); }
        },
        function () {
          var k = (typeof AshaLocalParser !== "undefined" && AshaLocalParser.classifyConfirmation)
            ? AshaLocalParser.classifyConfirmation(text)
            : (/^(haan|han|yes|sahi|ok|हो|हाँ|হ্যাঁ|હા)/i.test(text) ? "yes" : "unknown");
          if (k === "yes") { return sendReferral(); }
          if (k === "no") { return skipReferral(); }
          setVoiceState("offline", t("offline"));
          setStatus(t("offline_queued_status"));
        }
      );
    }
    S.parts.push(text);
    process(text, S.mode === "clarify" ? S.answering : null);
  }

  function onConfirmWord(kind, text) {
    if (kind === "yes") { return save(); }
    if (kind === "no") {
      var q = pickLocalized({
        hi: "क्या बदलना है? बोलें, जैसे बीपी 130 बाय 90, या नीचे जानकारी सुधारें दबाएँ।",
        en: "What needs to be changed? Say the correction, e.g. BP 130 by 90, or tap Correct Information.",
        hinglish: "Kya badalna hai? Bolein jaise BP 130 by 90, ya Correct Information dabayein.",
        mr: "काय बदलायचे आहे? बोला, जसे बीपी 130 बाय 90, किंवा माहिती दुरुस्त करा दाबा.",
        bn: "কী পরিবর্তন করতে হবে? বলুন, যেমন বিপি 130 বাই 90, অথবা তথ্য সংশোধন করুন চাপুন।",
        gu: "શું બદલવું છે? બોલો, જેમ કે બીપી 130 બાય 90, અથવા માહિતી સુધારો દબાવો."
      });
      setVoiceState("confirm", t("confirm_status"));
      showQuestion(q);
      return ask(q);
    }
    if (kind === "correction") {
      S.parts.push(text);
      return process(text, null);
    }
    ask(pickLocalized({
      hi: "समझ नहीं आया। हाँ या नहीं बोलें।",
      en: "Did not understand. Please say yes or no, or speak the correction.",
      hinglish: "Samajh nahi aaya. Haan ya nahi bolein.",
      mr: "समजले नाही. हो किंवा नाही बोला.",
      bn: "বুঝতে পারিনি। হ্যাঁ বা না বলুন।",
      gu: "સમજાયું નહીં. હા અથવા ના બોલો."
    }));
  }

  function offlineProcess(text) {
    if (typeof AshaLocalParser === "undefined") {
      setVoiceState("offline", t("offline"));
      setStatus(t("offline_queued_status"));
      return;
    }
    var rec = S.draft ? Object.assign({}, S.draft) : {};
    var patch = (S.mode === "clarify" && S.answering && AshaLocalParser.parseAnswer)
      ? AshaLocalParser.parseAnswer(S.answering, text)
      : AshaLocalParser.parse(text);
    Object.keys(patch).forEach(function (k) {
      var v = patch[k];
      if (k === "symptoms" && Array.isArray(v)) {
        var merged = (rec.symptoms || []).slice();
        v.forEach(function (s) { if (merged.indexOf(s) === -1) { merged.push(s); } });
        rec.symptoms = merged;
        if (merged.length) { rec.symptom_status = "reported"; }
      } else if (k === "symptom_status") {
        if (v && v !== "not_asked") { rec.symptom_status = v; }
        else if (!rec.symptom_status) { rec.symptom_status = "not_asked"; }
      } else if (k === "other_symptoms" && v) {
        rec.other_symptoms = rec.other_symptoms ? (rec.other_symptoms + "; " + v) : v;
        rec.symptom_status = "reported";
      } else if (v !== null && v !== undefined && !(Array.isArray(v) && !v.length)) {
        rec[k] = v;
      }
    });
    if (!rec.symptom_status) {
      rec.symptom_status = ((rec.symptoms && rec.symptoms.length) || rec.other_symptoms) ? "reported" : "not_asked";
    }
    S.draft = rec;
    S.source = "offline browser parser";
    DIAG.parserTxt = "offline: " + (rec.name || "—") + ", BP " + (rec.bp_systolic || "—") + "/" + (rec.bp_diastolic || "—");
    updateMicDiagUI();
    if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(rec); }
    renderFields(rec, []);

    var missingField = null;
    if (!rec.name) { missingField = "name"; }
    else if (rec.pregnancy_month == null) { missingField = "pregnancy_month"; }
    else if (!rec.bp_not_taken && (rec.bp_systolic == null || rec.bp_diastolic == null)) { missingField = "bp"; }
    else if (rec.symptom_status === "not_asked") { missingField = "symptoms"; }

    if (missingField) {
      S.mode = "clarify";
      S.answering = missingField;
      $("confirm").hidden = false;
      $("confirm-btns").hidden = true;
      $("banner").hidden = true;
      if ($("saved-actions")) { $("saved-actions").hidden = true; }
      if ($("clarify-actions")) { $("clarify-actions").hidden = false; }
      if ($("btn-not-measured")) { $("btn-not-measured").hidden = missingField !== "bp"; }
      if ($("btn-no-symptoms")) { $("btn-no-symptoms").hidden = missingField !== "symptoms"; }
      if ($("btn-sym-unknown")) { $("btn-sym-unknown").hidden = missingField !== "symptoms"; }
      var qKey = missingField === "symptoms" ? "q_symptoms" : (missingField === "bp" ? "q_bp" : (missingField === "pregnancy_month" ? "q_month" : "q_name"));
      var qTxt = t(qKey);
      if (qTxt === qKey) { qTxt = missingField === "symptoms" ? "Is the patient experiencing any symptoms?" : ("Please provide " + missingField); }
      showQuestion(qTxt);
      setVoiceState("missing", t("clarify_status"));
      setStatus(t("clarify_status"));
      ask(qTxt);
      return;
    }

    var risk = AshaLocalParser.checkRisk(rec);
    S.lastRisk = risk;
    S.mode = "confirm";
    S.answering = null;
    $("confirm").hidden = false;
    $("confirm-btns").hidden = false;
    if ($("clarify-actions")) { $("clarify-actions").hidden = true; }
    if ($("saved-actions")) { $("saved-actions").hidden = true; }
    showBanner(risk);
    showQuestion(t("offline_queued_status"));
    setVoiceState("offline", t("offline"));
    setStatus(t("offline_queued_status"));
  }

  function process(text, answering) {
    api("/api/process", { text: text, language: speechLocale(), draft: S.draft, answering: answering, input_mode: S.lastInputMode || "voice" }).then(
      function (r) {
        if (!r.ok) {
          setVoiceState("error", t("err_process_fail"));
          return setStatus(t("err_process_fail") + (r.data.error || ""));
        }
        var d = r.data;
        S.draft = d.record;
        S.source = d.source;
        S.lastNotes = d.notes || [];
        DIAG.parserTxt = (d.source || "parser") + ": " + (d.record.name || "—") +
          (d.record.pregnancy_month != null ? (" · m" + d.record.pregnancy_month) : "") +
          (d.record.bp_systolic != null ? (" · BP " + d.record.bp_systolic + "/" + d.record.bp_diastolic) : "") +
          (d.record.symptoms && d.record.symptoms.length ? (" · " + d.record.symptoms.join(",")) : "");
        updateMicDiagUI();
        if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(S.draft); }
        renderFields(d.record, S.lastNotes);
        renderDuplicates(d.duplicate_patients || []);

        if (!d.complete) {
          S.mode = "clarify";
          S.answering = d.next_question.field;
          S.lastQuestionObj = d.next_question;
          S.lastReadbackObj = null;
          S.lastRisk = null;
          $("confirm").hidden = false;
          $("confirm-btns").hidden = true;
          $("banner").hidden = true;
          if ($("saved-actions")) { $("saved-actions").hidden = true; }
          if ($("saved-followup")) { $("saved-followup").hidden = true; }
          if ($("clarify-actions")) { $("clarify-actions").hidden = false; }
          if ($("btn-not-measured")) { $("btn-not-measured").hidden = S.answering !== "bp"; }
          if ($("btn-no-symptoms")) { $("btn-no-symptoms").hidden = S.answering !== "symptoms"; }
          if ($("btn-sym-unknown")) { $("btn-sym-unknown").hidden = S.answering !== "symptoms"; }
          var qTxt = pickLocalized(d.next_question);
          showQuestion(qTxt);
          setVoiceState("missing", t("clarify_status"));
          setStatus(t("clarify_status"));
          ask(qTxt);
        } else {
          S.mode = "confirm";
          S.answering = null;
          S.lastQuestionObj = null;
          S.lastReadbackObj = d;
          S.lastRisk = d.risk;
          if ($("clarify-actions")) { $("clarify-actions").hidden = true; }
          if ($("saved-actions")) { $("saved-actions").hidden = true; }
          if ($("saved-followup")) { $("saved-followup").hidden = true; }
          $("confirm-btns").hidden = false;
          $("confirm").hidden = false;
          showBanner(d.risk);
          var rbTxt = pickLocalized(d, "readback");
          S.lastReadback = rbTxt;
          showQuestion(rbTxt);
          setVoiceState("confirm", t("confirm_status"));
          setStatus(t("confirm_status"));
          ask(rbTxt);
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
      return '<button class="chip" data-pick-pid="' + p.id + '">' + esc(p.name) + " (" + esc(p.patient_code) + ", " + esc(p.village || "—") + ")</button>";
    }).join(" ") + ' <button class="chip" data-pick-pid="new">' + esc(t("dup_new")) + "</button>";
  }

  function showQuestion(txt) {
    if ($("question")) {
      $("question").hidden = false;
      $("question").textContent = txt;
    }
  }

  function showBanner(risk) {
    var b = $("banner");
    b.hidden = false;
    b.className = "banner " + risk.level;
    var prefixKey = { green: "risk_green", yellow: "risk_yellow", red: "risk_red", incomplete: "risk_incomplete" }[risk.level];
    var prefix = (prefixKey ? t(prefixKey) : risk.level) + ": ";
    var lk = langKey();
    var msg = (risk.alerts && risk.alerts.length)
      ? risk.alerts.map(function (a) {
          var txt = lk === "en" ? (a.message_en || a.reason_en) : (a.message_hi || a.reason_en);
          return txt + (a.rule_id ? " [" + a.rule_id + "]" : "");
        }).join(" ")
      : (risk.incomplete_reason || "");
    b.textContent = prefix + msg;
  }

  function renderFields(rec, notes) {
    var syParts = (rec.symptoms || []).map(function (s) { return symName(s); });
    if (rec.other_symptoms) { syParts.push(rec.other_symptoms); }
    var sy = syParts.length
      ? syParts.join(", ")
      : (rec.symptom_status === "unknown"
        ? t("sym_not_assessed")
        : (rec.symptom_status === "none_confirmed" ? t("sym_none_confirmed") : t("none_recorded")));
    var bpTxt = rec.bp_not_taken ? t("not_taken") : (rec.bp_systolic ? rec.bp_systolic + "/" + rec.bp_diastolic + " mmHg" : "—");
    var moTxt = rec.pregnancy_month != null ? t("months_unit", { n: rec.pregnancy_month }) : "—";
    var rows = [
      [t("fld_name"), rec.name],
      [t("fld_month"), moTxt],
      [t("fld_bp"), bpTxt],
      [t("fld_symptoms"), sy]
    ];
    $("fields").innerHTML = rows.map(function (r) {
      return '<div class="frow"><span>' + esc(r[0]) + "</span><b>" + esc(r[1] == null ? "—" : r[1]) + "</b></div>";
    }).join("");
    $("notes").textContent = (notes || []).indexOf("bp_changed") >= 0
      ? pickLocalized({
          hi: "बीपी दो बार बोला गया; आख़िरी मान लिया गया।",
          en: "BP was spoken twice; latest reading kept.",
          hinglish: "BP do baar bola gaya; aakhri reading li gayi.",
          mr: "बीपी दोनदा सांगितला; शेवटचा आकडा घेतला.",
          bn: "বিপি দুবার বলা হয়েছে; শেষের মান রাখা হয়েছে।",
          gu: "બીપી બે વાર બોલાયું; છેલ્લું રીડિંગ રાખ્યું છે."
        })
      : "";
    var evBox = $("evidence-details"), evList = $("evidence-list");
    if (evBox && evList) {
      var ev = rec.evidence || {};
      var keys = Object.keys(ev);
      if (keys.length) {
        evBox.hidden = false;
        var lblMap = { name: t("fld_name"), pregnancy_month: t("fld_month"), bp: t("fld_bp"), symptoms: t("fld_symptoms") };
        evList.innerHTML = keys.map(function (k) {
          var item = ev[k] || {};
          var tag = item.clarified ? "clarified" : "initial";
          return '<div class="evidence-item"><b>' + esc(lblMap[k] || k) + "</b>: " + esc(item.value) +
            ' <span class="muted">(' + esc(item.input_mode || "voice") + ", " + tag + ')</span>' +
            '<div class="muted">"' + esc(item.source_fragment || "") + '"</div></div>';
        }).join("");
      } else {
        evBox.hidden = true;
        evList.innerHTML = "";
      }
    }
    var sumBox = $("visit-summary-box");
    if (sumBox) {
      if (rec.name && rec.pregnancy_month != null && (rec.bp_not_taken || rec.bp_systolic != null) && rec.symptom_status && rec.symptom_status !== "not_asked") {
        sumBox.hidden = false;
        var dtStr = new Date().toISOString().slice(0, 10);
        sumBox.innerHTML = "<strong>" + esc(dtStr) + "</strong> — " + esc(rec.name) + ", " + esc(moTxt) + ", BP " + esc(bpTxt) + ", " + esc(t("fld_symptoms")) + ": " + esc(sy);
      } else {
        sumBox.hidden = true;
      }
    }
  }

  function save() {
    if (S.saving || !S.draft) { return; }
    S.saving = true;
    if (S.draft.evidence) {
      Object.keys(S.draft.evidence).forEach(function (k) {
        if (S.draft.evidence[k]) { S.draft.evidence[k].confirmed = true; }
      });
    }
    setVoiceState("processing", t("processing_status"));
    var settings = store("asha") || {};
    var cid = "cid-" + Date.now() + "-" + Math.random().toString(36).slice(2, 7);
    var payload = {
      client_id: cid,
      record: S.draft,
      raw_text: S.parts.join(" | "),
      language: speechLocale(),
      source: S.source,
      asha_name: settings.name,
      village: settings.village
    };

    api("/api/visits", payload).then(
      function (r) {
        S.saving = false;
        if (!r.ok) {
          setVoiceState("error", t("err_save_fail"));
          return setStatus(t("err_save_fail") + (r.data.error || ""));
        }
        var d = r.data;
        S.visitId = d.visit_id;
        S.lastPatientId = d.patient_id;
        S.lastRisk = d.risk;
        S.lastDue = d.next_visit_due;
        if ($("consent-check") && $("consent-check").checked && d.patient_id) {
          api("/api/consent", { patient_id: d.patient_id, language: speechLocale(), scope: "maternal_visit_recording" }).then(function () {}, function () {});
        }
        api("/api/analytics/event", { event_type: "visit_saved", input_mode: S.source || "voice", language: speechLocale() }).then(function () {}, function () {});
        S.mode = d.referral_suggested ? "referral" : "saved";
        setVoiceState("saved", t("saved_status", { due: d.next_visit_due }));
        setStatus(t("saved_status", { due: d.next_visit_due }));
        showBanner(d.risk);
        $("confirm-btns").hidden = true;
        if ($("clarify-actions")) { $("clarify-actions").hidden = true; }
        if ($("saved-followup")) {
          $("saved-followup").hidden = false;
          $("saved-followup").textContent = t("saved_status", { due: d.next_visit_due });
        }
        if ($("saved-actions")) { $("saved-actions").hidden = false; }
        if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(null); }
        refreshDash();
        refreshNotifications();

        if (d.referral_suggested) {
          S.mode = "referral";
          $("refcard").hidden = false;
          $("refmsg").hidden = true;
          $("refask").hidden = false;
          $("refstatus").textContent = "";
          var rq = t("ref_prompt");
          showQuestion(rq);
          ask(rq);
        } else {
          finish();
          speak(t("saved_status", { due: d.next_visit_due }));
        }
      },
      function () {
        S.saving = false;
        if (typeof AshaIDB !== "undefined") {
          AshaIDB.addPending(payload).then(function () {
            renderNet(false);
            setVoiceState("offline", t("offline_queued_status"));
            setStatus(t("offline_queued_status"));
            if ($("saved-actions")) { $("saved-actions").hidden = false; }
            $("confirm-btns").hidden = true;
            finish();
          });
        } else {
          setVoiceState("offline", t("offline"));
          setStatus(t("err_save_fail"));
        }
      }
    );
  }

  function finish() {
    S.mode = "idle";
    S.paused = false;
    S.pausedReturnState = null;
    if (S.idleTimer) { clearTimeout(S.idleTimer); S.idleTimer = null; }
    S.draft = null;
    S.answering = null;
    S.parts = [];
    S.lastQuestion = "";
    S.lastQuestionObj = null;
    S.lastReadbackObj = null;
    setVoiceState("ready");
    if ($("dup-picker")) { $("dup-picker").hidden = true; }
    if ($("clarify-actions")) { $("clarify-actions").hidden = true; }
  }

  function discardVisit() {
    abortListening();
    try { window.speechSynthesis && speechSynthesis.cancel(); } catch (e) {}
    S.speaking = false;
    finish();
    S.lastRisk = null;
    S.lastNotes = [];
    $("confirm").hidden = true;
    $("refcard").hidden = true;
    $("question").hidden = true;
    if ($("saved-actions")) { $("saved-actions").hidden = true; }
    if ($("saved-followup")) { $("saved-followup").hidden = true; }
    if ($("manual-edit")) { $("manual-edit").hidden = true; }
    if ($("transcript-box")) { $("transcript-box").hidden = true; }
    $("said").textContent = "—";
    setVoiceState("ready");
    setStatus(t("ready_status"));
    if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(null); }
  }

  function skipReferral() {
    api("/api/referrals/decline", { visit_id: S.visitId, reason: "Worker declined referral" }).then(refreshDash, function () {});
    $("refstatus").textContent = t("ref_declined");
    $("refask").hidden = true;
    // Keep refcard visible showing the decline confirmation; reset conversation state
    S.mode = "referral_done";
    S.paused = false;
    S.draft = null;
    S.answering = null;
    S.parts = [];
    S.lastQuestion = "";
    if (S.idleTimer) { clearTimeout(S.idleTimer); S.idleTimer = null; }
    if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(null); }
    setVoiceState("saved", t("saved_status", { due: S.lastDue }));
    renderControls("saved");
  }

  function validLatLng(lat, lng) {
    return typeof lat === "number" && typeof lng === "number" &&
      !isNaN(lat) && !isNaN(lng) &&
      lat >= -90 && lat <= 90 && lng >= -180 && lng <= 180;
  }

  function getPos() {
    return new Promise(function (res) {
      if (typeof window !== "undefined" && window.isSecureContext === false && location.hostname !== "localhost" && location.hostname !== "127.0.0.1") {
        return res({ error: "insecure" });
      }
      if (!navigator.geolocation) { return res({ error: "unsupported" }); }
      navigator.geolocation.getCurrentPosition(
        function (p) {
          var lat = p.coords.latitude, lng = p.coords.longitude;
          if (!validLatLng(lat, lng)) { return res({ error: "invalid" }); }
          res({
            lat: lat,
            lng: lng,
            accuracy_m: p.coords.accuracy,
            captured_at: new Date().toISOString(),
            source: "browser_geolocation"
          });
        },
        function (err) {
          var code = err && err.code === 1 ? "denied" : (err && err.code === 3 ? "timeout" : "unavailable");
          res({ error: code });
        },
        { timeout: 6000, enableHighAccuracy: true }
      );
    });
  }

  function updateRefGpsUI(pos) {
    var box = $("ref-gps-status");
    var mapLink = $("ref-maps-link");
    if (!box) { return; }
    box.hidden = false;
    if (pos && validLatLng(pos.lat, pos.lng)) {
      var accTxt = pos.accuracy_m != null ? " (±" + Math.round(pos.accuracy_m) + " m)" : "";
      box.textContent = t("gps_captured") + accTxt + (S.publicDemo ? " [Session-only preview; not persisted in public demo]" : "");
      if (mapLink) {
        mapLink.hidden = false;
        mapLink.href = "https://www.google.com/maps?q=" + pos.lat.toFixed(6) + "," + pos.lng.toFixed(6);
      }
    } else {
      box.textContent = (pos && pos.error === "denied") ? t("gps_denied") : t("gps_unavailable");
      if (mapLink) { mapLink.hidden = true; mapLink.href = "#"; }
    }
  }

  function sendReferral(explicitPos) {
    if (S.referring || !S.visitId) { return; }
    S.referring = true;
    var st = store("asha") || {};
    $("refask").hidden = true;
    $("refstatus").textContent = t("ref_preparing");
    if ($("ref-gps-status")) {
      $("ref-gps-status").hidden = false;
      $("ref-gps-status").textContent = t("gps_getting");
    }
    var posPromise = explicitPos !== undefined ? Promise.resolve(explicitPos) : getPos();
    posPromise.then(function (pos) {
      S.gps = (pos && validLatLng(pos.lat, pos.lng)) ? pos : null;
      updateRefGpsUI(pos);
      return api("/api/referrals", {
        visit_id: S.visitId,
        lat: (!S.publicDemo && S.gps) ? S.gps.lat : null,
        lng: (!S.publicDemo && S.gps) ? S.gps.lng : null,
        accuracy_m: (!S.publicDemo && S.gps) ? S.gps.accuracy_m : null,
        location_captured_at: (!S.publicDemo && S.gps) ? S.gps.captured_at : null,
        location_source: S.publicDemo ? "public_demo_session_only" : (S.gps ? S.gps.source : "unavailable"),
        landmark: st.landmark,
        village: st.village,
        asha_name: st.name,
        asha_phone: st.phone,
        asha_worker_id: st.worker_code
      });
    }).then(
      function (r) {
        S.referring = false;
        if (!r.ok) {
          // On error: stay in referral mode so user can retry
          S.mode = "referral";
          $("refask").hidden = false;
          $("refstatus").textContent = t("err_save_fail") + ((r.data && r.data.error) || "");
          renderControls("saved");
          return;
        }
        S.lastReferralId = r.data.referral_id;
        $("refmsg").hidden = false;
        $("refmsg").textContent = r.data.message || r.data.error;
        var deliveryLine = r.data.delivery ? (r.data.delivery + " · ") : "";
        $("refstatus").textContent = deliveryLine + t("ref_status_prefix") + (r.data.status || "pending");
        if ($("ref-controls")) { $("ref-controls").hidden = false; }
        // Transition to referral_done: keeps refcard visible, resets conversation
        S.mode = "referral_done";
        S.paused = false;
        S.draft = null;
        S.answering = null;
        S.parts = [];
        S.lastQuestion = "";
        S.lastQuestionObj = null;
        S.lastReadbackObj = null;
        if (S.idleTimer) { clearTimeout(S.idleTimer); S.idleTimer = null; }
        if (typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(null); }
        setVoiceState("saved", t("saved_status", { due: S.lastDue }));
        renderControls("saved");
        if ($("refcard") && $("refcard").scrollIntoView) {
          $("refcard").scrollIntoView({ behavior: "smooth", block: "nearest" });
        }
        // Update ref-view-patient link with real patient id
        if ($("ref-view-patient") && S.lastPatientId && $("ref-view-patient").setAttribute) {
          $("ref-view-patient").setAttribute("data-patient-id", S.lastPatientId);
        }
        speak(t("ref_done_spoken"));
        refreshDash();
        refreshNotifications();
      },
      function () {
        S.referring = false;
        S.mode = "referral";
        $("refask").hidden = false;
        $("refstatus").textContent = t("err_save_fail");
        renderControls("saved");
      }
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
        loadBriefing();
      },
      function () {
        if ($("list")) { $("list").textContent = t("offline"); }
      }
    );
  }

  function renderDash() {
    if (!DASH) { return; }
    var st = DASH.stats || {};
    var qn = $("qn") ? $("qn").textContent : "0";
    $("kpi-grid").innerHTML = [
      [t("kpi_patients"), st.total_patients || 0, ""],
      [t("kpi_visits"), st.total_visits || 0, ""],
      [t("kpi_urgent"), st.urgent_count || 0, "red"],
      [t("kpi_today"), st.today_count || 0, "yellow"],
      [t("kpi_overdue"), st.overdue_count || 0, "red"],
      [t("kpi_referrals"), st.pending_referrals || 0, "yellow"],
      [t("kpi_completed"), st.completed_count || 0, "green"],
      [t("kpi_queue"), qn, ""]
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

    $("tabs").innerHTML = TABS.map(function (tb) {
      var n = (DASH[tb[0]] || []).length;
      return '<button class="tab' + (S.tab === tb[0] ? " active" : "") + '" data-t="' + tb[0] + '">' + esc(t(tb[1])) + " (" + n + ")</button>";
    }).join("");

    var items = DASH[S.tab] || [];
    $("list").innerHTML = items.length
      ? items.map(S.tab === "referrals" ? refItem : taskItem).join("")
      : '<p class="muted">' + esc(t("no_items")) + "</p>";

    var rv = DASH.recent_visits || [];
    if (rv.length) {
      $("activity-list").innerHTML = rv.map(function (v) {
        var bp = v.bp_not_taken ? t("not_taken") : (v.bp_systolic ? v.bp_systolic + "/" + v.bp_diastolic : "—");
        return '<div class="item ' + esc(v.risk) + '"><b>' + esc(v.name) + "</b> (" + esc(v.patient_code || "ID #" + v.patient_id) + ") · " +
          esc(v.pregnancy_month != null ? t("months_unit", { n: v.pregnancy_month }) : "—") +
          "<small>" + esc(v.created_at) + " · BP: " + esc(bp) + " · Risk: " + esc(v.risk.toUpperCase()) +
          " · Follow-up: " + esc(v.followup_status || "—") + "</small></div>";
      }).join("");
    } else {
      $("activity-list").innerHTML = '<p class="muted">' + esc(t("no_items")) + "</p>";
    }
  }

  function taskItem(tk) {
    var bp = tk.bp_not_taken ? t("not_taken") : (tk.bp_systolic ? tk.bp_systolic + "/" + tk.bp_diastolic : "—");
    return '<div class="item ' + esc(tk.risk) + '"><b>' + esc(tk.name) + "</b> · " +
      esc(tk.pregnancy_month != null ? t("months_unit", { n: tk.pregnancy_month }) : "—") +
      "<small>BP: " + esc(bp) + " · " + esc(tk.visit_date || "—") + " → " + esc(tk.due_date) + " · " + esc(tk.status) + "</small>" +
      '<div class="row row-start">' +
      (tk.status === "open"
        ? '<button class="chip" data-done="' + tk.task_id + '">' + esc(t("btn_mark_done")) + "</button>" +
          '<button class="chip" data-resched="' + tk.task_id + '">' + esc(t("btn_resched")) + "</button>"
        : "") +
      (tk.patient_id ? '<button class="chip" data-jump-pid="' + tk.patient_id + '">' + esc(t("btn_view_patient")) + "</button>" : "") +
      "</div></div>";
  }

  function formatRefStatus(r) {
    if (r.status === "pending") { return t("st_pending"); }
    if (r.status === "sent") { return t("st_sent"); }
    if (r.status === "acknowledged") { return t("st_acknowledged"); }
    if (r.status === "completed") { return t("st_completed"); }
    if (r.status === "declined") { return t("st_declined"); }
    return r.status || "Draft";
  }

  function refItem(r) {
    var stLabel = formatRefStatus(r);
    var isDeclined = r.status === "declined";
    return '<div class="item ' + (isDeclined ? "incomplete" : "red") + '"><b>' + esc(r.name) + "</b> · <strong>" + esc(stLabel) + "</strong>" +
      "<small>" + esc(r.delivery || "") + " · " + esc(r.created_at || "") + "</small>" +
      (r.maps_link ? '<small><a href="' + esc(r.maps_link) + '" target="_blank" rel="noopener">' + esc(t("open_maps")) + "</a></small>" : "") +
      (r.message ? '<pre class="pre">' + esc(r.message) + "</pre>" : "") +
      '<div class="row row-start">' +
      (r.status === "pending" || r.status === "sent" ? '<button class="chip" data-ack="' + r.id + '">' + esc(t("btn_ack")) + "</button>" : "") +
      (r.status === "acknowledged" ? '<button class="chip" data-ref-done="' + r.id + '">' + esc(t("btn_ref_done")) + "</button>" : "") +
      (r.patient_id ? '<button class="chip" data-jump-pid="' + r.patient_id + '">' + esc(t("btn_view_patient")) + "</button>" : "") +
      "</div></div>";
  }

  function renderAlertsSection() {
    if (!DASH || !$("alerts-list")) { return; }
    var alerts = DASH.alerts || [];
    var lk = langKey();
    $("alerts-list").innerHTML = alerts.length
      ? alerts.map(function (a) {
          var lvlTxt = a.level === "red" ? t("risk_red") : (a.level === "yellow" ? t("risk_yellow") : a.level.toUpperCase());
          var msg = lk === "en" ? (a.reason_en || a.message_hi) : (a.message_hi || a.reason_en);
          return '<div class="item ' + esc(a.level) + '"><b>' + esc(a.name) + "</b> · <strong>" + esc(lvlTxt) + "</strong> [" + esc(a.rule_id || "") + "]" +
            "<small>" + esc(a.reason_en) + " | BP: " + esc(a.bp_systolic || "—") + "/" + esc(a.bp_diastolic || "—") +
            " | " + esc(a.created_at || "—") + "</small>" +
            "<small>" + esc(msg) + "</small></div>";
        }).join("")
      : '<p class="muted">' + esc(t("no_items")) + "</p>";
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
    items = items.filter(function (tk) {
      if (rf && tk.risk !== rf) { return false; }
      if (q && (tk.name || "").toLowerCase().indexOf(q) === -1 && (tk.village || "").toLowerCase().indexOf(q) === -1) { return false; }
      return true;
    });
    $("fu-list").innerHTML = items.length
      ? items.map(taskItem).join("")
      : '<p class="muted">' + esc(t("no_items")) + "</p>";
  }

  function renderReferralsSection() {
    if (!DASH || !$("ref-list")) { return; }
    var refs = DASH.referrals || [];
    var sf = ($("ref-filter-status") && $("ref-filter-status").value) || "";
    if (sf) { refs = refs.filter(function (r) { return r.status === sf; }); }
    $("ref-list").innerHTML = refs.length
      ? refs.map(refItem).join("")
      : '<p class="muted">' + esc(t("no_items")) + "</p>";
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
          var bp = p.latest_bp_not_taken ? t("not_taken") : (p.latest_bp_sys ? p.latest_bp_sys + "/" + p.latest_bp_dia : "—");
          var syms = (p.latest_symptoms || []).map(function (s) { return symName(s); }).join(", ") || t("none_recorded");
          var mo = p.pregnancy_month != null ? t("months_unit", { n: p.pregnancy_month }) : "—";
          return '<div class="item ' + esc(p.latest_risk || "incomplete") + '"><b>' + esc(p.name) + "</b> (" + esc(p.patient_code) + ")" +
            "<small>" + esc(t("lbl_worker_village")) + ": " + esc(p.village || "—") + " · " + esc(mo) + " · BP: " + esc(bp) + "</small>" +
            "<small>" + esc(t("fld_symptoms")) + ": " + esc(syms) + " · " + esc(p.next_due_date || "—") + "</small>" +
            '<div class="row row-start"><button class="chip" data-view-pid="' + p.id + '">' + esc(t("btn_view_profile")) + "</button></div></div>";
        }).join("")
      : '<p class="muted">' + esc(t("no_items")) + "</p>";
  }

  function loadPatients(q) {
    var url = "/api/patients" + (q ? "?q=" + encodeURIComponent(q) : "");
    api(url).then(function (r) {
      PATIENTS_CACHE = r.data.patients || [];
      renderPatientsList();
    }, function () {});
  }

  function readSelectedPatientBP() {
    var sel = S.selectedPatient;
    if (!sel || !sel.visits || !sel.visits.length) {
      var noneMsg = t("no_prev_bp_msg");
      setStatus(noneMsg);
      speak(noneMsg);
      return;
    }
    var latest = sel.visits[0];
    var bpStr = latest.bp_not_taken ? t("not_taken") : (latest.bp_systolic + " by " + latest.bp_diastolic);
    var msg = t("prev_bp_spoken", { name: sel.patient.name, bp: bpStr, date: latest.created_at || "" });
    setStatus(msg);
    speak(msg);
  }

  function viewPatient(pid) {
    api("/api/patients/" + pid).then(function (r) {
      if (!r.ok) { return; }
      S.selectedPatient = r.data;
      var prof = $("patient-profile");
      prof.hidden = false;
      var p = r.data.patient;
      var visits = r.data.visits || [];
      var tasks = r.data.tasks || [];
      var refs = r.data.referrals || [];

      var timeline = [];
      visits.forEach(function (v) {
        var bp = v.bp_not_taken ? t("not_taken") : esc(v.bp_systolic) + "/" + esc(v.bp_diastolic);
        var syms = (v.symptoms || []).map(function (s) { return symName(s); }).join(", ") || t("none_recorded");
        timeline.push({ ts: v.created_at, kind: v.risk, title: "Visit (" + v.risk.toUpperCase() + ")", detail: t("months_unit", { n: v.pregnancy_month }) + " · BP " + bp + " · " + syms });
      });
      tasks.forEach(function (tk) {
        timeline.push({ ts: tk.due_date, kind: tk.risk || "green", title: "Follow-up (" + tk.status + ")", detail: tk.due_date });
      });
      refs.forEach(function (rf) {
        timeline.push({ ts: rf.created_at, kind: rf.status === "declined" ? "incomplete" : "red", title: "Referral (" + formatRefStatus(rf) + ")", detail: rf.delivery || "" });
      });
      timeline.sort(function (a, b) { return String(b.ts).localeCompare(String(a.ts)); });

      var addrLine = [p.house_no, p.village, p.block, p.district, p.state].filter(Boolean).join(", ");
      prof.innerHTML =
        '<div class="row"><h3>' + esc(p.name) + " (" + esc(p.patient_code) + ")</h3>" +
        '<div class="row row-start">' +
        '<button class="btn btn-sm btn-outline" id="btn-read-prev-bp">' + esc(t("btn_read_prev_bp")) + "</button>" +
        '<button class="btn btn-sm btn-outline" id="btn-close-prof">' + esc(t("btn_cancel")) + "</button></div></div>" +
        '<p class="muted">' + esc(t("lbl_worker_village")) + ": " + esc(addrLine || p.village || "—") + (p.landmark ? " · " + esc(p.landmark) : "") + " · " + esc(p.created_at) + "</p>" +
        '<div id="bp-chart" class="bp-chart-wrap"></div><div id="bp-chart-detail" class="small-note muted"></div>' +
        "<h4>Visit &amp; BP History (" + visits.length + ")</h4>" +
        (visits.length
          ? visits.map(function (v) {
              return '<div class="item ' + esc(v.risk) + '"><b>' + esc(t("months_unit", { n: v.pregnancy_month })) + "</b> · BP: " +
                (v.bp_not_taken ? t("not_taken") : esc(v.bp_systolic) + "/" + esc(v.bp_diastolic)) +
                "<small>" + esc(t("fld_symptoms")) + ": " + esc((v.symptoms || []).map(function (s) { return symName(s); }).join(", ") || t("none_recorded")) + " · " + esc(v.created_at) + "</small></div>";
            }).join("")
          : '<p class="muted">' + esc(t("no_items")) + "</p>") +
        "<h4>Patient Timeline (" + timeline.length + ")</h4>" +
        (timeline.length
          ? timeline.map(function (ev) {
              return '<div class="item ' + esc(ev.kind) + '"><b>' + esc(ev.title) + "</b><small>" + esc(ev.detail) + " · " + esc(ev.ts) + "</small></div>";
            }).join("")
          : '<p class="muted">' + esc(t("no_items")) + "</p>");

      if (CHARTS && $("bp-chart")) {
        CHARTS.renderBPChart($("bp-chart"), visits, $("bp-chart-detail"));
      }
      if ($("btn-read-prev-bp")) { $("btn-read-prev-bp").onclick = readSelectedPatientBP; }
      if ($("btn-close-prof")) { $("btn-close-prof").onclick = function () { prof.hidden = true; }; }
    });
  }

  /* ---------- offline queue + sync ---------- */
  function renderNet(force) {
    var online = (typeof force === "boolean") ? force : navigator.onLine;
    if ($("b-net")) {
      $("b-net").textContent = online ? t("online") : t("offline");
      $("b-net").className = "badge " + (online ? "on" : "off");
    }
    if ($("conn-pill")) {
      $("conn-pill").textContent = online ? t("online") : t("offline");
      $("conn-pill").className = "pill " + (online ? "online" : "offline");
    }
    if (typeof AshaIDB !== "undefined") {
      AshaIDB.getPending().then(function (q) {
        if ($("qn")) { $("qn").textContent = String(q.length); }
        if ($("sync")) {
          $("sync").innerHTML = esc(t("sync_btn", { n: q.length })).replace(String(q.length), '<span id="qn">' + q.length + "</span>");
        }
        var sb = $("notif-sync-banner");
        if (sb) {
          if (q.length > 0) {
            sb.hidden = false;
            sb.innerHTML = '<div class="notif-item-top"><strong>🔄 ' + esc(t("sync_btn", { n: q.length })) + '</strong></div>' +
              '<div class="small-note">' + esc(t("offline_queued_status")) + '</div>' +
              '<div class="notif-item-actions"><button type="button" class="btn btn-sm" id="btn-notif-sync">' + esc(t("sync_btn", { n: q.length })) + '</button></div>';
            if ($("btn-notif-sync")) { $("btn-notif-sync").onclick = syncQueue; }
          } else {
            sb.hidden = true;
            sb.innerHTML = "";
          }
        }
      });
    }
  }

  function syncQueue() {
    if (typeof AshaIDB === "undefined") { return; }
    AshaIDB.getPending().then(function (items) {
      if (!items.length) { return setStatus(t("no_items")); }
      setStatus("Syncing " + items.length + "…");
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
        refreshNotifications();
        setStatus("Synced ✅");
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

    var savedLang = store("asha_lang");
    if (savedLang && $("lang")) { $("lang").value = savedLang; }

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

    if ($("lang")) { $("lang").addEventListener("change", function () { abortListening(); applyI18n(); updateMicDiagUI(); }); }
    if ($("s-lang")) {
      $("s-lang").addEventListener("change", function () {
        if ($("lang")) { $("lang").value = $("s-lang").value; }
        abortListening();
        applyI18n();
        updateMicDiagUI();
      });
    }
    if ($("hinglish-sr-locale")) {
      $("hinglish-sr-locale").addEventListener("change", function () {
        S.hinglishLocale = $("hinglish-sr-locale").value || "hi-IN";
        abortListening();
        updateMicDiagUI();
      });
    }
    if ($("s-auto-listen") && $("auto")) {
      $("s-auto-listen").checked = $("auto").checked;
      $("s-auto-listen").addEventListener("change", function () { $("auto").checked = $("s-auto-listen").checked; });
      $("auto").addEventListener("change", function () { $("s-auto-listen").checked = $("auto").checked; });
    }

    applyI18n();
    checkMicPermission();

    if (!SR && $("support")) { $("support").hidden = false; }
    $("mic").onclick = function () { listen(true); };
    if ($("btn-stop")) { $("btn-stop").onclick = stopListening; }
    if ($("btn-retry")) { $("btn-retry").onclick = function () { listen(true); }; }
    if ($("btn-speak-answer")) { $("btn-speak-answer").onclick = function () { listen(true); }; }
    if ($("btn-diag-mic")) { $("btn-diag-mic").onclick = startMicDiag; }
    if ($("btn-diag-sr-test")) { $("btn-diag-sr-test").onclick = testSpeechRecognitionDiag; }
    if ($("btn-diag-stop")) { $("btn-diag-stop").onclick = stopMicDiag; }
    if ($("btn-edit-transcript") && $("transcript-edit-row") && $("transcript-edit-input")) {
      $("btn-edit-transcript").onclick = function () {
        $("transcript-edit-row").hidden = !$("transcript-edit-row").hidden;
        if (!$("transcript-edit-row").hidden) {
          $("transcript-edit-input").value = ($("said") && $("said").textContent !== "—") ? $("said").textContent : "";
          $("transcript-edit-input").focus();
        }
      };
    }
    if ($("btn-submit-transcript") && $("transcript-edit-input")) {
      $("btn-submit-transcript").onclick = function () {
        var v = $("transcript-edit-input").value.trim();
        if (!v) { return; }
        $("transcript-edit-row").hidden = true;
        handle(v, "transcript_corrected");
      };
    }
    if ($("btn-repeat-transcript")) {
      $("btn-repeat-transcript").onclick = function () {
        if ($("transcript-edit-row")) { $("transcript-edit-row").hidden = true; }
        listen(true);
      };
    }
    if ($("btn-repeat-q")) {
      $("btn-repeat-q").onclick = function () { if (S.lastQuestion) { speak(S.lastQuestion); } };
    }
    if ($("btn-not-measured")) {
      $("btn-not-measured").onclick = function () { handle("BP not taken"); };
    }
    if ($("btn-no-symptoms")) {
      $("btn-no-symptoms").onclick = function () { handle("No symptoms"); };
    }
    if ($("btn-sym-unknown")) {
      $("btn-sym-unknown").onclick = function () { handle("Not assessed"); };
    }
    if ($("ref-print")) {
      $("ref-print").onclick = function () { if (typeof window.print === "function") { window.print(); } };
    }
    if ($("btn-next-visit")) { $("btn-next-visit").onclick = discardVisit; }

    $("go").onclick = function () { var v = $("typed").value; $("typed").value = ""; handle(v, "typed"); };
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
        $("edit-symptoms").innerHTML = SYM_CODES.map(function (code) {
          var chk = cur.indexOf(code) >= 0 ? " checked" : "";
          return '<label><input type="checkbox" value="' + code + '"' + chk + "> " + esc(symName(code)) + "</label>";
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
      if (!nm) { errs.push(t("err_name_req")); }
      if (mo !== null && (mo < 1 || mo > 9)) { errs.push(t("err_month_range")); }
      if ((sys !== null && dia === null) || (sys === null && dia !== null)) { errs.push(t("err_bp_pair")); }
      if (sys !== null && dia !== null) {
        if (sys < 40 || sys > 280 || dia < 20 || dia > 180 || sys <= dia) { errs.push(t("err_bp_range")); }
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
        S.draft.symptom_status = (picked.length || S.draft.other_symptoms) ? "reported" : "none_confirmed";
      }
      $("manual-edit").hidden = true;
      renderFields(S.draft, S.lastNotes);
      var risk = typeof AshaLocalParser !== "undefined" ? AshaLocalParser.checkRisk(S.draft) : { level: "incomplete", alerts: [] };
      S.lastRisk = risk;
      showBanner(risk);
    };
    $("btn-readback").onclick = function () { if (S.lastReadback) { speak(S.lastReadback); } };
    if ($("btn-discard")) { $("btn-discard").onclick = discardVisit; }

    $("ref-yes").onclick = sendReferral;
    $("ref-no").onclick = skipReferral;
    if ($("ref-view-referrals")) { $("ref-view-referrals").onclick = function () { showSection("referrals"); }; }
    if ($("ref-next-visit")) {
      $("ref-next-visit").onclick = discardVisit;
    }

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
      var tabId = e.target.getAttribute && e.target.getAttribute("data-t");
      if (tabId) { S.tab = tabId; renderDash(); }
    };
    $("fu-tabs").onclick = function (e) {
      var tabId = e.target.getAttribute && e.target.getAttribute("data-fu");
      if (tabId) {
        S.fuTab = tabId;
        document.querySelectorAll("[data-fu]").forEach(function (x) { x.classList.toggle("active", x.getAttribute("data-fu") === tabId); });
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
        if (errEl) { errEl.hidden = false; errEl.textContent = t("err_name_req"); }
        return;
      }
      if (mo !== null && (mo < 1 || mo > 9)) {
        if (errEl) { errEl.hidden = false; errEl.textContent = t("err_month_range"); }
        return;
      }
      if (age !== null && (age < 15 || age > 55)) {
        if (errEl) { errEl.hidden = false; errEl.textContent = t("err_age_range"); }
        return;
      }
      if (errEl) { errEl.hidden = true; }
      api("/api/patients", {
        name: name,
        village: $("p-village").value.trim() || null,
        block: $("p-block") ? ($("p-block").value.trim() || null) : null,
        district: $("p-district") ? ($("p-district").value.trim() || null) : null,
        state: $("p-state") ? ($("p-state").value.trim() || null) : null,
        landmark: $("p-landmark") ? ($("p-landmark").value.trim() || null) : null,
        house_no: $("p-house") ? ($("p-house").value.trim() || null) : null,
        pregnancy_month: mo,
        age: age
      }).then(function () {
        $("add-patient-box").hidden = true;
        $("p-name").value = "";
        $("p-village").value = "";
        if ($("p-block")) { $("p-block").value = ""; }
        if ($("p-district")) { $("p-district").value = ""; }
        if ($("p-state")) { $("p-state").value = ""; }
        if ($("p-landmark")) { $("p-landmark").value = ""; }
        if ($("p-house")) { $("p-house").value = ""; }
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
    if ($("sync")) { $("sync").onclick = syncQueue; }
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
        S.publicDemo = Boolean(r.data.public_demo);
        if ($("b-ai")) {
          $("b-ai").textContent = r.data.ai_key_set ? "AI Provider Configured" : "Built-in Parser Active";
          $("b-ai").className = "badge " + (r.data.ai_key_set ? "on" : "neutral");
        }
        var tgLive = r.data.telegram_set && !r.data.public_demo;
        if ($("b-tg")) {
          $("b-tg").textContent = tgLive ? "Telegram: Configured" : "Telegram Preview Mode";
          $("b-tg").className = "badge " + (tgLive ? "on" : "off");
        }
        if ($("sys-status")) {
          $("sys-status").innerHTML =
            '<div class="frow"><span>Application Version</span><b>' + esc(r.data.version) + "</b></div>" +
            '<div class="frow"><span>Clinical Rule Set</span><b>' + esc(r.data.rule_version) + " (" + esc(r.data.review_status) + ")</b></div>" +
            '<div class="frow"><span>Speech Recognition</span><b>' + esc(r.data.stt) + "</b></div>" +
            '<div class="frow"><span>AI Provider (Anthropic)</span><b>' + (r.data.ai_key_set ? "AI Provider Configured (" + esc(r.data.model) + ")" : "Built-in Parser Active (no key needed)") + "</b></div>" +
            '<div class="frow"><span>Telegram Referral Bot</span><b>' + (tgLive ? "Configured" : "Telegram Preview Mode (no external sends)") + "</b></div>" +
            '<div class="frow"><span>Maps Integration</span><b>Browser Geolocation + Google Maps Links</b></div>';
        }
      },
      function () { if ($("b-ai")) { $("b-ai").textContent = "Server not reachable"; } }
    );

    renderNet();
    refreshDash();
    loadSettingsPanels();
  }

  function loadBriefing() {
    api("/api/briefing?lang=" + encodeURIComponent(langKey())).then(function (r) {
      if (!r.ok) { return; }
      S.lastBriefing = r.data;
      if ($("briefing-text")) { $("briefing-text").textContent = r.data.text || "—"; }
    }, function () {});
  }

  function speakBriefing() {
    if (S.lastBriefing && S.lastBriefing.text) {
      speak(S.lastBriefing.text);
      return;
    }
    api("/api/briefing?lang=" + encodeURIComponent(langKey())).then(function (r) {
      if (r.ok && r.data) {
        S.lastBriefing = r.data;
        if ($("briefing-text")) { $("briefing-text").textContent = r.data.text; }
        speak(r.data.text);
      }
    }, function () {});
  }

  function loadSettingsPanels() {
    if ($("cmd-help-list") && CMD && CMD.HELP_EXAMPLES) {
      $("cmd-help-list").innerHTML = CMD.HELP_EXAMPLES.map(function (ex) {
        return "<li>" + esc(ex) + "</li>";
      }).join("");
    }
    if ($("cmd-help-toggle") && $("cmd-help")) {
      $("cmd-help-toggle").onclick = function () { $("cmd-help").hidden = !$("cmd-help").hidden; };
    }
    if ($("btn-pause")) {
      $("btn-pause").onclick = function () {
        if (S.paused) { resumeConversation(); }
        else { pauseConversation(); }
      };
    }
    if ($("btn-cancel-visit")) { $("btn-cancel-visit").onclick = discardVisit; }
    if ($("ref-confirm-btn")) {
      $("ref-confirm-btn").onclick = function () {
        if (!S.lastReferralId) { return; }
        api("/api/referrals/" + S.lastReferralId + "/confirm", {}).then(function (r) {
          if (r.ok) {
            $("refstatus").textContent = "Referral confirmed ✅ (" + (r.data.status || "confirmed") + ")";
            refreshDash();
        refreshNotifications();
          }
        }, function () {});
      };
    }
    if ($("ref-gps-retry")) {
      $("ref-gps-retry").onclick = function () {
        if ($("ref-gps-status")) { $("ref-gps-status").textContent = t("gps_getting"); }
        getPos().then(function (pos) {
          S.gps = (pos && validLatLng(pos.lat, pos.lng)) ? pos : null;
          updateRefGpsUI(pos);
        });
      };
    }
    if ($("ref-gps-remove")) {
      $("ref-gps-remove").onclick = function () {
        S.gps = null;
        updateRefGpsUI({ error: "unavailable" });
      };
    }
    if ($("ref-copy")) {
      $("ref-copy").onclick = function () {
        var txt = $("refmsg") ? $("refmsg").textContent : "";
        if (navigator.clipboard && txt) { navigator.clipboard.writeText(txt).catch(function () {}); }
        $("refstatus").textContent = "Referral preview copied to clipboard.";
      };
    }
    if ($("ref-view-patient")) {
      $("ref-view-patient").onclick = function () {
        if (S.lastPatientId) {
          showSection("patients");
          viewPatient(S.lastPatientId);
        }
      };
    }
    if ($("btn-save-worker")) {
      $("btn-save-worker").onclick = function () {
        var payload = {
          name: $("s-name") ? $("s-name").value.trim() : "",
          worker_code: $("s-worker-id") ? $("s-worker-id").value.trim() : "",
          phone: $("s-phone") ? $("s-phone").value.trim() : "",
          village: $("s-village") ? $("s-village").value.trim() : ""
        };
        var cur = store("asha") || {};
        cur.name = payload.name; cur.worker_code = payload.worker_code;
        cur.phone = payload.phone; cur.village = payload.village;
        cur.landmark = $("s-landmark") ? $("s-landmark").value.trim() : "";
        store("asha", cur);
        api("/api/worker/profile", payload).then(function (r) {
          if ($("worker-save-msg")) {
            $("worker-save-msg").textContent = r.ok ? "Worker profile saved ✅" : (r.data.error || "Save failed");
          }
        }, function () {});
      };
    }
    if ($("btn-brief-listen")) { $("btn-brief-listen").onclick = speakBriefing; }
    if ($("btn-brief-repeat")) { $("btn-brief-repeat").onclick = speakBriefing; }
    if ($("btn-brief-stop")) {
      $("btn-brief-stop").onclick = function () {
        try { window.speechSynthesis && speechSynthesis.cancel(); } catch (e) {}
        S.speaking = false;
      };
    }
    if ($("brief-open-overdue")) {
      $("brief-open-overdue").onclick = function () { execVoiceCommand({ intent: "open_overdue" }); };
    }
    if ($("brief-open-alerts")) {
      $("brief-open-alerts").onclick = function () { showSection("alerts"); };
    }
    if ($("stt-status-list")) {
      api("/api/stt/status").then(function (r) {
        if (!r.ok || !r.data) { return; }
        var provs = r.data.providers || [];
        $("stt-status-list").innerHTML = provs.map(function (p) {
          return '<div class="frow"><span>' + esc(p.label) + "</span><b>" + (p.available ? "✅ Ready" : "⏳ Not configured") + "</b></div>";
        }).join("");
      }, function () {});
    }
    if ($("impact-metrics")) {
      api("/api/analytics").then(function (r) {
        if (!r.ok || !r.data) { return; }
        var op = r.data.operational || {};
        var tc = r.data.timing_comparison || {};
        $("impact-metrics").innerHTML =
          '<div class="frow"><span>Visits in DB (Synthetic)</span><b>' + esc(op.total_visits_in_db != null ? op.total_visits_in_db : 0) + "</b></div>" +
          '<div class="frow"><span>Voice Completion Rate</span><b>' + esc(op.voice_completion_rate != null ? Math.round(op.voice_completion_rate * 100) + "%" : "Not yet measured") + "</b></div>" +
          '<div class="frow"><span>Avg Documentation Time</span><b>' + esc(op.avg_documentation_ms != null ? op.avg_documentation_ms + " ms" : "Not yet measured") + "</b></div>" +
          '<div class="frow"><span>Manual vs Voice Time Reduction</span><b>' + esc(tc.time_reduction_pct != null ? tc.time_reduction_pct + "%" : (tc.status || "Not yet measured")) + "</b></div>" +
          '<div class="frow"><span>Referral Records</span><b>' + esc(op.referral_records != null ? op.referral_records : 0) + "</b></div>" +
          '<div class="frow"><span>Live Mic Word Error Rate (WER)</span><b>Not yet measured (requires human audio)</b></div>';
      }, function () {});
    }
    if ($("btn-run-bench")) {
      $("btn-run-bench").onclick = function () {
        Promise.all([api("/api/analytics/benchmark"), api("/api/analytics/challenge")]).then(function (res) {
          var r = res[0], rc = res[1];
          if (!r.ok || !r.data || !$("bench-results")) { return; }
          $("bench-results").hidden = false;
          var dev = (r.data.splits && r.data.splits.dev) || {};
          var held = (r.data.splits && r.data.splits.heldout) || {};
          var ch = (rc.ok && rc.data && rc.data.splits && rc.data.splits.challenge) || null;
          $("bench-results").innerHTML =
            "<strong>50-Sentence Benchmark (" + esc(r.data.parser_runtime_ms) + " ms):</strong><br>" +
            "Dev (25): " + esc(dev.passed_count) + "/" + esc(dev.total) + " (" + esc(Math.round((dev.exact_record_accuracy || 0) * 100)) + "%)<br>" +
            "Held-out (25): " + esc(held.passed_count) + "/" + esc(held.total) + " (" + esc(Math.round((held.exact_record_accuracy || 0) * 100)) + "%)" +
            (ch ? "<br><strong>100-Sentence Unseen Challenge (" + esc(rc.data.parser_runtime_ms) + " ms):</strong><br>" +
              "Passed: " + esc(ch.passed_count) + "/" + esc(ch.total) + " (" + esc(Math.round((ch.exact_record_accuracy || 0) * 100)) + "%), Failed: " + esc(ch.failed_count) +
              (ch.failure_ids && ch.failure_ids.length ? " [" + esc(ch.failure_ids.join(", ")) + "]" : "") : "");
        }, function () {});
      };
    }
    if ($("auth-status-line")) {
      api("/api/auth/status").then(function (r) {
        if (!r.ok || !r.data) { return; }
        var d = r.data;
        if (d.csrf_token) { S.csrfToken = d.csrf_token; }
        $("auth-status-line").textContent = "Auth required: " + (d.auth_required ? "YES" : "NO (Demo Mode)") +
          (d.user ? " · Signed in as " + d.user.username + " (" + d.user.role + ")" : "");
        if ($("btn-auth-logout")) { $("btn-auth-logout").hidden = !d.user; }
      }, function () {});
    }
    if ($("btn-auth-login")) {
      $("btn-auth-login").onclick = function () {
        var u = $("auth-user") ? $("auth-user").value.trim() : "";
        var p = $("auth-pass") ? $("auth-pass").value : "";
        api("/api/auth/login", { username: u, password: p }).then(function (r) {
          if (r.ok && r.data && r.data.csrf_token) { S.csrfToken = r.data.csrf_token; }
          if ($("auth-msg")) {
            $("auth-msg").textContent = r.ok ? "Signed in as " + r.data.user.username + " (" + r.data.user.role + ")" : (r.data.error || "Login failed");
          }
          loadSettingsPanels();
        }, function () {});
      };
    }
    if ($("btn-auth-logout")) {
      $("btn-auth-logout").onclick = function () {
        api("/api/auth/logout", {}).then(function () {
          if ($("auth-msg")) { $("auth-msg").textContent = "Signed out."; }
          loadSettingsPanels();
        }, function () {});
      };
    }
    setupAuthAndNotifications();
    setupMobileLifecycle();
  }

  function showToast(msg, kind) {
    var reg = $("toast-region");
    if (!reg || !msg) { return; }
    var el = document.createElement("div");
    el.className = "toast " + (kind || "");
    el.innerHTML = "<span>" + esc(msg) + '</span><button type="button" class="btn btn-sm btn-outline" aria-label="Dismiss">✖</button>';
    var btn = el.querySelector("button");
    if (btn) { btn.onclick = function () { if (el.parentNode) { el.parentNode.removeChild(el); } }; }
    reg.appendChild(el);
    if (kind !== "err") {
      setTimeout(function () { if (el.parentNode) { el.parentNode.removeChild(el); } }, 4000);
    }
  }

  function updateAccountHeader(d) {
    var user = d && d.user;
    if (user && d.csrf_token) { S.csrfToken = d.csrf_token; }
    var name = user ? (user.display_name || user.username) : "Demo Session";
    var role = user ? user.role.toUpperCase() : "Synthetic Demo";
    if ($("account-avatar")) { $("account-avatar").textContent = (name[0] || "D").toUpperCase(); }
    if ($("acct-name")) { $("acct-name").textContent = name; }
    if ($("acct-role")) { $("acct-role").textContent = role; }
    if ($("acct-pw-item")) { $("acct-pw-item").hidden = !user; }
    if ($("account-security-card")) { $("account-security-card").hidden = !user; }
  }

  function showLoginView() {
    S.sessionActive = false;
    if (typeof AshaIDB !== "undefined" && AshaIDB.setScope) { AshaIDB.setScope("anon"); }
    if ($("login-view")) { $("login-view").hidden = false; }
    if ($("app-shell")) { $("app-shell").hidden = true; }
    if ($("bottom-nav")) { $("bottom-nav").hidden = true; }
    if ($("notif-drawer")) { $("notif-drawer").hidden = true; }
    if ($("account-dropdown")) { $("account-dropdown").hidden = true; }
  }

  function enterApp(authData) {
    S.sessionActive = true;
    var u = authData && authData.user;
    if (typeof AshaIDB !== "undefined" && AshaIDB.setScope) {
      AshaIDB.setScope(u ? ("user:" + u.username) : ("demo:" + ((authData && authData.demo_session_id) || "shared")));
    }
    updateAccountHeader(authData);
    if ($("login-view")) { $("login-view").hidden = true; }
    if ($("app-shell")) { $("app-shell").hidden = false; }
    if ($("bottom-nav")) { $("bottom-nav").hidden = false; }
    refreshNotifications();
    loadNotifPrefs();
  }

  var NOTIF_FILTER = "all";
  function formatNotifText(n) {
    var p = n.params || {};
    var k = n.title_key || "";
    if (k === "notif_overdue_title") { return { title: "⏰ Overdue Follow-up", body: (p.name || "Patient") + " (" + (p.due_date || "") + ")" }; }
    if (k === "notif_due_today_title") { return { title: "📅 Follow-up Due Today", body: (p.name || "Patient") + " (" + (p.due_date || "") + ")" }; }
    if (k === "notif_risk_title") { return { title: "🚨 " + (p.level || "ALERT") + " Warning Sign", body: "Review visit for " + (p.name || "Patient") }; }
    if (k === "notif_ref_prep_title") { return { title: "🏥 Referral Prepared", body: "Status: " + (p.status || "pending") }; }
    return { title: n.title_fallback || "Notification", body: n.body_fallback || "" };
  }

  function refreshNotifications() {
    if (!$("notif-list")) { return; }
    api("/api/notifications?filter=" + encodeURIComponent(NOTIF_FILTER)).then(function (r) {
      if (!r.ok || !r.data) { return; }
      var items = r.data.notifications || [];
      var unread = r.data.unread_count || 0;
      if ($("notif-badge")) {
        $("notif-badge").hidden = unread === 0;
        $("notif-badge").textContent = unread > 99 ? "99+" : String(unread);
      }
      if ($("notif-empty")) { $("notif-empty").hidden = items.length > 0; }
      $("notif-list").innerHTML = items.map(function (n) {
        var txt = formatNotifText(n);
        var cls = "notif-item" + (n.read_at ? "" : " unread") + (n.priority === "high" ? " high" : "");
        return '<div class="' + cls + '">' +
          '<div class="notif-item-top"><strong>' + esc(txt.title) + '</strong><span class="muted small-note">' + esc((n.created_at || "").slice(0, 16).replace("T", " ")) + '</span></div>' +
          '<div class="small-note">' + esc(txt.body) + '</div>' +
          '<div class="notif-item-actions">' +
            (n.related_entity_type === "patient" && n.related_entity_id ? '<button class="btn btn-sm btn-outline" data-n-open-pid="' + n.related_entity_id + '">Open</button>' : '') +
            '<button class="btn btn-sm btn-outline" data-n-act="' + (n.read_at ? "unread" : "read") + '" data-n-id="' + n.id + '">' + (n.read_at ? "Mark Unread" : "Mark Read") + '</button>' +
            '<button class="btn btn-sm btn-outline" data-n-act="archive" data-n-id="' + n.id + '">Archive</button>' +
          '</div></div>';
      }).join("");
    }, function () {});
  }

  function loadNotifPrefs() {
    api("/api/notification-preferences").then(function (r) {
      if (!r.ok || !r.data || !r.data.preferences) { return; }
      var p = r.data.preferences;
      if ($("pref-followup")) { $("pref-followup").checked = !!p.followup_reminders; }
      if ($("pref-referral")) { $("pref-referral").checked = !!p.referral_updates; }
      if ($("pref-doc")) { $("pref-doc").checked = !!p.doc_reminders; }
      if ($("pref-sync")) { $("pref-sync").checked = !!p.sync_updates; }
      if ($("pref-system")) { $("pref-system").checked = !!p.system_updates; }
      if ($("pref-device")) { $("pref-device").checked = !!p.device_notifications; }
      if ($("pref-sound")) { $("pref-sound").checked = !!p.sound_enabled; }
      updateDeviceNotifStatus();
    }, function () {});
  }

  function updateDeviceNotifStatus() {
    var st = $("device-notif-status");
    if (!st) { return; }
    if (typeof Notification === "undefined") {
      st.textContent = "Browser notifications are not supported on this device. In-app notifications remain active.";
      return;
    }
    st.textContent = "Browser permission: " + Notification.permission + " (in-app notifications always active).";
  }

  function maybeDeviceNotify() {
    if (!S.sessionActive || typeof Notification === "undefined" || Notification.permission !== "granted") { return; }
    if (!$("pref-device") || !$("pref-device").checked) { return; }
    var opts = { body: "Open ASHA Talk to review a new alert.", tag: "asha-talk-alert" };
    try {
      if (navigator.serviceWorker && navigator.serviceWorker.ready) {
        navigator.serviceWorker.ready.then(function (reg) {
          if (reg && reg.showNotification) { reg.showNotification("ASHA Talk", opts); }
          else { new Notification("ASHA Talk", opts); }
        }, function () {});
      } else {
        new Notification("ASHA Talk", opts);
      }
    } catch (e) {}
  }

  function setupAuthAndNotifications() {
    if ($("login-lang") && $("lang")) {
      $("login-lang").value = $("lang").value;
      $("login-lang").addEventListener("change", function () {
        $("lang").value = $("login-lang").value;
        $("lang").dispatchEvent(new Event("change"));
      });
      $("lang").addEventListener("change", function () {
        $("login-lang").value = $("lang").value;
      });
    }
    if ($("btn-toggle-pw") && $("login-pass")) {
      $("btn-toggle-pw").onclick = function () {
        var isPw = $("login-pass").type === "password";
        $("login-pass").type = isPw ? "text" : "password";
        $("btn-toggle-pw").setAttribute("aria-pressed", isPw ? "true" : "false");
        $("btn-toggle-pw").textContent = isPw ? t("btn_hide_pw") : t("btn_show_pw");
        if ($("pw-live")) { $("pw-live").textContent = isPw ? "Password visible" : "Password hidden"; }
      };
    }
    if ($("btn-login-help") && $("login-help-box")) {
      $("btn-login-help").onclick = function () { $("login-help-box").hidden = !$("login-help-box").hidden; };
    }
    if ($("login-form")) {
      $("login-form").addEventListener("submit", function (e) {
        e.preventDefault();
        var u = $("login-user") ? $("login-user").value.trim() : "";
        var p = $("login-pass") ? $("login-pass").value : "";
        var rem = $("login-remember") ? $("login-remember").checked : false;
        if ($("login-err")) { $("login-err").hidden = true; }
        if (!u || !p) {
          if ($("login-err")) { $("login-err").hidden = false; $("login-err").textContent = t("login_err_empty"); }
          return;
        }
        if ($("btn-login-submit")) { $("btn-login-submit").disabled = true; }
        api("/api/auth/login", { username: u, password: p, remember_me: rem }).then(function (r) {
          if ($("btn-login-submit")) { $("btn-login-submit").disabled = false; }
          if (!r.ok) {
            if ($("login-pass")) { $("login-pass").value = ""; }
            if ($("login-err")) { $("login-err").hidden = false; $("login-err").textContent = t("login_err_bad"); }
            return;
          }
          if ($("login-pass")) { $("login-pass").value = ""; }
          enterApp(r.data);
          showToast("Signed in successfully", "ok");
        }, function () {
          if ($("btn-login-submit")) { $("btn-login-submit").disabled = false; }
          if ($("login-err")) { $("login-err").hidden = false; $("login-err").textContent = "Network error. Please retry."; }
        });
      });
    }
    if ($("btn-explore-demo")) {
      $("btn-explore-demo").onclick = function () {
        $("btn-explore-demo").disabled = true;
        api("/api/auth/demo", {}).then(function (r) {
          $("btn-explore-demo").disabled = false;
          enterApp(r.ok ? r.data : { user: null });
          showToast("Demo session started (fictional data)", "ok");
        }, function () {
          $("btn-explore-demo").disabled = false;
          enterApp({ user: null });
        });
      };
    }
    if ($("btn-notif-bell") && $("notif-drawer")) {
      $("btn-notif-bell").onclick = function () {
        var open = $("notif-drawer").hidden;
        $("notif-drawer").hidden = !open;
        $("btn-notif-bell").setAttribute("aria-expanded", open ? "true" : "false");
        if (open) { refreshNotifications(); }
      };
    }
    if ($("btn-notif-close") && $("notif-drawer")) {
      $("btn-notif-close").onclick = function () {
        $("notif-drawer").hidden = true;
        if ($("btn-notif-bell")) { $("btn-notif-bell").setAttribute("aria-expanded", "false"); }
      };
    }
    if ($("notif-filters")) {
      $("notif-filters").addEventListener("click", function (e) {
        var btn = e.target && e.target.closest("[data-nfilter]");
        if (!btn) { return; }
        NOTIF_FILTER = btn.getAttribute("data-nfilter") || "all";
        var btns = $("notif-filters").querySelectorAll("[data-nfilter]");
        for (var i = 0; i < btns.length; i++) { btns[i].classList.toggle("active", btns[i] === btn); }
        refreshNotifications();
      });
    }
    if ($("btn-notif-read-all")) {
      $("btn-notif-read-all").onclick = function () {
        api("/api/notifications/read-all", {}).then(function () { refreshNotifications(); });
      };
    }
    if ($("notif-list")) {
      $("notif-list").addEventListener("click", function (e) {
        var openBtn = e.target && e.target.closest("[data-n-open-pid]");
        if (openBtn) {
          var pid = parseInt(openBtn.getAttribute("data-n-open-pid"), 10);
          $("notif-drawer").hidden = true;
          showSection("patients");
          if (pid) { viewPatient(pid); }
          return;
        }
        var actBtn = e.target && e.target.closest("[data-n-act]");
        if (!actBtn) { return; }
        var nid = actBtn.getAttribute("data-n-id");
        var act = actBtn.getAttribute("data-n-act");
        api("/api/notifications/" + nid + "/" + act, {}).then(function () { refreshNotifications(); });
      });
    }
    if ($("btn-account-menu") && $("account-dropdown")) {
      $("btn-account-menu").onclick = function (e) {
        e.stopPropagation();
        var open = $("account-dropdown").hidden;
        $("account-dropdown").hidden = !open;
        $("btn-account-menu").setAttribute("aria-expanded", open ? "true" : "false");
      };
      $("account-dropdown").addEventListener("click", function (e) {
        var item = e.target && e.target.closest("[data-acct-act]");
        if (!item) { return; }
        var act = item.getAttribute("data-acct-act");
        $("account-dropdown").hidden = true;
        if (act === "profile" || act === "prefs" || act === "password") {
          showSection("settings");
        } else if (act === "help") {
          showSection("visit");
          if ($("cmd-help")) { $("cmd-help").hidden = false; }
        } else if (act === "signout") {
          api("/api/auth/logout", {}).then(function () {
            api("/api/auth/demo/exit", {}).then(function () {
              S.csrfToken = null;
              showLoginView();
              showToast("Signed out", "ok");
            }, showLoginView);
          }, showLoginView);
        }
      });
      if (document && document.addEventListener) {
        document.addEventListener("click", function () {
          if ($("account-dropdown") && !$("account-dropdown").hidden) { $("account-dropdown").hidden = true; }
        });
      }
    }
    if ($("pref-device")) {
      $("pref-device").addEventListener("change", function () {
        if ($("pref-device").checked && typeof Notification !== "undefined" && Notification.permission === "default") {
          Notification.requestPermission().then(function (perm) {
            if (perm !== "granted") { $("pref-device").checked = false; }
            updateDeviceNotifStatus();
          }, updateDeviceNotifStatus);
        } else {
          updateDeviceNotifStatus();
        }
      });
    }
    if ($("btn-save-prefs")) {
      $("btn-save-prefs").onclick = function () {
        var payload = {
          followup_reminders: $("pref-followup") ? $("pref-followup").checked : true,
          referral_updates: $("pref-referral") ? $("pref-referral").checked : true,
          doc_reminders: $("pref-doc") ? $("pref-doc").checked : true,
          sync_updates: $("pref-sync") ? $("pref-sync").checked : true,
          system_updates: $("pref-system") ? $("pref-system").checked : true,
          device_notifications: $("pref-device") ? $("pref-device").checked : false,
          sound_enabled: $("pref-sound") ? $("pref-sound").checked : false
        };
        api("/api/notification-preferences", payload).then(function (r) {
          if ($("prefs-msg")) { $("prefs-msg").textContent = r.ok ? "Preferences saved ✅" : "Failed to save"; }
          if (r.ok) { showToast("Notification preferences saved", "ok"); }
        });
      };
    }
    if ($("btn-change-pw")) {
      $("btn-change-pw").onclick = function () {
        var cur = $("pw-cur") ? $("pw-cur").value : "";
        var nw = $("pw-new") ? $("pw-new").value : "";
        api("/api/auth/change-password", { current_password: cur, new_password: nw }).then(function (r) {
          if ($("pw-cur")) { $("pw-cur").value = ""; }
          if ($("pw-new")) { $("pw-new").value = ""; }
          if ($("pw-change-msg")) {
            $("pw-change-msg").textContent = r.ok ? "Password updated ✅" : (r.data.error || "Update failed");
          }
        });
      };
    }
    api("/api/auth/status").then(function (r) {
      if (r.ok && r.data && (r.data.authenticated || r.data.demo_active)) {
        enterApp(r.data);
      } else {
        showLoginView();
      }
    }, function () {
      showLoginView();
    });
  }

  function setupMobileLifecycle() {
    if (typeof document !== "undefined" && document.addEventListener) {
      document.addEventListener("visibilitychange", function () {
        if (document.hidden) {
          stopListening();
          try { window.speechSynthesis && speechSynthesis.cancel(); } catch (e) {}
          S.speaking = false;
          if (S.mode !== "idle" && !S.paused) { pauseConversation(); }
          if (S.draft && typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(S.draft); }
        }
      });
      document.addEventListener("focusin", function (e) {
        var el = e && e.target;
        if (el && (el.tagName === "INPUT" || el.tagName === "SELECT") && el.scrollIntoView) {
          setTimeout(function () {
            try { el.scrollIntoView({ block: "center", behavior: "smooth" }); } catch (ex) {}
          }, 180);
        }
      });
    }
    if (typeof addEventListener === "function") {
      addEventListener("pagehide", function () {
        stopListening();
        if (S.draft && typeof AshaIDB !== "undefined") { AshaIDB.saveDraft(S.draft); }
      });
      addEventListener("popstate", function () {
        if ($("notif-drawer") && !$("notif-drawer").hidden) {
          $("notif-drawer").hidden = true;
          return;
        }
        if ($("patient-profile") && !$("patient-profile").hidden) {
          $("patient-profile").hidden = true;
          return;
        }
        if ($("manual-edit") && !$("manual-edit").hidden) {
          $("manual-edit").hidden = true;
          return;
        }
        if ($("cmd-help") && !$("cmd-help").hidden) {
          $("cmd-help").hidden = true;
          return;
        }
      });
      var deferredPrompt = null;
      addEventListener("beforeinstallprompt", function (e) {
        e.preventDefault();
        deferredPrompt = e;
        if ($("btn-pwa-install")) {
          $("btn-pwa-install").hidden = false;
          $("btn-pwa-install").onclick = function () {
            if (!deferredPrompt) { return; }
            deferredPrompt.prompt();
            deferredPrompt.userChoice.then(function () {
              deferredPrompt = null;
              if ($("btn-pwa-install")) { $("btn-pwa-install").hidden = true; }
            });
          };
        }
      });
    }
    if (typeof navigator !== "undefined" && navigator.serviceWorker && navigator.serviceWorker.getRegistration) {
      navigator.serviceWorker.getRegistration().then(function (reg) {
        if (reg && reg.waiting && $("sw-update-msg")) {
          $("sw-update-msg").hidden = false;
          $("sw-update-msg").textContent = "A newer version of ASHA Talk is ready. Reload after finishing your current visit.";
        }
      }, function () {});
    }
  }

  window.__asha = { S: S, handle: handle, listen: listen, abortListening: abortListening, DIAG: DIAG, offlineProcess: offlineProcess, save: save, esc: esc, applyI18n: applyI18n, CONV_STATES: CONV_STATES };
  init();
})();
