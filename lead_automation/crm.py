import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from lead_automation.intake import LeadEvent

SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id TEXT PRIMARY KEY, source TEXT NOT NULL, contact TEXT NOT NULL,
    qualification TEXT, score TEXT, reason TEXT, confidence REAL, signals TEXT,
    status TEXT NOT NULL DEFAULT 'new', owner TEXT, clarify_until REAL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS identities (
    kind TEXT NOT NULL, value TEXT NOT NULL, lead_id TEXT NOT NULL REFERENCES leads(id),
    PRIMARY KEY (kind, value)
);
CREATE TABLE IF NOT EXISTS events (
    source TEXT NOT NULL, event_id TEXT NOT NULL, lead_id TEXT NOT NULL REFERENCES leads(id),
    message TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
    state TEXT NOT NULL DEFAULT 'pending', available_at REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (source, event_id)
);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY, lead_id TEXT NOT NULL REFERENCES leads(id),
    kind TEXT NOT NULL, details TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class IdentityConflict(Exception):
    pass


def initialize(path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with transaction(path) as db:
        db.executescript(SCHEMA)


@contextmanager
def transaction(path: str):
    db = sqlite3.connect(path, timeout=2)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def database_path() -> str:
    return os.getenv("LEAD_DB", "var/leads.sqlite3")


def audit(db: sqlite3.Connection, lead_id: str, kind: str, **details) -> None:
    db.execute(
        "INSERT INTO activity (lead_id,kind,details) VALUES (?,?,?)",
        (lead_id, kind, json.dumps(details)),
    )


def capture(db: sqlite3.Connection, event: LeadEvent) -> tuple[str, bool]:
    existing = db.execute(
        "SELECT lead_id FROM events WHERE source=? AND event_id=?",
        (event.source, event.event_id),
    ).fetchone()
    if existing:
        return existing["lead_id"], True

    matches = set()
    for kind, value in event.identities().items():
        match = db.execute(
            "SELECT lead_id FROM identities WHERE kind=? AND value=?", (kind, value)
        ).fetchone()
        if match:
            matches.add(match["lead_id"])
    if len(matches) > 1:
        raise IdentityConflict("identifiers refer to different leads")

    contact = event.contact.model_dump(exclude_none=True)
    if matches:
        lead_id = matches.pop()
        previous = db.execute("SELECT contact FROM leads WHERE id=?", (lead_id,)).fetchone()
        merged = json.loads(previous["contact"]) | contact
        db.execute(
            "UPDATE leads SET contact=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (json.dumps(merged), lead_id),
        )
    else:
        lead_id = uuid4().hex
        db.execute(
            "INSERT INTO leads (id,source,contact) VALUES (?,?,?)",
            (lead_id, event.source, json.dumps(contact)),
        )

    db.executemany(
        "INSERT OR IGNORE INTO identities VALUES (?,?,?)",
        [(kind, value, lead_id) for kind, value in event.identities().items()],
    )
    db.execute(
        "INSERT INTO events (source,event_id,lead_id,message) VALUES (?,?,?,?)",
        (event.source, event.event_id, lead_id, event.message),
    )
    audit(db, lead_id, "captured", source=event.source, message_length=len(event.message))
    return lead_id, False
