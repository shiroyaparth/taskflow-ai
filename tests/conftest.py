import pytest


@pytest.fixture(autouse=True)
def no_real_brevo_settings(monkeypatch):
    """app.main loads .env, so strip real Brevo settings to keep tests from sending mail."""
    for name in ("BREVO_API_KEY", "BREVO_SENDER_EMAIL", "BREVO_SENDER_NAME"):
        monkeypatch.delenv(name, raising=False)
