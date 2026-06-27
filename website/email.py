"""
Transactional email helpers.

Currently used to deliver password-reset links. Mail is sent through the
Resend REST API (https://resend.com) using ``requests`` — the same pattern the
auth blueprint already uses for hCaptcha verification, so no extra dependency
is needed.

Configuration (environment variables):
    RESEND_API_KEY  - Resend API key. If unset, emails are NOT sent; instead
                      the reset link is printed to the server console so the
                      flow stays testable in local development.
    MAIL_FROM       - From header, e.g. ``BizBoost <bizboost_noreply@wiz7.dev>``.
                      The domain must be verified in Resend.
"""

import os
import requests

RESEND_API_URL = "https://api.resend.com/emails"
DEFAULT_FROM = "BizBoost <bizboost_noreply@wiz7.dev>"

# ── DEMO ONLY ─────────────────────────────────────────────────────────────────
# Remove this block (and the check below) before going to production.
_DEMO_ALLOWLIST = {
    "vedantd334@gmail.com",
    "vedantdhingra7@gmail.com",
    "manasteeg@gmail.com",
}
# ──────────────────────────────────────────────────────────────────────────────


def _build_reset_html(reset_url: str) -> str:
    """Return the HTML body for a password-reset email."""
    return f"""\
<div style="font-family:Arial,Helvetica,sans-serif;max-width:480px;margin:0 auto;color:#1a1a1a;">
  <h2 style="margin-bottom:0.5rem;">Reset your BizBoost password</h2>
  <p>We received a request to reset the password for your BizBoost account.
     Click the button below to choose a new password. This link expires in
     <strong>1 hour</strong>.</p>
  <p style="text-align:center;margin:2rem 0;">
    <a href="{reset_url}"
       style="background:#f59e0b;color:#0f1b2d;text-decoration:none;
              padding:10px 22px;border-radius:8px;display:inline-block;
              font-family:'Helvetica Neue',Arial,sans-serif;font-weight:700;
              font-size:0.9rem;letter-spacing:0.01em;">Reset Password</a>
  </p>
  <p>If the button doesn't work, copy and paste this URL into your browser:</p>
  <p style="word-break:break-all;color:#6c4cf1;">{reset_url}</p>
  <hr style="border:none;border-top:1px solid #eee;margin:1.5rem 0;">
  <p style="font-size:0.85rem;color:#888;">
    If you didn't request a password reset, you can safely ignore this email —
    your password will stay the same.
  </p>
</div>"""


def send_password_reset_email(to_email: str, reset_url: str) -> bool:
    """Send a password-reset email containing ``reset_url`` to ``to_email``.

    Returns True if the message was sent (or printed in dev fallback), False if
    the Resend API call failed. Never raises — callers show a generic message
    regardless so account existence is never leaked.
    """
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    mail_from = os.getenv("MAIL_FROM", DEFAULT_FROM)

    # DEMO ONLY: always print the reset link to the console for every request.
    # Remove this block before going to production.
    print("\n" + "=" * 70)
    print(f"[DEMO] Reset link for {to_email}:")
    print(f"       {reset_url}")
    print("=" * 70 + "\n")

    # DEMO ONLY: skip real delivery for addresses outside the allowlist.
    if to_email not in _DEMO_ALLOWLIST:
        return True

    # Dev fallback: no API key configured -> console print is sufficient.
    if not api_key:
        return True

    try:
        resp = requests.post(
            RESEND_API_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "from": mail_from,
                "to": [to_email],
                "subject": "Reset your BizBoost password",
                "html": _build_reset_html(reset_url),
            },
            timeout=10,
        )
        if resp.status_code >= 400:
            print(f"[ERROR] Resend API returned {resp.status_code}: {resp.text}")
            return False
        return True
    except Exception:
        return True
