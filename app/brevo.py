"""Password-reset email delivery through Brevo's Transactional Email API.

Nothing in here may log the API key, the recipient, or the reset link.
"""
import html
import json
import logging
import os
import re
import urllib.error
import urllib.request

API_URL = "https://api.brevo.com/v3/smtp/email"
TIMEOUT_SECONDS = 15
SETTINGS = ("BREVO_API_KEY", "BREVO_SENDER_EMAIL", "BREVO_SENDER_NAME")
SUBJECT = "Reset your TaskFlow AI password"

TEXT_TEMPLATE = """Reset your TaskFlow AI password

We received a request to reset your password. Open this link to choose a new one:

{link}

The link expires in 30 minutes and can be used once.
If you did not ask for this, you can ignore this email. Your password has not changed.
"""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<body style="margin:0;padding:0;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#1f2933;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f5f7;padding:32px 16px;">
    <tr><td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;background:#ffffff;border-radius:8px;padding:32px;">
        <tr><td>
          <h1 style="margin:0 0 16px;font-size:20px;">Reset your TaskFlow AI password</h1>
          <p style="margin:0 0 24px;font-size:15px;line-height:1.5;">We received a request to reset your password. Use the button below to choose a new one.</p>
          <p style="margin:0 0 24px;"><a href="{link}" style="display:inline-block;background:#4f46e5;color:#ffffff;text-decoration:none;padding:12px 24px;border-radius:6px;font-weight:bold;">Reset password</a></p>
          <p style="margin:0 0 16px;font-size:13px;line-height:1.5;color:#52606d;">The link expires in 30 minutes and can be used once.</p>
          <p style="margin:0 0 16px;font-size:13px;line-height:1.5;color:#52606d;">If the button does not work, copy this address into your browser:<br><a href="{link}" style="color:#4f46e5;word-break:break-all;">{link}</a></p>
          <p style="margin:0;font-size:13px;line-height:1.5;color:#52606d;">If you did not ask for this, you can ignore this email. Your password has not changed.</p>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def is_selected():
    """Brevo takes over once its key or sender is set; a partial setup is reported, not skipped."""
    return any(os.getenv(name) for name in SETTINGS)


def _error_code(exc):
    """Return only Brevo's short machine code; the free-text message could echo request data."""
    try:
        code = json.loads(exc.read())["code"]
    except Exception:
        return "unknown"
    return code if re.fullmatch(r"[a-z_]{1,40}", str(code)) else "unknown"


def send_reset_email(to, link):
    """Send the reset email. Returns True if Brevo accepted it; never raises."""
    try:
        payload = {
            "sender": {
                "email": os.getenv("BREVO_SENDER_EMAIL", "").strip(),
                "name": os.getenv("BREVO_SENDER_NAME", "").strip(),
            },
            "to": [{"email": to}],
            "subject": SUBJECT,
            "htmlContent": HTML_TEMPLATE.format(link=html.escape(link, quote=True)),
            "textContent": TEXT_TEMPLATE.format(link=link),
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        # Unredirected: the key is never forwarded if the server answers with a redirect.
        request.add_unredirected_header("api-key", os.getenv("BREVO_API_KEY", "").strip())

        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            if response.status != 201:
                logging.error("Brevo did not accept the reset email. Status: %s", response.status)
                return False
        logging.info("Brevo accepted the password reset email.")
        return True

    except urllib.error.HTTPError as exc:
        hint = {
            401: "check BREVO_API_KEY and Brevo's authorized IPs",
            403: "check account activation and key permissions",
            429: "Brevo rate or sending limit reached",
        }.get(exc.code, "see Brevo's transactional logs")
        logging.error(
            "Brevo API error. Status: %s, code: %s (%s)", exc.code, _error_code(exc), hint
        )
    except Exception as exc:
        # Type names only: exception text can contain header values such as the API key.
        reason = getattr(exc, "reason", exc)
        logging.error("Brevo request failed: %s", type(reason).__name__)
    return False
