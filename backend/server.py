"""ASHA Talk: standard-library-only REST & static server (no pip install needed).
Starts without any API key. Uses SQLite for persistent storage."""
import datetime as dt
import json
import mimetypes
import os
import re
import secrets
import sys
import tempfile
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analytics
import audit
import auth
import consent
import db
import llm
import notifications
import referral
import speech_provider
import visit_parser as vp
from risk import DISCLAIMER, REVIEW_STATUS, RULE_VERSION, RULES, SYMPTOM_CODES, check_risk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONT = os.environ.get("ASHA_FRONTEND_DIR") or os.path.join(ROOT, "frontend")
DATA = os.environ.get("ASHA_DATA_DIR") or os.path.join(ROOT, "data")
MAX_BODY_BYTES = 1024 * 1024  # 1 MB request-size limit

with open(os.path.join(DATA, "followup.json"), encoding="utf-8") as _f:
    NEXT_DAYS = json.load(_f)["days_until_next_visit"]

SYM_HI = {
    "swelling": "सूजन",
    "headache": "सिर दर्द",
    "severe_headache": "तेज़ सिर दर्द",
    "blurred_vision": "धुंधला दिखना",
    "bleeding": "ब्लीडिंग",
    "fever": "बुखार",
    "convulsions": "दौरे",
    "reduced_baby_movement": "बच्चा कम हिल रहा",
    "severe_abdominal_pain": "तेज़ पेट दर्द",
    "water_break": "पानी की थैली फटी",
    "breathlessness": "साँस फूलना",
    "pallor": "पीलापन",
}

SYM_MR = {
    "swelling": "सूज",
    "headache": "डोकेदुखी",
    "severe_headache": "तीव्र डोकेदुखी",
    "blurred_vision": "धूसर दिसणे",
    "bleeding": "रक्तस्त्राव",
    "fever": "ताप",
    "convulsions": "झटके",
    "reduced_baby_movement": "बाळाची हालचाल कमी",
    "severe_abdominal_pain": "तीव्र पोटदुखी",
    "water_break": "पाणी गेले",
    "breathlessness": "दम लागणे",
    "pallor": "फिकटपणा",
}

SYM_BN = {
    "swelling": "পা ফোলা",
    "headache": "মাথাব্যথা",
    "severe_headache": "প্রচণ্ড মাথাব্যথা",
    "blurred_vision": "ঝাপসা দেখা",
    "bleeding": "রক্তপাত",
    "fever": "জ্বর",
    "convulsions": "খিঁচুনি",
    "reduced_baby_movement": "বাচ্চার নড়াচড়া কম",
    "severe_abdominal_pain": "তীব্র পেট ব্যথা",
    "water_break": "জল ভাঙা",
    "breathlessness": "শ্বাসকষ্ট",
    "pallor": "ফ্যাকাশে ভাব",
}

SYM_GU = {
    "swelling": "સોજો",
    "headache": "માથાનો દુખાવો",
    "severe_headache": "તીવ્ર માથાનો દુખાવો",
    "blurred_vision": "ઝાંખું દેખાવું",
    "bleeding": "રક્તસ્ત્રાવ",
    "fever": "તાવ",
    "convulsions": "આંચકી",
    "reduced_baby_movement": "બાળકનું હલનચલન ઓછું",
    "severe_abdominal_pain": "પેટમાં તીવ્ર દુખાવો",
    "water_break": "પાણી નીકળવું",
    "breathlessness": "શ્વાસ ચઢવો",
    "pallor": "ફીક્કાશ",
}

QUESTIONS = {
    "name": (
        "महिला का नाम क्या है?",
        "What is the patient's name?",
        "Mahila ka naam kya hai?",
        "रुग्णाचे नाव काय आहे?",
        "রোগীর নাম কী?",
        "દર્દીનું નામ શું છે?",
    ),
    "pregnancy_month": (
        "कितने महीने की गर्भवती हैं?",
        "How many months pregnant?",
        "Kitne mahine ki pregnant hain?",
        "गर्भारपणाचा कितवा महिना सुरू आहे?",
        "কত মাসের গর্ভবতী?",
        "ગર્ભાવસ્થાનો કેટલામો મહિનો છે?",
    ),
    "bp": (
        "बीपी कितना था? ऊपर वाला और नीचे वाला बोलें, या 'नहीं लिया' बोलें।",
        "What was the BP? Say both numbers, or say 'not taken'.",
        "BP kitna tha? Dono number bolein ya 'nahi liya' bolein.",
        "बीपी किती होता? दोन्ही आकडे सांगा किंवा 'मोजले नाही' म्हणा.",
        "বিপি কত ছিল? দুটো সংখ্যা বলুন বা 'মাপা হয়নি' বলুন।",
        "બીપી કેટલું હતું? બંને આંકડા બોલો અથવા 'માપ્યું નથી' કહો.",
    ),
    "bp_invalid": (
        "बीपी ठीक से समझ नहीं आया (60-260 / 30-160 से बाहर या नीचे वाला बड़ा)। फिर से बोलें, जैसे 140 बाय 90।",
        "BP looks out of range or diastolic >= systolic. Please re-enter, e.g. 140 by 90.",
        "BP theek se samajh nahi aaya. Phir se bolein, jaise 140 by 90.",
        "बीपी नीट समजला नाही. कृपया पुन्हा सांगा, जसे 140 बाय 90.",
        "বিপি ঠিকমতো বোঝা যায়নি। আবার বলুন, যেমন ১৪০ বাই ৯০।",
        "બીપી બરાબર સમજાયું નથી. ફરીથી કહો, જેમ કે ૧૪૦ બાય ૯૦.",
    ),
    "month_invalid": (
        "महीना 1 से 9 के बीच बोलें।",
        "Please say a pregnancy month from 1 to 9.",
        "Mahina 1 se 9 ke beech bolein.",
        "महिना 1 ते 9 मध्ये सांगा.",
        "১ থেকে ৯ মাসের মধ্যে বলুন।",
        "૧ થી ૯ મહિનાની વચ્ચે કહો.",
    ),
    "symptoms": (
        "क्या मरीज को कोई लक्षण या परेशानी है?",
        "Is the patient experiencing any symptoms?",
        "Mareez ko koi lakshan ya takleef hai?",
        "रुग्णाला काही लक्षणे किंवा त्रास आहे का?",
        "রোগীর কি কোনো লক্ষণ বা সমস্যা আছে?",
        "શું દર્દીને કોઈ લક્ષણો કે તકલીફ છે?",
    ),
}

