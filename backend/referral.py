"""Builds the referral alert preview.
Sends via Telegram ONLY if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set; otherwise local preview only."""
import datetime as dt
import json
import os
import urllib.request


def maps_link(lat, lng):
    if lat is None or lng is None:
        return None
    try:
        la = float(lat)
        lo = float(lng)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= la <= 90.0 and -180.0 <= lo <= 180.0):
        return None
    return "https://www.google.com/maps?q=%s,%s" % (round(la, 6), round(lo, 6))


def build_message(visit, reasons, asha_name, asha_phone, village, landmark, link, symptoms=None,
                  patient_code=None, patient_address=None, asha_worker_id=None,
                  accuracy_m=None, location_source=None, destination="ANM / PHC"):
    bp_line = (
        "BP: %s/%s" % (visit["bp_systolic"], visit["bp_diastolic"])
        if visit.get("bp_systolic")
        else "BP: not recorded"
    )
    sym_list = symptoms if symptoms is not None else json.loads(visit.get("symptoms") or "[]")
    sym_line = "Symptoms: " + (", ".join(s.replace("_", " ") for s in sym_list) if sym_list else "none reported")
    gps_line = link or "GPS not available"
    if link and accuracy_m is not None:
        gps_line += f" (accuracy ±{round(float(accuracy_m))}m, source: {location_source or 'ASHA device'})"
    elif link and location_source:
        gps_line += f" (source: {location_source})"
    lines = [
        "URGENT REFERRAL (ASHA Talk prototype - synthetic data)",
        "Time: %s" % dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Destination: %s" % destination,
        "Patient: %s%s, %s months pregnant" % (
            visit["name"],
            f" ({patient_code})" if patient_code else "",
            visit.get("pregnancy_month") or "?",
        ),
        bp_line,
        sym_line,
        "Reason: " + ", ".join(reasons or ["worker-confirmed referral"]),
        "Patient Address: %s" % (patient_address or village or "not given"),
        "Village: %s" % (village or "not given"),
        "Landmark: %s" % (landmark or "not given"),
        "ASHA Captured Location: %s" % gps_line,
        "ASHA Worker: %s%s %s" % (
            asha_name or "not given",
            f" [{asha_worker_id}]" if asha_worker_id else "",
            asha_phone or "",
        ),
    ]
    return "\n".join(lines)


def telegram_configured():
    return bool(
        os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        and os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    )


def send_with_status(message, timeout=10):
    """Returns (delivery_status_text, sent_ok_bool)."""
    if not telegram_configured():
        return "preview only: Telegram key not set", False
    try:
        url = "https://api.telegram.org/bot%s/sendMessage" % os.environ["TELEGRAM_BOT_TOKEN"].strip()
        body = json.dumps({"chat_id": os.environ["TELEGRAM_CHAT_ID"].strip(), "text": message}).encode()
        req = urllib.request.Request(url, data=body, headers={"content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ok = json.loads(r.read()).get("ok")
        if ok:
            return "sent via Telegram", True
        return "Telegram refused the message", False
    except Exception as e:
        return "send failed (%s); alert saved locally" % type(e).__name__, False


def send(message, timeout=10):
    """Returns delivery_status_text."""
    return send_with_status(message, timeout=timeout)[0]
