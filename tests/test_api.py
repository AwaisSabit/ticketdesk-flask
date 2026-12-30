def test_health_endpoint_is_public(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_api_requires_login(client):
    assert client.get("/api/tickets").status_code == 401
    assert client.get("/api/stats").status_code == 401
    assert client.post("/api/tickets", json={}).status_code == 401


def test_api_stats_match_dashboard(auth_client):
    stats = auth_client.get("/api/stats").get_json()
    assert stats["total"] == 14
    assert stats["active"] + stats["done"] == stats["total"]
    assert stats["overdue"] == 3
    assert stats["unassigned_active"] == 2


def test_api_ticket_detail_includes_replies_and_activity(auth_client):
    ticket = auth_client.get("/api/tickets/1").get_json()
    assert ticket["title"] == "Cannot sign in after password reset"
    assert ticket["is_overdue"] is True
    assert ticket["assignee"] == "Maya Chen"
    assert "replies" in ticket and "activity" in ticket


def test_api_unknown_ticket_is_404(auth_client):
    assert auth_client.get("/api/tickets/9999").status_code == 404


def test_api_create_ticket(auth_client):
    response = auth_client.post("/api/tickets", json={
        "title": "API created ticket",
        "description": "Created through the JSON API.",
        "requester_name": "Robin Ellis",
        "requester_email": "robin@example.com",
        "category_id": 1,
        "priority": "urgent",
    })
    assert response.status_code == 201
    ticket = response.get_json()
    assert ticket["status"] == "open"
    assert ticket["is_overdue"] is False
    assert ticket["sla_due_at"] > ticket["created_at"]


def test_api_create_ticket_validation_errors(auth_client):
    response = auth_client.post("/api/tickets", json={"title": "Hi"})
    assert response.status_code == 400
    assert response.get_json()["errors"]


def test_api_patch_status(auth_client):
    response = auth_client.patch("/api/tickets/1", json={"status": "waiting"})
    assert response.status_code == 200
    assert response.get_json()["status"] == "waiting"


def test_api_patch_rejects_bad_status(auth_client):
    response = auth_client.patch("/api/tickets/1", json={"status": "pending"})
    assert response.status_code == 400


def test_api_add_reply_and_internal_note(auth_client):
    response = auth_client.post(
        "/api/tickets/1/replies", json={"body": "Public update for requester."})
    assert response.status_code == 201
    response = auth_client.post(
        "/api/tickets/1/replies",
        json={"body": "Private team note.", "is_internal": True})
    assert response.status_code == 201
    replies = auth_client.get("/api/tickets/1").get_json()["replies"]
    assert [r["is_internal"] for r in replies] == [False, True]


def test_api_categories_and_agents(auth_client):
    categories = auth_client.get("/api/categories").get_json()["categories"]
    assert len(categories) == 5
    agents = auth_client.get("/api/agents").get_json()["agents"]
    assert len(agents) == 5
    assert all("password_hash" not in a for a in agents)
