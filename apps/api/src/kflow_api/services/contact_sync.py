"""Kipps contact pull + two-way reconcile.

Configured token enables mirroring; an empty token or disabled flag is a no-op.
KFlow remains authoritative: a failed Kipps call is logged and local state is
kept.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.schemas.tags import SyncPullOut, SyncSummaryOut
from kflow_api.services import contacts as contact_service
from kflow_api.services import tags as tag_service
from kflow_core import normalize_phone, tag_slug
from kflow_db import Contact as DbContact
from kflow_db import ContactTag, Tag as DbTag, utcnow
from kflow_kipps_client import (
    Contact as KippsContact,
    KippsClient,
    KippsConfig,
    KippsConfigError,
    KippsError,
    Tag as KippsTag,
)

logger = logging.getLogger("kflow.kipps_sync")


@dataclass(frozen=True)
class PullResult:
    created: int = 0
    updated: int = 0
    tags_imported: int = 0
    skipped: bool = False


@dataclass(frozen=True)
class SyncSummary:
    pulled: PullResult = field(default_factory=PullResult)
    pushed: int = 0
    failed: int = 0
    skipped: bool = False


def client_for(config: Settings, *, transport=None) -> KippsClient | None:
    """Configured outbound client, or None when mirroring is off/unconfigured."""
    if not config.kipps_contact_sync_enabled or not config.kipps_api_token.strip():
        return None
    try:
        kipps_config = KippsConfig(
            base_url=config.kipps_api_base_url.strip() or "https://backend.kipps.ai",
            api_key=config.kipps_api_token.strip(),
            timeout_seconds=config.kipps_api_timeout_seconds,
            max_retries=config.kipps_api_max_retries,
        )
    except KippsConfigError as exc:
        logger.warning("Kipps mirror disabled: %s", type(exc).__name__)
        return None
    return KippsClient(kipps_config, transport=transport)


def resolve_client(config: Settings | None, client: KippsClient | None) -> KippsClient | None:
    if client is not None:
        return client
    if config is None:
        return None
    return client_for(config)


def find_contact_by_phone(db: Session, phone: str) -> DbContact | None:
    return contact_service.find_contact_by_phone(db, phone)


def _local_tag_for_remote(db: Session, remote_tag: KippsTag) -> tuple[DbTag, bool]:
    remote_id = str(remote_tag.id)
    existing = db.scalar(select(DbTag).where(DbTag.kipps_tag_id == remote_id))
    if existing is not None:
        # Kipps owns imported tag definitions, including renames.
        if existing.type == "kipps" and existing.name != remote_tag.name:
            existing.name = remote_tag.name
            db.flush()
        return existing, False
    slug = tag_slug(remote_tag.name) or f"kipps-{remote_id}"
    by_slug = db.scalar(select(DbTag).where(DbTag.slug == slug))
    if by_slug is not None and by_slug.kipps_tag_id in (None, remote_id):
        by_slug.kipps_tag_id = remote_id
        if by_slug.type == "kipps" and by_slug.name != remote_tag.name:
            by_slug.name = remote_tag.name
        db.flush()
        return by_slug, False
    if by_slug is not None:
        slug = f"{slug}-{remote_id[:8]}"
    created = DbTag(
        slug=slug,
        name=remote_tag.name,
        type="kipps",
        kipps_tag_id=remote_id,
    )
    db.add(created)
    db.flush()
    return created, True


def _pull_tag_catalog(db: Session, remote_tags: list[KippsTag]) -> int:
    """Import every Kipps tag definition, including unassigned ones.

    Kipps-owned tags (`type="kipps"`) follow the remote catalog: new tags are
    imported so the catalogs match, renames update the local display name, and
    tags deleted on Kipps are removed locally with their assignments. Local
    KFlow-owned tags are only matched to their remote id and are never deleted
    by a pull.
    """
    imported = 0
    remote_ids: set[str] = set()
    for remote in remote_tags:
        _local_tag, created = _local_tag_for_remote(db, remote)
        imported += int(created)
        remote_ids.add(str(remote.id))

    stale = list(db.scalars(select(DbTag).where(DbTag.type == "kipps")))
    for tag in stale:
        if str(tag.kipps_tag_id or "") in remote_ids:
            continue
        db.execute(delete(ContactTag).where(ContactTag.tag_id == tag.id))
        db.delete(tag)
    db.flush()
    return imported


def _pull_contact(db: Session, remote: KippsContact) -> tuple[bool, int]:
    phone = normalize_phone(remote.phone_number or "")
    if not re.sub(r"\D", "", phone):
        return False, 0
    local = find_contact_by_phone(db, phone)
    full_name = " ".join(part for part in (remote.first_name, remote.last_name) if part).strip()
    created = False
    if local is None:
        source = "chat" if (remote.source or "").upper() == "WHATSAPP" else "manual"
        local = DbContact(
            name=full_name or contact_service.display_name_for_phone(phone),
            phone=phone,
            email=remote.email,
            source=source,
            kipps_contact_id=str(remote.id),
            kipps_synced_at=utcnow(),
        )
        db.add(local)
        db.flush()
        created = True
    else:
        if full_name and contact_service.is_placeholder_name(local.name, local.phone):
            local.name = full_name
        if not local.email and remote.email:
            local.email = remote.email
        if local.phone != phone:
            local.phone = phone
        local.kipps_contact_id = str(remote.id)
        local.kipps_synced_at = utcnow()

    imported = 0
    seen_kipps_tag_ids: set[str] = set()
    for item in remote.tags:
        if not isinstance(item, KippsTag):
            # Sparse responses carry names only; find an existing local tag.
            local_tag = db.scalar(select(DbTag).where(DbTag.slug == tag_slug(str(item))))
            if local_tag is None:
                continue
            remote_id = local_tag.kipps_tag_id or str(item)
        else:
            local_tag, was_created = _local_tag_for_remote(db, item)
            imported += int(was_created)
            remote_id = str(item.id)
        # Only tags KFlow knows nothing about are owned by Kipps. Derived and
        # manual tags follow their KFlow source; a `kipps` row would resurrect
        # them after the source record (e.g. an enrollment) is removed.
        if local_tag.type != "kipps":
            continue
        tag_service.assign_tag(
            db,
            contact_id=local.id,
            tag_id=local_tag.id,
            source_type="kipps",
            source_id=remote_id,
        )
        seen_kipps_tag_ids.add(local_tag.id)

    # Kipps-owned assignments mirror the remote contact: removing a tag in
    # Kipps must remove the corresponding local `kipps` assignment on pull.
    for row in list(
        db.scalars(
            select(ContactTag).where(
                ContactTag.contact_id == local.id,
                ContactTag.source_type == "kipps",
            )
        )
    ):
        if row.tag_id not in seen_kipps_tag_ids:
            db.delete(row)
    db.flush()
    return created, imported


def pull_contacts(
    db: Session,
    config: Settings | None,
    *,
    client: KippsClient | None = None,
) -> PullResult:
    """Pull Kipps contacts/tags into KFlow, upserting by normalized phone."""
    kipps = resolve_client(config, client)
    if kipps is None:
        return PullResult(skipped=True)
    contact_service.repair_contacts(db)
    created = updated = 0
    tags_imported = _pull_tag_catalog(db, kipps.contacts.list_tags())
    page_number = 1
    fetched = 0
    while True:
        page = kipps.contacts.list(page=page_number, page_size=100)
        if not page.results:
            break
        for remote in page.results:
            was_created, imported = _pull_contact(db, remote)
            created += int(was_created)
            updated += int(not was_created)
            tags_imported += imported
        fetched += len(page.results)
        if fetched >= page.count:
            break
        page_number += 1
    tag_service.remove_stale_kipps_assignments(db)
    db.commit()
    return PullResult(created=created, updated=updated, tags_imported=tags_imported)


def reconcile(
    db: Session,
    config: Settings | None,
    *,
    client: KippsClient | None = None,
) -> SyncSummary:
    """Two-way sync: pull Kipps tags/contacts, then push local tags/contacts."""
    from kflow_api.services.tag_sync import push_contact_record, push_tag_catalog

    kipps = resolve_client(config, client)
    if kipps is None:
        return SyncSummary(skipped=True)
    pulled = pull_contacts(db, config, client=kipps)
    local_contacts = list(
        db.scalars(select(DbContact).order_by(DbContact.created_at, DbContact.id))
    )
    remote_tags = kipps.contacts.list_tags()
    pushed = failed = 0
    try:
        push_tag_catalog(db, kipps, remote_tags=remote_tags)
        db.commit()
    except KippsError as exc:
        db.rollback()
        failed += 1
        logger.warning(
            "Kipps sync failed",
            extra={
                "action": "reconcile_tags",
                "error": type(exc).__name__,
                "status": getattr(exc, "status_code", None),
            },
        )
        remote_tags = kipps.contacts.list_tags()
    for contact in local_contacts:
        try:
            push_contact_record(db, kipps, contact, remote_tags=remote_tags)
            db.commit()
            pushed += 1
        except KippsError as exc:
            db.rollback()
            failed += 1
            logger.warning(
                "Kipps sync failed",
                extra={
                    "action": "reconcile_contact",
                    "error": type(exc).__name__,
                    "status": getattr(exc, "status_code", None),
                },
            )
    return SyncSummary(pulled=pulled, pushed=pushed, failed=failed)


def sync_contact(
    db: Session,
    config: Settings | None,
    contact_id: str,
    *,
    client: KippsClient | None = None,
) -> SyncSummary:
    """Reconcile one contact plus the Kipps tag catalog in both directions."""
    from kflow_api.services.tag_sync import push_contact_record, push_tag_catalog

    contact = contact_service.contact_or_404(db, contact_id)
    kipps = resolve_client(config, client)
    if kipps is None:
        return SyncSummary(skipped=True)

    remote_tag_list = kipps.contacts.list_tags()
    tags_imported = _pull_tag_catalog(db, remote_tag_list)
    db.commit()

    pulled = PullResult()
    remote = kipps.contacts.get_by_phone(contact.phone)
    if remote is not None and remote.id is not None:
        # view-details is sparse: it lacks the phone it was looked up by.
        sparse = remote.model_copy(update={"phone_number": contact.phone})
        created, _imported = _pull_contact(db, sparse)
        tag_service.remove_stale_kipps_assignments(db)
        db.commit()
        pulled = PullResult(
            created=int(created),
            updated=int(not created),
            tags_imported=tags_imported,
        )
    else:
        pulled = PullResult(tags_imported=tags_imported)

    remote_tags = kipps.contacts.list_tags()
    push_tag_catalog(db, kipps, remote_tags=remote_tags)
    db.commit()
    push_contact_record(db, kipps, contact, remote_tags=remote_tags)
    db.commit()
    return SyncSummary(pulled=pulled, pushed=1, failed=0)


def summary_out(summary: SyncSummary) -> SyncSummaryOut:
    """One place maps the sync result to the admin wire model."""
    return SyncSummaryOut(
        pulled=SyncPullOut(
            created=summary.pulled.created,
            updated=summary.pulled.updated,
            tagsImported=summary.pulled.tags_imported,
        ),
        pushed=summary.pushed,
        failed=summary.failed,
        skipped=summary.skipped,
    )
