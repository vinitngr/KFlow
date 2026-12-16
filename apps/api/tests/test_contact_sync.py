from __future__ import annotations

from kflow_api.config import Settings
from kflow_api.services import contact_sync, tags
from kflow_db import Contact
from tests.kipps_fake import FakeKipps, make_kipps, config_for_sync_tests, session_for_sync_tests


def test_pull_upserts_by_normalized_phone_fills_missing_and_imports_tags() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    waitlist = fake.add_tag("kubernetes-waitlist", "kt-1")
    fake.add_tag("chat", "kt-2")
    fake.add_contact(
        "919000000001",
        first_name="Vinit",
        last_name="Nagar",
        email="vinit@example.com",
        tag_names=["chat"],
    )
    fake.add_contact(
        "919876543210",
        first_name="Aarav",
        last_name="Sharma",
        email="aarav@example.com",
        source="MANUAL",
        tag_names=["kubernetes-waitlist"],
    )
    with Session() as db:
        existing = Contact(name="Vinit Local", phone="+919000000001", source="manual")
        db.add(existing)
        db.commit()

        result = contact_sync.pull_contacts(db, config_for_sync_tests(), client=make_kipps(fake))
        assert result.skipped is False
        assert result.updated == 1
        assert result.created == 1
        assert result.tags_imported == 2

        db.refresh(existing)
        # Missing email is filled; existing local name is not overwritten.
        assert existing.email == "vinit@example.com"
        assert existing.name == "Vinit Local"
        assert existing.kipps_contact_id in fake.contacts
        assert existing.kipps_synced_at is not None
        existing_tags = tags.contact_tags_for(db, existing.id)
        assert [(tag.slug, tag.type, tag.kipps_tag_id) for tag in existing_tags] == [
            ("chat", "kipps", "kt-2")
        ]

        created = contact_sync.find_contact_by_phone(db, "+919876543210")
        assert created is not None
        assert created.name == "Aarav Sharma"
        assert [tag.slug for tag in tags.contact_tags_for(db, created.id)] == [
            "kubernetes-waitlist"
        ]
        assert waitlist["id"] == "kt-1"
    engine.dispose()


def test_reconcile_pushes_extra_local_contact_to_kipps() -> None:
    engine, Session = session_for_sync_tests()
    fake = FakeKipps()
    fake.add_contact("919000000001", first_name="Vinit", tag_names=["chat"])
    with Session() as db:
        local_only = Contact(name="Local Only", phone="+919000000000", source="manual")
        db.add(local_only)
        db.commit()

        summary = contact_sync.reconcile(db, config_for_sync_tests(), client=make_kipps(fake))
        assert summary.skipped is False
        assert summary.failed == 0
        assert summary.pulled.created == 1
        assert summary.pushed == 2
        assert len(fake.contacts) == 2
        pushed = next(
            c for c in fake.contacts.values() if c["phone_number"] == "+919000000000"
        )
        assert pushed["first_name"] == "Local"
        assert pushed["last_name"] == "Only"
        db.refresh(local_only)
        assert local_only.kipps_contact_id == pushed["id"]
    engine.dispose()


def test_config_disables_mirror_without_token_and_reads_kipps_aliases(monkeypatch) -> None:
    monkeypatch.setenv("KIPPS_API_TIMEOUT_MS", "2500")
    monkeypatch.setenv("KIPPS_API_MAX_RETRIES", "4")
    config = Settings(
        _env_file=None,
        kipps_api_token="",
        kipps_contact_sync_enabled=True,
    )
    assert contact_sync.client_for(config) is None
    assert config.kipps_api_timeout_seconds == 2.5
    assert config.kipps_api_max_retries == 4
    engine, Session = session_for_sync_tests()
    with Session() as db:
        db.add(Contact(name="Asha", phone="+919876543210"))
        db.commit()
        assert contact_sync.pull_contacts(db, config).skipped
        assert contact_sync.reconcile(db, config).skipped
    engine.dispose()
