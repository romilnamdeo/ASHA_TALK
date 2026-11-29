"""Deterministic Maternal Risk Engine: plain configurable rules, NEVER uses AI/LLM.
Reads data/rules.json. Supports four states: red, yellow, green, incomplete."""
import json
import os

_DIR = os.path.dirname(os.path.abspath(__file__))
_DATA = os.environ.get("ASHA_DATA_DIR") or os.path.join(os.path.dirname(_DIR), "data")
with open(os.path.join(_DATA, "rules.json"), encoding="utf-8") as f:
    _CFG = json.load(f)

RULES = _CFG["rules"]
SYMPTOM_CODES = _CFG["symptom_codes"]
RULE_VERSION = _CFG.get("version", "1.0-draft")
REVIEW_STATUS = _CFG.get("review_status", "UNREVIEWED PROTOTYPE")
DISCLAIMER = _CFG.get("_note", "")

_OPS = {
    ">=": lambda a, b: a >= b,
    ">": lambda a, b: a > b,
    "<=": lambda a, b: a <= b,
    "<": lambda a, b: a < b,
    "==": lambda a, b: a == b,
}
_ORDER = {"green": 0, "incomplete": 1, "yellow": 2, "red": 3}


def _match(cond, rec):
    if "symptom" in cond:
        return cond["symptom"] in (rec.get("symptoms") or [])
    val = rec.get(cond["field"])
    return val is not None and _OPS[cond["op"]](val, cond["value"])


def check_risk(rec):
    """Evaluate configured rules. AND across groups, OR inside each group.
    Never downgrades a RED or YELLOW alert when another field is missing."""
    hits = [r for r in RULES if all(any(_match(c, rec) for c in g) for g in r["groups"])]
    level = "green"
    for r in hits:
        if _ORDER[r["level"]] > _ORDER[level]:
            level = r["level"]

    missing_bp = rec.get("bp_systolic") is None or rec.get("bp_diastolic") is None
    missing_month = "pregnancy_month" in rec and rec.get("pregnancy_month") is None
    uncertain = bool(rec.get("uncertain_fields"))

    # Only classify as incomplete if no red/yellow warning was already triggered
    if level == "green" and (missing_bp or missing_month or uncertain):
        level = "incomplete"

    return {
        "level": level,
        "rule_version": RULE_VERSION,
        "review_status": REVIEW_STATUS,
        "incomplete_reason": (
            "BP or pregnancy month missing/uncertain" if (missing_bp or missing_month or uncertain) else None
        ),
        "alerts": [
            {
                "rule_id": r["id"],
                "level": r["level"],
                "reason_en": r["reason_en"],
                "message_en": r["message_en"],
                "message_hi": r["message_hi"],
            }
            for r in hits
        ],
    }
