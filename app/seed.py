from datetime import timedelta

from .db import execute, get_db, log_activity, query_one, to_iso, utcnow
from .domain import sla_due
from .security import hash_password

DEMO_PASSWORD = "demo1234"

AGENTS = [
    ("admin", "Admin User", "admin"),
    ("maya", "Maya Chen", "agent"),
    ("omar", "Omar Farouk", "agent"),
    ("priya", "Priya Nair", "agent"),
    ("sam", "Sam Ortiz", "agent"),
]

CATEGORIES = [
    ("Account Access", "Sign-in, passwords and account recovery"),
    ("Billing", "Invoices, payments and refunds"),
    ("Technical Support", "Errors, outages and how-to help"),
    ("Product Question", "Questions about features and plans"),
    ("Service Request", "New setups, changes and appointments"),
]

# title, description, requester, email, category, assignee username or None,
# priority, status, hours ago created
TICKETS = [
    ("Cannot sign in after password reset",
     "Password reset email arrived but the new password is rejected.",
     "Lena Fischer", "lena@example.com", "Account Access", "maya",
     "urgent", "open", 10),
    ("Invoice shows the wrong total",
     "March invoice total does not match the quoted amount.",
     "Diego Ramos", "diego@example.com", "Billing", "omar",
     "high", "in_progress", 30),
    ("Dashboard charts load very slowly",
     "Charts take over a minute to appear on weekday mornings.",
     "Grace Liu", "grace@example.com", "Technical Support", "priya",
     "medium", "waiting", 100),
    ("Two-factor codes arrive late",
     "Codes arrive after they have already expired.",
     "Tom Becker", "tom@example.com", "Account Access", "maya",
     "urgent", "in_progress", 1),
    ("Refund for a duplicate payment",
     "The same payment was taken twice on Monday.",
     "Aisha Bello", "aisha@example.com", "Billing", "omar",
     "high", "open", 5),
    ("How do I export my monthly report?",
     "Need the steps to export a report as a spreadsheet.",
     "Ivan Petrov", "ivan@example.com", "Product Question", None,
     "medium", "open", 20),
    ("Request a second workspace",
     "Please set up a separate workspace for the training team.",
     "Nora Haddad", "nora@example.com", "Service Request", "sam",
     "low", "waiting", 50),
    ("Mobile app crashes on the settings page",
     "The app closes every time settings are opened.",
     "Ken Watanabe", "ken@example.com", "Technical Support", "priya",
     "medium", "in_progress", 10),
    ("Update the billing contact email",
     "Invoices should go to the finance mailbox instead.",
     "Sara Lindqvist", "sara@example.com", "Billing", None,
     "low", "open", 20),
    ("Password reset link expired too quickly",
     "Link expired before it could be used; a fresh one worked.",
     "Paul Mensah", "paul@example.com", "Account Access", "maya",
     "high", "resolved", 80),
    ("Printer setup for the front desk",
     "New printer needed configuring for the front desk team.",
     "Ruth Adler", "ruth@example.com", "Service Request", "sam",
     "medium", "resolved", 120),
    ("Question about annual plan discount",
     "Asked whether annual billing is cheaper than monthly.",
     "Hugo Silva", "hugo@example.com", "Product Question", "omar",
     "low", "closed", 200),
    ("Intermittent error saving a form",
     "Saving failed twice, then worked after a refresh.",
     "Mina Park", "mina@example.com", "Technical Support", "priya",
     "high", "resolved", 60),
    ("Old account needs closing",
     "Former staff account was disabled and closed as requested.",
     "Owen Doyle", "owen@example.com", "Account Access", "admin",
     "medium", "closed", 300),
]


def seed_demo_data(now=None):
    """Insert demo users, categories and tickets once, on an empty database."""
    if query_one("SELECT id FROM users LIMIT 1"):
        return False
    now = now or utcnow()
    user_ids = {}
    for username, display_name, role in AGENTS:
        cur = execute(
            "INSERT INTO users (username, display_name, password_hash, role, created_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (username, display_name, hash_password(DEMO_PASSWORD), role, to_iso(now)),
        )
        user_ids[username] = cur.lastrowid
    category_ids = {}
    for name, description in CATEGORIES:
        cur = execute(
            "INSERT INTO categories (name, description) VALUES (?, ?)",
            (name, description),
        )
        category_ids[name] = cur.lastrowid
    for (title, description, requester, email, category, assignee,
         priority, status, hours_ago) in TICKETS:
        created = now - timedelta(hours=hours_ago)
        resolved_at = to_iso(created + timedelta(hours=6)) if status in (
            "resolved", "closed") else None
        cur = execute(
            "INSERT INTO tickets (title, description, requester_name, requester_email,"
            " category_id, assignee_id, priority, status, created_at, updated_at,"
            " sla_due_at, resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (title, description, requester, email, category_ids[category],
             user_ids.get(assignee), priority, status, to_iso(created),
             to_iso(created), to_iso(sla_due(created, priority)), resolved_at),
        )
        log_activity(cur.lastrowid, "System", "created",
                     "Ticket created from the demo seed.", when=created)
        if assignee:
            log_activity(cur.lastrowid, "System", "assigned",
                         f"Assigned to {assignee}.", when=created)
    get_db().commit()
    return True
