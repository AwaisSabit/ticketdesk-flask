import functools

from flask import Blueprint, jsonify, request, session

from .db import (TICKET_SELECT, get_ticket, list_agents, list_categories,
                 query_all)
from .domain import dashboard_stats, ticket_to_dict
from .security import current_user
from .tickets_views import add_reply, filter_tickets, insert_ticket, update_ticket

bp = Blueprint("api", __name__, url_prefix="/api")


def api_login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify({"error": "Login required."}), 401
        return view(*args, **kwargs)

    return wrapped


@bp.route("/health")
def health():
    return jsonify({"status": "ok", "service": "ticketdesk"})


@bp.route("/tickets")
@api_login_required
def api_tickets():
    tickets = filter_tickets(request.args)
    return jsonify({
        "count": len(tickets),
        "tickets": [ticket_to_dict(t) for t in tickets],
    })


@bp.route("/stats")
@api_login_required
def api_stats():
    tickets = query_all(TICKET_SELECT)
    return jsonify(dashboard_stats(tickets))


@bp.route("/categories")
@api_login_required
def api_categories():
    return jsonify({"categories": [dict(c) for c in list_categories()]})


@bp.route("/agents")
@api_login_required
def api_agents():
    agents = [
        {"id": a["id"], "username": a["username"],
         "display_name": a["display_name"], "role": a["role"]}
        for a in list_agents()
    ]
    return jsonify({"agents": agents})
@bp.route("/tickets", methods=["POST"])
@api_login_required
def api_create_ticket():
    data = request.get_json(silent=True) or {}
    ticket_id, errors = insert_ticket(data, current_user()["display_name"])
    if errors:
        return jsonify({"errors": errors}), 400
    return jsonify(ticket_to_dict(get_ticket(ticket_id))), 201


@bp.route("/tickets/<int:ticket_id>")
@api_login_required
def api_ticket_detail(ticket_id):
    ticket = get_ticket(ticket_id)
    if ticket is None:
        return jsonify({"error": "Ticket not found."}), 404
    result = ticket_to_dict(ticket)
    result["replies"] = [
        dict(r) for r in query_all(
            "SELECT id, author_name, body, is_internal, created_at FROM replies"
            " WHERE ticket_id = ? ORDER BY created_at, id", (ticket_id,))
    ]
    for reply in result["replies"]:
        reply["is_internal"] = bool(reply["is_internal"])
    result["activity"] = [
        dict(h) for h in query_all(
            "SELECT actor_name, action, detail, created_at FROM activity"
            " WHERE ticket_id = ? ORDER BY created_at DESC, id DESC", (ticket_id,))
    ]
    return jsonify(result)
@bp.route("/tickets/<int:ticket_id>", methods=["PATCH"])
@api_login_required
def api_update_ticket(ticket_id):
    ticket = get_ticket(ticket_id)
    if ticket is None:
        return jsonify({"error": "Ticket not found."}), 404
    data = dict(ticket)
    data.update(request.get_json(silent=True) or {})
    # sqlite Row keys include joined names; keep only editable fields.
    editable = ("title", "description", "requester_name", "requester_email",
                "category_id", "assignee_id", "priority", "status")
    data = {k: data.get(k) for k in editable}
    errors = update_ticket(ticket, data, current_user()["display_name"])
    if errors:
        return jsonify({"errors": errors}), 400
    return jsonify(ticket_to_dict(get_ticket(ticket_id)))


@bp.route("/tickets/<int:ticket_id>/replies", methods=["POST"])
@api_login_required
def api_add_reply(ticket_id):
    if get_ticket(ticket_id) is None:
        return jsonify({"error": "Ticket not found."}), 404
    data = request.get_json(silent=True) or {}
    error = add_reply(ticket_id, current_user(), data.get("body"),
                      bool(data.get("is_internal")))
    if error:
        return jsonify({"errors": [error]}), 400
    return jsonify({"ok": True}), 201

