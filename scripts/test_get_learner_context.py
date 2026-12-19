#!/usr/bin/env python3
"""Real HTTP smoke test for POST /api/tools/get_learner_context.

Does not use FastAPI TestClient. Reads credentials from env/args; never print
the full key.

Usage:
  export KFLOW_TOOL_API_KEY='...'
  python3 scripts/test_get_learner_context.py --phone '+919876543210'
  python3 scripts/test_get_learner_context.py --phone '+919876543210' --query 'AI' --section all
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=os.environ.get("KFLOW_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--key", default=os.environ.get("KFLOW_TOOL_API_KEY"))
    parser.add_argument("--phone", default=os.environ.get("KFLOW_TEST_PHONE"))
    parser.add_argument("--section", default="summary", choices=["summary", "courses", "demos", "payments", "refunds", "all"])
    parser.add_argument("--query")
    parser.add_argument("--course-id")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    if not args.key:
        print("Missing API key. Set KFLOW_TOOL_API_KEY or pass --key.", file=sys.stderr)
        return 2
    if not args.phone:
        print("Missing phone. Pass --phone or set KFLOW_TEST_PHONE.", file=sys.stderr)
        return 2

    payload: dict[str, object] = {"phone": args.phone, "section": args.section, "limit": args.limit}
    if args.query:
        payload["query"] = args.query
    if args.course_id:
        payload["courseId"] = args.course_id

    url = args.base_url.rstrip("/") + "/api/tools/get_learner_context"
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {args.key}",
        },
        method="POST",
    )
    print(f"POST {url}")
    print(f"body: {json.dumps(payload, ensure_ascii=False)}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode()
            print(f"status: {resp.status}")
            print(raw)
            return 0 if resp.status == 200 else 1
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode(errors="replace")
        print(f"status: {exc.code}")
        print(raw)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
