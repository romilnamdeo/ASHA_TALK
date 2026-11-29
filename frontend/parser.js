/* Browser-side deterministic fallback parser & risk checker for offline use.
   Mirrors backend/visit_parser.py and backend/risk.py so confirmed offline records
   can be parsed, reviewed, and saved locally in IndexedDB when the server is unreachable. */
(function (root) {
  var DEV_MAP = { "०":"0","१":"1","२":"2","३":"3","४":"4","५":"5","६":"6","७":"7","८":"8","९":"9" };
  var NUMWORDS = {
    ek:1, one:1, "एक":1, do:2, two:2, "दो":2, "दोन":2, teen:3, three:3, "तीन":3,
    char:4, chaar:4, four:4, "चार":4, panch:5, paanch:5, five:5, "पांच":5, "पाँच":5, "पाच":5,
    chhe:6, chhah:6, chah:6, cheh:6, six:6, "छह":6, "छः":6, "छे":6, "सहा":6,
    saat:7, seven:7, "सात":7, aath:8, eight:8, "आठ":8, nau:9, nine:9, "नौ":9, "नऊ":9
  };
  var SYMPTOMS = {
    swelling: ["swelling", "sujan", "soojan", "sujhan", "सूजन", "सुजले", "सूज"],
    severe_headache: ["severe headache", "tez sar dard", "tez sir dard", "तेज़ सिर दर्द", "तीव्र डोकेदुखी"],
    headache: ["headache", "sar dard", "sir dard", "sar mein dard", "sir mein dard", "सिर दर्द", "सरदर्द", "डोकेदुखी"],
    blurred_vision: ["dhundhla", "dhundhli", "blurred", "blurry", "धुंधला", "धुंधली", "धुसर"],
    bleeding: ["bleeding", "blood aa", "khoon aa", "khoon beh", "ब्लीडिंग", "खून आ", "रक्तस्त्राव"],
    fever: ["bukhar", "fever", "बुखार", "ताप"],
    convulsions: ["daura", "daure", "fits", "convulsion", "दौरा", "दौरे", "झटके"],
    reduced_baby_movement: ["kam hil", "hil nahi", "hilna band", "baby movement", "कम हिल", "बाळाची हालचाल कमी"],
    severe_abdominal_pain: ["pet mein dard", "pet me dard", "pet dard", "abdominal pain", "पेट में दर्द", "पोटात दुख"],
    water_break: ["paani nikal", "pani nikal", "paani toot", "water break", "पानी निकल", "पाणी गेले"],
    breathlessness: ["saans phool", "saans fool", "breathless", "सांस फूल", "साँस फूल", "दम लाग"],
    pallor: ["peela", "peeli", "pale", "pallor", "पीला", "पीली", "फिकट"]
  };
  var NEG_WORDS = ["nahi", "nahin", "no ", "नहीं", "नही", "not ", "नाही"];
  var NAME_STOP = {
    ko:1, ki:1, ka:1, ke:1, ne:1, hai:1, hain:1, he:1, "है":1, "हैं":1, "को":1, "की":1, "का":1, "के":1,
    pregnant:1, bp:1, "बीपी":1, garbhwati:1, "गर्भवती":1, ho:1, se:1, and:1, aur:1, "और":1, mahila:1, patient:1,
    is:1, was:1, are:1, has:1, have:1, had:1, she:1, her:1
  };

  function norm(s) {
    return String(s || "").replace(/[०-९]/g, function (c) { return DEV_MAP[c] || c; }).replace(/\s+/g, " ").trim();
  }

  function parseBP(text) {
    var t = norm(text).toLowerCase();
    var readings = [], m;
    var re = /(\d{2,3})\s*(?:\/|\bby\b|बाय|बै|\bupon\b|\bover\b|-)\s*(\d{2,3})/g;
    while ((m = re.exec(t)) !== null) {
      var after = t.slice(m.index + m[0].length, m.index + m[0].length + 12);
      if (/^\s*(nahi|nahin|no\b|नहीं|नही|नाही)/.test(after)) { continue; }
      readings.push([parseInt(m[1], 10), parseInt(m[2], 10)]);
    }
    return readings.length ? readings[readings.length - 1] : null;
  }

  function parseMonth(text) {
    var t = norm(text).toLowerCase();
    var m = t.match(/(\d{1,2})(?:st|nd|rd|th)?\s*(?:mahine|mahina|month|months|महीने|महीना|महिने|महिन्यांची|महिन्याची)/);
    if (m) { return parseInt(m[1], 10); }
    var toks = t.split(/[\s,।.]+/);
    for (var i = 0; i < toks.length - 1; i++) {
      if (NUMWORDS[toks[i]] && /^(mahine|mahina|month|months|महीने|महीना|महिने|महिन्यांची|महिन्याची)$/.test(toks[i + 1])) {
        return NUMWORDS[toks[i]];
      }
    }
    return null;
  }

  function parseSymptoms(text) {
    var t = " " + norm(text).toLowerCase() + " ";
    var out = [];
    Object.keys(SYMPTOMS).forEach(function (code) {
      var kws = SYMPTOMS[code];
      for (var k = 0; k < kws.length; k++) {
        var idx = t.indexOf(kws[k]);
        if (idx !== -1) {
          var tail = t.slice(idx + kws[k].length, idx + kws[k].length + 25);
          if (!NEG_WORDS.some(function (n) { return tail.indexOf(n) !== -1; })) {
            if (!(code === "headache" && out.indexOf("severe_headache") !== -1)) {
              out.push(code);
              break;
            }
          }
        }
      }
    });
    return out;
  }

  function parseName(text) {
    var t = norm(text);
    var words = t.split(/[\s,।.]+/).filter(Boolean);
    var out = [];
    for (var i = 0; i < words.length && out.length < 3; i++) {
      var lw = words[i].toLowerCase();
      if (NAME_STOP[lw] || NUMWORDS[lw] || /^\d/.test(lw)) { break; }
      out.push(words[i]);
    }
    return out.length ? out.join(" ") : null;
  }

  function checkRiskLocal(rec) {
    var s = rec.bp_systolic, d = rec.bp_diastolic, sy = rec.symptoms || [];
    var alerts = [], level = "green";
    if ((s >= 160 && d >= 110) || sy.indexOf("convulsions") >= 0 || sy.indexOf("bleeding") >= 0 ||
        sy.indexOf("reduced_baby_movement") >= 0 || sy.indexOf("severe_abdominal_pain") >= 0 ||
        sy.indexOf("water_break") >= 0 || sy.indexOf("severe_headache") >= 0 ||
        ((s >= 140 || d >= 90) && (sy.indexOf("headache") >= 0 || sy.indexOf("swelling") >= 0 || sy.indexOf("blurred_vision") >= 0))) {
      level = "red";
      alerts.push({ level: "red", message_hi: "ख़तरे का संकेत (Offline check)। कृपया तुरंत रेफ़रल करें।" });
    } else if ((s >= 140 || d >= 90) || sy.indexOf("fever") >= 0 || sy.indexOf("pallor") >= 0 || sy.indexOf("breathlessness") >= 0) {
      level = "yellow";
      alerts.push({ level: "yellow", message_hi: "ध्यान देने योग्य संकेत (Offline check)। ANM/डॉक्टर से जाँच कराएँ।" });
    } else if (s == null || d == null || rec.pregnancy_month == null) {
      level = "incomplete";
    }
    return { level: level, alerts: alerts };
  }

  root.AshaLocalParser = {
    parse: function (text) {
      var bp = parseBP(text);
      return {
        name: parseName(text),
        pregnancy_month: parseMonth(text),
        bp_systolic: bp ? bp[0] : null,
        bp_diastolic: bp ? bp[1] : null,
        bp_not_taken: /not taken|nahi liya|yaad nahi/i.test(text),
        symptoms: parseSymptoms(text),
        uncertain_fields: []
      };
    },
    checkRisk: checkRiskLocal
  };
})(typeof window !== "undefined" ? window : global);