FIELDS = (
    "patient_id",
    "name",
    "pregnancy_month",
    "bp_systolic",
    "bp_diastolic",
    "bp_not_taken",
    "symptoms",
    "symptom_status",
    "other_symptoms",
    "iron_tablets",
    "tt_injection",
    "address",
    "uncertain_fields",
    "correction_details",
    "evidence",
)


def empty():
    return {k: None for k in FIELDS} | {"symptoms": [], "symptom_status": "not_asked", "uncertain_fields": [], "bp_not_taken": False, "address": {}, "evidence": {}}


def merge(base, new, union_symptoms=True):
    out = dict(base)
    negated = set(new.get("negated_symptoms") or [])
    for k in FIELDS:
        v = new.get(k)
        if k == "symptoms":
            cur = set(base.get(k) or []) | set(v or []) if union_symptoms else set(v or [])
            cur -= negated
            out[k] = sorted(cur)
        elif k == "uncertain_fields":
            out[k] = sorted(set(base.get(k) or []) | set(v or [])) if union_symptoms else list(v or [])
        elif k == "symptom_status":
            if out.get("symptoms") or out.get("other_symptoms") or v == "reported":
                out[k] = "reported"
            elif negated and not out.get("symptoms") and not out.get("other_symptoms"):
                out[k] = "none_confirmed"
            elif v and v != "not_asked":
                out[k] = v
            elif not out.get(k):
                out[k] = "not_asked"
        elif k == "address":
            merged_addr = dict(base.get("address") or {})
            for ak, av in (v or {}).items():
                if av:
                    merged_addr[ak] = av
            out[k] = merged_addr
        elif k == "evidence":
            merged_ev = dict(base.get("evidence") or {})
            for ek, ev in (v or {}).items():
                if ev:
                    merged_ev[ek] = ev
            out[k] = merged_ev
        elif v is not None:
            out[k] = v
    return out


def extract(text):
    """Returns (record, source, notes). AI if key set and call works, else built-in parser."""
    parsed = vp.parse_visit(text)
    notes = []
    if parsed.get("bp_changed"):
        notes.append("bp_changed")
    if llm.key_set():
        try:
            ai_rec = llm.verify_evidence(llm.extract_with_ai(text, SYMPTOM_CODES), text)
            if ai_rec.get("correction_details"):
                notes.append("bp_changed")
            return ai_rec, "AI (Anthropic)", notes
        except Exception as e:
            notes.append("ai_failed")
            return parsed, "built-in parser (AI call failed: %s)" % type(e).__name__, notes
    return parsed, "built-in parser (AI key not set)", notes


def validate(rec, allow_missing_bp=False):
    """Returns the first problem as a question key, or None if the record is ready."""
    if not rec.get("name"):
        return "name"
    m = rec.get("pregnancy_month")
    if m is None:
        return "pregnancy_month"
    if not 1 <= m <= 9:
        rec["pregnancy_month"] = None
        return "month_invalid"
    if not rec.get("bp_not_taken"):
        s, d = rec.get("bp_systolic"), rec.get("bp_diastolic")
        if s is None or d is None:
            return "bp"
        if not (60 <= s <= 260 and 30 <= d <= 160 and d < s):
            rec["bp_systolic"] = rec["bp_diastolic"] = None
            return "bp_invalid"
    elif not allow_missing_bp:
        s, d = rec.get("bp_systolic"), rec.get("bp_diastolic")
        if (s is not None and d is not None) and not (60 <= s <= 260 and 30 <= d <= 160 and d < s):
            rec["bp_systolic"] = rec["bp_diastolic"] = None
            return "bp_invalid"
    sym_status = rec.get("symptom_status") or ("reported" if rec.get("symptoms") or rec.get("other_symptoms") else "not_asked")
    if sym_status == "not_asked":
        return "symptoms"
    return None


def readback(rec, notes):
    sy = rec.get("symptoms") or []
    other = (rec.get("other_symptoms") or "").strip()
    sym_status = rec.get("symptom_status") or ("reported" if sy or other else "not_asked")

    def _fmt_sym(sym_map, none_txt, unk_txt, en_mode=False):
        parts = [s.replace("_", " ") if en_mode else sym_map.get(s, s) for s in sy]
        if other:
            parts.append(other)
        if parts:
            return ", ".join(parts)
        return unk_txt if sym_status == "unknown" else none_txt

    bp_hi = "नहीं लिया गया" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s बाय %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_en = "not recorded" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s/%s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_hl = "nahi liya" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s by %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_mr = "मोजले नाही" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s बाय %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_bn = "মাপা হয়নি" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s বাই %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    bp_gu = "માપ્યું નથી" if rec.get("bp_not_taken") or rec.get("bp_systolic") is None else "%s બાય %s" % (rec["bp_systolic"], rec["bp_diastolic"])
    hi = "%s, %s महीने, बीपी %s, लक्षण: %s। क्या यह सही है?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_hi,
        _fmt_sym(SYM_HI, "कोई नहीं", "नहीं जाँचे गए"),
    )
    en = "%s, %s months, BP %s, symptoms: %s. Is this correct?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_en,
        _fmt_sym({}, "none", "not assessed", en_mode=True),
    )
    hl = "%s, %s mahine, BP %s, lakshan: %s. Kya yeh sahi hai?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_hl,
        _fmt_sym({}, "koi nahi", "jaanche nahi gaye", en_mode=True),
    )
    mr = "%s, %s महिने, बीपी %s, लक्षणे: %s. हे बरोबर आहे का?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_mr,
        _fmt_sym(SYM_MR, "काही नाही", "तपासले नाहीत"),
    )
    bn = "%s, %s মাস, বিপি %s, লক্ষণ: %s। এটি কি সঠিক?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_bn,
        _fmt_sym(SYM_BN, "কোনোটিই নয়", "পরীক্ষা করা হয়নি"),
    )
    gu = "%s, %s મહિના, બીપી %s, લક્ષણો: %s. શું આ સાચું છે?" % (
        rec["name"],
        rec["pregnancy_month"],
        bp_gu,
        _fmt_sym(SYM_GU, "કોઈ નહીં", "તપાસ્યા નથી"),
    )
    if "bp_changed" in notes:
        hi = "बीपी दो बार बोला गया, आख़िरी वाला लिया है। " + hi
        en = "BP was said twice; the last one is used. " + en
        hl = "BP do baar bola gaya; aakhri wala liya hai. " + hl
        mr = "बीपी दोनदा सांगितला; शेवटचा आकडा घेतला आहे. " + mr
        bn = "বিপি দুবার বলা হয়েছে; শেষের মান নেওয়া হয়েছে। " + bn
        gu = "બીપી બે વાર બોલાયું છે; છેલ્લો આંકડો લીધો છે. " + gu
    return hi, en, hl, mr, bn, gu


