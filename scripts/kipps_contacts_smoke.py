#!/usr/bin/env python3
"""Live smoke test for the Kipps contacts client.

Run from the repo root:

    KIPPS_API_KEY='...' apps/api/.venv/bin/python scripts/kipps_contacts_smoke.py

Write test against an existing contact (adds then removes a smoke tag):

    KIPPS_API_KEY='...' apps/api/.venv/bin/python scripts/kipps_contacts_smoke.py \
        --phone '+919876543210' --write

Full write test including a temporary contact (created and deleted):

    KIPPS_API_KEY='...' apps/api/.venv/bin/python scripts/kipps_contacts_smoke.py \
        --phone '+919876543210' --temp-phone '+910000000001' --write

The script never prints the API key. Read-only by default.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "kipps-client" / "src"))

from kflow_kipps_client import (  # noqa: E402
    ContactCreate,
    ContactUpdate,
    KippsApiError,
    KippsClient,
    KippsConfig,
    KippsError,
    Tag,
)

DEFAULT_BASE_URL = "https://backend.kipps.ai"


def _api_key(args: argparse.Namespace) -> str:
    return (
        args.api_key
        or os.environ.get("KIPPS_API_KEY")
        or os.environ.get("KIPPS_API_TOKEN")
        or ""
    ).strip()


def _step(name: str) -> None:
    print(f"\n== {name} ==")


def _ok(message: str) -> None:
    print(f"  [OK] {message}")


def _fail(message: str) -> None:
    print(f"  [FAIL] {message}")


def _tag_names(contact) -> list[str]:
    return [tag.name if isinstance(tag, Tag) else tag for tag in contact.tags]


def _contact_summary(contact) -> str:
    name = " ".join(part for part in (contact.first_name, contact.last_name) if part)
    phone = contact.phone_number or "-"
    return f"id={contact.id} name={name or '-'} phone={phone} tags={_tag_names(contact)}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-key", help="Kipps API key (default env KIPPS_API_KEY / KIPPS_API_TOKEN)")
    parser.add_argument("--base-url", default=os.environ.get("KIPPS_API_BASE_URL") or DEFAULT_BASE_URL)
    parser.add_argument("--search", help="Optional search term for contacts list")
    parser.add_argument("--phone", help="Existing contact phone for get/add/remove tag checks")
    parser.add_argument(
        "--temp-phone",
        help="Optional throwaway phone to test contact create/update/delete (deleted after)",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Create/rename/delete smoke tag and test tag add/remove (needs --phone or --temp-phone)",
    )
    args = parser.parse_args()

    key = _api_key(args)
    if not key:
        print(
            "Missing API key. Pass --api-key or set KIPPS_API_KEY / KIPPS_API_TOKEN.",
            file=sys.stderr,
        )
        return 2
    if args.write and not (args.phone or args.temp_phone):
        print(
            "--write requires --phone (existing contact) or --temp-phone (throwaway contact).",
            file=sys.stderr,
        )
        return 2

    print(f"Base URL: {args.base_url}")
    print(f"API key:  configured (not printed)")

    failures = 0
    client = None
    try:
        client = KippsClient(KippsConfig(base_url=args.base_url, api_key=key))
    except KippsError as exc:
        _fail(f"config: {exc}")
        return 1

    _step("1. credential-test")
    try:
        result = client.credential_test()
        _ok(result.message)
    except KippsApiError as exc:
        if exc.status_code == 404:
            print("  [SKIP] credential-test endpoint not found on this host; checking auth via tags list")
        else:
            _fail(f"{type(exc).__name__}: {exc}")
            failures += 1
    except KippsError as exc:
        _fail(f"{type(exc).__name__}: {exc}")
        failures += 1

    _step("2. list tags")
    try:
        tags = client.contacts.list_tags()
        _ok(f"{len(tags)} tag(s) — auth OK")
        for tag in tags[:10]:
            print(f"    id={tag.id} name={tag.name!r}")
        if len(tags) > 10:
            print(f"    ... and {len(tags) - 10} more")
    except KippsError as exc:
        _fail(f"{type(exc).__name__}: {exc}")
        failures += 1
        print("\nStopping: could not authenticate/read tags.")
        return 1

    _step("3. list contacts")
    try:
        page = client.contacts.list(page=1, page_size=5, search=args.search)
        _ok(f"count={page.count}, returned={len(page.results)}")
        for contact in page.results:
            print(f"    {_contact_summary(contact)}")
    except KippsError as exc:
        _fail(f"{type(exc).__name__}: {exc}")
        failures += 1

    smoke_tag = None
    temp_contact = None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")

    try:
        if args.write:
            _step("4. create + rename smoke tag")
            try:
                smoke_tag = client.contacts.create_tag(f"kflow-smoke-{stamp}")
                _ok(f"created tag id={smoke_tag.id} name={smoke_tag.name!r}")
                smoke_tag = client.contacts.rename_tag(
                    smoke_tag.id, f"kflow-smoke-{stamp}-renamed"
                )
                _ok(f"renamed tag id={smoke_tag.id} name={smoke_tag.name!r}")
            except KippsError as exc:
                _fail(f"{type(exc).__name__}: {exc}")
                failures += 1

        if args.phone:
            _step("5. get contact by phone")
            contact = None
            try:
                contact = client.contacts.get_by_phone(args.phone)
                _ok(_contact_summary(contact))
            except KippsApiError as exc:
                if exc.status_code == 404:
                    _fail(f"contact not found for phone {args.phone}")
                else:
                    _fail(f"{type(exc).__name__}: {exc}")
                failures += 1
            except KippsError as exc:
                _fail(f"{type(exc).__name__}: {exc}")
                failures += 1

            if args.write and contact is not None and smoke_tag is not None:
                _step("6. add + remove smoke tag on existing contact")
                try:
                    before = client.contacts.get_by_phone(args.phone)
                    before_tags = _tag_names(before)
                    added = client.contacts.add_tag(before, smoke_tag)
                    _ok(f"after add: tags={_tag_names(added)}")
                    if smoke_tag.name not in _tag_names(added):
                        _fail("tag name missing from contact after add")
                        failures += 1
                    removed = client.contacts.remove_tag(added, smoke_tag)
                    _ok(f"after remove: tags={_tag_names(removed)}")
                    if smoke_tag.name in _tag_names(removed):
                        _fail("tag name still present after remove")
                        failures += 1
                    if before_tags and not all(t in _tag_names(removed) for t in before_tags):
                        _fail("other existing contact tags were lost")
                        failures += 1
                except KippsError as exc:
                    _fail(f"{type(exc).__name__}: {exc}")
                    failures += 1

        if args.write and args.temp_phone:
            _step("7. temp contact create / update / add-remove tag / delete")
            try:
                temp_contact = client.contacts.create(
                    ContactCreate(
                        phone_number=args.temp_phone,
                        first_name="KFlow Smoke",
                        source="MANUAL",
                    )
                )
                _ok(f"created contact id={temp_contact.id}")
                temp_contact = client.contacts.update(
                    temp_contact.id, ContactUpdate(first_name="KFlow Smoke Updated")
                )
                _ok(f"updated contact first_name={temp_contact.first_name!r}")
                if smoke_tag is not None:
                    temp_contact = client.contacts.add_tag(temp_contact, smoke_tag)
                    _ok(f"after add: tags={_tag_names(temp_contact)}")
                    if smoke_tag.name not in _tag_names(temp_contact):
                        _fail("tag name missing from temp contact after add")
                        failures += 1
                    temp_contact = client.contacts.remove_tag(temp_contact, smoke_tag)
                    _ok(f"after remove: tags={_tag_names(temp_contact)}")
                    if smoke_tag.name in _tag_names(temp_contact):
                        _fail("tag name still present on temp contact after remove")
                        failures += 1
                client.contacts.delete(temp_contact.id)
                temp_contact = None
                _ok("deleted temp contact")
            except KippsError as exc:
                _fail(f"{type(exc).__name__}: {exc}")
                failures += 1
    finally:
        if temp_contact is not None:
            try:
                client.contacts.delete(temp_contact.id)
                _ok(f"cleanup: deleted temp contact id={temp_contact.id}")
            except KippsError as exc:
                _fail(f"cleanup temp contact failed: {type(exc).__name__}: {exc}")
                failures += 1
        if smoke_tag is not None:
            try:
                client.contacts.delete_tag(smoke_tag.id)
                remaining = [t for t in client.contacts.list_tags() if t.id == smoke_tag.id]
                if remaining:
                    _fail(f"cleanup: smoke tag id={smoke_tag.id} still listed")
                    failures += 1
                else:
                    _ok(f"cleanup: deleted smoke tag id={smoke_tag.id}")
            except KippsError as exc:
                _fail(f"cleanup smoke tag failed: {type(exc).__name__}: {exc}")
                failures += 1

    _step("Result")
    if failures:
        print(f"  {failures} check(s) failed")
        return 1
    print("  All checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
