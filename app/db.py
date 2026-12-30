import sqlite3
from datetime import datetime, timezone

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'agent',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    requester_name TEXT NOT NULL,
    requester_email TEXT NOT NULL,
    category_id INTEGER NOT NULL REFERENCES categories(id),
    assignee_id INTEGER REFERENCES users(id),
    priority TEXT NOT NULL DEFAULT 'medium',
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    sla_due_at TEXT NOT NULL,
    resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    author_id INTEGER REFERENCES users(id),
    author_name TEXT NOT NULL,
    body TEXT NOT NULL,
    is_internal INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    actor_name TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_assignee ON tickets(assignee_id);
CREATE INDEX IF NOT EXISTS idx_replies_ticket ON replies(ticket_id);
CREATE INDEX IF NOT EXISTS idx_activity_ticket ON activity(ticket_id);
"""


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0)


def to_iso(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).replace(microsecond=0).isoformat()
    return value


def parse_iso(value):
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value)


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"])
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def query_all(sql, params=()):
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=()):
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=()):
    db = get_db()
    cur = db.execute(sql, params)
    db.commit()
    return cur


def log_activity(ticket_id, actor_name, action, detail="", when=None):
    execute(
        "INSERT INTO activity (ticket_id, actor_name, action, detail, created_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (ticket_id, actor_name, action, detail, to_iso(when or utcnow())),
    )


TICKET_SELECT = """
SELECT t.*, c.name AS category_name,
       u.display_name AS assignee_name, u.username AS assignee_username
FROM tickets t
JOIN categories c ON c.id = t.category_id
LEFT JOIN users u ON u.id = t.assignee_id
"""


def get_ticket(ticket_id):
    return query_one(TICKET_SELECT + " WHERE t.id = ?", (ticket_id,))


def list_categories():
    return query_all("SELECT * FROM categories ORDER BY name")


def list_agents():
    return query_all(
        "SELECT * FROM users WHERE is_active = 1 ORDER BY display_name"
    )