def api_briefing(lang_code="hi", scope=None):
    d = db.dashboard(scope=scope)
    st = d["stats"]
    lk = (lang_code or "hi").split("-")[0].lower()
    if lang_code == "hinglish":
        lk = "hinglish"
    today_n = st["today_count"]
    urg_n = st["urgent_count"]
    ov_n = st["overdue_count"]
    up_n = st["upcoming_count"]
    ref_n = st["pending_referrals"]
    done_n = st["completed_count"]
    texts = {
        "en": f"Hello. Today you have {today_n} scheduled visits, {urg_n} urgent cases needing review, {ov_n} overdue follow-ups, {up_n} upcoming tasks, {ref_n} pending referrals, and {done_n} completed tasks.",
        "hi": f"नमस्ते। आज आपकी {today_n} निर्धारित मुलाकातें हैं। {urg_n} तत्काल मामले, {ov_n} बकाया मुलाकातें, {ref_n} लंबित रेफरल और {done_n} पूर्ण कार्य हैं।",
        "hinglish": f"Namaste. Aaj aapki {today_n} visits hain. {urg_n} patients ko urgent review ki zarurat hai, {ov_n} follow-ups overdue hain, {ref_n} referrals pending hain, aur {done_n} tasks poore ho chuke hain.",
        "mr": f"नमस्कार. आज तुमच्या {today_n} भेटी आहेत. {urg_n} तातडीचे रुग्ण, {ov_n} थकित भेटी, {ref_n} प्रलंबित संदर्भ आणि {done_n} पूर्ण कामे आहेत.",
        "bn": f"নমস্কার। আজ আপনার {today_n}টি নির্ধারিত ভিজিট আছে। {urg_n}টি জরুরি কেস, {ov_n}টি বকেয়া ফলো-আপ, {ref_n}টি পেন্ডিং রেফারেল এবং {done_n}টি সম্পন্ন কাজ রয়েছে।",
        "gu": f"નમસ્તે. આજે તમારી {today_n} મુલાકાતો છે. {urg_n} તાત્કાલિક કેસ, {ov_n} બાકી ફોલો-અપ, {ref_n} પેન્ડિંગ રેફરલ અને {done_n} પૂર્ણ કાર્યો છે.",
    }
    return 200, {
        "today": d["today"],
        "stats": st,
        "text": texts.get(lk, texts["hi"]),
        "texts": texts,
    }


def api_process(b, scope=None):
    text = (b.get("text") or "").strip()
    draft = b.get("draft") or None
    answering = b.get("answering")
    if not text:
        return 400, {"error": "empty text"}

    notes, source = [], "built-in parser"
    input_mode = b.get("input_mode") or "voice"
    if draft and answering:
        delta = vp.parse_answer(answering, text)
        rec = merge(draft, delta)
        cand_names = []
    else:
        new, source, notes = extract(text)
        cand_names = new.get("candidate_names") or []
        if draft:
            if draft.get("name") and not re.search(r"(naam|name|नाम|नाव|নাম|નામ)", text, re.I):
                new["name"] = None
            rec = merge(draft, new)
        else:
            rec = merge(empty(), new)
        delta = new
        for extra_k in ("negated_symptoms", "unknown_symptoms", "past_symptoms"):
            if new.get(extra_k):
                rec[extra_k] = new[extra_k]

    # Source-linked evidence tracking (no fabricated confidence scores)
    ev = dict(rec.get("evidence") or {})
    frag = text[:160]
    if delta.get("name") and rec.get("name"):
        ev["name"] = {"value": rec["name"], "source_fragment": frag, "input_mode": input_mode, "clarified": bool(answering), "confirmed": False}
    if delta.get("pregnancy_month") is not None and rec.get("pregnancy_month") is not None:
        ev["pregnancy_month"] = {"value": rec["pregnancy_month"], "source_fragment": frag, "input_mode": input_mode, "clarified": bool(answering), "confirmed": False}
    if delta.get("bp_systolic") is not None or delta.get("bp_not_taken"):
        bp_val = "Not measured" if rec.get("bp_not_taken") else f"{rec.get('bp_systolic')}/{rec.get('bp_diastolic')}"
        ev["bp"] = {"value": bp_val, "source_fragment": frag, "input_mode": input_mode, "clarified": bool(answering), "confirmed": False}
    if delta.get("symptoms") or delta.get("other_symptoms") or delta.get("negated_symptoms") or (delta.get("symptom_status") and delta.get("symptom_status") != "not_asked"):
        sym_val = rec.get("symptoms") or ([] if rec.get("symptom_status") != "reported" else [])
        if rec.get("other_symptoms"):
            sym_val = list(sym_val) + [rec["other_symptoms"]]
        ev["symptoms"] = {
            "value": ", ".join(sym_val) if sym_val else rec.get("symptom_status"),
            "source_fragment": frag,
            "input_mode": input_mode,
            "clarified": bool(answering),
            "confirmed": False,
        }
    rec["evidence"] = ev

    # Check for duplicate patients with same name if patient_id is not yet selected
    duplicate_patients = []
    if rec.get("name") and not rec.get("patient_id"):
        matches = db.find_patients_by_name(rec["name"], scope=scope)
        if len(matches) > 1:
            duplicate_patients = matches

    problem = validate(rec, allow_missing_bp=bool(rec.get("bp_not_taken")))
    out = {
        "record": rec,
        "source": source,
        "notes": notes,
        "complete": problem is None,
        "next_question": None,
        "duplicate_patients": duplicate_patients,
        "candidate_names": cand_names,
    }
    if problem:
        key = (
            "bp"
            if problem in ("bp", "bp_invalid")
            else ("pregnancy_month" if problem in ("pregnancy_month", "month_invalid") else ("symptoms" if problem == "symptoms" else "name"))
        )
        hi, en, hl, mr, bn, gu = QUESTIONS[problem]
        if problem == "symptoms" and (rec.get("past_symptoms") or rec.get("negated_symptoms")):
            hi = "क्या इसके अलावा मरीज को कोई और लक्षण या परेशानी है?"
            en = "Is the patient experiencing any other symptoms?"
            hl = "Kya iske alawa mareez ko koi aur lakshan ya takleef hai?"
        out["next_question"] = {"field": key, "hi": hi, "en": en, "hinglish": hl, "mr": mr, "bn": bn, "gu": gu}
    else:
        out["risk"] = check_risk(rec)
        (
            out["readback_hi"],
            out["readback_en"],
            out["readback_hinglish"],
            out["readback_mr"],
            out["readback_bn"],
            out["readback_gu"],
        ) = readback(rec, notes)
    return 200, out


