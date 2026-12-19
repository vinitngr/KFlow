from __future__ import annotations

from kflow_email import EmailMessage, escalation_email


def test_escalation_email_carries_both_action_links() -> None:
    open_url = "http://localhost:8000/api/email-actions/escalations/open?a=1&b=2"
    resolve_url = "http://localhost:8000/api/email-actions/escalations/resolve?x=1&y=2"
    message: EmailMessage = escalation_email(
        to="agent@example.com",
        workspace_name="Kipps.ai",
        learner_name="Rohan",
        phone="+919876543210",
        priority="high",
        tags=["Refund", "Course support"],
        summary="Learner wants a refund for a missing module.",
        open_url=open_url,
        resolve_url=resolve_url,
        link_ttl_hours=72,
    )
    assert message.to == ("agent@example.com",)
    assert "New learner escalation" in message.subject
    assert "Rohan" in message.text
    assert "+919876543210" in message.text
    assert "Refund, Course support" in message.text
    assert open_url in message.text and resolve_url in message.text
    assert "Open chat & claim" in message.text
    assert "Mark resolved" in message.text
    assert "72 hours" in message.text

    html = message.html or ""
    assert open_url.replace("&", "&amp;") in html
    assert resolve_url.replace("&", "&amp;") in html
    assert "Open chat &amp; claim" in html
    assert "Mark resolved" in html


def test_escalation_email_escapes_html_in_fields() -> None:
    message = escalation_email(
        to="agent@example.com",
        workspace_name='<script>"bad"</script>',
        learner_name="<img src=x>",
        phone="+919876543210",
        priority="urgent",
        tags=["A & B"],
        summary="Needs <b>help</b>\nsecond line",
        open_url="http://localhost:8000/open",
        resolve_url="http://localhost:8000/resolve",
        link_ttl_hours=1,
    )
    html = message.html or ""
    assert "<script>" not in html
    assert "<img" not in html
    assert "<b>help</b>" not in html
    assert "&lt;script&gt;" in html
    assert "&lt;img src=x&gt;" in html
    assert "A &amp; B" in html
    assert "Needs &lt;b&gt;help&lt;/b&gt;<br>second line" in html
