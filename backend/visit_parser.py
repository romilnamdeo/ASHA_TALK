"""Built-in deterministic multilingual rule-based parser for Hindi / Hinglish / Marathi / English.
Works with NO API key. Also used as the fallback when the optional AI call fails."""
import re

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")

NUMWORDS = {
    "ek": 1, "one": 1, "एक": 1,
    "do": 2, "two": 2, "दो": 2, "दोन": 2,
    "teen": 3, "three": 3, "तीन": 3,
    "char": 4, "chaar": 4, "four": 4, "चार": 4,
    "panch": 5, "paanch": 5, "five": 5, "पांच": 5, "पाँच": 5, "पाच": 5,
    "chhe": 6, "chhah": 6, "chah": 6, "cheh": 6, "six": 6, "छह": 6, "छः": 6, "छे": 6, "सहा": 6,
    "saat": 7, "seven": 7, "सात": 7,
    "aath": 8, "eight": 8, "आठ": 8,
    "nau": 9, "nine": 9, "नौ": 9, "नऊ": 9,
}

# Spoken number-word dictionary for blood pressure conversion (60-260 range)
_TENS_AND_UNITS = {
    "zero": 0, "ten": 10, "das": 10, "दस": 10, "दहा": 10,
    "twenty": 20, "bees": 20, "बीस": 20, "वीस": 20,
    "thirty": 30, "tees": 30, "तीस": 30,
    "forty": 40, "fourty": 40, "chalis": 40, "chaalis": 40, "चालीस": 40, "चाळीस": 40,
    "fifty": 50, "pachas": 50, "पचास": 50, "पन्नास": 50, "pannas": 50,
    "sixty": 60, "saath": 60, "साठ": 60,
    "seventy": 70, "sattar": 70, "सत्तर": 70,
    "eighty": 80, "assi": 80, "अस्सी": 80, "ऐंशी": 80,
    "ninety": 90, "nabbe": 90, "नब्बे": 90, "नव्वद": 90, "navvad": 90,
    "one": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3,
    "four": 4, "char": 4, "five": 5, "panch": 5, "six": 6, "chhe": 6,
    "seven": 7, "saat": 7, "eight": 8, "aath": 8, "nine": 9, "nau": 9,
    "one ten": 110, "one twenty": 120, "one thirty": 130, "one forty": 140,
    "one fifty": 150, "one sixty": 160, "one seventy": 170, "one eighty": 180,
    "one ninety": 190, "two hundred": 200,
    "one hundred": 100, "hundred": 100, "sau": 100, "ek sau": 100, "एक सौ": 100,
    "shambhar": 100, "शंभर": 100,
}

MONTH_WORDS = r"(?:mahine|mahina|mahinon|month|months|महीने|महीना|महिने|महिना|महिन्यांची|महिन्याची|मास)"
NEG_START = {"nahi", "nahin", "no", "nope", "sorry", "matlab", "नहीं", "नही", "अरे", "arre", "oh", "नाही"}
NAME_STOP = {
    "ko", "ki", "ka", "ke", "ne", "hai", "hain", "he", "है", "हैं", "को", "की", "का", "के", "ने",
    "आहे", "आहेत", "ची", "चा", "चे", "ला", "pregnant", "bp", "बीपी", "garbhwati", "गर्भवती",
    "गरोदर", "ho", "se", "and", "aur", "और", "आणि", "mahila", "patient", "aaj", "visit",
    "is", "was", "are", "has", "have", "had", "she", "her",
}