def api_save(b, scope=None):
    rec = merge(empty(), b.get("record") or {}, union_symptoms=False)
    problem = validate(rec, allow_missing_bp=True)
    if problem:
        return 400, {"error": "record incomplete or invalid", "problem": problem}
    risk = check_risk(rec)
    next_days = NEXT_DAYS.get(risk["level"], 7)
    vid, due, pid, duplicate_sync = db.save_visit(
        rec,
        b.get("raw_text", ""),
        b.get("language", ""),
        b.get("source", ""),
        risk["level"],
        next_days,
        b.get("asha_name"),
        b.get("village"),
        patient_id=rec.get("patient_id") or b.get("patient_id"),
        client_id=b.get("client_id"),
        alerts=risk["alerts"],
        scope=scope,
    )
    return 200, {
        "visit_id": vid,
        "patient_id": pid,
        "next_visit_due": due,
        "risk": risk,
        "referral_suggested": risk["level"] == "red",
        "duplicate_sync": duplicate_sync,
    }


def api_referral(b, scope=None):
    v = db.get_visit(b.get("visit_id"), scope=scope)
    if not v:
        return 404, {"error": "visit not found"}
    syms = json.loads(v["symptoms"] or "[]")
    risk = check_risk({"bp_systolic": v["bp_systolic"], "bp_diastolic": v["bp_diastolic"], "symptoms": syms})

    prof = db.get_patient_profile(v["patient_id"], scope=scope) if v.get("patient_id") else None
    pat = (prof or {}).get("patient") or {}
    worker = db.get_worker_profile(
        user_id=scope.get("user_id") if scope else None,
        demo_session_id=scope.get("demo_session_id") if scope else None,
    ) or {}

    addr_parts = [pat.get(k) for k in ("house_no", "village", "block", "district", "state") if pat.get(k)]
    patient_address = ", ".join(addr_parts) if addr_parts else (b.get("patient_address") or v.get("village") or "")
    village = pat.get("village") or b.get("village") or v.get("village")
    landmark = pat.get("landmark") or b.get("landmark")
    asha_name = b.get("asha_name") or worker.get("name") or v.get("asha_name")
    asha_phone = b.get("asha_phone") or worker.get("phone")
    asha_wid = b.get("asha_worker_id") or worker.get("worker_code")

    public_demo = os.environ.get("ASHA_PUBLIC_DEMO") == "1"
    if public_demo:
        lat, lng, link = None, None, None
        acc_m = None
        cap_at = None
        loc_src = "not stored in public demo"
    else:
        lat, lng = b.get("lat"), b.get("lng")
        link = referral.maps_link(lat, lng)
        if not link:
            lat, lng = None, None
        acc_m = b.get("accuracy_m") if link else None
        cap_at = b.get("location_captured_at") if link else None
        loc_src = (b.get("location_source") or "browser_geolocation") if link else "unavailable"

    top = [a["reason_en"] for a in risk["alerts"] if a["level"] == risk["level"]]
    msg = referral.build_message(
        v, top, asha_name, asha_phone, village, landmark, link,
        symptoms=syms,
        patient_code=pat.get("patient_code"),
        patient_address=patient_address,
        asha_worker_id=asha_wid,
        accuracy_m=acc_m,
        location_source=loc_src if link else None,
    )
    if public_demo:
        delivery, sent_ok = "preview only (public demo mode)", False
    else:
        delivery, sent_ok = referral.send_with_status(msg)
    status = "sent" if sent_ok else "pending"
    rid = db.add_referral(
        v["id"], v["name"], village, landmark, lat, lng, link, msg, delivery, status=status,
        accuracy_m=acc_m, location_captured_at=cap_at, location_source=loc_src,
        patient_address=patient_address, asha_worker_id=asha_wid, confirmed=1 if b.get("confirmed") else 0,
        scope=scope,
    )
    return 200, {
        "referral_id": rid,
        "patient_code": pat.get("patient_code"),
        "patient_address": patient_address,
        "asha_name": asha_name,
        "asha_worker_id": asha_wid,
        "message": msg,
        "maps_link": link,
        "accuracy_m": acc_m,
        "location_source": loc_src,
        "delivery": delivery,
        "status": status,
    }


def api_referral_decline(b, scope=None):
    vid = b.get("visit_id")
    if not vid or not db.get_visit(vid, scope=scope):
        return 404, {"error": "visit not found"}
    rid = db.record_referral_decision(vid, "declined", b.get("reason") or "Worker declined referral", b.get("asha_name"), scope=scope)
    return 200, {"referral_id": rid, "status": "declined"}


