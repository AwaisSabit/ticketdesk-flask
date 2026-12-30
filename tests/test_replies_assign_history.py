from tests.conftest import form_token


def post_reply(client, ticket_id=1, body="We are looking into this now.",
               internal=False):
    data = {"body": body, "_csrf_token": form_token(client, f"/tickets/{ticket_id}")}
    if internal:
        data["is_internal"] = "1"
    return client.post(f"/tickets/{ticket_id}/reply", data=data)


def test_public_reply_appears_on_ticket(auth_client):
    assert post_reply(auth_client).status_code == 302
    html = auth_client.get("/tickets/1").get_data(as_text=True)
    assert "We are looking into this now." in html
    assert "Public reply" in html


def test_internal_note_is_labelled(auth_client):
    post_reply(auth_client, body="Checked the logs, waiting on vendor.",
               internal=True)
    html = auth_client.get("/tickets/1").get_data(as_text=True)
    assert "Internal note" in html
    assert "Checked the logs" in html


def test_empty_reply_is_rejected(auth_client):
    post_reply(auth_client, body="   ")
    ticket = auth_client.get("/api/tickets/1").get_json()
    assert ticket["replies"] == []


def test_reply_to_unknown_ticket_is_404(auth_client):
    token = form_token(auth_client, "/tickets/1")
    response = auth_client.post(
        "/tickets/9999/reply", data={"body": "Hello", "_csrf_token": token})
    assert response.status_code == 404


def test_assign_ticket_to_agent(auth_client):
    agents = auth_client.get("/api/agents").get_json()["agents"]
    sam = next(a for a in agents if a["username"] == "sam")
    token = form_token(auth_client, "/tickets/6")
    response = auth_client.post(
        "/tickets/6/assign",
        data={"assignee_id": str(sam["id"]), "_csrf_token": token})
    assert response.status_code == 302
    ticket = auth_client.get("/api/tickets/6").get_json()
    assert ticket["assignee"] == "Sam Ortiz"
    assert auth_client.get("/api/stats").get_json()["unassigned_active"] == 1


def test_unassign_ticket(auth_client):
    token = form_token(auth_client, "/tickets/1")
    auth_client.post("/tickets/1/assign",
                     data={"assignee_id": "", "_csrf_token": token})
    assert auth_client.get("/api/tickets/1").get_json()["assignee"] is None


def test_assign_to_unknown_agent_is_rejected(auth_client):
    token = form_token(auth_client, "/tickets/1")
    auth_client.post("/tickets/1/assign",
                     data={"assignee_id": "9999", "_csrf_token": token})
    assert auth_client.get("/api/tickets/1").get_json()["assignee"] == "Maya Chen"


def test_history_records_creation_and_assignment(auth_client):
    html = auth_client.get("/tickets/1").get_data(as_text=True)
    assert "Activity history" in html
    assert "created" in html and "assigned" in html


def test_history_records_replies(auth_client):
    post_reply(auth_client)
    actions = [h["action"] for h in
               auth_client.get("/api/tickets/1").get_json()["activity"]]
    assert "reply" in actions
