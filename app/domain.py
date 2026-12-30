import re
from datetime import timedelta

from .db import parse_iso, utcnow

STATUSES = ("open", "in_progress", "waiting", "resolved", "closed")
ACTIVE_STATUSES = ("open", "in_progress", "waiting")
DONE_STATUSES = ("resolved", "closed")
PRIORITIES = ("urgent", "high", "medium", "low")

# Hours from creation until the ticket is due, by priority.
SLA_HOURS = {"urgent": 4, "high": 24, "medium": 72, "low": 168}

STATUS_LABELS = {
    "open": "Open",
    "in_progress": "In progress",
    "waiting": "Waiting",
    "resolved": "Resolved",
    "closed": "Closed",
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def sla_due(created_at, priority):
    return parse_iso(created_at) + timedelta(hours=SLA_HOURS[priority])


def is_active(ticket):
    return ticket["status"] in ACTIVE_STATUSES


def is_overdue(ticket, now=None):
    """Only active tickets can be overdue; resolved/closed never count."""
    if not is_active(ticket):
        return False
    return parse_iso(ticket["sla_due_at"]) < (now or utcnow())


def validate_ticket(data, category_ids, agent_ids):
    """Return a list of human-readable errors for ticket form/API data."""
    errors = []
    title = (data.get("title") or "").strip()
    if len(title) < 5:
        errors.append("Title must be at least 5 characters.")
    if len(title) > 160:
        errors.append("Title must be 160 characters or fewer.")
    if not (data.get("description") or "").strip():
        errors.append("Description is required.")
    if not (data.get("requester_name") or "").strip():
        errors.append("Requester name is required.")
    email = (data.get("requester_email") or "").strip()
    if not EMAIL_RE.match(email):
        errors.append("A valid requester email is required.")
    if data.get("priority", "medium") not in PRIORITIES:
        errors.append("Priority must be urgent, high, medium or low.")
    if data.get("status", "open") not in STATUSES:
        errors.append("Status is not recognised.")
    try:
        category_id = int(data.get("category_id") or 0)
    except (TypeError, ValueError):
        category_id = 0
    if category_id not in category_ids:
        errors.append("Please choose a valid category.")
    assignee = data.get("assignee_id")
    if assignee not in (None, "", "unassigned"):
        try:
            assignee_id = int(assignee)
        except (TypeError, ValueError):
            assignee_id = -1
        if assignee_id not in agent_ids:
            errors.append("Please choose a valid assignee.")
    return errors


def dashboard_stats(tickets, now=None):
    """Headline counts, all over the same set of tickets.

    total == active + done, and overdue/unassigned only count active
    tickets, so the numbers on the dashboard always reconcile.
    """
    now = now or utcnow()
    total = len(tickets)
    active = [t for t in tickets if is_active(t)]
    done = [t for t in tickets if t["status"] in DONE_STATUSES]
    overdue = [t for t in active if is_overdue(t, now)]
    unassigned = [t for t in active if t["assignee_id"] is None]
    by_status = {s: sum(1 for t in tickets if t["status"] == s) for s in STATUSES}
    by_priority_active = {
        p: sum(1 for t in active if t["priority"] == p) for p in PRIORITIES
    }
    return {
        "total": total,
        "active": len(active),
        "done": len(done),
        "overdue": len(overdue),
        "unassigned_active": len(unassigned),
        "by_status": by_status,
        "by_priority_active": by_priority_active,
    }


def ticket_to_dict(ticket, now=None):
    return {
        "id": ticket["id"],
        "title": ticket["title"],
        "description": ticket["description"],
        "requester_name": ticket["requester_name"],
        "requester_email": ticket["requester_email"],
        "category_id": ticket["category_id"],
        "category": ticket["category_name"],
        "assignee_id": ticket["assignee_id"],
        "assignee": ticket["assignee_name"],
        "priority": ticket["priority"],
        "status": ticket["status"],
        "status_label": STATUS_LABELS[ticket["status"]],
        "is_overdue": is_overdue(ticket, now),
        "created_at": ticket["created_at"],
        "updated_at": ticket["updated_at"],
        "sla_due_at": ticket["sla_due_at"],
        "resolved_at": ticket["resolved_at"],
    }