def api_seed(_b):
    today = dt.date.today()

    def visit(name, month, s, d, sy, days_ago, village="Demo Gaon", bp_not_taken=False):
        rec = empty() | {
            "name": name,
            "pregnancy_month": month,
            "bp_systolic": s,
            "bp_diastolic": d,
            "bp_not_taken": bp_not_taken,
            "symptoms": sy,
        }
        risk = check_risk(rec)
        r = risk["level"]
        return db.save_visit(
            rec,
            "(demo data)",
            "demo",
            "demo seed",
            r,
            NEXT_DAYS.get(r, 7),
            "Sunita Kumari (Demo ASHA)",
            village,
            today=today - dt.timedelta(days=days_ago),
            alerts=risk["alerts"],
        )[0]

    visit("Radha (demo)", 5, 118, 76, [], 40, "Rampur")
    visit("Radha (demo)", 6, 120, 78, [], 31, "Rampur")  # overdue (green: 30d)
    visit("Meena (demo)", 4, 110, 70, [], 36, "Kishanpur")  # overdue
    visit("Geeta (demo)", 8, 142, 92, [], 7, "Rampur")  # yellow, due today
    visit("Pooja (demo)", 3, 112, 72, [], 0, "Sitapur")  # green, upcoming in 30d
    visit("Kiran (demo)", 5, None, None, [], 0, "Sitapur", bp_not_taken=True)  # incomplete
    v_red = visit("Rekha (demo)", 7, 150, 100, ["swelling", "headache"], 0, "Rampur")  # urgent RED
    v_old = visit("Savita (demo)", 8, 165, 112, [], 2, "Kishanpur")  # urgent, referral acknowledged
    rid = db.add_referral(v_old, "Savita (demo)", "Kishanpur", "near the temple", None, None, None, "demo referral", "demo data")
    db.set_referral_status(rid, "acknowledged")
    return 200, {"seeded": True, "urgent_example_visit_id": v_red}


def api_config(_b=None):
    return 200, {
        "app_name": "ASHA Talk",
        "ai_key_set": llm.key_set(),
        "model": os.environ.get("LLM_MODEL", "claude-sonnet-5-5"),
        "telegram_set": referral.telegram_configured(),
        "public_demo": os.environ.get("ASHA_PUBLIC_DEMO") == "1",
        "telegram_preview_only": os.environ.get("ASHA_PUBLIC_DEMO") == "1" or not referral.telegram_configured(),
        "stt": "browser (Web Speech API, no key needed)",
        "rule_version": RULE_VERSION,
        "review_status": REVIEW_STATUS,
        "version": "asha-talk-1.0",
    }


_RATE_BUCKETS = {}


