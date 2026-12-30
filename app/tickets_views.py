import csv
import io

from flask import (Blueprint, Response, abort, flash, redirect, render_template,
                   request, url_for)

from .db import (TICKET_SELECT, execute, get_ticket, list_agents,
                 list_categories, log_activity, query_all, to_iso, utcnow)
from .domain import (PRIORITIES, STATUSES, STATUS_LABELS, is_overdue, sla_due,
                     validate_ticket)
from .security import check_csrf, current_user, login_required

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
def insert_ticket(data, actor_name):
    """Validate and insert a ticket; return (ticket_id, errors)."""
    categories = list_categories()
    agents = list_agents()
    errors = validate_ticket(
        data, {c["id"] for c in categories}, {a["id"] for a in agents}
    )
    if errors:
        return None, errors
    now = utcnow()
    priority = data.get("priority") or "medium"
    status = data.get("status") or "open"
    assignee = data.get("assignee_id")
    assignee_id = int(assignee) if assignee not in (None, "", "unassigned") else None
    resolved_at = to_iso(now) if status in ("resolved", "closed") else None
    cur = execute(
        "INSERT INTO tickets (title, description, requester_name, requester_email,"
        " category_id, assignee_id, priority, status, created_at, updated_at,"
        " sla_due_at, resolved_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            data["title"].strip(), data["description"].strip(),
            data["requester_name"].strip(), data["requester_email"].strip(),
            int(data["category_id"]), assignee_id, priority, status,
            to_iso(now), to_iso(now), to_iso(sla_due(now, priority)), resolved_at,
        ),
    )
    log_activity(cur.lastrowid, actor_name, "created", "Ticket created.")
    if assignee_id:
        name = next(a["display_name"] for a in agents if a["id"] == assignee_id)
        log_activity(cur.lastrowid, actor_name, "assigned", f"Assigned to {name}.")
    return cur.lastrowid, []


@bp.route("/tickets/new", methods=["GET", "POST"])
@login_required
def new_ticket():
    errors = []
    if request.method == "POST":
        check_csrf()
        user = current_user()
        ticket_id, errors = insert_ticket(request.form, user["display_name"])
        if ticket_id:
            flash("Ticket created.")
            return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
        for error in errors:
            flash(error, "error")
    return render_template(
        "ticket_form.html",
        heading="Create a ticket",
        ticket=request.form if request.method == "POST" else {},
        categories=list_categories(),
        agents=list_agents(),
        priorities=PRIORITIES,
        statuses=STATUSES,
        status_labels=STATUS_LABELS,
    )
@bp.route("/tickets/<int:ticket_id>")
@login_required
def ticket_detail(ticket_id):
    ticket = get_ticket(ticket_id)
    if ticket is None:
        abort(404)
    replies = query_all(
        "SELECT * FROM replies WHERE ticket_id = ? ORDER BY created_at, id",
        (ticket_id,),
    )
    history = query_all(
        "SELECT * FROM activity WHERE ticket_id = ? ORDER BY created_at DESC, id DESC",
        (ticket_id,),
    )
    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        replies=replies,
        history=history,
        agents=list_agents(),
        status_labels=STATUS_LABELS,
        overdue=is_overdue(ticket),
    )
def add_reply(ticket_id, author, body, is_internal):
    body = (body or "").strip()
    if not body:
        return "Reply text is required."
    now = to_iso(utcnow())
    execute(
        "INSERT INTO replies (ticket_id, author_id, author_name, body,"
        " is_internal, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (ticket_id, author["id"], author["display_name"], body,
         1 if is_internal else 0, now),
    )
    execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now, ticket_id))
    kind = "internal note" if is_internal else "public reply"
    log_activity(ticket_id, author["display_name"], "reply", f"Added a {kind}.")
    return None


@bp.route("/tickets/<int:ticket_id>/reply", methods=["POST"])
@login_required
def reply(ticket_id):
    check_csrf()
    if get_ticket(ticket_id) is None:
        abort(404)
    error = add_reply(
        ticket_id, current_user(), request.form.get("body"),
        request.form.get("is_internal") == "1",
    )
    if error:
        flash(error, "error")
    else:
        flash("Reply added.")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
