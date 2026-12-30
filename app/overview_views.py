from flask import Blueprint, render_template

from .db import query_all
from .security import login_required

bp = Blueprint("overview", __name__)

ACTIVE = "('open', 'in_progress', 'waiting')"


@bp.route("/categories")
@login_required
def categories():
    rows = query_all(
        f"""
        SELECT c.*, COUNT(t.id) AS total,
               SUM(CASE WHEN t.status IN {ACTIVE} THEN 1 ELSE 0 END) AS active
        FROM categories c LEFT JOIN tickets t ON t.category_id = c.id
        GROUP BY c.id ORDER BY c.name
        """
    )
    return render_template("overview.html", heading="Categories", rows=rows,
                           kind="category")


@bp.route("/agents")
@login_required
def agents():
    rows = query_all(
        f"""
        SELECT u.display_name AS name, u.username, u.role,
               COUNT(t.id) AS total,
               SUM(CASE WHEN t.status IN {ACTIVE} THEN 1 ELSE 0 END) AS active
        FROM users u LEFT JOIN tickets t ON t.assignee_id = u.id
        WHERE u.is_active = 1
        GROUP BY u.id ORDER BY u.display_name
        """
    )
    unassigned = query_all(
        f"SELECT COUNT(*) AS n FROM tickets WHERE assignee_id IS NULL"
        f" AND status IN {ACTIVE}"
    )[0]["n"]
    return render_template("overview.html", heading="Agents", rows=rows,
                           kind="agent", unassigned=unassigned)