def _check_throttle(ip, bucket="general", limit=120, window_s=60):
    now = time.time()
    key = (ip or "local", bucket)
    hits = [ts for ts in _RATE_BUCKETS.get(key, []) if now - ts < window_s]
    if len(hits) >= limit:
        _RATE_BUCKETS[key] = hits
        return False
    hits.append(now)
    _RATE_BUCKETS[key] = hits
    return True


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj=None, raw=None, ctype="application/json", extra_headers=None):
        data = raw if raw is not None else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or ctype == "application/json" else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for k, v in extra_headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _session(self):
        cookies = auth.parse_cookies(self.headers.get("Cookie", ""))
        tok = cookies.get("asha_session")
        if not tok:
            ah = self.headers.get("Authorization", "")
            if ah.lower().startswith("bearer "):
                tok = ah[7:].strip()
        return auth.get_session(tok), tok

    def _cookie_flags(self, max_age=None):
        flags = "Path=/; HttpOnly; SameSite=Lax"
        if max_age is not None:
            flags += f"; Max-Age={int(max_age)}"
        if (self.headers.get("X-Forwarded-Proto") or "").lower() == "https":
            flags += "; Secure"
        return flags

    def _notif_scope(self, sess=None):
        if sess and isinstance(sess.get("user_id"), int):
            return {"user_id": sess["user_id"], "demo_session_id": None}
        cookies = auth.parse_cookies(self.headers.get("Cookie", ""))
        return {"user_id": None, "demo_session_id": cookies.get("asha_demo") or "shared-demo"}

    def _db_scope(self, sess=None):
        if sess and isinstance(sess.get("user_id"), int):
            return {"user_id": sess["user_id"], "demo_session_id": "", "role": sess.get("role", "asha")}
        cookies = auth.parse_cookies(self.headers.get("Cookie", ""))
        return {"user_id": None, "demo_session_id": cookies.get("asha_demo") or "", "role": "demo"}

    def _require_auth(self, roles=None, check_csrf=False, always_protect=False):
        sess, _ = self._session()
        if not auth.auth_required() and not always_protect:
            return sess or {"user_id": "demo", "username": "demo", "role": "asha"}, None
        if not sess:
            return None, (401, {"error": "authentication required"})
        if roles and sess["role"] not in roles:
            return None, (403, {"error": "forbidden for role: " + sess["role"]})
        if check_csrf:
            cookies = auth.parse_cookies(self.headers.get("Cookie", ""))
            if cookies.get("asha_session"):
                hdr = self.headers.get("X-CSRF-Token", "")
                if not hdr or hdr != sess["csrf_token"]:
                    return None, (403, {"error": "invalid or missing CSRF token"})
        return sess, None

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY_BYTES:
                # Drain bounded payload so HTTP/1.1 clients (e.g. urllib through Docker proxy) receive 413 without write deadlock
                rem = min(n, MAX_BODY_BYTES * 2)
                while rem > 0:
                    chunk = self.rfile.read(min(rem, 65536))
                    if not chunk:
                        break
                    rem -= len(chunk)
                return {"__too_large__": True}
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/config":
            return self._send(*api_config())
        if u.path == "/healthz":
            return self._send(200, {"ok": True, "app": "ASHA Talk"})
        if u.path == "/api/rules":
            return self._send(200, {"version": RULE_VERSION, "review_status": REVIEW_STATUS, "disclaimer": DISCLAIMER, "rules": RULES, "next_days": NEXT_DAYS})
        if u.path == "/api/stt/status":
            return self._send(200, speech_provider.status())
        if u.path == "/api/auth/status":
            sess, _ = self._session()
            cookies = auth.parse_cookies(self.headers.get("Cookie", ""))
            demo_sid = cookies.get("asha_demo")
            return self._send(200, {
                "auth_required": auth.auth_required(),
                "authenticated": bool(sess),
                "demo_active": bool(demo_sid) and not bool(sess),
                "demo_session_id": demo_sid if not sess else None,
                "user": {"username": sess["username"], "role": sess["role"], "display_name": sess["display_name"]} if sess else None,
                "csrf_token": sess["csrf_token"] if sess else None,
            })
        if u.path == "/api/notifications":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            qs = parse_qs(u.query)
            flt = qs.get("filter", ["all"])[0]
            try:
                lim = max(1, min(100, int(qs.get("limit", ["50"])[0])))
                off = max(0, int(qs.get("offset", ["0"])[0]))
            except ValueError:
                lim, off = 50, 0
            sc = self._notif_scope(sess)
            return self._send(200, notifications.list_notifications(user_id=sc["user_id"], demo_session_id=sc["demo_session_id"], filter_by=flt, limit=lim, offset=off))
        if u.path == "/api/notifications/unread-count":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            sc = self._notif_scope(sess)
            return self._send(200, {"unread_count": notifications.unread_count(user_id=sc["user_id"], demo_session_id=sc["demo_session_id"])})
        if u.path == "/api/notification-preferences":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            sc = self._notif_scope(sess)
            return self._send(200, {"preferences": notifications.get_preferences(user_id=sc["user_id"], demo_session_id=sc["demo_session_id"])})
        if u.path == "/api/briefing":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            l = parse_qs(u.query).get("lang", ["hi"])[0]
            return self._send(*api_briefing(l, scope=self._db_scope(sess)))
        if u.path == "/api/analytics":
            return self._send(200, analytics.summary())
        if u.path == "/api/analytics/benchmark":
            return self._send(200, analytics.run_benchmark())
        if u.path == "/api/analytics/challenge":
            return self._send(200, analytics.run_benchmark(analytics.CHALLENGE_BENCHMARK))
        if u.path == "/api/analytics/export":
            fmt = parse_qs(u.query).get("format", ["json"])[0]
            raw, ctype = analytics.export_report(fmt)
            return self._send(200, raw=raw.encode("utf-8"), ctype=ctype)
        if u.path == "/api/audit":
            sess, err = self._require_auth(roles=("admin", "anm"), always_protect=auth.auth_required())
            if err:
                return self._send(*err)
            return self._send(200, {"logs": audit.recent(50)})
        if u.path.startswith("/api/consent/"):
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            try:
                pid = int(u.path.split("/")[3])
                if not db.get_patient_profile(pid, scope=self._db_scope(sess)):
                    return self._send(404, {"error": "patient not found"})
                return self._send(200, {"consents": consent.get_for_patient(pid)})
            except (ValueError, IndexError):
                return self._send(400, {"error": "invalid patient id"})
        if u.path == "/api/export":
            sess, err = self._require_auth(roles=("admin", "anm", "asha"))
            if err:
                return self._send(*err)
            return self._send(200, db.export_all(scope=self._db_scope(sess)))
        if u.path == "/api/worker/profile":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            dbs = self._db_scope(sess)
            return self._send(200, {"profile": db.get_worker_profile(dbs["user_id"], dbs["demo_session_id"])})
        if u.path == "/api/patients":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            qs = parse_qs(u.query)
            q = qs.get("q", [None])[0]
            v = qs.get("village", [None])[0]
            return self._send(200, {"patients": db.find_patients(q, v, scope=self._db_scope(sess))})
        if u.path.startswith("/api/patients/"):
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            try:
                pid = int(u.path.split("/")[3])
                prof = db.get_patient_profile(pid, scope=self._db_scope(sess))
                return self._send(200, prof) if prof else self._send(404, {"error": "patient not found"})
            except (ValueError, IndexError):
                return self._send(400, {"error": "invalid patient id"})
        if u.path == "/api/dashboard":
            sess, err = self._require_auth()
            if err:
                return self._send(*err)
            q = parse_qs(u.query).get("today", [None])[0]
            try:
                t = dt.date.fromisoformat(q) if q else None
            except ValueError:
                t = None
            return self._send(200, db.dashboard(t, scope=self._db_scope(sess)))

        path = "/index.html" if u.path in ("/", "") else u.path
        full = os.path.realpath(os.path.join(FRONT, path.lstrip("/")))
        if not full.startswith(os.path.realpath(FRONT)) or not os.path.isfile(full):
            return self._send(404, {"error": "not found"})
        with open(full, "rb") as f:
            self._send(200, raw=f.read(), ctype=mimetypes.guess_type(full)[0] or "application/octet-stream")

    def do_POST(self):
        u = urlparse(self.path).path
        ip = self.client_address[0] if self.client_address else "local"
        if u == "/api/auth/login" and not _check_throttle(ip, "login", limit=20, window_s=60):
            return self._send(429, {"error": "too many login attempts"})
        if u == "/api/stt":
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY_BYTES * 5:
                return self._send(413, {"error": "audio too large"})
            audio_bytes = self.rfile.read(n) if n > 0 else b""
            lang_hdr = self.headers.get("X-Language", "hi-IN")
            return self._send(*speech_provider.transcribe_audio(audio_bytes, lang_hdr))

        b = self._body()
        if b.get("__too_large__"):
            self.close_connection = True
            data = json.dumps({"error": "request body too large"}).encode()
            self.send_response(413)
            self.send_header("Connection", "close")
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if u == "/api/auth/register":
            req_role = b.get("role", "asha")
            if auth.auth_required():
                sess, err_r = self._require_auth(roles=("admin",))
                if err_r and req_role != "asha":
                    return self._send(*err_r)
                if err_r:
                    req_role = "asha"
            user, err_msg = auth.register_user(b.get("username"), b.get("password"), req_role, b.get("display_name"))
            if err_msg:
                return self._send(400, {"error": err_msg})
            audit.log(user["username"], user["role"], "user_register", "user", user["id"], "ok")
            return self._send(200, {"user": user})
        if u == "/api/auth/login":
            ip = (self.client_address[0] if self.client_address else "local")
            uname = (b.get("username") or "").strip().lower()
            now_ts = time.time()
            fails = [t for t in _LOGIN_FAILS.get((ip, uname), []) if now_ts - t < 60]
            if len(fails) >= 5:
                return self._send(429, {"error": "too many failed login attempts, retry in 60s"})
            res = auth.login(b.get("username"), b.get("password"), remember_me=bool(b.get("remember_me")))
            if not res:
                fails.append(now_ts)
                _LOGIN_FAILS[(ip, uname)] = fails
                audit.log(b.get("username") or "unknown", "unknown", "login", "session", "", "denied")
                return self._send(401, {"error": "invalid credentials"})
            _LOGIN_FAILS.pop((ip, uname), None)
            audit.log(res["user"]["username"], res["user"]["role"], "login", "session", res["user"]["id"], "ok")
            max_age = res["ttl_seconds"] if b.get("remember_me") else None
            return self._send(
                200,
                {"ok": True, "user": res["user"], "csrf_token": res["csrf_token"], "expires_at": res["expires_at"]},
                extra_headers=[("Set-Cookie", f"asha_session={res['token']}; {self._cookie_flags(max_age)}")],
            )
        if u == "/api/auth/demo":
            if auth.auth_required():
                return self._send(403, {"error": "demo mode disabled when authentication is required"})
            demo_sid = "demo-" + secrets.token_urlsafe(12)
            notifications.create_notification(
                notification_type="system",
                priority="low",
                title_key="notif_demo_welcome_title",
                message_key="notif_demo_welcome_body",
                title_fallback="Synthetic Demo Session Active",
                body_fallback="Using fictional maternal records. Reminders and alerts are demonstration-only.",
                deduplication_key=f"demo_welcome_{demo_sid}",
                demo_session_id=demo_sid,
            )
            return self._send(
                200,
                {"ok": True, "demo_active": True, "demo_session_id": demo_sid},
                extra_headers=[("Set-Cookie", f"asha_demo={demo_sid}; {self._cookie_flags()}")],
            )
        if u == "/api/auth/demo/exit":
            return self._send(
                200,
                {"ok": True},
                extra_headers=[("Set-Cookie", f"asha_demo=; {self._cookie_flags(0)}")],
            )
        if u == "/api/auth/logout":
            sess, tok = self._session()
            if sess:
                audit.log(sess["username"], sess["role"], "logout", "session", sess["user_id"], "ok")
            auth.logout(tok)
            return self._send(200, {"ok": True}, extra_headers=[("Set-Cookie", f"asha_session=; {self._cookie_flags(0)}")])
        if u == "/api/auth/change-password":
            sess, err = self._require_auth(check_csrf=True, always_protect=True)
            if err:
                return self._send(*err)
            _, tok = self._session()
            ok_pw, msg_pw = auth.change_password(sess["user_id"], b.get("current_password"), b.get("new_password"), keep_token=tok)
            if not ok_pw:
                return self._send(400, {"error": msg_pw})
            audit.log(sess["username"], sess["role"], "password_change", "user", sess["user_id"], "ok")
            return self._send(200, {"ok": True})

        sess, err = self._require_auth(check_csrf=True)
        if err:
            return self._send(*err)

        try:
            if u == "/api/classify":
                return self._send(200, {"kind": vp.classify_confirmation(b.get("text", ""))})
            if u == "/api/process":
                t0 = time.perf_counter()
                code, res = api_process(b, scope=self._db_scope(sess))
                lat = round((time.perf_counter() - t0) * 1000, 1)
                analytics.record_event("process", latency_ms=int(lat), language=b.get("language"))
                return self._send(code, res)
            if u == "/api/visits":
                code, res = api_save(b, scope=self._db_scope(sess))
                if code == 200:
                    audit.log(sess["username"], sess["role"], "visit_saved", "visit", res.get("visit_id"), "ok")
                    analytics.record_event(
                        "visit_saved",
                        input_mode=b.get("input_mode", "voice" if "parser" in (b.get("source") or "") else "manual"),
                        duration_ms=b.get("duration_ms"),
                        clarifications=b.get("clarifications", 0),
                        corrections=b.get("corrections", 0),
                        language=b.get("language"),
                    )
                    rlevel = (res.get("risk") or {}).get("level")
                    if rlevel in ("red", "yellow") and not res.get("duplicate_sync"):
                        sc = self._notif_scope(sess)
                        pname = (b.get("record") or {}).get("name") or "Patient"
                        notifications.create_notification(
                            notification_type="risk_alert",
                            priority="high" if rlevel == "red" else "normal",
                            title_key="notif_risk_title",
                            message_key="notif_risk_body",
                            params={"name": pname, "level": rlevel.upper()},
                            title_fallback=f"{rlevel.upper()} warning sign recorded",
                            body_fallback=f"Review visit for {pname}",
                            related_entity_type="patient",
                            related_entity_id=res.get("patient_id"),
                            deduplication_key=f"visit_risk_{res.get('visit_id')}",
                            user_id=sc["user_id"],
                            demo_session_id=sc["demo_session_id"],
                        )
                return self._send(code, res)
            if u == "/api/referrals":
                code, res = api_referral(b, scope=self._db_scope(sess))
                if code == 200:
                    audit.log(sess["username"], sess["role"], "referral_prepared", "referral", res.get("referral_id"), res.get("status", "pending"))
                    sc = self._notif_scope(sess)
                    notifications.create_notification(
                        notification_type="referral",
                        priority="high",
                        title_key="notif_ref_prep_title",
                        message_key="notif_ref_prep_body",
                        params={"status": res.get("status", "pending")},
                        title_fallback="Referral preview prepared",
                        body_fallback="Awaiting worker confirmation",
                        related_entity_type="referral",
                        related_entity_id=res.get("referral_id"),
                        deduplication_key=f"ref_prep_{res.get('referral_id')}",
                        user_id=sc["user_id"],
                        demo_session_id=sc["demo_session_id"],
                    )
                return self._send(code, res)
            if u == "/api/referrals/decline":
                code, res = api_referral_decline(b, scope=self._db_scope(sess))
                if code == 200:
                    audit.log(sess["username"], sess["role"], "referral_declined", "visit", b.get("visit_id"), "declined")
                return self._send(code, res)
            if u == "/api/demo/seed":
                return self._send(*api_seed(b))
            if u == "/api/analytics/event":
                analytics.record_event(
                    b.get("event_type", "ui_event"),
                    input_mode=b.get("input_mode"),
                    duration_ms=b.get("duration_ms"),
                    clarifications=b.get("clarifications", 0),
                    corrections=b.get("corrections", 0),
                    failures=b.get("failures", 0),
                    latency_ms=b.get("latency_ms"),
                    language=b.get("language"),
                )
                return self._send(200, {"ok": True})
            if u == "/api/consent":
                cid = consent.record(b.get("patient_id"), b.get("patient_name"), bool(b.get("consent_given", True)), b.get("processing_mode", "local_parser"), sess["username"])
                audit.log(sess["username"], sess["role"], "consent_recorded", "consent", cid, "ok")
                return self._send(200, {"consent_id": cid})
            if u.startswith("/api/consent/") and u.endswith("/withdraw"):
                cid = int(u.split("/")[3])
                consent.withdraw(cid)
                audit.log(sess["username"], sess["role"], "consent_withdrawn", "consent", cid, "ok")
                return self._send(200, {"ok": True})
            if u == "/api/worker/profile":
                dbs = self._db_scope(sess)
                wp = db.save_worker_profile(b, dbs["user_id"], dbs["demo_session_id"])
                if not wp:
                    return self._send(400, {"error": "worker name required"})
                audit.log(sess["username"], sess["role"], "worker_profile_saved", "worker", wp["id"], "ok")
                return self._send(200, {"profile": wp})
            if u == "/api/patients":
                name = (b.get("name") or "").strip()
                if not name:
                    return self._send(400, {"error": "patient name required"})
                dbs = self._db_scope(sess)
                p = db.create_patient(name, b.get("village"), b.get("age"), b.get("phone"), b.get("pregnancy_month"), scope=dbs)
                if any(k in b for k in ("block", "district", "state", "landmark", "house_no", "address_notes")):
                    db.update_patient(p["id"], b, scope=dbs)
                    p = db.get_patient_profile(p["id"], scope=dbs)["patient"]
                audit.log(sess["username"], sess["role"], "patient_created", "patient", p["id"], "ok")
                return self._send(200, {"patient": p})
            if u.startswith("/api/patients/") and u.endswith("/update"):
                pid = int(u.split("/")[3])
                prof = db.update_patient(pid, b, scope=self._db_scope(sess))
                if not prof:
                    return self._send(404, {"error": "patient not found"})
                audit.log(sess["username"], sess["role"], "patient_updated", "patient", pid, "ok")
                return self._send(200, prof)
            if u.startswith("/api/referrals/") and u.endswith("/confirm"):
                rid = int(u.split("/")[3])
                if not db.set_referral_status(rid, "confirmed", scope=self._db_scope(sess)):
                    return self._send(404, {"error": "referral not found"})
                audit.log(sess["username"], sess["role"], "referral_confirmed", "referral", rid, "ok")
                return self._send(200, {"ok": True, "status": "confirmed"})
            if u == "/api/demo/reset":
                if auth.auth_required() and sess["role"] != "admin":
                    return self._send(403, {"error": "admin role required to reset"})
                db.reset()
                audit.log(sess["username"], sess["role"], "demo_reset", "system", "", "ok")
                return self._send(200, {"reset": True})
            if u.startswith("/api/referrals/") and u.endswith("/ack"):
                if auth.auth_required() and sess["role"] not in ("anm", "admin"):
                    return self._send(403, {"error": "anm or admin role required"})
                rid = int(u.split("/")[3])
                if not db.set_referral_status(rid, "acknowledged", scope=self._db_scope(sess)):
                    return self._send(404, {"error": "referral not found"})
                audit.log(sess["username"], sess["role"], "referral_ack", "referral", rid, "ok")
                return self._send(200, {"ok": True})
            if u.startswith("/api/referrals/") and u.endswith("/complete"):
                if auth.auth_required() and sess["role"] not in ("anm", "admin"):
                    return self._send(403, {"error": "anm or admin role required"})
                rid = int(u.split("/")[3])
                if not db.set_referral_status(rid, "completed", scope=self._db_scope(sess)):
                    return self._send(404, {"error": "referral not found"})
                audit.log(sess["username"], sess["role"], "referral_complete", "referral", rid, "ok")
                return self._send(200, {"ok": True})
            if u.startswith("/api/tasks/") and u.endswith("/done"):
                tid = int(u.split("/")[3])
                if not db.set_task_status(tid, "done", scope=self._db_scope(sess)):
                    return self._send(404, {"error": "task not found"})
                sc = self._notif_scope(sess)
                notifications.resolve_task_notifications(tid, user_id=sc["user_id"], demo_session_id=sc["demo_session_id"])
                audit.log(sess["username"], sess["role"], "task_done", "task", tid, "ok")
                return self._send(200, {"ok": True})
            if u == "/api/notifications/read-all":
                sc = self._notif_scope(sess)
                notifications.mark_all_read(user_id=sc["user_id"], demo_session_id=sc["demo_session_id"])
                return self._send(200, {"ok": True})
            if u.startswith("/api/notifications/") and (u.endswith("/read") or u.endswith("/unread") or u.endswith("/archive")):
                nid = int(u.split("/")[3])
                act = u.split("/")[4]
                sc = self._notif_scope(sess)
                if not notifications.set_state(nid, act, user_id=sc["user_id"], demo_session_id=sc["demo_session_id"]):
                    return self._send(404, {"error": "notification not found"})
                return self._send(200, {"ok": True})
            if u == "/api/notification-preferences":
                sc = self._notif_scope(sess)
                prefs = notifications.save_preferences(b, user_id=sc["user_id"], demo_session_id=sc["demo_session_id"])
                return self._send(200, {"preferences": prefs})
            if u.startswith("/api/tasks/") and u.endswith("/reschedule"):
                due = b.get("due_date")
                if not due:
                    return self._send(400, {"error": "due_date required"})
                dt.date.fromisoformat(due)
                tid = int(u.split("/")[3])
                db.set_task_status(tid, "open", due_date=due)
                audit.log(sess["username"], sess["role"], "task_reschedule", "task", tid, "ok")
                return self._send(200, {"ok": True})
        except ValueError:
            return self._send(400, {"error": "invalid parameter"})
        except Exception as e:
            return self._send(500, {"error": "server error: %s" % type(e).__name__})
        self._send(404, {"error": "not found"})


_LOGIN_FAILS = {}


def make_server(port):
    try:
        db.init()
    except Exception:
        db.DB_PATH = os.path.join(tempfile.gettempdir(), "asha.db")
        db.init()
    if os.environ.get("ASHA_AUTO_SEED", "0") == "1":
        try:
            with db.conn() as c:
                cnt = c.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
            if cnt == 0:
                api_seed({})
        except Exception:
            pass
    return ThreadingHTTPServer(("0.0.0.0", port), H)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print("ASHA Talk running on http://localhost:%d  (AI key set: %s)" % (port, llm.key_set()), flush=True)
    make_server(port).serve_forever()
