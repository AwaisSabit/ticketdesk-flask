from flask import Blueprint, render_template, request

from .db import TICKET_SELECT, list_agents, list_categories, query_all
from .domain import PRIORITIES, STATUSES, STATUS_LABELS, is_overdue
from .security import login_required

bp = Blueprint("tickets", __name__)


def filter_tickets(args):
    """Return tickets matching status/priority/assignee/category/text filters."""
    clauses, params = [], []
    if args.get("status") in STATUSES:
        clauses.append("t.status = ?")
        params.append(args["status"])
    if args.get("priority") in PRIORITIES:
        clauses.append("t.priority = ?")
        params.append(args["priority"])
    if args.get("category_id"):
        clauses.append("t.category_id = ?")
        params.append(args["category_id"])
    assignee = args.get("assignee_id")
    if assignee == "unassigned":
        clauses.append("t.assignee_id IS NULL")
    elif assignee:
        clauses.append("t.assignee_id = ?")
        params.append(assignee)
    text = (args.get("q") or "").strip()
    if text:
        like = f"%{text}%"
        clauses.append(
            "(t.title LIKE ? OR t.description LIKE ? OR t.requester_name LIKE ?"
            " OR t.requester_email LIKE ?)"
        )
        params.extend([like, like, like, like])
    sql = TICKET_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sort = args.get("sort", "created")
    order = {
        "created": "t.created_at DESC",
        "due": "t.sla_due_at ASC",
        "updated": "t.updated_at DESC",
    }.get(sort, "t.created_at DESC")
    sql += f" ORDER BY {order}"
    tickets = query_all(sql, params)
    if args.get("overdue") == "1":
        tickets = [t for t in tickets if is_overdue(t)]
    return tickets


@bp.route("/tickets")
@login_required
def list_tickets():
    tickets = filter_tickets(request.args)
    return render_template(
        "tickets.html",
        tickets=tickets,
        categories=list_categories(),
        agents=list_agents(),
        statuses=STATUSES,
        priorities=PRIORITIES,
        status_labels=STATUS_LABELS,
        filters=request.args,
        is_overdue=is_overdue,
    )
# MORE_ROUTES
