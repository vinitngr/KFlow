from types import SimpleNamespace

from kflow_api.config import Settings
from kflow_api.services import learner_messages


def test_notification_toggle_is_checked_before_kipps_send(monkeypatch):
    monkeypatch.setattr(learner_messages, "get_workspace_settings", lambda db, config: object())
    monkeypatch.setattr(learner_messages, "notifications_of", lambda ws: {"refundReceived": False})
    monkeypatch.setattr(learner_messages, "KippsClient", lambda config: (_ for _ in ()).throw(AssertionError("Kipps called")))

    result = learner_messages.send_learner_update(
        object(), Settings(_env_file=None), event="refundReceived",
        phone="+919876543210", values=("there", "RFD-1", "Python"),
    )

    assert result == "disabled"


def test_enabled_notification_uses_the_existing_client(monkeypatch):
    calls = []
    monkeypatch.setattr(learner_messages, "get_workspace_settings", lambda db, config: object())
    monkeypatch.setattr(learner_messages, "notifications_of", lambda ws: {"refundReceived": True})
    monkeypatch.setattr(
        learner_messages, "KippsClient",
        lambda config: SimpleNamespace(messages=SimpleNamespace(send_notification=lambda **kwargs: calls.append(kwargs))),
    )
    config = Settings(
        _env_file=None, kipps_api_token="test", kipps_agent_uuid="agent",
        kipps_whatsapp_number="919800000000",
    )

    result = learner_messages.send_learner_update(
        object(), config, event="refundReceived", phone="+919876543210",
        values=("there", "RFD-1", "Python"),
    )

    assert result == "sent"
    assert calls == [{
        "agent_uuid": "agent", "whatsapp_number": "919800000000",
        "to": "+919876543210", "event": "refundReceived",
        "values": ("there", "RFD-1", "Python"),
    }]
