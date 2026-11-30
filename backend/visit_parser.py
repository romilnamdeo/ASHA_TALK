"""Built-in deterministic multilingual rule-based parser for:
Hindi / Hinglish / Marathi / Bengali / Gujarati / English.
Works with NO API key. Also used as the fallback when the optional AI call fails."""
import re

_DEV = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯૦૧૨૩૪૫૬૭૮૯", "012345678901234567890123456789")

NUMWORDS = {
    "ek": 1, "one": 1, "एक": 1, "এক": 1, "એક": 1,
    "do": 2, "two": 2, "दो": 2, "दोन": 2, "দুই": 2, "બે": 2,
    "teen": 3, "three": 3, "तीन": 3, "তিন": 3, "ત્રણ": 3,
    "char": 4, "chaar": 4, "four": 4, "चार": 4, "চার": 4, "ચાર": 4,
    "panch": 5, "paanch": 5, "five": 5, "पांच": 5, "पाँच": 5, "पाच": 5, "পাঁচ": 5, "પાંચ": 5,
    "chhe": 6, "chhah": 6, "chah": 6, "cheh": 6, "six": 6, "छह": 6, "छः": 6, "छे": 6, "सहा": 6, "ছয়": 6, "ছয়": 6, "છ": 6,
    "saat": 7, "seven": 7, "सात": 7, "সাত": 7, "સાત": 7,
    "aath": 8, "eight": 8, "आठ": 8, "আট": 8, "આઠ": 8,
    "nau": 9, "nine": 9, "नौ": 9, "नऊ": 9, "নয়": 9, "নয়": 9, "નવ": 9,
}

# Spoken number-word dictionary for blood pressure conversion (60-260 range)
_TENS_AND_UNITS = {
    "zero": 0, "ten": 10, "das": 10, "दस": 10, "दहा": 10, "দশ": 10, "દસ": 10,
    "twenty": 20, "bees": 20, "बीस": 20, "वीस": 20, "কুড়ি": 20, "વીસ": 20,
    "thirty": 30, "tees": 30, "तीस": 30, "তিরিশ": 30, "ત્રીસ": 30,
    "forty": 40, "fourty": 40, "chalis": 40, "chaalis": 40, "चालीस": 40, "चाळीस": 40, "চল্লিশ": 40, "ચાલીસ": 40,
    "fifty": 50, "pachas": 50, "पचास": 50, "पन्नास": 50, "pannas": 50, "পঞ্চাশ": 50, "પચાસ": 50,
    "sixty": 60, "saath": 60, "साठ": 60, "ষাট": 60, "સાઠ": 60,
    "painsath": 65, "पैंसठ": 65,
    "seventy": 70, "sattar": 70, "सत्तर": 70, "সত্তর": 70, "સિત્તેર": 70,
    "pachhattar": 75, "पचहत्तर": 75,
    "eighty": 80, "assi": 80, "अस्सी": 80, "ऐंशी": 80, "আশি": 80, "એંસી": 80,
    "pachasi": 85, "पचासी": 85,
    "ninety": 90, "nabbe": 90, "नब्बे": 90, "नव्वद": 90, "navvad": 90, "নব্বই": 90, "નેવું": 90,
    "pachanve": 95, "पचानवे": 95,
    "one": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3,
    "four": 4, "char": 4, "five": 5, "panch": 5, "six": 6, "chhe": 6,
    "seven": 7, "saat": 7, "eight": 8, "aath": 8, "nine": 9, "nau": 9,
    "one ten": 110, "one twenty": 120, "one thirty": 130, "one forty": 140,
    "one fifty": 150, "one sixty": 160, "one seventy": 170, "one eighty": 180,
    "one ninety": 190, "two hundred": 200, "do sau": 200, "दो सौ": 200, "sawa sau": 125, "सवा सौ": 125,
    "one hundred": 100, "hundred": 100, "sau": 100, "ek sau": 100, "एक सौ": 100,
    "shambhar": 100, "शंभर": 100, "একশো": 100, "એક સો": 100, "સો": 100,
}