SYMPTOMS = {
    "swelling": [
        "swelling", "sujan", "soojan", "sujhan", "सूजन", "सुजले", "सूज", "पाय सुज",
    ],
    "severe_headache": [
        "severe headache", "tez sar dard", "tez sir dard", "bahut sar dard", "bahut sir dard",
        "तेज़ सिर दर्द", "तेज सिर दर्द", "तेज़ सर दर्द", "तीव्र डोकेदुखी", "खूप डोकेदुखी",
    ],
    "headache": [
        "headache", "sar dard", "sir dard", "sar mein dard", "sir mein dard", "sar me dard",
        "sir me dard", "सिर दर्द", "सरदर्द", "सर दर्द", "सिर में दर्द", "सर में दर्द", "sardard",
        "डोकेदुखी", "डोकं दुख",
    ],
    "blurred_vision": [
        "dhundhla", "dhundhli", "blurred", "blurry", "धुंधला", "धुंधली", "dhundh",
        "धुसर", "धूसर", "दिसत नाही",
    ],
    "bleeding": [
        "bleeding", "blood aa", "khoon aa", "khoon beh", "ब्लीडिंग", "खून आ", "खून बह",
        "रक्तस्त्राव",
    ],
    "fever": ["bukhar", "fever", "बुखार", "ताप"],
    "convulsions": ["daura", "daure", "fits", "convulsion", "दौरा", "दौरे", "झटके", "आकडी"],
    "reduced_baby_movement": [
        "kam hil", "hil nahi", "hilna band", "baby movement", "kam move", "कम हिल",
        "हिल नहीं", "हिलना बंद", "बाळाची हालचाल कमी", "हालचाल कमी",
    ],
    "severe_abdominal_pain": [
        "pet mein dard", "pet me dard", "pet dard", "abdominal pain", "पेट में दर्द",
        "पेट दर्द", "पोटात दुख", "पोटात तीव्र दुख",
    ],
    "water_break": [
        "paani nikal", "pani nikal", "paani toot", "water break", "पानी निकल", "पानी की थैली",
        "पाणी गेले", "पाणी सुटले",
    ],
    "breathlessness": [
        "saans phool", "saans fool", "saans lene", "breathless", "सांस फूल", "साँस फूल",
        "दम लाग",
    ],
    "pallor": ["peela", "peeli", "pale", "pallor", "पीला", "पीली", "फिकट"],
}
NEG_WORDS = ("nahi", "nahin", "no ", "नहीं", "नही", "not ", "नाही")


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").translate(_DEV)).strip()


def _words_to_bp_digits(text):
    """Convert common spoken English/Hindi/Marathi BP number phrases into digits before regex BP parsing."""
    t = _norm(text).lower()
    # Handle "ek sau pachas" / "one hundred fifty" / "ekashe pannas"
    hundreds_map = [
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(pachas|पचास|pannas|पन्नास|fifty)\b", "150"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(chalis|chaalis|चालीस|चाळीस|forty|fourty)\b", "140"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(tees|तीस|thirty)\b", "130"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(bees|बीस|वीस|twenty)\b", "120"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(das|दस|दहा|ten)\b", "110"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(saath|साठ|sixty)\b", "160"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(sattar|सत्तर|seventy)\b", "170"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(assi|अस्सी|eighty)\b", "180"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे)\s+(nabbe|नब्बे|navvad|नव्वद|ninety)\b", "190"),
        (r"\b(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|sau|सौ|shambhar|शंभर)\b", "100"),
    ]
    for pat, rep in hundreds_map:
        t = re.sub(pat, rep, t)
    # Handle "one fifty", "one forty", etc.
    for phrase, val in sorted(_TENS_AND_UNITS.items(), key=lambda x: -len(x[0])):
        if val >= 20:
            t = re.sub(r"\b" + re.escape(phrase) + r"\b", str(val), t)
    return t


def parse_bp(text):
    """Return (all readings, last reading). A reading is (sys, dia)."""
    t = _words_to_bp_digits(text)
    readings = []
    pat = r"(\d{2,3})\s*(?:/|\bby\b|बाय|बै|\bupon\b|\bover\b|-)\s*(\d{2,3})"
    for m in re.finditer(pat, t):
        after = t[m.end(): m.end() + 12]
        if re.match(r"\s*(nahi|nahin|no\b|नहीं|नही|नाही)", after):
            continue
        readings.append((int(m.group(1)), int(m.group(2))))
    if not readings:
        for m in re.finditer(r"(?:bp|बीपी)\D{0,12}?(\d{2,3})\s+(\d{2,3})", t):
            readings.append((int(m.group(1)), int(m.group(2))))
    return readings, (readings[-1] if readings else None)


def is_bp_not_taken(text):
    t = _norm(text).lower()
    return bool(re.search(
        r"(?:bp|बीपी)?\s*(?:nahi liya|nahin liya|not taken|yaad nahi|याद नहीं|नहीं लिया|नाही घेतला|skip|skipped)",
        t,
    ))


def parse_month(text):
    t = _norm(text).lower()
    found = None
    for m in re.finditer(r"(\d{1,2})(?:st|nd|rd|th|वां|वाँ|व्या)?\s*" + MONTH_WORDS, t):
        found = int(m.group(1))
    for m in re.finditer(r"([^\s,.]+)\s+" + MONTH_WORDS, t):
        if m.group(1) in NUMWORDS:
            found = NUMWORDS[m.group(1)]
    for m in re.finditer(r"(?:month|mahina|महीना|महिना)\s+(\d{1,2})\b", t):
        found = int(m.group(1))
    return found


