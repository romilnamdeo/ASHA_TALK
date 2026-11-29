"""Builds the referral alert preview.
Sends via Telegram ONLY if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set; otherwise local preview only."""
import datetime as dt
import json
import os
import urllib.request


def maps_link(lat, lng):
    if lat is None or lng is None:
        return None
    return "https://www.google.com/maps?q=%s,%s" % (lat, lng)


def build_message(visit, reasons, asha_name, asha_phone, village, landmark, link, symptoms=None):
    bp_line = (
        "BP: %s/%s" % (visit["bp_systolic"], visit["bp_diastolic"])
        if visit.get("bp_systolic")
        else "BP: not recorded"
    )
    sym_list = symptoms if symptoms is not None else json.loads(visit.get("symptoms") or "[]")
    sym_line = "Symptoms: " + (", ".join(s.replace("_", " ") for s in sym_list) if sym_list else "none reported")
    lines = [
        "URGENT REFERRAL (ASHA Talk prototype - synthetic data)",
        "Time: %s" % dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "Patient: %s, %s months pregnant" % (visit["name"], visit.get("pregnancy_month") or "?"),
        bp_line,
        sym_line,
        "Reason: " + ", ".join(reasons or ["worker-confirmed referral"]),
        "Village: %s" % (village or "not given"),
        "Landmark: %s" % (landmark or "not given"),
        "Location: %s" % (link or "GPS not available"),
        "ASHA: %s %s" % (asha_name or "not given", asha_phone or ""),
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
