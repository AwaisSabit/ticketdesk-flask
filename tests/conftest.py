import re

import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE": str(tmp_path / "test.db"),
        "SECRET_KEY": "test-key",
    })


@pytest.fixture()
def client(app):
    return app.test_client()


def csrf_from(html):
    match = re.search(r'name="_csrf_token" value="([^"]+)"', html)
    assert match, "CSRF token not found in page"
    return match.group(1)


def login(client, username="admin", password="demo1234"):
    page = client.get("/login")
    token = csrf_from(page.get_data(as_text=True))
    return client.post(
        "/login",
        data={"username": username, "password": password, "_csrf_token": token},
    )


@pytest.fixture()
def auth_client(client):
    response = login(client)
    assert response.status_code == 302
    return client


def form_token(client, path):
    page = client.get(path)
    assert page.status_code == 200
    return csrf_from(page.get_data(as_text=True))
