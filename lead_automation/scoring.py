import re
from dataclasses import dataclass

from lead_automation.qualification import Qualification

SERVICE = re.compile(r"\b(?:web\s*site|web app|mobile app|app development|automation|crm|integration|dashboard|e[ -]?commerce|shopify|software|data pipeline)\b", re.I)
EXCLUDED = re.compile(r"\b(?:internship|homework|job opening|just browsing|student project|sell you|free course)\b", re.I)
URGENT = re.compile(r"\b(?:urgent|asap|this week|next week|within (?:[1-9]|1[0-4]) days?|within [12] weeks?)\b", re.I)


@dataclass(frozen=True)
class Score:
    label: str
    reason: str
    confidence: float
    signals: dict[str, int]


def score_lead(fields: Qualification, reachable: bool) -> Score:
    need = fields.need or ""
    fit = bool(SERVICE.search(need)) and not EXCLUDED.search(need)
    signals = {
        "service_fit": 35 if fit else 0,
        "defined_need": 15 if fit and len(need.split()) >= 2 else 0,
        "budget": 20 if fields.budget and re.search(r"[1-9]", fields.budget) else 0,
        "timeline": 20 if URGENT.search(fields.timeline or "") else 8 if fields.timeline else 0,
        "decision_authority": 10 if fields.decision_maker else 0,
    }
    points = sum(signals.values())
    if fit and points >= 75 and (signals["budget"] or signals["timeline"] == 20):
        label = "Hot"
    elif fit:
        label = "Warm"
    else:
        label = "Cold"
    coverage = sum(bool(signals[key]) for key in ("budget", "timeline", "decision_authority"))
    if fit:
        confidence = (0.65 if reachable else 0.48) + 0.10 * coverage
    elif need:
        confidence = 0.82
    else:
        confidence = 0.40
    reason = f"{points}/100. " + ", ".join(
        name.replace("_", " ") for name, weight in signals.items() if weight
    ) if points else "No supported service need was established."
    return Score(label, reason, round(confidence, 2), signals)


TRANSITIONS = {
    "new": {"qualifying", "handed_over", "opted_out"},
    "qualifying": {"scored", "handed_over", "opted_out"},
    "scored": {"booking", "followup_sent", "parked", "handed_over", "opted_out"},
    "booking": {"closed", "handed_over", "opted_out"},
    "followup_sent": {"qualifying", "closed", "handed_over", "opted_out"},
    "parked": {"qualifying", "closed", "handed_over", "opted_out"},
    "handed_over": {"closed", "opted_out"},
    "closed": {"handed_over", "opted_out"},
    "opted_out": set(),
}


def transition(db, lead_id: str, status: str) -> None:
    from lead_automation.crm import audit

    current = db.execute("SELECT status FROM leads WHERE id=?", (lead_id,)).fetchone()["status"]
    if current == status:
        return
    if status not in TRANSITIONS[current]:
        raise ValueError(f"invalid lead transition {current} -> {status}")
    db.execute(
        "UPDATE leads SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (status, lead_id),
    )
    audit(db, lead_id, "status_changed", previous=current, status=status)
