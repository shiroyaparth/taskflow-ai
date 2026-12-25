import os
import tempfile

os.environ.update(
    DATABASE_URL=f"sqlite:///{tempfile.mkdtemp()}/test.db", SECRET_KEY="test-secret-" * 4,
    OPENROUTER_API_KEY="", SMTP_HOST="test", SMTP_FROM="a@example.com", FRONTEND_URL="http://test",
)

import pytest
from fastapi.testclient import TestClient

from app import limits, models, reset
from app.database import engine
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    models.Base.metadata.drop_all(engine)
    models.Base.metadata.create_all(engine)
    limits._hits.clear()


def login(email, password="password123"):
    return client.post("/login", json={"email": email, "password": password})


def signup(email):
    client.post("/register", json={"name": "T", "email": email, "password": "password123"})
    return {"Authorization": "Bearer " + login(email).json()["access_token"]}


def test_users_cannot_see_each_others_tasks():
    a, b = signup("a@example.com"), signup("b@example.com")
    task = client.post("/tasks", json={"title": "secret plan"}, headers=a).json()
    assert client.get(f"/tasks/{task['id']}", headers=b).status_code == 404
    assert "secret plan" not in client.post("/ai/chat", json={"prompt": "hi"}, headers=b).text


def test_reopen():
    a = signup("a@example.com")
    task = client.post("/tasks", json={"title": "x"}, headers=a).json()
    client.patch(f"/tasks/{task['id']}/complete", headers=a)
    assert client.patch(f"/tasks/{task['id']}/reopen", headers=a).json()["status"] == "pending"


def test_password_reset(monkeypatch):
    links = []

    monkeypatch.setenv("RESEND_API_KEY", "re_test_key")
    monkeypatch.setenv("RESEND_FROM", "TaskFlow AI <onboarding@resend.dev>")

    monkeypatch.setattr(reset, "send_email", lambda to, link: links.append(link))
    old = signup("a@example.com")
    client.post("/forgot-password", json={"email": "a@example.com"})
    body = {"token": links[0].split("=")[1], "password": "newpassword123"}
    assert client.post("/reset-password", json=body).status_code == 200
    assert client.post("/reset-password", json=body).status_code == 400
    assert client.get("/tasks", headers=old).status_code == 401
    assert login("a@example.com", "newpassword123").status_code == 200


def test_login_rate_limit():
    codes = [login("x@example.com").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
