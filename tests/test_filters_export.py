import csv
import io


def api_ids(client, query=""):
    data = client.get(f"/api/tickets{query}").get_json()
    return data["count"], [t["id"] for t in data["tickets"]]


def test_filter_by_status(auth_client):
    count, _ = api_ids(auth_client, "?status=open")
    assert count == 4


def test_filter_by_priority(auth_client):
    count, _ = api_ids(auth_client, "?priority=urgent")
    assert count == 2


def test_filter_by_category(auth_client):
    categories = auth_client.get("/api/categories").get_json()["categories"]
    billing = next(c for c in categories if c["name"] == "Billing")
    count, _ = api_ids(auth_client, f"?category_id={billing['id']}")
    assert count == 3


def test_filter_by_assignee(auth_client):
    agents = auth_client.get("/api/agents").get_json()["agents"]
    maya = next(a for a in agents if a["username"] == "maya")
    count, _ = api_ids(auth_client, f"?assignee_id={maya['id']}")
    assert count == 3


def test_filter_unassigned(auth_client):
    count, ids = api_ids(auth_client, "?assignee_id=unassigned")
    assert count == 2
    assert set(ids) == {6, 9}


def test_filter_overdue_only(auth_client):
    count, ids = api_ids(auth_client, "?overdue=1")
    assert count == 3
    assert set(ids) == {1, 2, 3}


def test_search_by_title_text(auth_client):
    count, ids = api_ids(auth_client, "?q=invoice")
    assert count >= 1 and 2 in ids


def test_search_by_requester(auth_client):
    count, ids = api_ids(auth_client, "?q=Lena")
    assert ids == [1]


def test_search_with_no_match(auth_client):
    count, ids = api_ids(auth_client, "?q=zzzz-no-match")
    assert count == 0 and ids == []


def test_combined_filters(auth_client):
    count, ids = api_ids(auth_client, "?status=open&priority=high")
    assert ids == [5]


def test_ticket_list_page_shows_overdue_badge(auth_client):
    html = auth_client.get("/tickets?overdue=1").get_data(as_text=True)
    assert "Overdue" in html
    assert "3 ticket(s) found" in html


def test_categories_page_lists_categories(auth_client):
    html = auth_client.get("/categories").get_data(as_text=True)
    assert "Billing" in html and "Technical Support" in html


def test_agents_page_lists_agents_and_unassigned(auth_client):
    html = auth_client.get("/agents").get_data(as_text=True)
    assert "Maya Chen" in html
    assert "2 active ticket(s) are unassigned" in html


def test_csv_export_has_header_and_all_rows(auth_client):
    response = auth_client.get("/tickets/export.csv")
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    rows = list(csv.reader(io.StringIO(response.get_data(as_text=True))))
    assert rows[0][:3] == ["id", "title", "requester_name"]
    assert len(rows) == 15  # header plus 14 seeded tickets


def test_csv_export_respects_filters(auth_client):
    response = auth_client.get("/tickets/export.csv?status=closed")
    rows = list(csv.DictReader(io.StringIO(response.get_data(as_text=True))))
    assert len(rows) == 2
    assert all(r["status"] == "closed" for r in rows)
    assert all(r["is_overdue"] == "no" for r in rows)