def parse_symptoms(text):
    t = " " + _norm(text).lower().replace("khoon ki kami", "").replace("खून की कमी", "") + " "
    out = []
    for code, kws in SYMPTOMS.items():
        # Avoid matching plain headache if severe_headache already matched at same spot
        for kw in kws:
            i = t.find(kw)
            while i != -1:
                tail = re.split(r"[,.;।]", t[i + len(kw): i + len(kw) + 25])[0]
                head = re.split(r"[,.;।]", t[max(0, i - 14): i])[-1]
                negated = any(w in tail for w in NEG_WORDS) or head.strip().endswith(("no", "koi", "बिना", "bina"))
                if not negated:
                    if code == "headache" and "severe_headache" in out:
                        break
                    out.append(code)
                    break
                i = t.find(kw, i + 1)
            if code in out:
                break
    return out


def _fmt_name(n):
    n = n.strip()
    return n.title() if re.match(r"^[A-Za-z .'-]+$", n) else n


def parse_name(text):
    t = _norm(text)
    m = re.search(r"(?:naam|name|नाम|नाव)\s+([^\s,।.]+(?:\s+(?:devi|bai|देवी|बाई))?)", t, re.I)
    if m:
        return _fmt_name(m.group(1))
    toks = []
    for s in re.split(r"[,।.;]", t):
        words = s.split()
        while words and words[0].lower() in NEG_START:
            words.pop(0)
        if words:
            toks = words
            break
    name = []
    for w in toks:
        lw = w.lower()
        if lw in NAME_STOP or lw in NUMWORDS or re.match(r"^\d", lw) or lw in NEG_START or re.match(MONTH_WORDS, lw):
            break
        name.append(w)
        if len(name) == 3:
            break
    return _fmt_name(" ".join(name)) if name else None


def parse_extra(text):
    t = _norm(text).lower()
    iron = True if re.search(r"\b(iron|tablet|tablets|goli|folic)\b", t) else None
    tt = True if re.search(r"\btt\b.*(inject|laga)|inject.*\btt\b", t) else None
    return iron, tt


def parse_visit(text):
    readings, bp = parse_bp(text)
    iron, tt = parse_extra(text)
    month = parse_month(text)
    name = parse_name(text)
    bp_skipped = is_bp_not_taken(text)
    missing = []
    if not name:
        missing.append("name")
    if month is None:
        missing.append("pregnancy_month")
    if not bp and not bp_skipped:
        missing.append("bp")
    return {
        "name": name,
        "pregnancy_month": month,
        "bp_systolic": bp[0] if bp else None,
        "bp_diastolic": bp[1] if bp else None,
        "bp_not_taken": bp_skipped,
        "symptoms": parse_symptoms(text),
        "iron_tablets": iron,
        "tt_injection": tt,
        "bp_readings_heard": len(readings),
        "bp_changed": len(set(readings)) > 1,
        "missing_fields": missing,
        "uncertain_fields": [],
        "correction_details": (
            "Multiple BP values heard; using last reading %s/%s" % (bp[0], bp[1])
            if len(set(readings)) > 1 and bp
            else None
        ),
    }


def parse_answer(field, text):
    """Targeted parse for a clarification answer."""
    t = _norm(text)
    if field == "name":
        words = [w for w in re.split(r"[\s,।.]+", t) if w and w.lower() not in NEG_START | NAME_STOP]
        return {"name": _fmt_name(" ".join(words[:3]))} if words else {}
    if field == "pregnancy_month":
        m = re.search(r"\b(\d{1,2})\b", t)
        if m:
            return {"pregnancy_month": int(m.group(1))}
        for w in re.split(r"[\s,।.]+", t.lower()):
            if w in NUMWORDS:
                return {"pregnancy_month": NUMWORDS[w]}
        return {}
    if field == "bp":
        if is_bp_not_taken(t):
            return {"bp_not_taken": True, "bp_systolic": None, "bp_diastolic": None}
        _, bp = parse_bp(t)
        if bp:
            return {"bp_systolic": bp[0], "bp_diastolic": bp[1], "bp_not_taken": False}
        t_digits = _words_to_bp_digits(t)
        nums = re.findall(r"\b(\d{2,3})\b", t_digits)
        if len(nums) >= 2:
            return {"bp_systolic": int(nums[0]), "bp_diastolic": int(nums[1]), "bp_not_taken": False}
    return {}


YES = ("haan", "han ", "haa", "yes", "sahi", "theek", "ठीक", "सही", "हाँ", "हां", "हा ", "ok", "okay", "correct", "bilkul", "हो", "बरोबर")
NO = ("nahi", "nahin", "no", "galat", "wrong", "नहीं", "नही", "गलत", "ग़लत", "नाही", "चूक")


def classify_confirmation(text):
    t = " " + _norm(text).lower() + " "
    if parse_bp(t)[1] or parse_month(t) is not None or parse_symptoms(t):
        return "correction"
    if any(w in t for w in NO):
        return "no"
    if any(w in t for w in YES):
        return "yes"
    return "unknown"
