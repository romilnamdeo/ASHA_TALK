/* Modular global voice command intent engine for ASHA Talk.
   Supports English, Hindi, Hinglish, Marathi, Bengali, and Gujarati.
   Read-only & navigation commands execute immediately; destructive/write actions require confirmation. */
(function (root) {
  function parseCommand(text) {
    var raw = String(text || "").trim();
    var t = raw.toLowerCase();
    if (!t) { return null; }

    // Language switch commands
    if (/(?:english|अंग्रेजी|इंग्रजी|ইংরেজি|અંગ્રેજી).*(?:badlo|switch|change|karo|करो|बदलो)/.test(t) || /^(?:switch to )?english$/.test(t)) {
      return { intent: "change_lang", lang: "en-IN", safe: true };
    }
    if (/(?:hindi|हिंदी|हिन्दी|হিন্দি|હિન્દી).*(?:badlo|switch|change|karo|करो|बदलो)/.test(t)) {
      return { intent: "change_lang", lang: "hi-IN", safe: true };
    }
    if (/hinglish.*(?:badlo|switch|change|karo)/.test(t)) {
      return { intent: "change_lang", lang: "hinglish", safe: true };
    }
    if (/(?:marathi|मराठी).*(?:badlo|switch|change|karo|करा)/.test(t)) {
      return { intent: "change_lang", lang: "mr-IN", safe: true };
    }
    if (/(?:bengali|bangla|বাংলা).*(?:badlo|switch|change|karo|করুন)/.test(t)) {
      return { intent: "change_lang", lang: "bn-IN", safe: true };
    }
    if (/(?:gujarati|ગુજરાતી).*(?:badlo|switch|change|karo|કરો)/.test(t)) {
      return { intent: "change_lang", lang: "gu-IN", safe: true };
    }

    // Conversation control commands
    if (/^(?:pause|रुको|रुकें|थांबा|বিরতি|રોકો)$/.test(t) || /pause\s+(?:visit|listening)/.test(t)) {
      return { intent: "pause", safe: true };
    }
    if (/^(?:continue|resume|जारी रखें|आगे बढ़ें|पुढे चला|চালু করুন|ચાલુ રાખો)$/.test(t)) {
      return { intent: "continue", safe: true };
    }
    if (/(?:cancel visit|रद्द करें|भेट रद्द|ভিজিট বাতিল|મુલાકાત રદ)/.test(t)) {
      return { intent: "cancel_visit", safe: false };
    }
    if (/(?:start next visit|nayi visit shuru karo|new visit|नई मुलाकात|नवीन भेट|নতুন ভিজিট|નવી મુલાકાત)/.test(t)) {
      return { intent: "new_visit", safe: true };
    }
    if (/(?:dobara bolo|repeat|फिर से बोलो|पुन्हा बोला|আবার বলুন|ફરીથી બોલો)/.test(t)) {
      return { intent: "repeat_last", safe: true };
    }

    // Patient lookup: "Sunita ka record dikhao", "find Sunita", "Sunita ki pichli do BP readings batao"
    var mFind = raw.match(/^([A-Za-z\u0900-\u0CFF]+(?:\s+[A-Za-z\u0900-\u0CFF]+)?)\s+(?:ka|ki|ke|chi|चा|ची|का|की|এর|ની|નું)\s+(?:record|profile|bp|history|रिपोर्ट|रिकॉर्ड|माहिती)/i);
    if (mFind) {
      var nameQ = mFind[1].trim();
      if (/bp/i.test(t)) {
        return { intent: "read_patient_bp", query: nameQ, safe: true };
      }
      return { intent: "search_patient", query: nameQ, safe: true };
    }
    var mFindEn = raw.match(/^(?:find|search|show|open)\s+patient\s+([A-Za-z\u0900-\u0CFF ]+)$/i);
    if (mFindEn) {
      return { intent: "search_patient", query: mFindEn[1].trim(), safe: true };
    }

    // Previous BP of selected patient
    if (/(?:pichli bp|previous bp|last bp|पिछली बीपी|मागील बीपी|আগের বিপি|અગાઉનું બીપી)/.test(t)) {
      return { intent: "read_prev_bp", safe: true };
    }

    // Daily briefing & lists
    if (/(?:briefing|summary|सारांश|सकाळचा आढावा)/.test(t)) {
      return { intent: "read_briefing", safe: true };
    }
    if (/(?:aaj ki visits|today'?s visits|आज की मुलाकातें|आजच्या भेटी|আজকের ভিজিট|આજની મુલાકાતો)/.test(t)) {
      return { intent: "read_today_visits", safe: true };
    }
    if (/(?:overdue|बकाया|थकित|বকেয়া|બાકી)/.test(t)) {
      return { intent: "open_overdue", safe: true };
    }
    if (/(?:urgent|alerts?|चेतावनी|इशारे|ধোক্যাचे|জরুরি|તાત્કાલિક)/.test(t)) {
      return { intent: "open_alerts", safe: true };
    }
    if (/(?:dashboard|मुख्य पृष्ठ|मुख्यपृष्ठ|ড্যাশবোর্ড|ડેશબોર્ડ)/.test(t)) {
      return { intent: "open_dashboard", safe: true };
    }
    if (/(?:patients?|mareez|मरीज|रुग्ण|রোগী|દર્દી)/.test(t)) {
      return { intent: "open_patients", safe: true };
    }
    if (/(?:follow-?ups?|mulaqatein|मुलाकातें|पुढील भेटी|ফলো-আপ|ફોલો-અપ)/.test(t)) {
      return { intent: "open_followups", safe: true };
    }
    if (/(?:referral|रेफरल|संदर्भ|রেফারেল|રેફરલ)/.test(t)) {
      return { intent: "open_referrals", safe: true };
    }
    if (/(?:settings?|सेटिंग्स|सेटिंग्ज|সেটিংস|સેટિંગ્સ)/.test(t)) {
      return { intent: "open_settings", safe: true };
    }

    return null;
  }

  var HELP_EXAMPLES = [
    "Dashboard kholo / Open Dashboard",
    "Patients dikhao / Open Patients",
    "Sunita ka record dikhao",
    "Aaj ki visits batao",
    "Urgent patients dikhao",
    "Overdue follow-ups batao",
    "Pichli BP reading batao",
    "Referral taiyar karo",
    "Dobara bolo / Repeat",
    "Nayi visit shuru karo",
    "Settings kholo",
    "English mein badlo"
  ];

  root.AshaCommands = {
    parseCommand: parseCommand,
    HELP_EXAMPLES: HELP_EXAMPLES
  };
})(typeof window !== "undefined" ? window : global);
