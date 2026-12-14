from __future__ import annotations

from kflow_email import EmailMessage, invite_email


def test_invite_email_carries_workspace_and_link() -> None:
    message: EmailMessage = invite_email(
        to="new@example.com",
        workspace_name="Kipps.ai",
        inviter_name="Vinit",
        setup_url="http://localhost:3000/setup-password?token=abc-123",
    )
    assert message.to == ("new@example.com",)
    assert "Kipps.ai" in message.subject
    assert "Vinit invited you" in message.text
    assert "http://localhost:3000/setup-password?token=abc-123" in message.text
    assert "http://localhost:3000/setup-password?token=abc-123" in (message.html or "")
    # The HTML button links to the setup URL with the token escaped.
    assert 'href="http://localhost:3000/setup-password?token=abc-123"' in (message.html or "")


def test_invite_email_escapes_html_in_fields() -> None:
    message = invite_email(
        to="x@example.com",
        workspace_name='<script>"bad"</script>',
        inviter_name="A & B",
        setup_url="http://localhost:3000/setup-password?token=a&b=c",
    )
    html = message.html or ""
    assert "<script>" not in html
    assert "&amp;" in html
