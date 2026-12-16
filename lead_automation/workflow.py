import json
import os
import re
import sqlite3
import time
from dataclasses import asdict

from lead_automation.booking import SCHEMA as BOOKING_SCHEMA, offer_slots, reserve
from lead_automation.crm import audit, transaction
from lead_automation.qualification import DEFAULT_PROMPT, INJECTION, SENSITIVE, Qualification, qualify
from lead_automation.scoring import score_lead, transition

MAX_MESSAGES = 3
CLARIFY_SECONDS = 24 * 60 * 60
OPT_OUT = re.compile(
    r"^\s*(?:stop|unsubscribe|opt[ -]?out)\s*[.!]?\s*$|"
    r"\b(?:stop (?:contacting|messaging|emailing) me|do not contact me|remove me from your list)\b",
    re.I,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY, lead_id TEXT NOT NULL REFERENCES leads(id),
    kind TEXT NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0, available_at REAL NOT NULL DEFAULT 0,
    UNIQUE (lead_id, kind)
);
CREATE TABLE IF NOT EXISTS errors (
    id INTEGER PRIMARY KEY, lead_id TEXT REFERENCES leads(id),
    stage TEXT NOT NULL, reason TEXT NOT NULL, reference TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def initialize_workflow(path: str) -> None:
    with transaction(path) as db:
        db.executescript(SCHEMA + BOOKING_SCHEMA)


def record_error(db, lead_id, stage, reason, reference=None) -> None:
    db.execute(
        "INSERT INTO errors (lead_id,stage,reason,reference) VALUES (?,?,?,?)",
        (lead_id, stage, reason, reference),
    )


def hand_over(db, lead_id: str, reason: str) -> None:
    transition(db, lead_id, "handed_over")
    db.execute("UPDATE leads SET clarify_until=NULL WHERE id=?", (lead_id,))
    db.execute(
        "UPDATE outbox SET state='cancelled' WHERE lead_id=? AND state='pending'", (lead_id,)
    )
    audit(db, lead_id, "handover", reason=reason)


def persist_score(db, lead_id: str, fields: Qualification, reachable: bool):
    score = score_lead(fields, reachable)
    db.execute(
        """UPDATE leads SET qualification=?, score=?, reason=?, confidence=?, signals=?,
           updated_at=CURRENT_TIMESTAMP WHERE id=?""",
        (fields.model_dump_json(), score.label, score.reason, score.confidence,
         json.dumps(score.signals), lead_id),
    )
    audit(db, lead_id, "scored", **asdict(score))
    return score


def guard_intake(db, lead_id: str, message: str) -> None:
    lead = db.execute("SELECT status, score FROM leads WHERE id=?", (lead_id,)).fetchone()
    if OPT_OUT.search(message):
        if lead["score"] is None:
            persist_score(db, lead_id, Qualification(), False)
        transition(db, lead_id, "opted_out")
        db.execute("UPDATE leads SET clarify_until=NULL WHERE id=?", (lead_id,))
        db.execute(
            "UPDATE outbox SET state='cancelled' WHERE lead_id=? AND state='pending'",
            (lead_id,),
        )
        audit(db, lead_id, "opted_out")
    elif lead["status"] not in {"closed", "handed_over", "opted_out"}:
        if SENSITIVE.search(message) or INJECTION.search(message):
            if lead["score"] is None:
                persist_score(db, lead_id, Qualification(), False)
            reason = "sensitive_message" if SENSITIVE.search(message) else "instruction_detected"
            hand_over(db, lead_id, reason)


def enqueue(db, lead_id: str, kind: str, body: str) -> bool:
    rows = db.execute(
        "SELECT kind FROM outbox WHERE lead_id=? AND state IN ('pending','sent')",
        (lead_id,),
    ).fetchall()
    if len(rows) >= MAX_MESSAGES or any(row["kind"] == kind for row in rows):
        return False
    result = db.execute(
        "INSERT OR IGNORE INTO outbox (lead_id,kind,body) VALUES (?,?,?)", (lead_id,kind,body)
    )
    return result.rowcount == 1


def route(db, lead_id: str, fields: Qualification, reachable: bool) -> None:
    score = persist_score(db, lead_id, fields, reachable)
    transition(db, lead_id, "scored")
    db.execute("UPDATE leads SET clarify_until=NULL WHERE id=?", (lead_id,))
    if score.confidence < 0.60 or (score.label != "Cold" and not reachable):
        hand_over(db, lead_id, "low_confidence_or_missing_contact")
    elif score.label == "Hot":
        enqueue(db, lead_id, "booking_offer", offer_slots(db, lead_id))
        transition(db, lead_id, "booking")
    elif score.label == "Warm":
        topic = "your website project" if re.search(r"web\s*site", fields.need or "", re.I) else "your technology project"
        enqueue(db, lead_id, "warm_followup", f"Thanks for reaching out about {topic}. Would you like to discuss the scope with our team?")
        transition(db, lead_id, "followup_sent")
    else:
        transition(db, lead_id, "parked")


def claim_event(path: str):
    now = time.time()
    with transaction(path) as db:
        event = db.execute(
            """SELECT e.* FROM events e
               WHERE e.state IN ('pending','working') AND e.available_at <= ?
               AND NOT EXISTS (
                   SELECT 1 FROM events earlier WHERE earlier.lead_id=e.lead_id
                   AND earlier.rowid<e.rowid AND earlier.state IN ('pending','working')
               )
               ORDER BY e.rowid LIMIT 1""", (now,),
        ).fetchone()
        if event:
            db.execute(
                """UPDATE events SET state='working', attempts=attempts+1, available_at=?
                   WHERE source=? AND event_id=?""",
                (now + 120, event["source"], event["event_id"]),
            )
        return event


def process_event(path: str, *, live: bool = False, prompt: str = DEFAULT_PROMPT) -> bool:
    event = claim_event(path)
    if event is None:
        return False
    key = (event["source"], event["event_id"])
    lead_id = event["lead_id"]
    try:
        with transaction(path) as db:
            lead = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
        extraction = None
        if lead["status"] in {"new", "qualifying", "followup_sent", "parked"}:
            extraction = qualify(event["message"], prompt, live)
        with transaction(path) as db:
            current = db.execute(
                "SELECT state, attempts FROM events WHERE source=? AND event_id=?", key
            ).fetchone()
            if current["state"] != "working" or current["attempts"] != event["attempts"] + 1:
                return True
            lead = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
            if extraction and lead["status"] in {"new", "qualifying", "followup_sent", "parked"}:
                apply_qualification(db, lead, extraction)
            elif lead["status"] == "booking":
                outcome, confirmation = reserve(db, lead_id, event["message"])
                if confirmation:
                    if not enqueue(db, lead_id, "booking_confirmation", confirmation):
                        transition(db, lead_id, "handed_over")
                        audit(db, lead_id, "handover", reason="booking_confirmation_message_cap")
                elif outcome == "unrecognized_slot_reply" and db.execute(
                    "SELECT 1 FROM events WHERE lead_id=? AND message=? AND state='done'",
                    (lead_id, event["message"]),
                ).fetchone():
                    audit(db, lead_id, "repeated_inquiry_ignored", source=event["source"])
                else:
                    hand_over(db, lead_id, outcome)
            db.execute("UPDATE events SET state='done' WHERE source=? AND event_id=?", key)
    except sqlite3.Error:
        with transaction(path) as db:
            attempts = event["attempts"] + 1
            db.execute(
                """UPDATE events SET state=?, available_at=?
                   WHERE source=? AND event_id=? AND state='working' AND attempts=?""",
                ("failed" if attempts >= 3 else "pending", time.time() + 2 ** attempts, *key, attempts),
            )
            if attempts >= 3:
                record_error(db, lead_id, "workflow", "database_write_failed", event["source"])
    return True


def apply_qualification(db, lead, extraction) -> None:
    lead_id = lead["id"]
    transition(db, lead_id, "qualifying")
    previous = json.loads(lead["qualification"] or "{}")
    fields = Qualification.model_validate(previous | extraction.fields.model_dump(exclude_none=True))
    reachable = db.execute("SELECT 1 FROM identities WHERE lead_id=?", (lead_id,)).fetchone() is not None
    audit(
        db, lead_id, "qualification", model=extraction.model, prompt=extraction.prompt,
        attempts=extraction.attempts, input_tokens=extraction.input_tokens,
        output_tokens=extraction.output_tokens, failure=extraction.failure,
        output_presence={name: value is not None for name, value in extraction.fields.model_dump().items()},
    )
    if extraction.failure or fields.sensitive:
        persist_score(db, lead_id, fields, reachable)
        if extraction.failure:
            record_error(db, lead_id, "qualification", extraction.failure)
        hand_over(db, lead_id, "model_failed" if extraction.failure else "sensitive_message")
        return

    score = score_lead(fields, reachable)
    question = None
    if not fields.need:
        question = "What technology service are you looking for?"
    elif score.label == "Warm" and not fields.budget and not fields.timeline:
        question = "What budget range and target date should we work with?"
    if reachable and question:
        if enqueue(db, lead_id, "clarification", question):
            persist_score(db, lead_id, fields, reachable)
            db.execute("UPDATE leads SET clarify_until=? WHERE id=?", (time.time() + CLARIFY_SECONDS, lead_id))
            return
    route(db, lead_id, fields, reachable)


def expire_clarifications(path: str) -> None:
    with transaction(path) as db:
        leads = db.execute(
            "SELECT * FROM leads WHERE status='qualifying' AND clarify_until <= ?", (time.time(),)
        ).fetchall()
        for lead in leads:
            fields = Qualification.model_validate_json(lead["qualification"])
            audit(db, lead["id"], "clarification_expired")
            route(db, lead["id"], fields, True)


def deliver_simulated(path: str, fail: bool = False) -> None:
    with transaction(path) as db:
        pending = db.execute(
            """SELECT o.*, l.status FROM outbox o JOIN leads l ON l.id=o.lead_id
               WHERE o.state='pending' AND o.available_at <= ? ORDER BY o.id""",
            (time.time(),),
        ).fetchall()
        for message in pending:
            lead_id = message["lead_id"]
            current = db.execute(
                "SELECT o.state, l.status FROM outbox o JOIN leads l ON l.id=o.lead_id WHERE o.id=?",
                (message["id"],),
            ).fetchone()
            if current["state"] != "pending":
                continue
            if current["status"] in {"opted_out", "handed_over"}:
                db.execute("UPDATE outbox SET state='cancelled' WHERE id=?", (message["id"],))
                continue
            if fail:
                attempts = message["attempts"] + 1
                db.execute(
                    "UPDATE outbox SET state=?, attempts=?, available_at=? WHERE id=?",
                    ("failed" if attempts >= 3 else "pending", attempts, time.time() + 2 ** attempts, message["id"]),
                )
                if attempts >= 3:
                    record_error(db, lead_id, "delivery", "simulated_delivery_failure", str(message["id"]))
                    hand_over(db, lead_id, "delivery_failed")
                continue
            db.execute("UPDATE outbox SET state='sent' WHERE id=?", (message["id"],))
            audit(db, lead_id, "simulated_delivery", action=message["kind"])


def run_cycle(path: str) -> None:
    for _ in range(20):
        if not process_event(path, live=os.getenv("LEAD_LIVE") == "1", prompt=os.getenv("LEAD_PROMPT", DEFAULT_PROMPT)):
            break
    expire_clarifications(path)
    deliver_simulated(path)
