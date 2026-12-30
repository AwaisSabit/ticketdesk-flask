import functools

from flask import Blueprint, jsonify, request, session

from .db import TICKET_SELECT, list_agents, list_categories, query_all
from .domain import dashboard_stats, ticket_to_dict
from .tickets_views import filter_tickets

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
# MORE_API
