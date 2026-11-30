/* Browser-side deterministic fallback parser & risk checker for offline use.
   Mirrors backend/visit_parser.py and backend/risk.py across Hindi, Hinglish, Marathi, Bengali, Gujarati, and English. */
(function (root) {
  var DEV_MAP = {
    "०":"0","१":"1","२":"2","३":"3","४":"4","५":"5","६":"6","७":"7","८":"8","९":"9",
    "০":"0","১":"1","২":"2","৩":"3","৪":"4","৫":"5","৬":"6","৭":"7","৮":"8","৯":"9",
    "૦":"0","૧":"1","૨":"2","૩":"3","૪":"4","૫":"5","૬":"6","૭":"7","૮":"8","૯":"9"
  };
  var NUMWORDS = {
    ek:1, one:1, "एक":1, "এক":1, "એક":1,
    do:2, two:2, "दो":2, "दोन":2, "দুই":2, "બે":2,
    teen:3, three:3, "तीन":3, "তিন":3, "ત્રણ":3,
    char:4, chaar:4, four:4, "चार":4, "চার":4, "ચાર":4,
    panch:5, paanch:5, five:5, "पांच":5, "पाँच":5, "पाच":5, "পাঁচ":5, "પાંચ":5,
    chhe:6, chhah:6, chah:6, cheh:6, six:6, "छह":6, "छः":6, "छे":6, "सहा":6, "ছয়":6, "ছয়":6, "છ":6,
    saat:7, seven:7, "सात":7, "সাত":7, "સાત":7,
    aath:8, eight:8, "आठ":8, "আট":8, "આઠ":8,
    nau:9, nine:9, "नौ":9, "नऊ":9, "নয়":9, "নয়":9, "નવ":9
  };
  var SYMPTOMS = {
    swelling: ["swelling", "sujan", "soojan", "sujhan", "pair phool", "सूजन", "सुजले", "सूज", "पायावर सूज", "পা ফুলেছে", "ফোলা", "পা ফোলা", "સોજો", "પગમાં સોજો", "પગ પર સોજો"],
    severe_headache: ["severe headache", "tez sar dard", "tez sir dard", "तेज़ सिर दर्द", "तीव्र डोकेदुखी", "প্রচণ্ড মাথাব্যথা", "ખૂબ માથાનો દુખાવો"],
    headache: ["headache", "sar dard", "sir dard", "sar mein dard", "sir mein dard", "सिर दर्द", "सर दर्द", "सरदर्द", "डोकेदुखी", "डोकं दुख", "माथं दुख", "মাথাব্যথা", "মাথা ধরেছে", "માથાનો દુખાવો", "માથું દુખે"],
    blurred_vision: ["dhundhla", "dhundhli", "blurred", "blurry", "धुंधला", "धुंधली", "धुसर", "ঝাপসা", "ઝાંખું"],
    bleeding: ["bleeding", "blood aa", "khoon aa", "khoon beh", "ब्लीडिंग", "खून आ", "रक्तस्त्राव", "রক্তপাত", "રક્તસ્ત્રાવ"],
    fever: ["bukhar", "fever", "बुखार", "ताप", "জ্বর", "તાવ"],
    convulsions: ["daura", "daure", "fits", "convulsion", "दौरा", "दौरे", "झटके", "খিঁচুনি", "આંચકી"],
    reduced_baby_movement: ["kam hil", "hil nahi", "hilna band", "baby movement", "कम हिल", "बाळाची हालचाल कमी", "বাচ্চা কম নড়", "બાળક ઓછું હલ"],
    severe_abdominal_pain: ["pet mein dard", "pet me dard", "pet dard", "abdominal pain", "पेट में दर्द", "पोटात दुख", "পেটে ব্যথা", "પેટમાં દુખાવો"],
    water_break: ["paani nikal", "pani nikal", "paani toot", "water break", "पानी निकल", "पाणी गेले", "জল ভাঙা", "પાણી નીકળ"],
    breathlessness: ["saans phool", "saans fool", "breathless", "सांस फूल", "साँस फूल", "दम लाग", "শ্বাসকষ্ট", "શ્વાસ ચઢ"],
    pallor: ["peela", "peeli", "pale", "pallor", "पीला", "पीली", "फिकट", "ফ্যাকাশে", "ફીક્કું"],
    vomiting: ["vomit", "vomiting", "ulti", "ultiyan", "उल्टी", "उलटियां", "उलट्या", "বমি", "ઉલટી"],
    dizziness: ["chakkar", "chakar", "dizzy", "dizziness", "चक्कर", "भोवळ", "মাথা ঘোরা", "ચક્કર"]
  };
  var NONE_SYMPTOM_PHRASES = [
    "no symptom", "no symptoms", "none", "nothing", "normal", "all good", "all fine", "feeling fine",
    "koi lakshan nahi", "koi aur lakshan nahi", "no other symptom", "no other symptoms", "lakshan nahi", "koi pareshani nahi", "pareshani nahi", "koi takleef nahi", "takleef nahi",
    "koi dikat nahi", "koi dikkat nahi", "sab theek", "sab thik", "theek hai", "thik hai", "bilkul theek", "bilkul thik", "kuch nahi",
    "कोई लक्षण नहीं", "लक्षण नहीं", "कोई परेशानी नहीं", "परेशानी नहीं", "कोई तकलीफ नहीं", "तकलीफ नहीं", "सब ठीक", "कुछ नहीं", "सामान्य",
    "कोणतेही लक्षण नाही", "लक्षणे नाहीत", "काही त्रास नाही", "त्रास नाही", "सर्व ठीक", "काही नाही",
    "কোনো লক্ষণ নেই", "কোন লক্ষণ নেই", "লক্ষণ নেই", "কোনো সমস্যা নেই", "সব ঠিক", "কিছু নেই",
    "કોઈ લક્ષણ નથી", "લક્ષણ નથી", "કોઈ તકલીફ નથી", "બધું બરાબર", "કંઈ નથી"
  ];
  var NOT_ASSESSED_PHRASES = [
    "not assessed", "not asked", "not checked", "unknown", "dont know", "don't know",
    "pata nahi", "maloom nahi", "jaancha nahi", "check nahi kiya", "poochha nahi",
    "पता नहीं", "मालूम नहीं", "जांचा नहीं", "नहीं जांचा", "चेक नहीं किया",
    "माहित नाही", "तपासले नाही", "জানি না", "পরীক্ষা করা হয়নি", "ખબર નથી", "તપાસ્યું નથી"
  ];
  var NEG_WORDS = ["nahi", "nahin", "no ", "नहीं", "नही", "not ", "नाही", "না", "নয়", "নেই", "નથી", "ના"];
  var UNKNOWN_WORDS = ["pata nahi", "maloom nahi", "not sure", "पता नहीं", "माहित नाही", "জানি না", "ખબર નથી"];
  var PAST_WORDS = ["pehle", "pichli baar", "pichhle", "last time", "last visit", "earlier", "before", "previously", "पहले", "पिछली बार", "आधी", "আগে", "પહેલાં"];
  var NAME_STOP = {
    ko:1, ki:1, ka:1, ke:1, ne:1, hai:1, hain:1, he:1, "है":1, "हैं":1, "को":1, "की":1, "का":1, "के":1,
    pregnant:1, bp:1, "बीपी":1, "বিপি":1, "બીપી":1, garbhwati:1, "गर्भवती":1, ho:1, se:1, and:1, aur:1, "और":1, mahila:1, patient:1,
    is:1, was:1, are:1, has:1, have:1, had:1, she:1, her:1,
    "এর":1, "কে":1, "হয়েছে":1, "আছে":1, "গর্ভবতী":1, "છે":1, "ને":1, "ની":1, "સગર્ભા":1
  };

  function norm(s) {
    return String(s || "").replace(/[०-९০-৯૦-૯]/g, function (c) { return DEV_MAP[c] || c; }).replace(/\s+/g, " ").trim();
  }

  function wordsToBpDigits(text) {
    var t = norm(text).toLowerCase();
    var map = [
      [/(?:dedh\s+sau|डेढ़\s+सौ|डेड\s+सौ|देढ\s+सौ|didshe|दीडशे|dersho|দেড়শ|দেড়শো|dodhso|દોઢસો|દોઢ\s+સો)/g, "150"],
      [/(?:sawa\s+sau|सवा\s+सौ)/g, "125"],
      [/(?:do\s+sau|दो\s+सौ|two\s+hundred)/g, "200"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:pachpan|पचपन)/g, "155"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:pachas|पचास|pannas|पन्नास|পঞ্চাশ|પચાસ|fifty)/g, "150"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:paintalis|पैंतालीस)/g, "145"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:chalis|chaalis|चालीस|चाळीस|চল্লিশ|ચાલીસ|forty|fourty)/g, "140"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:paintees|पैंतीस)/g, "135"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:tees|तीस|তিরিশ|ત્રીસ|thirty)/g, "130"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:pachchees|पच्चीस)/g, "125"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:bees|बीस|वीस|কুড়ি|વીસ|twenty)/g, "120"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:das|दस|दहा|দশ|દસ|ten)/g, "110"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:saath|साठ|ষাট|સાઠ|sixty)/g, "160"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:sattar|सत्तर|সত্তর|સિત્તેર|seventy)/g, "170"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:assi|अस्सी|ऐंशी|আশি|એંસી|eighty)/g, "180"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(?:nabbe|नब्बे|navvad|नव्वद|নব্বই|નેવું|ninety)/g, "190"],
      [/(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|sau|सौ|shambhar|शंभर|একশো|એક\s+સો|સો)/g, "100"],
      [/(?:one\s+ninety)/g, "190"], [/(?:one\s+eighty)/g, "180"], [/(?:one\s+seventy)/g, "170"],
      [/(?:one\s+sixty)/g, "160"], [/(?:one\s+fifty)/g, "150"], [/(?:one\s+forty)/g, "140"],
      [/(?:one\s+thirty)/g, "130"], [/(?:one\s+twenty)/g, "120"], [/(?:one\s+ten)/g, "110"],
      [/(?:pachanve|पचानवे|ninety)/g, "95"], [/(?:nabbe|नब्बे|navvad|नव्वद|নব্বই|નેવું)/g, "90"],
      [/(?:pachasi|पचासी)/g, "85"], [/(?:assi|अस्सी|ऐंशी|আশি|એંસી|eighty)/g, "80"],
      [/(?:pachhattar|पचहत्तर)/g, "75"], [/(?:sattar|सत्तर|সত্তর|સિત્તેર|seventy)/g, "70"],
      [/(?:painsath|पैंसठ)/g, "65"], [/(?:saath|साठ|ষাট|સાઠ|sixty)/g, "60"],
      [/(?:pachas|पचास|pannas|पन्नास|পঞ্চাশ|પચાસ|fifty)/g, "50"],
      [/(?:chalis|chaalis|चालीस|चाळीस|চল্লিশ|ચાલીસ|forty|fourty)/g, "40"]
    ];
    map.forEach(function (pair) { t = t.replace(pair[0], pair[1]); });
    return t;
  }

  function parseBP(text) {
    var t = wordsToBpDigits(text);
    var readings = [], m;
    var re = /(\d{2,3})\s*(?:\/|\bby\b|\bbata\b|\bbate\b|\bbai\b|बाय|बै|बटा|बता|बटे|बट्टे|बाई|भागिले|ভাগ|বাই|ઓવર|બાય|બટા|ભાગ્યા|\bupon\b|\bover\b|[x×\-])\s*(\d{2,3})/g;
    while ((m = re.exec(t)) !== null) {
      var after = t.slice(m.index + m[0].length, m.index + m[0].length + 12);
      if (/^\s*(nahi|nahin|no\b|नहीं|नही|नाही|না|નથી)/.test(after)) { continue; }
      readings.push([parseInt(m[1], 10), parseInt(m[2], 10)]);
    }
    if (!readings.length) {
      var re2 = /(\d{2,3})\s*(?:,|\s+|\s+(?:aur|and|और|आणि|এবং|અને)\s+)\s*(\d{2,3})/g;
      while ((m = re2.exec(t)) !== null) {
        var s = parseInt(m[1], 10), d = parseInt(m[2], 10);
        if (s >= 70 && s <= 260 && d >= 40 && d <= 160 && d < s) {
          var after2 = t.slice(m.index + m[0].length, m.index + m[0].length + 18);
          if (!/^\s*(nahi|nahin|no\b|नहीं|नही|नाही|না|નથી|mahine|mahina|month|months|महीने|महीना|महिने|महिन्यांची|महिन्याची|মাস|মাসের|মাসে|મહિના|મહિનો|મહિને)/.test(after2)) {
            readings.push([s, d]);
          }
        }
      }
    }
    return readings.length ? readings[readings.length - 1] : null;
  }

  function parseMonth(text) {
    var t = norm(text).toLowerCase();
    var m = t.match(/(\d{1,2})(?:st|nd|rd|th|তম|મો)?\s*(?:mahine|mahina|month|months|महीने|महीना|महिने|महिन्यांची|महिन्याची|মাস|মাসের|মাসে|મહિના|મહિનો|મહિને)/);
    if (m) { return parseInt(m[1], 10); }
    var toks = t.split(/[\s,।.]+/);
    for (var i = 0; i < toks.length - 1; i++) {
      if (NUMWORDS[toks[i]] && /^(mahine|mahina|month|months|महीने|महीना|महिने|महिन्यांची|महिन्याची|মাস|মাসের|মাসে|મહિના|મહિનો|મહિને)$/.test(toks[i + 1])) {
        return NUMWORDS[toks[i]];
      }
    }
    return null;
  }

  function parseSymptoms(text) {
    var t = " " + norm(text).toLowerCase().replace(/khoon ki kami|खून की कमी/g, "") + " ";
    var out = [], neg = [], unk = [], past = [];
    Object.keys(SYMPTOMS).forEach(function (code) {
      var kws = SYMPTOMS[code];
      for (var k = 0; k < kws.length; k++) {
        var idx = t.indexOf(kws[k]);
        while (idx !== -1) {
          var tail = t.slice(idx + kws[k].length, idx + kws[k].length + 32).split(/[,.;।]/)[0];
          var headParts = t.slice(Math.max(0, idx - 18), idx).split(/[,.;।]/);
          var head = headParts[headParts.length - 1];
          if (UNKNOWN_WORDS.some(function (u) { return tail.indexOf(u) !== -1 || head.indexOf(u) !== -1; })) {
            if (unk.indexOf(code) === -1) { unk.push(code); }
          } else {
            var isNeg = NEG_WORDS.some(function (n) { return tail.indexOf(n) !== -1; }) || /(?:^|\s)(?:no|koi|बिना|bina)$/.test(head.trim());
            var isPast = PAST_WORDS.some(function (p) { return head.indexOf(p) !== -1; }) &&
              (isNeg || /(ab nahi|aaj nahi|अभी नहीं|आज नहीं|no longer|not now)/.test(t.slice(idx)) || (tail.indexOf("tha") !== -1 && tail.indexOf("abhi") === -1));
            if (isPast) {
              if (past.indexOf(code) === -1) { past.push(code); }
            } else if (!isNeg) {
              if (!(code === "headache" && out.indexOf("severe_headache") !== -1)) {
                if (out.indexOf(code) === -1) { out.push(code); }
              }
            } else {
              if (neg.indexOf(code) === -1) { neg.push(code); }
            }
          }
          idx = t.indexOf(kws[k], idx + 1);
        }
      }
    });
    return { present: out, negated: neg, unknown: unk, past: past };
  }

  function parseName(text) {
    var words = norm(text).split(/[\s,।.]+/);
    var out = [];
    for (var i = 0; i < words.length; i++) {
      var lw = words[i].toLowerCase();
      if (!lw) { continue; }
      if (NAME_STOP[lw] || NUMWORDS[lw] || /^\d/.test(lw) || /^(mahine|mahina|month|months|महीने|महिने|महिन्यांची|মাস|মাসের|મહિના)/.test(lw)) {
        break;
      }
      out.push(words[i]);
      if (out.length === 3) { break; }
    }
    return out.length ? out.join(" ") : null;
  }

  function checkRisk(rec) {
    var s = rec.bp_systolic, d = rec.bp_diastolic, sy = rec.symptoms || [];
    var has = function (k) { return sy.indexOf(k) !== -1; };
    if ((s >= 160 && d >= 110) || (s >= 140 && d >= 90 && (has("headache") || has("severe_headache") || has("blurred_vision") || has("swelling"))) ||
        has("convulsions") || has("bleeding") || has("reduced_baby_movement") || has("severe_abdominal_pain") || has("water_break") || has("severe_headache")) {
      return { level: "red", alerts: [{ rule_id: "OFFLINE", message_hi: "गंभीर संकेत — तुरंत जांच करवाएं।" }] };
    }
    if ((s >= 140 && d >= 90) || has("fever") || has("pallor") || has("breathlessness")) {
      return { level: "yellow", alerts: [{ rule_id: "OFFLINE", message_hi: "सावधानी — जल्द ANM से मिलवाएं।" }] };
    }
    if (s == null || d == null || rec.pregnancy_month == null) {
      return { level: "incomplete", alerts: [], incomplete_reason: "Required field missing." };
    }
    return { level: "green", alerts: [] };
  }

  function classifyConfirmation(text) {
    var tClean = norm(text).toLowerCase().replace(/[।.,!?'"";:()\-]+/g, " ").replace(/\s+/g, " ").trim();
    if (!tClean) { return "unknown"; }
    if (parseBP(text) || parseMonth(text) != null || parseSymptoms(text).present.length) {
      return "correction";
    }
    var yesList = ["haan ji", "ji haan", "haan", "han", "haa", "yes", "yeah", "yep", "sahi hai", "sahi", "theek hai", "theek", "confirm", "confirmed", "ok", "okay", "correct", "bilkul", "हाँ जी", "हां जी", "हाँ", "हां", "ठीक है", "ठीक", "सही है", "सही", "बिल्कुल", "होय", "हो", "बरोबर", "হ্যাঁ", "ঠিক আছে", "હા", "બરાબર"];
    var noList = ["nahi", "nahin", "no", "nope", "galat hai", "galat", "wrong", "नहीं", "नही", "गलत है", "गलत", "नाही", "चूक", "না", "ভুল", "નથી", "ના", "ખોટું"];
    var hasP = function (arr) {
      return arr.some(function (p) {
        return (" " + tClean + " ").indexOf(" " + p + " ") >= 0;
      });
    };
    var hasNo = hasP(noList);
    var hasYes = hasP(yesList);
    if (hasNo && !hasYes) { return "no"; }
    if (hasYes && !hasNo) { return "yes"; }
    if (hasNo) { return "no"; }
    if (hasYes) { return "yes"; }
    return "unknown";
  }

  function detectSymptomStatus(text, present, negated, isSymptomAnswer) {
    if (present && present.length) { return "reported"; }
    var low = " " + norm(text).toLowerCase().replace(/[।.,!?'"";:()\-]+/g, " ").replace(/\s+/g, " ").trim() + " ";
    if (NOT_ASSESSED_PHRASES.some(function (p) { return low.indexOf(" " + p + " ") !== -1; })) {
      return "unknown";
    }
    if (NONE_SYMPTOM_PHRASES.some(function (p) { return low.indexOf(" " + p + " ") !== -1; })) {
      return "none_confirmed";
    }
    if (isSymptomAnswer && (low.trim() === "no" || low.trim() === "nahi" || low.trim() === "nahin" || low.trim() === "नहीं" || low.trim() === "नाही" || low.trim() === "না" || low.trim() === "નથી" || low.trim() === "ના")) {
      return "none_confirmed";
    }
    if (negated && negated.length) {
      return isSymptomAnswer ? "none_confirmed" : "not_asked";
    }
    return "not_asked";
  }

  root.AshaLocalParser = {
    parse: function (text) {
      var bp = parseBP(text);
      var notTaken = /(?:nahi liya|not taken|not measured|yaad nahi|नहीं लिया|नाही घेतला|मोजले नाही|मोजला नाही|মাপা হয়নি|માપ્યું નથી)/i.test(norm(text));
      var syObj = parseSymptoms(text);
      var symStatus = detectSymptomStatus(text, syObj.present, syObj.negated, false);
      return {
        name: parseName(text),
        pregnancy_month: parseMonth(text),
        bp_systolic: bp ? bp[0] : null,
        bp_diastolic: bp ? bp[1] : null,
        bp_not_taken: notTaken,
        symptoms: syObj.present,
        negated_symptoms: syObj.negated,
        unknown_symptoms: syObj.unknown,
        uncertain_fields: syObj.unknown,
        symptom_status: symStatus,
        other_symptoms: null
      };
    },
    parseAnswer: function (field, text) {
      var patch = {};
      if (field === "name") {
        patch.name = parseName(text) || norm(text) || null;
      } else if (field === "pregnancy_month" || field === "month_invalid") {
        var m = parseMonth(text);
        if (m == null) {
          var num = norm(text).match(/\b(\d{1,2})\b/);
          if (num) { m = parseInt(num[1], 10); }
        }
        patch.pregnancy_month = m;
      } else if (field === "bp" || field === "bp_invalid") {
        if (/(?:nahi liya|not taken|not measured|yaad nahi|नहीं लिया|नाही घेतला|मोजले नाही|मोजला नाही|মাপা হয়নি|માપ્યું નથી)/i.test(norm(text))) {
          patch.bp_not_taken = true;
        } else {
          var bp = parseBP(text);
          if (bp) { patch.bp_systolic = bp[0]; patch.bp_diastolic = bp[1]; }
        }
      } else if (field === "symptoms") {
        var syObj = parseSymptoms(text);
        var st = detectSymptomStatus(text, syObj.present, syObj.negated, true);
        if (syObj.present.length) {
          patch.symptoms = syObj.present;
          patch.symptom_status = "reported";
        } else if (st === "none_confirmed" || st === "unknown") {
          patch.symptom_status = st;
        } else if (norm(text)) {
          patch.other_symptoms = norm(text);
          patch.symptom_status = "reported";
        }
        if (syObj.negated.length) { patch.negated_symptoms = syObj.negated; }
        if (syObj.unknown.length) { patch.unknown_symptoms = syObj.unknown; }
      }
      return patch;
    },
    checkRisk: checkRisk,
    classifyConfirmation: classifyConfirmation
  };
})(typeof window !== "undefined" ? window : global);