MONTH_WORDS = r"(?:mahine|mahina|mahinon|month|months|महीने|महीना|महिने|महिना|महिन्यांची|महिन्याची|मास|মাস|মাসের|মাসে|મહિના|મહિનો|મહિને)"
NEG_START = {"nahi", "nahin", "no", "nope", "sorry", "matlab", "नहीं", "नही", "अरे", "arre", "oh", "नाही", "না", "નથી"}
NAME_STOP = {
    "ko", "ki", "ka", "ke", "ne", "hai", "hain", "he", "है", "हैं", "को", "की", "का", "के", "ने",
    "आहे", "आहेत", "ची", "चा", "चे", "ला", "pregnant", "bp", "बीपी", "garbhwati", "गर्भवती",
    "गरोदर", "ho", "se", "and", "aur", "और", "आणि", "mahila", "patient", "aaj", "visit",
    "is", "was", "are", "has", "have", "had", "she", "her",
    "এর", "কে", "হয়েছে", "আছে", "গর্ভবতী", "বিপি", "মাসের", "মাস",
    "છે", "ને", "ની", "નું", "સગર્ભા", "ગર્ભવતી", "બીપી", "મહિના", "મહિનાની",
}

SYMPTOMS = {
    "swelling": [
        "swelling", "sujan", "soojan", "sujhan", "pair phool", "pairon mein sujan",
        "सूजन", "सुजले", "सूज", "पाय सुज", "पायावर सूज", "पैर फूल",
        "ফোলা", "পা ফোলা", "পা ফুলে", "পা ফুলেছে", "સોજો", "પગમાં સોજો", "પગ પર સોજો", "પગ સુજે",
    ],
    "severe_headache": [
        "severe headache", "tez sar dard", "tez sir dard", "bahut sar dard", "bahut sir dard",
        "तेज़ सिर दर्द", "तेज सिर दर्द", "तेज़ सर दर्द", "तीव्र डोकेदुखी", "खूप डोकेदुखी",
        "প্রচণ্ড মাথাব্যথা", "তীব্র মাথাব্যথা", "ખૂબ માથાનો દુખાવો", "તીવ્ર માથાનો દુખાવો",
    ],
    "headache": [
        "headache", "sar dard", "sir dard", "sar mein dard", "sir mein dard", "sar me dard",
        "sir me dard", "सिर दर्द", "सरदर्द", "सर दर्द", "सिर में दर्द", "सर में दर्द", "sardard",
        "डोकेदुखी", "डोकं दुख", "डोके दुखत", "माथं दुख", "মাথাব্যথা", "মাথা ব্যথা", "মাথা ধর", "মাথা ধরেছে", "માથાનો દુખાવો", "માથું દુખે",
    ],
    "blurred_vision": [
        "dhundhla", "dhundhli", "blurred", "blurry", "धुंधला", "धुंधली", "dhundh",
        "धुसर", "धूसर", "दिसत नाही", "ঝাপসা", "অস্পষ্ট", "ઝાંખું", "ધૂંધળું",
    ],
    "bleeding": [
        "bleeding", "blood aa", "khoon aa", "khoon beh", "ब्लीडिंग", "खून आ", "खून बह",
        "रक्तस्त्राव", "রক্তপাত", "রক্তক্ষরণ", "রক্ত বের", "રક્તસ્ત્રાવ", "લોહી નીકળ", "બ્લીડિંગ",
    ],
    "fever": ["bukhar", "fever", "बुखार", "ताप", "জ্বর", "તાવ"],
    "convulsions": ["daura", "daure", "fits", "convulsion", "दौरा", "दौरे", "झटके", "आकडी", "খিঁচুনি", "આંચકી", "ખેંચ"],
    "reduced_baby_movement": [
        "kam hil", "hil nahi", "hilna band", "baby movement", "kam move", "कम हिल",
        "हिल नहीं", "हिलना बंद", "बाळाची हालचाल कमी", "हालचाल कमी",
        "বাচ্চা কম নড়", "বাচ্চার নড়াচড়া কম", "બાળક ઓછું હલ", "હલનચલન ઓછું",
    ],
    "severe_abdominal_pain": [
        "pet mein dard", "pet me dard", "pet dard", "abdominal pain", "पेट में दर्द",
        "पेट दर्द", "पोटात दुख", "पोटात तीव्र दुख", "পেটে ব্যথা", "তীব্র পেট ব্যথা", "પેટમાં દુખાવો", "પેટ દુખે",
    ],
    "water_break": [
        "paani nikal", "pani nikal", "paani toot", "water break", "पानी निकल", "पानी की थैली",
        "पाणी गेले", "पाणी सुटले", "জল ভাঙা", "পানি ভেঙে", "પાણી નીકળ", "પાણીની કોથળી",
    ],
    "breathlessness": [
        "saans phool", "saans fool", "saans lene", "breathless", "सांस फूल", "साँस फूल",
        "दम लाग", "শ্বাসকষ্ট", "দম ফোলা", "શ્વાસ ચઢ", "શ્વાસ ફૂલ",
    ],
    "pallor": ["peela", "peeli", "pale", "pallor", "पीला", "पीली", "फिकट", "ফ্যাকাশে", "ફીક્કું", "પીળાશ"],
    "vomiting": ["vomiting", "vomit", "ulti", "ultiyan", "उल्टी", "उल्टियाँ", "ओकारी", "বমি", "ઊલટી"],
    "dizziness": ["dizziness", "dizzy", "chakkar", "चक्कर", "गरगर", "মাথা ঘোরা", "ચક્કર"],
}
NONE_SYMPTOM_PHRASES = (
    "no symptom", "no symptoms", "none", "nothing", "all normal", "sab theek", "sab thik",
    "कोई लक्षण नहीं",
    "koi lakshan nahi", "koi aur lakshan nahi", "no other symptom", "no other symptoms", "koi takleef nahi", "koi dikkat nahi", "koi pareshani nahi",
    "koi samasya nahi", "normal", "कोई लक्षण नहीं", "कोई और लक्षण नहीं", "कोई परेशानी नहीं", "कोई दिक्कत नहीं",
    "सब ठीक", "काही त्रास नाही", "सर्व ठीक", "कोणतीही लक्षणे नाहीत",
    "কোনো লক্ষণ নেই", "কোনো সমস্যা নেই", "সব ঠিক", "કોઈ લક્ષણ નથી", "કોઈ તકલીફ નથી", "બધું બરાબર",
)
NOT_ASSESSED_PHRASES = (
    "not assessed", "not asked", "unknown", "pata nahi", "maloom nahi", "yaad nahi",
    "jaanch nahi", "check nahi", "पता नहीं", "मालूम नहीं", "जांच नहीं",
    "माहित नाही", "तपासले नाही", "জানি না", "পরীক্ষা হয়নি", "ખબર નથી", "તપાસ્યું નથી",
)
NEG_WORDS = ("nahi", "nahin", "no ", "नहीं", "नही", "not ", "नाही", "না", "নয়", "নেই", "નથી", "ના")
UNKNOWN_WORDS = ("pata nahi", "maloom nahi", "not sure", "don't know", "dont know", "पता नहीं", "माहित नाही", "जानी ना", "জানি না", "ખબર નથી")
PAST_WORDS = ("pehle", "pichli baar", "pichhle", "last time", "last visit", "earlier", "before", "previously", "पहले", "पिछली बार", "आधी", "আগে", "પહેલાં")


