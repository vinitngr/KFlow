from fastapi.testclient import TestClient


def test_contact_privacy_switches_persist_independently(admin_client: TestClient) -> None:
    settings_url = "/api/admin/settings"
    initial = admin_client.get(settings_url).json()["settings"]
    assert initial["maskPhoneNumbers"] is True
    assert initial["maskEmailAddresses"] is True

    response = admin_client.patch(settings_url, json={"maskPhoneNumbers": False})
    assert response.status_code == 200, response.text
    saved = admin_client.get(settings_url).json()["settings"]
    assert saved["maskPhoneNumbers"] is False
    assert saved["maskEmailAddresses"] is True

    response = admin_client.patch(settings_url, json={"maskEmailAddresses": False})
    assert response.status_code == 200, response.text
    saved = admin_client.get(settings_url).json()["settings"]
    assert saved["maskPhoneNumbers"] is False
    assert saved["maskEmailAddresses"] is False
