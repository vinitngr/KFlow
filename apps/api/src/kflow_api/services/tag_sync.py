"""Best-effort Kipps tag mirror for local tag/contact writes.

KFlow's database is authoritative. Every function writes locally first and
then mirrors to Kipps; transport/API failures are logged and never fail the
local operation. Wire payloads come only from `kflow_kipps_client` models.
"""

from __future__ import annotations

import logging
from sqlalchemy.orm import Session

from kflow_api.config import Settings
from kflow_api.plugins.errors import ApiError
from kflow_api.services import tags as tag_service
from kflow_api.services.contact_sync import resolve_client
from kflow_db import Contact as DbContact
from kflow_db import ContactTag, Tag as DbTag, utcnow
from kflow_kipps_client import (
    Contact as KippsContact,
    ContactCreate,
    KippsApiError,
    KippsClient,
    KippsError,
    Tag as KippsTag,
)

logger = logging.getLogger("kflow.kipps_sync")


def _warn(action: str, exc: Exception) -> None:
    logger.warning(
        "Kipps sync failed",
        extra={
            "action": action,
            "error": type(exc).__name__,
            "status": getattr(exc, "status_code", None),
        },
    )


def _split_name(name: str) -> tuple[str | None, str | None]:
    parts = (name or "").strip().split(None, 1)
    if not parts:
        return None, None
    return parts[0], parts[1] if len(parts) > 1 else None


def _tag_names(contact: KippsContact) -> list[str]:
    return [tag.name if isinstance(tag, KippsTag) else str(tag) for tag in contact.tags]


def _ensure_remote_contact(client: KippsClient, contact: DbContact) -> KippsContact:
    try:
        remote = client.contacts.get_by_phone(contact.phone)
    except KippsApiError as exc:
        if exc.status_code != 404:
            raise
        remote = None
    if remote is not None and remote.id is not None:
        return remote
    first, last = _split_name(contact.name)
    return client.contacts.create(
        ContactCreate(
            phone_number=contact.phone,
            first_name=first,
            last_name=last,
            email=contact.email,
            source="MANUAL",
        )
    )


def _ensure_remote_tag(
    db: Session,
    tag: DbTag,
    client: KippsClient,
    remote_tags: list[KippsTag],
) -> KippsTag:
    remote_name = tag.name if tag.type == "kipps" else tag.slug
    if tag.kipps_tag_id:
        matched = next((item for item in remote_tags if str(item.id) == str(tag.kipps_tag_id)), None)
        if matched is not None:
            if tag.type == "kipps":
                # Kipps owns imported tag definitions; follow its display name
                # and never rename a Kipps-owned tag to the local slug.
                if tag.name != matched.name:
                    tag.name = matched.name
                    db.flush()
                return matched
            if matched.name != tag.slug:
                matched = client.contacts.rename_tag(matched.id, tag.slug)
                remote_tags[:] = [
                    matched if str(item.id) == str(matched.id) else item
                    for item in remote_tags
                ]
            return matched

    found = next((item for item in remote_tags if item.name == remote_name), None)
    if found is None and tag.type != "kipps":
        found = next(
            (item for item in remote_tags if item.name.casefold() == remote_name.casefold()),
            None,
        )
    if found is None:
        try:
            found = client.contacts.create_tag(remote_name)
            remote_tags.append(found)
        except KippsApiError:
            # A concurrent create may have won; re-read before giving up.
            remote_tags[:] = client.contacts.list_tags()
            found = next(
                (
                    item
                    for item in remote_tags
                    if item.name.casefold() == remote_name.casefold()
                ),
                None,
            )
            if found is None:
                raise
    tag.kipps_tag_id = str(found.id)
    db.flush()
    return found


def push_tag_catalog(
    db: Session,
    client: KippsClient,
    *,
    remote_tags: list[KippsTag] | None = None,
) -> list[KippsTag]:
    """Ensure every local tag exists in Kipps, even with no assigned contacts."""
    tags = remote_tags if remote_tags is not None else client.contacts.list_tags()
    for tag in tag_service.list_tags(db):
        _ensure_remote_tag(db, tag, client, tags)
    db.flush()
    return tags