def _norm(text):
    return re.sub(r"\s+", " ", (text or "").translate(_DEV)).strip()


def _words_to_bp_digits(text):
    """Convert common spoken English/Hindi/Marathi/Bengali/Gujarati BP phrases into digits."""
    t = _norm(text).lower()
    hundreds_map = [
        (r"(?:dedh\s+sau|डेढ़\s+सौ|डेड\s+सौ|देढ\s+सौ|didshe|दीडशे|dersho|দেড়শ|দেড়শো|dodhso|દોઢસો|દોઢ\s+સો)", "150"),
        (r"(?:sawa\s+sau|सवा\s+सौ)", "125"),
        (r"(?:do\s+sau|दो\s+सौ|two\s+hundred)", "200"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(pachpan|पचपन)", "155"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(pachas|पचास|pannas|पन्नास|পঞ্চাশ|પચાસ|fifty)", "150"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(paintalis|पैंतालीस)", "145"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(chalis|chaalis|चालीस|चाळीस|চল্লিশ|ચાલીસ|forty|fourty)", "140"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(paintees|पैंतीस)", "135"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(tees|तीस|তিরিশ|ત્રીસ|thirty)", "130"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(pachchees|पच्चीस)", "125"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(bees|बीस|वीस|কুড়ি|વીસ|twenty)", "120"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(das|दस|दहा|দশ|દસ|ten)", "110"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(saath|साठ|ষাট|સાઠ|sixty)", "160"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(sattar|सत्तर|সত্তর|સિત્તેર|seventy)", "170"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(assi|अस्सी|ऐंशी|আশি|એંસી|eighty)", "180"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|একশো|એક\s+સો)\s+(nabbe|नब्बे|navvad|नव्वद|নব্বই|નેવું|ninety)", "190"),
        (r"(?:ek\s+sau|एक\s+सौ|one\s+hundred|ekashe|एकशे|sau|सौ|shambhar|शंभर|একশো|એક\s+સો|સો)", "100"),
    ]
    for pat, rep in hundreds_map:
        t = re.sub(pat, rep, t)
    for phrase, val in sorted(_TENS_AND_UNITS.items(), key=lambda x: -len(x[0])):
        if val >= 20:
            t = re.sub(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", str(val), t)
    return t


def parse_bp(text):
    """Return (all readings, last reading). A reading is (sys, dia)."""
    t = _words_to_bp_digits(text)
    readings = []
    pat = r"(\d{2,3})\s*(?:/|\bby\b|\bbata\b|\bbate\b|\bbai\b|बाय|बै|बटा|बता|बटे|बट्टे|बाई|भागिले|ভাগ|বাই|ઓવર|બાય|બટા|ભાગ્યા|\bupon\b|\bover\b|[x×\-])\s*(\d{2,3})"
    for m in re.finditer(pat, t):
        after = t[m.end(): m.end() + 14]
        if re.match(r"\s*(nahi|nahin|no\b|नहीं|नही|नाही|না|નથી)", after):
            continue
        readings.append((int(m.group(1)), int(m.group(2))))
    if not readings:
        for m in re.finditer(r"(?:bp|बीपी|বিপি|બીપી)\D{0,12}?(\d{2,3})\s+(\d{2,3})", t):
            readings.append((int(m.group(1)), int(m.group(2))))
    if not readings:
        # Fallback for plausible BP pair separated by space/comma/and (e.g. '150 100', '150, 100', '150 और 100')
        for m in re.finditer(r"(\d{2,3})\s*(?:,|\s+|\s+(?:aur|and|और|आणि|এবং|અને)\s+)\s*(\d{2,3})", t):
            s, d = int(m.group(1)), int(m.group(2))
            if 70 <= s <= 260 and 40 <= d <= 160 and d < s:
                after = t[m.end(): m.end() + 18]
                if not re.match(r"\s*(?:nahi|nahin|no\b|नहीं|नही|नाही|না|નથી|" + MONTH_WORDS + ")", after):
                    readings.append((s, d))
    return readings, (readings[-1] if readings else None)


def parse_partial_bp(text):
    """Detect partial BP component corrections like 'upar wala 130' or 'neeche wala 80'."""
    t = _words_to_bp_digits(text)
    out = {}
    m_sys = re.search(r"(?:upar\s+wala|upper|systolic|ऊपर\s+वाला)\D{0,8}(\d{2,3})", t)
    if m_sys:
        out["bp_systolic"] = int(m_sys.group(1))
    m_dia = re.search(r"(?:neeche\s+wala|niche\s+wala|lower|diastolic|नीचे\s+वाला)\D{0,8}(\d{2,3})", t)
    if m_dia:
        out["bp_diastolic"] = int(m_dia.group(1))
    return out


def is_bp_not_taken(text):
    t = _norm(text).lower()
    return bool(re.search(
        r"(?:bp|बीपी|বিপি|બીપી)?\s*(?:nahi liya|nahin liya|not taken|not measured|yaad nahi|याद नहीं|नहीं लिया|नाही घेतला|मोजले नाही|मोजला नाही|মাপা হয়নি|নেওয়া হয়নি|માપ્યું નથી|લીધું નથી|skip|skipped)",
        t,
    ))


def parse_month(text):
    t = _norm(text).lower()
    found = None
    for m in re.finditer(r"(\d{1,2})(?:st|nd|rd|th|वां|वाँ|व्या|তম|મો)?\s*" + MONTH_WORDS, t):
        found = int(m.group(1))
    for m in re.finditer(r"([^\s,.]+)\s+" + MONTH_WORDS, t):
        if m.group(1) in NUMWORDS:
            found = NUMWORDS[m.group(1)]
    for m in re.finditer(r"(?:month|mahina|महीना|महिना|মাস|મહિનો)\s+(\d{1,2})\b", t):
        found = int(m.group(1))
    return found


def parse_symptoms_detailed(text):
    """Return (present, negated, unknown, past) symptom code lists."""
    t = " " + _norm(text).lower().replace("khoon ki kami", "").replace("खून की कमी", "") + " "
    present, negated, unknown, past = [], [], [], []
    for code, kws in SYMPTOMS.items():
        for kw in kws:
            i = t.find(kw)
            while i != -1:
                tail = re.split(r"[,.;।]", t[i + len(kw): i + len(kw) + 32])[0]
                head = re.split(r"[,.;।]", t[max(0, i - 18): i])[-1]
                window = head + " " + tail
                is_unk = any(w in tail or w in head for w in UNKNOWN_WORDS)
                is_neg = any(w in tail for w in NEG_WORDS) or head.strip().endswith(("no", "koi", "बिना", "bina"))
                is_past = any(w in head for w in PAST_WORDS) and (
                    any(x in t[i:] for x in ("ab nahi", "aaj nahi", "अभी नहीं", "आज नहीं", "no longer", "not now", "aaj theek"))
                    or is_neg
                    or ("tha" in tail and "abhi" not in tail and "still" not in tail)
                )
                if is_unk:
                    if code not in unknown:
                        unknown.append(code)
                elif is_past:
                    if code not in past:
                        past.append(code)
                elif is_neg:
                    if code not in negated:
                        negated.append(code)
                else:
                    if not (code == "headache" and "severe_headache" in present):
                        if code not in present:
                            present.append(code)
                i = t.find(kw, i + 1)
    return present, negated, unknown, past


def parse_symptoms(text):
    present, _, _, _ = parse_symptoms_detailed(text)
    return present


def _fmt_name(n):
    n = n.strip()
    return n.title() if re.match(r"^[A-Za-z .'-]+$", n) else n


def parse_candidate_names(text):
    """Detect if two distinct names appear like 'Sunita ya Meena'."""
    t = _norm(text)
    m = re.match(r"^\s*([A-Za-z\u0900-\u0CFF]+)\s+(?:ya|or|या|किंवा|বা|અથવા)\s+([A-Za-z\u0900-\u0CFF]+)\b", t, re.I)
    if m:
        n1, n2 = _fmt_name(m.group(1)), _fmt_name(m.group(2))
        if n1.lower() not in NAME_STOP and n2.lower() not in NAME_STOP and n1.lower() != n2.lower():
            return [n1, n2]
    return []


def parse_name(text):
    t = _norm(text)
    if parse_candidate_names(t):
        return None
    m = re.search(r"(?:naam|name|नाम|नाव|নাম|નામ)\s+([^\s,।.]+(?:\s+(?:devi|bai|देवी|बाई|দেবী|બેન))?)", t, re.I)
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


def detect_symptom_status(text, present=None, negated=None, unknown=None, answering_symptoms=False, other_symptoms=None):
    t = _norm(text).lower()
    if present or other_symptoms:
        return "reported"
    if any(p in t for p in NOT_ASSESSED_PHRASES) or unknown:
        return "unknown"
    if any(p in t for p in NONE_SYMPTOM_PHRASES):
        return "none_confirmed"
    if answering_symptoms:
        if negated:
            return "none_confirmed"
        cls = classify_confirmation(text)
        if cls == "no":
            return "none_confirmed"
    return "not_asked"


def parse_visit(text):
    readings, bp = parse_bp(text)
    partial_bp = parse_partial_bp(text) if not bp else {}
    iron, tt = parse_extra(text)
    month = parse_month(text)
    cands = parse_candidate_names(text)
    name = parse_name(text)
    bp_skipped = is_bp_not_taken(text)
    present, negated, unknown, past = parse_symptoms_detailed(text)
    sym_status = detect_symptom_status(text, present=present, negated=negated, unknown=unknown)

    missing = []
    if not name:
        missing.append("name")
    if month is None:
        missing.append("pregnancy_month")
    if not bp and not bp_skipped:
        missing.append("bp")
    if sym_status == "not_asked":
        missing.append("symptoms")

    uncertain = list(unknown)
    if cands:
        uncertain.append("name")

    return {
        "name": name,
        "candidate_names": cands,
        "pregnancy_month": month,
        "bp_systolic": bp[0] if bp else partial_bp.get("bp_systolic"),
        "bp_diastolic": bp[1] if bp else partial_bp.get("bp_diastolic"),
        "bp_not_taken": bp_skipped,
        "symptoms": present,
        "symptom_status": sym_status,
        "negated_symptoms": negated,
        "unknown_symptoms": unknown,
        "past_symptoms": past,
        "iron_tablets": iron,
        "tt_injection": tt,
        "address": parse_address(text),
        "bp_readings_heard": len(readings),
        "bp_changed": len(set(readings)) > 1,
        "missing_fields": missing,
        "uncertain_fields": uncertain,
        "correction_details": (
            "Multiple BP values heard; using last reading %s/%s" % (bp[0], bp[1])
            if len(set(readings)) > 1 and bp
            else None
        ),
    }


def parse_answer(field, text):
    """Targeted parse for a clarification answer (also captures any co-mentioned symptoms/address)."""
    t = _norm(text)
    out = {}
    present, negated, unknown, past = parse_symptoms_detailed(t)
    if present:
        out["symptoms"] = present
        out["symptom_status"] = "reported"
    if negated:
        out["negated_symptoms"] = negated
    if unknown:
        out["unknown_symptoms"] = unknown
    addr = parse_address(t)
    if addr:
        out["address"] = addr
    if field == "symptoms":
        st = detect_symptom_status(t, present=present, negated=negated, unknown=unknown, answering_symptoms=True)
        if st == "not_asked" and len(t) >= 2:
            # Preserve unrecognized free-text symptom observation
            out["other_symptoms"] = t
            out["symptom_status"] = "reported"
        else:
            out["symptom_status"] = st
        return out
    if field == "name":
        words = [w for w in re.split(r"[\s,।.]+", t) if w and w.lower() not in NEG_START | NAME_STOP]
        if words:
            out["name"] = _fmt_name(" ".join(words[:3]))
        return out
    if field == "pregnancy_month":
        m = re.search(r"\b(\d{1,2})\b", t)
        if m:
            out["pregnancy_month"] = int(m.group(1))
            return out
        for w in re.split(r"[\s,।.]+", t.lower()):
            if w in NUMWORDS:
                out["pregnancy_month"] = NUMWORDS[w]
                return out
        return out
    if field == "bp":
        if is_bp_not_taken(t):
            out.update({"bp_not_taken": True, "bp_systolic": None, "bp_diastolic": None})
            return out
        _, bp = parse_bp(t)
        if bp:
            out.update({"bp_systolic": bp[0], "bp_diastolic": bp[1], "bp_not_taken": False})
            return out
        part = parse_partial_bp(t)
        if part:
            out.update(part)
            return out
        t_digits = _words_to_bp_digits(t)
        nums = re.findall(r"\b(\d{2,3})\b", t_digits)
        if len(nums) >= 2:
            out.update({"bp_systolic": int(nums[0]), "bp_diastolic": int(nums[1]), "bp_not_taken": False})
            return out
    return out


YES = (
    "haan ji", "ji haan", "haan", "han", "haa", "yes", "yeah", "yep",
    "sahi hai", "sahi", "theek hai", "theek", "thik hai", "thik",
    "confirm", "confirmed", "ok", "okay", "correct", "bilkul",
    "हाँ जी", "हां जी", "हाँ", "हां", "हा", "ठीक है", "ठीक", "सही है", "सही", "बिल्कुल",
    "होय", "हो", "बरोबर", "হ্যাঁ", "ঠিক আছে", "હા", "બરાબર",
)
NO = (
    "nahi", "nahin", "no", "nope", "galat hai", "galat", "wrong",
    "correct karo", "change karo", "badlo",
    "नहीं", "नही", "गलत है", "गलत", "ग़लत",
    "नाही", "चूक", "না", "ভুল", "નથી", "ના", "ખોટું",
)


def _has_phrase(t_clean, phrases):
    for p in phrases:
        if re.search(r"(?:^|\s)" + re.escape(p) + r"(?:\s|$)", t_clean):
            return True
    return False


def classify_confirmation(text):
    t_raw = _norm(text).lower()
    t_clean = re.sub(r"[।.,!?'\";:()\-]+", " ", t_raw)
    t_clean = re.sub(r"\s+", " ", t_clean).strip()
    if not t_clean:
        return "unknown"
    if parse_bp(t_raw)[1] or parse_partial_bp(t_raw) or parse_month(t_raw) is not None or parse_symptoms(t_raw):
        return "correction"
    # Ignore "koi dikkat nahi" / "no problem" when paired with confirmation
    t_no_check = re.sub(r"\b(?:koi\s+(?:dikkat|pareshani|problem)\s+nahi|no\s+problem)\b", " ", t_clean).strip()
    has_no = _has_phrase(t_no_check, NO)
    has_yes = _has_phrase(t_clean, YES)
    if has_no and not has_yes:
        return "no"
    if has_yes and not has_no:
        return "yes"
    if has_no:
        return "no"
    if has_yes:
        return "yes"
    return "unknown"


def parse_address(text):
    """Extract explicit residential address fields without guessing missing parts."""
    t = _norm(text)
    out = {}
    m_v = re.search(r"\b([A-Za-z\u0900-\u0CFF][A-Za-z\u0900-\u0CFF\s]{1,28}?)\s+(?:gaon|gaav|village|gram|गाँव|गांव|ग्राम)\b", t, re.I)
    if not m_v:
        m_v = re.search(r"\b(?:village|gaon|ग्राम|गाँव)\s*[:\-]?\s*([A-Za-z\u0900-\u0CFF]+)", t, re.I)
    if m_v:
        cand = m_v.group(1).strip().split()[-1]
        if cand.lower() not in NAME_STOP:
            out["village"] = _fmt_name(cand)
    m_b = re.search(r"\b([A-Za-z\u0900-\u0CFF][A-Za-z\u0900-\u0CFF\s]{1,28}?)\s+(?:block|tehsil|taluka|ब्लॉक|प्रखंड)\b", t, re.I)
    if not m_b:
        m_b = re.search(r"\b(?:block|ब्लॉक)\s*[:\-]?\s*([A-Za-z\u0900-\u0CFF]+)", t, re.I)
    if m_b:
        out["block"] = _fmt_name(m_b.group(1).strip().split()[-1])
    m_d = re.search(r"\b([A-Za-z\u0900-\u0CFF][A-Za-z\u0900-\u0CFF\s]{1,28}?)\s+(?:district|zila|jila|जिला)\b", t, re.I)
    if not m_d:
        m_d = re.search(r"\b(?:district|zila|jila|जिला)\s*[:\-]?\s*([A-Za-z\u0900-\u0CFF]+)", t, re.I)
    if m_d:
        out["district"] = _fmt_name(m_d.group(1).strip().split()[-1])
    m_s = re.search(r"\b(Madhya Pradesh|Uttar Pradesh|Maharashtra|Gujarat|West Bengal|Bihar|Rajasthan|Odisha|Karnataka|Tamil Nadu|Kerala|Assam)\b", t, re.I)
    if m_s:
        out["state"] = m_s.group(1).title()
    m_l = re.search(r"(?:near|opposite|ke paas|ke samne|पाशी|जवळ|के पास)\s+([A-Za-z0-9\u0900-\u0CFF\s]{2,40}?)(?=[,।.]|$)", t, re.I)
    if not m_l:
        m_l = re.search(r"([A-Za-z0-9\u0900-\u0CFF\s]{2,40}?)\s+(?:ke paas|ke samne|के पास|जवळ)\b", t, re.I)
    if m_l:
        out["landmark"] = m_l.group(1).strip(" ,।.")
    m_h = re.search(r"\b(?:house\s*(?:no|number|#)|makan\s*(?:no|number)|मकान\s*नंबर)\s*[:\-]?\s*([A-Za-z0-9\-\/]+)", t, re.I)
    if m_h:
        out["house_no"] = m_h.group(1).strip()
    return out