def update_ticket(ticket, data, actor_name):
    """Validate and apply an edit; return a list of errors."""
    categories = list_categories()
    agents = list_agents()
    errors = validate_ticket(
        data, {c["id"] for c in categories}, {a["id"] for a in agents}
    )
    if errors:
        return errors
    now = utcnow()
    priority = data.get("priority") or ticket["priority"]
    status = data.get("status") or ticket["status"]
    assignee = data.get("assignee_id")
    assignee_id = int(assignee) if assignee not in (None, "", "unassigned") else None
    if status in ("resolved", "closed"):
        resolved_at = ticket["resolved_at"] or to_iso(now)
    else:
        resolved_at = None
    execute(
        "UPDATE tickets SET title = ?, description = ?, requester_name = ?,"
        " requester_email = ?, category_id = ?, assignee_id = ?, priority = ?,"
        " status = ?, updated_at = ?, sla_due_at = ?, resolved_at = ? WHERE id = ?",
        (
            data["title"].strip(), data["description"].strip(),
            data["requester_name"].strip(), data["requester_email"].strip(),
            int(data["category_id"]), assignee_id, priority, status,
            to_iso(now), to_iso(sla_due(ticket["created_at"], priority)),
            resolved_at, ticket["id"],
        ),
    )
    changes = []
    if status != ticket["status"]:
        changes.append(f"status {ticket['status']} to {status}")
    if priority != ticket["priority"]:
        changes.append(f"priority {ticket['priority']} to {priority}")
    if assignee_id != ticket["assignee_id"]:
        changes.append("assignee changed")
    log_activity(ticket["id"], actor_name, "updated",
                 "; ".join(changes) if changes else "Ticket details edited.")
    return []


@bp.route("/tickets/<int:ticket_id>/edit", methods=["GET", "POST"])
@login_required
def edit_ticket(ticket_id):
    ticket = get_ticket(ticket_id)
    if ticket is None:
        abort(404)
    if request.method == "POST":
        check_csrf()
        errors = update_ticket(ticket, request.form, current_user()["display_name"])
        if not errors:
            flash("Ticket updated.")
            return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
        for error in errors:
            flash(error, "error")
        ticket = request.form
    return render_template(
        "ticket_form.html",
        heading=f"Edit ticket #{ticket_id}",
        ticket=ticket,
        categories=list_categories(),
        agents=list_agents(),
        priorities=PRIORITIES,
        statuses=STATUSES,
        status_labels=STATUS_LABELS,
    )
@bp.route("/tickets/<int:ticket_id>/assign", methods=["POST"])
@login_required
def assign(ticket_id):
    check_csrf()
    ticket = get_ticket(ticket_id)
    if ticket is None:
        abort(404)
    raw = request.form.get("assignee_id") or ""
    agents = {a["id"]: a for a in list_agents()}
    if raw == "":
        assignee_id, label = None, "Unassigned"
    elif raw.isdigit() and int(raw) in agents:
        assignee_id = int(raw)
        label = agents[assignee_id]["display_name"]
    else:
        flash("Please choose a valid assignee.", "error")
        return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
    execute(
        "UPDATE tickets SET assignee_id = ?, updated_at = ? WHERE id = ?",
        (assignee_id, to_iso(utcnow()), ticket_id),
    )
    log_activity(ticket_id, current_user()["display_name"], "assigned",
                 f"Assigned to {label}.")
    flash(f"Ticket assigned to {label}.")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
@bp.route("/tickets/export.csv")
@login_required
def export_csv():
    tickets = filter_tickets(request.args)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "id", "title", "requester_name", "requester_email", "category",
        "assignee", "priority", "status", "is_overdue", "created_at",
        "sla_due_at", "resolved_at",
    ])
    for t in tickets:
        writer.writerow([
            t["id"], t["title"], t["requester_name"], t["requester_email"],
            t["category_name"], t["assignee_name"] or "", t["priority"],
            t["status"], "yes" if is_overdue(t) else "no", t["created_at"],
            t["sla_due_at"], t["resolved_at"] or "",
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=tickets.csv"},
    )

