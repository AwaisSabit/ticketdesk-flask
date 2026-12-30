from datetime import datetime, timedelta, timezone

import pytest

from app.domain import (SLA_HOURS, dashboard_stats, is_overdue, sla_due,
                        validate_ticket)

NOW = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)


def make_ticket(status="open", priority="medium", hours_ago=1, assignee_id=1):
    created = NOW - timedelta(hours=hours_ago)
    return {
        "status": status,
        "priority": priority,
        "assignee_id": assignee_id,
        "created_at": created.isoformat(),
        "sla_due_at": sla_due(created, priority).isoformat(),
    }


@pytest.mark.parametrize("priority,hours", list(SLA_HOURS.items()))
def test_sla_due_adds_priority_hours(priority, hours):
    assert sla_due(NOW, priority) == NOW + timedelta(hours=hours)


def test_urgent_sla_is_shortest_and_low_is_longest():
    assert SLA_HOURS["urgent"] < SLA_HOURS["high"] < SLA_HOURS["medium"]
    assert SLA_HOURS["medium"] < SLA_HOURS["low"]


@pytest.mark.parametrize("status", ["open", "in_progress", "waiting"])
def test_active_ticket_past_due_is_overdue(status):
    ticket = make_ticket(status=status, priority="urgent", hours_ago=10)
    assert is_overdue(ticket, NOW) is True


@pytest.mark.parametrize("status", ["resolved", "closed"])
def test_done_ticket_is_never_overdue(status):
    ticket = make_ticket(status=status, priority="urgent", hours_ago=500)
    assert is_overdue(ticket, NOW) is False


def test_active_ticket_within_sla_is_not_overdue():
    assert is_overdue(make_ticket(priority="low", hours_ago=10), NOW) is False


def test_dashboard_stats_reconcile():
    tickets = [
        make_ticket(status="open", priority="urgent", hours_ago=10),
        make_ticket(status="waiting", priority="low", hours_ago=1, assignee_id=None),
        make_ticket(status="resolved", priority="urgent", hours_ago=500),
        make_ticket(status="closed", priority="high", hours_ago=500, assignee_id=None),
    ]
    stats = dashboard_stats(tickets, NOW)
    assert stats["total"] == 4
    assert stats["active"] + stats["done"] == stats["total"]
    assert stats["overdue"] == 1
    assert stats["unassigned_active"] == 1
    assert sum(stats["by_status"].values()) == 4
    assert sum(stats["by_priority_active"].values()) == stats["active"]


def valid_data(**overrides):
    data = {
        "title": "A clear ticket title",
        "description": "Something needs attention.",
        "requester_name": "Test Person",
        "requester_email": "person@example.com",
        "category_id": "1",
        "assignee_id": "1",
        "priority": "high",
        "status": "open",
    }
    data.update(overrides)
    return data


def test_validate_accepts_good_ticket():
    assert validate_ticket(valid_data(), {1, 2}, {1, 2}) == []


@pytest.mark.parametrize("overrides", [
    {"title": "Hi"},
    {"title": "x" * 161},
    {"description": ""},
    {"requester_name": ""},
    {"requester_email": "not-an-email"},
    {"priority": "whenever"},
    {"status": "pending"},
    {"category_id": "99"},
    {"category_id": ""},
    {"assignee_id": "99"},
    {"assignee_id": "abc"},
])
def test_validate_rejects_bad_ticket(overrides):
    assert validate_ticket(valid_data(**overrides), {1, 2}, {1, 2})


def test_validate_allows_unassigned():
    assert validate_ticket(valid_data(assignee_id=""), {1}, {1}) == []
