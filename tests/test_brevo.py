import io
import json
import logging
import socket
import urllib.error
from datetime import datetime, timedelta

import pytest

# test_app sets the test environment and provides the database-reset fixture.
from test_app import clean, client, login, signup  # noqa: F401

from app import brevo, models, reset
from app.database import SessionLocal

KEY = "xkeysib-test-not-a-real-key"
LINK = "http://test/reset.html#token=SECRET-TOKEN"
TO = "a@example.com"


class Response:
    def __init__(self, status=201):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", KEY)
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "noreply@example.com")
    monkeypatch.setenv("BREVO_SENDER_NAME", "TaskFlow AI")


def mock_http(monkeypatch, result):
    """Replace the network call; `result` is returned, or raised if it is an exception."""
    calls = []

    def urlopen(request, timeout):
        calls.append((request, timeout))
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(brevo.urllib.request, "urlopen", urlopen)
    return calls


def http_error(status, body):
    return urllib.error.HTTPError(brevo.API_URL, status, "error", {}, io.BytesIO(body))


def assert_no_secrets(text):
    for secret in (KEY, "SECRET-TOKEN", "reset.html", TO):
        assert secret not in text


def test_successful_request(configured, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    calls = mock_http(monkeypatch, Response())

    assert brevo.send_reset_email(TO, LINK) is True

    request, timeout = calls[0]
    body = json.loads(request.data)
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert request.get_method() == "POST"
    assert request.unredirected_hdrs["Api-key"] == KEY
    assert timeout == brevo.TIMEOUT_SECONDS
    assert body["sender"] == {"email": "noreply@example.com", "name": "TaskFlow AI"}
    assert body["to"] == [{"email": TO}]
    assert LINK in body["textContent"]
    assert f'href="{LINK}"' in body["htmlContent"]
    assert_no_secrets(caplog.text)


@pytest.mark.parametrize(
    "result, expected_log",
    [
        (http_error(401, b'{"code":"unauthorized","message":"Key not found"}'), "401"),
        (http_error(500, b"<html>SECRET-TOKEN</html>"), "500"),
        (http_error(400, json.dumps({"code": LINK, "message": LINK}).encode()), "400"),
        (urllib.error.URLError(ConnectionRefusedError()), "ConnectionRefusedError"),
        (socket.timeout("timed out"), "TimeoutError"),
        (ValueError(f"Invalid header value {KEY}"), "ValueError"),
        (Response(200), "did not accept"),
    ],
    ids=["auth", "server", "bad-request", "connection", "timeout", "bad-header", "not-201"],
)
def test_failures_are_logged_safely(configured, monkeypatch, caplog, result, expected_log):
    mock_http(monkeypatch, result)

    assert brevo.send_reset_email(TO, LINK) is False
    assert expected_log in caplog.text
    assert_no_secrets(caplog.text)


def test_delivery_failure_does_not_change_the_response(configured, monkeypatch):
    signup(TO)
    mock_http(monkeypatch, http_error(500, b"{}"))
    failed = client.post("/forgot-password", json={"email": TO})
    unknown = client.post("/forgot-password", json={"email": "nobody@example.com"})
    assert (failed.status_code, failed.json()) == (unknown.status_code, unknown.json())
    assert failed.status_code == 200


@pytest.mark.parametrize("missing", brevo.SETTINGS)
def test_missing_configuration(configured, monkeypatch, caplog, missing):
    calls = mock_http(monkeypatch, Response())
    monkeypatch.delenv(missing)
    signup(TO)

    known = client.post("/forgot-password", json={"email": TO})
    unknown = client.post("/forgot-password", json={"email": "nobody@example.com"})

    assert known.status_code == unknown.status_code == 503
    assert known.json() == unknown.json()
    assert missing in caplog.text
    assert not calls


def request_token(monkeypatch):
    calls = mock_http(monkeypatch, Response())
    assert client.post("/forgot-password", json={"email": TO}).status_code == 200
    text = json.loads(calls[0][0].data)["textContent"]
    return text.split("#token=")[1].split()[0]


def test_reset_flow_end_to_end_with_mocked_brevo(configured, monkeypatch):
    signup(TO)
    token = request_token(monkeypatch)

    with SessionLocal() as db:
        row = db.query(models.ResetToken).one()
        assert row.token_hash == reset.digest(token) != token

    body = {"token": token, "password": "newpassword123"}
    assert client.post("/reset-password", json=body).status_code == 200
    assert client.post("/reset-password", json=body).status_code == 400
    assert login(TO, "newpassword123").status_code == 200


def test_expired_and_invalid_tokens_are_rejected(configured, monkeypatch):
    signup(TO)
    token = request_token(monkeypatch)
    with SessionLocal() as db:
        db.query(models.ResetToken).update(
            {"expires_at": datetime.utcnow() - timedelta(seconds=1)}
        )
        db.commit()

    for bad in (token, "not-a-real-token"):
        body = {"token": bad, "password": "newpassword123"}
        assert client.post("/reset-password", json=body).status_code == 400
    assert login(TO).status_code == 200
