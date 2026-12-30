import re

from tests.conftest import csrf_from, login


def test_dashboard_redirects_to_login_when_logged_out(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_login_page_shows_demo_login(client):
    html = client.get("/login").get_data(as_text=True)
    assert "admin" in html and "demo1234" in html


def test_login_with_demo_credentials(client):
    response = login(client)
    assert response.status_code == 302
    assert client.get("/").status_code == 200


def test_login_with_wrong_password_fails(client):
    response = login(client, password="wrong-password")
    assert response.status_code == 200
    assert "Invalid username or password" in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_login_with_unknown_user_fails(client):
    response = login(client, username="nobody")
    assert "Invalid username or password" in response.get_data(as_text=True)


def test_agent_can_also_log_in(client):
    assert login(client, username="maya").status_code == 302
    assert "Maya Chen" in client.get("/").get_data(as_text=True)


def test_logout_ends_the_session(auth_client):
    token = csrf_from(auth_client.get("/").get_data(as_text=True))
    response = auth_client.post("/logout", data={"_csrf_token": token})
    assert response.status_code == 302
    assert auth_client.get("/").status_code == 302


def test_post_without_csrf_token_is_rejected(client):
    response = client.post(
        "/login", data={"username": "admin", "password": "demo1234"})
    assert response.status_code == 400


def headline_numbers(html):
    return [int(n) for n in re.findall(r'class="num">(\d+)<', html)]


def test_dashboard_headline_numbers_on_seeded_data(auth_client):
    html = auth_client.get("/").get_data(as_text=True)
    total, active, done, overdue, unassigned = headline_numbers(html)
    assert (total, active, done, overdue, unassigned) == (14, 9, 5, 3, 2)
    assert active + done == total


def test_dashboard_lists_overdue_and_recent_tickets(auth_client):
    html = auth_client.get("/").get_data(as_text=True)
    assert "Overdue now" in html
    assert "Cannot sign in after password reset" in html
    assert "Most recent tickets" in html


def test_favicon_is_served(client):
    response = client.get("/favicon.ico")
    assert response.status_code == 200
    assert b"<svg" in response.data


def test_stylesheet_is_served_and_linked(auth_client):
    assert auth_client.get("/static/style.css").status_code == 200
    html = auth_client.get("/").get_data(as_text=True)
    assert "style.css" in html and "favicon.svg" in html
