from tests.conftest import form_token


def ticket_form(client, **overrides):
    data = {
        "title": "New printer will not connect",
        "description": "The office printer drops off the network.",
        "requester_name": "Jamie Fox",
        "requester_email": "jamie@example.com",
        "category_id": "3",
        "assignee_id": "",
        "priority": "high",
        "status": "open",
        "_csrf_token": form_token(client, "/tickets/new"),
    }
    data.update(overrides)
    return data


def test_create_ticket_redirects_to_detail(auth_client):
    response = auth_client.post("/tickets/new", data=ticket_form(auth_client))
    assert response.status_code == 302
    assert "/tickets/" in response.headers["Location"]
    html = auth_client.get(response.headers["Location"]).get_data(as_text=True)
    assert "New printer will not connect" in html
    assert "Jamie Fox" in html


def test_created_ticket_appears_in_list_and_counts(auth_client):
    auth_client.post("/tickets/new", data=ticket_form(auth_client))
    assert "New printer will not connect" in \
        auth_client.get("/tickets").get_data(as_text=True)
    assert auth_client.get("/api/stats").get_json()["total"] == 15


def test_create_ticket_with_bad_email_is_rejected(auth_client):
    response = auth_client.post(
        "/tickets/new",
        data=ticket_form(auth_client, requester_email="not-an-email"))
    assert response.status_code == 200
    assert "valid requester email" in response.get_data(as_text=True)
    assert auth_client.get("/api/stats").get_json()["total"] == 14


def test_create_ticket_with_short_title_is_rejected(auth_client):
    response = auth_client.post(
        "/tickets/new", data=ticket_form(auth_client, title="Hi"))
    assert "at least 5 characters" in response.get_data(as_text=True)


def test_create_ticket_requires_login(client):
    assert client.get("/tickets/new").status_code == 302


def test_edit_ticket_changes_status_and_priority(auth_client):
    data = ticket_form(auth_client, title="Cannot sign in after password reset",
                       status="resolved", priority="low")
    data["_csrf_token"] = form_token(auth_client, "/tickets/1/edit")
    response = auth_client.post("/tickets/1/edit", data=data)
    assert response.status_code == 302
    ticket = auth_client.get("/api/tickets/1").get_json()
    assert ticket["status"] == "resolved"
    assert ticket["priority"] == "low"
    assert ticket["resolved_at"] is not None
    assert ticket["is_overdue"] is False


def test_reopening_a_ticket_clears_resolved_at(auth_client):
    data = ticket_form(auth_client, status="open")
    data["_csrf_token"] = form_token(auth_client, "/tickets/10/edit")
    auth_client.post("/tickets/10/edit", data=data)
    ticket = auth_client.get("/api/tickets/10").get_json()
    assert ticket["status"] == "open"
    assert ticket["resolved_at"] is None


def test_edit_unknown_ticket_is_404(auth_client):
    assert auth_client.get("/tickets/9999/edit").status_code == 404


def test_detail_unknown_ticket_is_404(auth_client):
    assert auth_client.get("/tickets/9999").status_code == 404
