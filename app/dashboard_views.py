from flask import Blueprint, render_template

from .db import TICKET_SELECT, query_all
from .domain import STATUS_LABELS, dashboard_stats, is_overdue
from .security import login_required

bp = Blueprint("dashboard", __name__)


@bp.route("/")
@login_required
def index():
    tickets = query_all(TICKET_SELECT + " ORDER BY t.created_at DESC")
    stats = dashboard_stats(tickets)
    overdue = [t for t in tickets if is_overdue(t)][:5]
    recent = tickets[:5]
    return render_template(
        "dashboard.html",
        stats=stats,
        overdue=overdue,
        recent=recent,
        status_labels=STATUS_LABELS,
    )
