import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from lead_automation.crm import audit
from lead_automation.scoring import transition

ZONE = ZoneInfo("Asia/Kolkata")
SLOT_COMMAND = re.compile(r"\s*(?:book|slot)\s+([1-3])\s*[.!]?\s*", re.I)

SCHEMA = """
CREATE TABLE IF NOT EXISTS booking_offers (
    lead_id TEXT NOT NULL REFERENCES leads(id), choice INTEGER NOT NULL,
    starts_at TEXT NOT NULL, PRIMARY KEY (lead_id, choice)
);
CREATE TABLE IF NOT EXISTS bookings (
    lead_id TEXT PRIMARY KEY REFERENCES leads(id), starts_at TEXT UNIQUE NOT NULL,
    platform TEXT NOT NULL DEFAULT 'Google Meet (simulated)',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def offer_slots(db, lead_id: str) -> str:
    now = datetime.now(ZONE)
    first = (now + timedelta(days=1)).replace(hour=11, minute=0, second=0, microsecond=0)
    occupied = {row["starts_at"] for row in db.execute("SELECT starts_at FROM bookings")}
    slots = []
    while len(slots) < 3:
        if first.weekday() < 5 and first.isoformat() not in occupied:
            slots.append(first)
        first += timedelta(days=1)
    db.executemany(
        "INSERT INTO booking_offers VALUES (?,?,?)",
        [(lead_id, number, slot.isoformat()) for number, slot in enumerate(slots, 1)],
    )
    choices = "; ".join(f"{number}. {slot:%a %d %b %Y, %H:%M} IST" for number, slot in enumerate(slots, 1))
    return f"Choose a simulated Google Meet consultation. {choices}. Reply BOOK 1, BOOK 2, or BOOK 3."


def reserve(db, lead_id: str, message: str) -> tuple[str, str | None]:
    choice = SLOT_COMMAND.fullmatch(message)
    if not choice:
        return "unrecognized_slot_reply", None
    offer = db.execute(
        "SELECT starts_at FROM booking_offers WHERE lead_id=? AND choice=?",
        (lead_id, int(choice[1])),
    ).fetchone()
    if not offer:
        return "slot_unavailable", None
    starts_at = datetime.fromisoformat(offer["starts_at"])
    if starts_at <= datetime.now(ZONE):
        return "slot_expired", None
    saved = db.execute(
        "INSERT OR IGNORE INTO bookings (lead_id,starts_at) VALUES (?,?)",
        (lead_id, offer["starts_at"]),
    )
    if not saved.rowcount:
        return "slot_unavailable", None
    audit(db, lead_id, "consultation_reserved", starts_at=offer["starts_at"], platform="Google Meet (simulated)")
    transition(db, lead_id, "closed")
    return "reserved", f"Your simulated Google Meet consultation is confirmed for {starts_at:%a %d %b %Y, %H:%M} IST. Your booking reference is {lead_id[:8]}."
