#!/usr/bin/env python3
"""Live smoke test for the Kipps WhatsApp template-send client.

Run from the repo root:

    export KIPPS='<kipps-api-key>'
    export KIPPS_AGENT_UUID='<kipps-agent-uuid>'
    apps/api/.venv/bin/python scripts/kipps_template_smoke.py

Defaults target the `course_launch` template, recipient +918112248984, sender
+918160259460, and a sample header image. Override any of them with flags.

Useful checks before sending:

    # Show the exact JSON that would be posted, without calling Kipps:
    export KIPPS_AGENT_UUID='<uuid>'
    apps/api/.venv/bin/python scripts/kipps_template_smoke.py --dry-run

    # Use a different image/body values:
    export KIPPS='<key>'
    export KIPPS_AGENT_UUID='<uuid>'
    apps/api/.venv/bin/python scripts/kipps_template_smoke.py \
        --image-url 'https://example.com/test.jpg' \
        --body-params 'Test Learner' 'KFlow course' 'KFlow Full Stack' '4,999' '31 Dec 2026'

The token is read from --api-key, KIPPS_API_KEY, KIPPS_API_TOKEN, or KIPPS and
is never printed. The script does not touch the KFlow database.
"""

from __future__ import annotations

import argparse
import json as jsonlib
import os
import sys
from pathlib import Path
from typing import Any, Mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "kipps-client" / "src"))

from kflow_kipps_client import (  # noqa: E402
    HttpResponse,
    HttpTransport,
    KippsApiError,
    KippsClient,
    KippsConfig,
    KippsError,
)

DEFAULT_BASE_URL = "https://backend.kipps.ai"
DEFAULT_TO = "+918112248984"
DEFAULT_SENDER = "+918160259460"
DEFAULT_TEMPLATE = "waitlist_joined"
DEFAULT_IMAGE_URL = ""
DEFAULT_BODY_PARAMS = [
    "Vinit",
    "KFlow Full Stack",
    "next batch opens",
]


def _api_key(args: argparse.Namespace) -> str:
    return (
        args.api_key
        or os.environ.get("KIPPS_API_KEY")
        or os.environ.get("KIPPS_API_TOKEN")
        or os.environ.get("KIPPS")
        or ""
    ).strip()


def _agent_uuid(args: argparse.Namespace) -> str:
    return (
        args.agent_uuid
        or os.environ.get("KIPPS_AGENT_UUID")
        or os.environ.get("KIPPS_AGENT")
        or ""
    ).strip()


def _components(args: argparse.Namespace) -> list[dict[str, Any]] | None:
    if args.components_json:
        try:
            value = jsonlib.loads(args.components_json)
        except jsonlib.JSONDecodeError as exc:
            raise SystemExit(f"--components-json is not valid JSON: {exc}") from exc
        if not isinstance(value, list):
            raise SystemExit("--components-json must be a JSON array")
        return value
    # For IMAGE-header templates Kipps needs a header component; for text-only
    # templates leave this unset. (Kipps n8n node only maps BODY params.)
    if not args.image_url:
        return None
    return [
        {
            "type": "header",
            "parameters": [
                {"type": "image", "image": {"link": args.image_url}}
            ],
        }
    ]


def _parameters(args: argparse.Namespace) -> dict[str, Any] | None:
    """Kipps/n8n shape: positional body params as {"body": ["v1", ...]}."""
    if not args.body_params:
        return None
    return {"body": [str(value) for value in args.body_params]}


class DryRunTransport(HttpTransport):
    def request(
        self,
        method: str,
        url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: float,
    ) -> HttpResponse:
        print("\nDry run — no request sent")
        print(f"  {method} {url}")
        print("  body:")
        print(jsonlib.dumps(json, indent=2, ensure_ascii=False))
        return HttpResponse(200, {"dry_run": "true"})


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--api-key", help="Kipps API key (or env KIPPS/KIPPS_API_TOKEN/KIPPS_API_KEY)")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("KIPPS_API_BASE_URL") or DEFAULT_BASE_URL,
    )
    parser.add_argument("--agent-uuid", help="Kipps agent UUID (or env KIPPS_AGENT_UUID)")
    parser.add_argument("--to", default=os.environ.get("KIPPS_TEST_TO") or DEFAULT_TO)
    parser.add_argument(
        "--whatsapp-number",
        default=os.environ.get("KIPPS_WHATSAPP_NUMBER") or DEFAULT_SENDER,
        help="Sender/business number; ignored with --external",
    )
    parser.add_argument(
        "--external",
        action="store_true",
        help="Call the external endpoint without whatsapp_number (currently known broken; see kipps-config/BUGS.md)",
    )
    parser.add_argument("--template-name", default=DEFAULT_TEMPLATE)
    parser.add_argument("--conversation-id", help="Optional existing Kipps conversation UUID")
    parser.add_argument(
        "--image-url",
        default=os.environ.get("KIPPS_TEMPLATE_IMAGE_URL") or DEFAULT_IMAGE_URL,
        help="Header image URL; pass an empty string to omit the header component",
    )
    parser.add_argument(
        "--body-params",
        nargs="*",
        default=DEFAULT_BODY_PARAMS,
        help=f"Template body variables in order (default: {DEFAULT_BODY_PARAMS})",
    )
    parser.add_argument(
        "--components-json",
        help="Raw template_components JSON array; overrides --image-url/--body-params",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the request without calling Kipps (token not required)",
    )
    args = parser.parse_args()

    agent_uuid = _agent_uuid(args)
    if not agent_uuid:
        print(
            "Missing Kipps agent UUID. Pass --agent-uuid or set KIPPS_AGENT_UUID.",
            file=sys.stderr,
        )
        return 2

    key = _api_key(args)
    if not key and not args.dry_run:
        print(
            "Missing Kipps API key. Pass --api-key or set KIPPS, KIPPS_API_TOKEN, "
            "or KIPPS_API_KEY.",
            file=sys.stderr,
        )
        return 2

    components = _components(args)
    parameters = _parameters(args)
    sender = None if args.external else args.whatsapp_number
    print(f"Base URL:        {args.base_url}")
    print(f"Endpoint:        {'external' if sender is None else 'whatsapp-agent'}")
    print(f"Agent UUID:      {agent_uuid}")
    print(f"To (recipient):  {args.to}")
    print(f"From (sender):   {sender or '-'}")
    print(f"Template:        {args.template_name}")
    print(f"Parameters:      {jsonlib.dumps(parameters, ensure_ascii=False)}")
    print(f"Components:      {jsonlib.dumps(components, ensure_ascii=False)}")
    print("API key:         configured (not printed)" if key else "API key:         dry-run")

    client = KippsClient(
        KippsConfig(base_url=args.base_url, api_key=key or "dry-run"),
        transport=DryRunTransport() if args.dry_run else None,
        sleep=lambda _: None,
    )

    try:
        result = client.messages.send_template(
            agent_uuid=agent_uuid,
            to=args.to,
            template_name=args.template_name,
            parameters=parameters,
            conversation_id=args.conversation_id,
            template_components=components,
            whatsapp_number=sender,
        )
    except KippsApiError as exc:
        print(
            f"\n[FAIL] KippsApiError status={exc.status_code}: {exc.message}",
            file=sys.stderr,
        )
        if exc.body is not None:
            print(jsonlib.dumps(exc.body, indent=2, ensure_ascii=False, default=str), file=sys.stderr)
        return 1
    except KippsError as exc:
        print(f"\n[FAIL] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        return 0

    print("\n[OK] Kipps accepted the template request")
    print(jsonlib.dumps(result.root, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