def push_contact_record(
    db: Session,
    client: KippsClient,
    contact: DbContact,
    *,
    remote_tags: list[KippsTag] | None = None,
) -> DbContact:
    """Ensure the Kipps contact exists and mirror its current local tags."""
    remote = _ensure_remote_contact(client, contact)
    remote_names = _tag_names(remote)
    all_remote_tags = remote_tags if remote_tags is not None else client.contacts.list_tags()
    local_tags = tag_service.list_tags(db)
    for tag in local_tags:
        _ensure_remote_tag(db, tag, client, all_remote_tags)
    assigned = tag_service.tags_for_contact_sync(db, contact.id)

    # Map each local tag to the name Kipps knows it by. Local-owned tags mirror
    # their slug; Kipps-imported tags keep the remote display name (which can
    # differ in case/punctuation from the local slug, e.g. "Escalate").
    remote_name_by_tag: dict[str, str] = {}
    mapped_names: set[str] = set()
    for local_tag in local_tags:
        remote_match = None
        if local_tag.kipps_tag_id:
            remote_match = next(
                (
                    item
                    for item in all_remote_tags
                    if str(item.id) == str(local_tag.kipps_tag_id)
                ),
                None,
            )
        if remote_match is not None:
            remote_name = remote_match.name
        elif local_tag.type == "kipps":
            remote_name = local_tag.name
        else:
            remote_name = local_tag.slug
        remote_name_by_tag[local_tag.id] = remote_name
        mapped_names.add(remote_name)
        mapped_names.add(local_tag.slug)

    # Preserve tags owned outside KFlow; replace our mapped tags from local state.
    preserved = [name for name in remote_names if name not in mapped_names]
    final_names = list(
        dict.fromkeys(
            preserved
            + [remote_name_by_tag.get(tag.id, tag.slug) for tag in assigned]
        )
    )
    if final_names != remote_names:
        client.contacts.set_tags(remote.id, final_names)

    contact.kipps_contact_id = str(remote.id)
    contact.kipps_synced_at = utcnow()
    db.flush()
    return contact


def sync_contact_tags_task(db: Session, config: Settings, contact_id: str) -> None:
    """Background-task entry point for mirroring one contact's tags to Kipps."""
    push_contact_tags(db, config, contact_id)


def push_contact_tags(
    db: Session,
    config: Settings | None,
    contact_id: str,
    *,
    client: KippsClient | None = None,
) -> bool:
    """Mirror one contact's current local tags and ensure the contact exists."""
    contact = db.get(DbContact, contact_id)
    kipps = resolve_client(config, client)
    if contact is None or kipps is None:
        return False
    try:
        push_contact_record(db, kipps, contact)
        db.commit()
        return True
    except KippsError as exc:
        db.rollback()
        _warn("push_contact_tags", exc)
        return False


def create_tag(
    db: Session,
    config: Settings | None,
    *,
    slug: str,
    name: str,
    type: str = "manual",
    client: KippsClient | None = None,
) -> DbTag:
    tag = tag_service.create_tag(db, slug=slug, name=name, type=type)
    kipps = resolve_client(config, client)
    if kipps is None:
        return tag
    try:
        remote_tags = kipps.contacts.list_tags()
        _ensure_remote_tag(db, tag, kipps, remote_tags)
        db.commit()
    except KippsError as exc:
        db.rollback()
        _warn("create_tag", exc)
    return tag


def delete_tag(
    db: Session,
    config: Settings | None,
    *,
    tag_id: str,
    client: KippsClient | None = None,
) -> bool:
    """Delete locally, then delete the same Kipps tag when configured."""
    tag = db.get(DbTag, tag_id)
    if tag is None:
        return False
    remote_id = tag.kipps_tag_id
    slug = tag.slug
    tag_service.delete_tag(db, tag)

    kipps = resolve_client(config, client)
    if kipps is None:
        return True
    try:
        if remote_id:
            kipps.contacts.delete_tag(remote_id)
        else:
            found = next(
                (item for item in kipps.contacts.list_tags() if item.name == slug),
                None,
            )
            if found is not None:
                kipps.contacts.delete_tag(found.id)
    except KippsApiError as exc:
        if exc.status_code != 404:
            _warn("delete_tag", exc)
    except KippsError as exc:
        _warn("delete_tag", exc)
    return True


def assign_contact_tag(
    db: Session,
    config: Settings | None,
    *,
    contact_id: str,
    tag_id: str,
    source_type: str = "manual",
    source_id: str = "",
    client: KippsClient | None = None,
) -> ContactTag:
    if db.get(DbContact, contact_id) is None:
        raise ApiError(404, "NOT_FOUND", f"No contact with id {contact_id}")
    tag_service.tag_or_404(db, tag_id)
    assignment = tag_service.assign_tag(
        db,
        contact_id=contact_id,
        tag_id=tag_id,
        source_type=source_type,
        source_id=source_id,
    )
    db.commit()
    push_contact_tags(db, config, contact_id, client=client)
    return assignment


def remove_contact_tag(
    db: Session,
    config: Settings | None,
    *,
    contact_id: str,
    tag_id: str,
    source_type: str = "manual",
    source_id: str = "",
    client: KippsClient | None = None,
) -> bool:
    removed = tag_service.remove_contact_tag(
        db,
        contact_id=contact_id,
        tag_id=tag_id,
        source_type=source_type,
        source_id=source_id,
    )
    db.commit()
    if removed:
        push_contact_tags(db, config, contact_id, client=client)
    return removed
