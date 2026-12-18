#!/usr/bin/env python3
"""Run opt-in integration checks against a real KFlow API."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from course_checks import CourseChecks
from write_checks import WriteChecks

ROOT = Path(__file__).resolve().parent


class LiveSuite(CourseChecks, WriteChecks):
    def __init__(self, base_url: str, headers: dict[str, str], timeout: float):
        self.base_url = base_url.rstrip("/")
        self.headers = headers
        self.timeout = timeout
        self.results: list[tuple[str, str, str]] = []
        self.errors: list[str] = []
        self.last_error_hint: str | None = None

    def call(self, method: str, path: str, payload: dict[str, Any] | None = None,
             extra_headers: dict[str, str] | None = None,
             omit_authorization: bool = False) -> tuple[int, Any]:
        base_headers = {} if omit_authorization else self.headers
        headers = {"Accept": "application/json", **base_headers, **(extra_headers or {})}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        config = [
            f"url = {json.dumps(self.base_url + path)}",
            f"request = {json.dumps(method)}",
            f"max-time = {self.timeout}",
            *[f"header = {json.dumps(f'{name}: {value}')}" for name, value in headers.items()],
        ]
        if payload is not None:
            config.append(f"data = {json.dumps(json.dumps(payload))}")

        response = subprocess.run(
            [
                "curl", "--config", "-", "--silent", "--show-error", "--include",
                "--write-out", "\n__KFLOW_HTTP_STATUS__%{http_code}",
            ],
            input="\n".join(config) + "\n",
            capture_output=True,
            text=True,
            timeout=self.timeout + 5,
            check=False,
        )
        if response.returncode != 0:
            self.last_error_hint = None
            raise RuntimeError(f"curl transport failed: {response.stderr.strip()[:160]}")

        response_text, marker, status_text = response.stdout.rpartition(
            "\n__KFLOW_HTTP_STATUS__"
        )
        if not marker or not status_text.strip().isdigit():
            raise RuntimeError("curl did not return an HTTP status")
        status = int(status_text.strip())
        raw_headers, separator, body_text = response_text.partition("\r\n\r\n")
        if not separator:
            raw_headers, separator, body_text = response_text.partition("\n\n")
        response_headers = {}
        if separator:
            for line in raw_headers.splitlines()[1:]:
                name, colon, value = line.partition(":")
                if colon:
                    response_headers[name.strip().lower()] = value.strip()
        try:
            body = json.loads(body_text) if body_text else None
        except json.JSONDecodeError:
            body = {"message": "non-JSON error response"}
        self.last_error_hint = (
            self._http_error_hint(response_headers, body) if status >= 400 else None
        )
        return status, body

    @staticmethod
    def _http_error_hint(headers: Any, body: Any) -> str | None:
        if isinstance(body, dict):
            error = body.get("error")
            if isinstance(error, dict) and error.get("code"):
                return f"KFlow API error code: {error['code']}"
        server = headers.get("server", "")
        if headers.get("cf-ray") or "cloudflare" in server.lower():
            return "Cloudflare edge returned the response; KFlow may not have received the request"
        if isinstance(body, dict) and body.get("message") == "non-JSON error response":
            content_type = headers.get("content-type", "unknown content type")
            return f"upstream returned a non-JSON error ({content_type})"
        return None

    def check(self, name: str, action, summary: str) -> Any:
        try:
            value = action()
            self.results.append((name, "PASS", summary))
            return value
        except Exception as error:  # Every case is reported; later cases still run.
            message = str(error).replace("\n", " ")[:200]
            self.results.append((name, "FAIL", message))
            self.errors.append(name)
            return None

    def skip(self, name: str, reason: str) -> None:
        self.results.append((name, "SKIP", reason))

    def require(self, condition: bool, message: str) -> None:
        if not condition:
            raise AssertionError(message)

    def expect_json(self, method: str, path: str, payload: dict[str, Any] | None = None,
                    *, status: int = 200, extra_headers: dict[str, str] | None = None) -> Any:
        code, body = self.call(method, path, payload, extra_headers)
        if code != status:
            hint = f" ({self.last_error_hint})" if self.last_error_hint else ""
            raise AssertionError(
                f"{method} {path}: expected HTTP {status}, got {code}{hint}"
            )
        return body

    def run_ping(self) -> None:
        body = self.expect_json(
            "POST", "/api/tools/ping",
            {"message": "integration-check", "source": "kflow-live-tool-tests"},
        )
        self.require(body.get("ok") is True and body.get("authorized") is True,
                     "ping reached the API, but the configured key was not authorized")

    @staticmethod
    def auth_cases() -> list[tuple[str, dict[str, Any]]]:
        return [
            ("/api/tools/courses/search", {}),
            ("/api/tools/courses/get", {"courseId": "unauthorized-test-id"}),
            ("/api/tools/waitlist", {"topic": "Unauthorized test topic"}),
            ("/api/tools/enroll_learner", {
                "name": "Unauthorized Test", "phone": "+10000000000",
                "email": "unauthorized@example.invalid", "courseId": "unauthorized-test-id",
            }),
            ("/api/tools/create_order", {
                "phone": "+10000000000", "courseId": "unauthorized-test-id",
            }),
            ("/api/tools/check_payment_status", {
                "phone": "+10000000000", "courseId": "unauthorized-test-id",
            }),
            ("/api/tools/regenerate_payment_link", {
                "phone": "+10000000000", "courseId": "unauthorized-test-id",
            }),
            ("/api/tools/create_refund_request", {
                "phone": "+10000000000", "courseTitle": "Unauthorized test",
                "reason": "Unauthorized test only", "idempotencyKey": "unauthorized-test-1",
            }),
            ("/api/tools/refund_status", {"phone": "+10000000000"}),
        ]

    def check_auth_rejection(self, path: str, payload: dict[str, Any]) -> None:
        code, _ = self.call("POST", path, payload, omit_authorization=True)
        if code != 401:
            hint = f" ({self.last_error_hint})" if self.last_error_hint else ""
            raise AssertionError(
                f"without credentials returned HTTP {code}, expected 401{hint}"
            )

    def check_invalid_key_rejection(self, path: str = "/api/tools/courses/search") -> None:
        header_name = next(iter(self.headers))
        invalid_value = "Bearer invalid-test-key" if header_name.lower() == "authorization" \
            else "invalid-test-key"
        code, _ = self.call(
            "POST", path, {},
            extra_headers={header_name: invalid_value},
            omit_authorization=True,
        )
        if code != 401:
            hint = f" ({self.last_error_hint})" if self.last_error_hint else ""
            raise AssertionError(f"invalid key returned HTTP {code}, expected 401{hint}")

    def check_ping_unauthorized(self, invalid_key: bool = False) -> None:
        extra_headers = {}
        if invalid_key:
            header_name = next(iter(self.headers))
            extra_headers[header_name] = (
                "Bearer invalid-test-key" if header_name.lower() == "authorization"
                else "invalid-test-key"
            )
        code, body = self.call(
            "POST", "/api/tools/ping",
            {"message": "unauthorized-check", "source": "kflow-live-tool-tests"},
            extra_headers=extra_headers,
            omit_authorization=True,
        )
        self.require(
            code == 200 and isinstance(body, dict) and body.get("authorized") is False,
            f"unauthorized ping returned HTTP {code} or did not report authorized=false",
        )
    def report(self, path: Path, notes: list[str]) -> None:
        counts = {state: sum(result == state for _, result, _ in self.results)
                  for state in ("PASS", "FAIL", "SKIP")}
        target = urlsplit(self.base_url)
        safe_target = f"{target.scheme}://{target.hostname or 'unknown'}"
        if target.port:
            safe_target += f":{target.port}"
        lines = [
            "# Live tool test report", "",
            f"- Run: {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
            f"- Target: `{safe_target}`",
            f"- Result: **{counts['PASS']} passed, {counts['FAIL']} failed, "
            f"{counts['SKIP']} skipped**", "",
        ]
        if notes:
            lines.extend(["## Coverage notes", *[f"- {note}" for note in notes], ""])
        failures = [(name, detail) for name, state, detail in self.results if state == "FAIL"]
        lines.append("## Issues")
        grouped_failures: dict[str, list[tuple[str, str]]] = {}
        standalone_failures: list[tuple[str, str]] = []
        for name, detail in failures:
            match = re.search(r"(?:got|returned HTTP)\s*(\d+)(.*)", detail)
            if match:
                grouped_failures.setdefault(f"HTTP {match.group(1)}", []).append(
                    (name, match.group(2).strip(" ,"))
                )
            else:
                standalone_failures.append((name, detail))
        for status, entries in grouped_failures.items():
            names = ", ".join(name for name, _ in entries)
            hints = list(dict.fromkeys(hint for _, hint in entries if hint))
            suffix = f" — {'; '.join(hints)}" if hints else ""
            lines.append(f"- **{status} ({len(entries)} checks)** — {names}{suffix}")
        lines.extend(f"- **{name}** — {detail}" for name, detail in standalone_failures)
        if not failures:
            lines.append("- No failing checks.")
        skipped = [(name, detail) for name, state, detail in self.results if state == "SKIP"]
        if skipped:
            lines.extend(["", "## Not run", *[f"- {name} — {detail}" for name, detail in skipped]])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--domain",
        choices=("all", "courses", "demand", "refunds", "payments", "ping"),
        default="all",
    )
    parser.add_argument("--include-write-tools", action="store_true",
                        help="Create a waitlist entry and refund request; these records persist.")
    parser.add_argument("--include-payment-writes", action="store_true",
                        help="Create an enrollment/order and request a real payment link.")
    parser.add_argument("--update-test-course", action="store_true",
                        help="Temporarily change and restore attributes on a dedicated test course.")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args(argv)
    if args.report is None:
        args.report = ROOT / ("report.md" if args.domain == "all"
                              else f"report-{args.domain}.md")
    if args.update_test_course and args.domain not in {"all", "courses"}:
        parser.error("--update-test-course is only available for the courses domain.")
    if args.include_payment_writes and args.domain not in {"all", "payments"}:
        parser.error("--include-payment-writes is only available for the payments domain.")

    base_url = os.getenv("KFLOW_TEST_BASE_URL", "").strip()
    auth_header_name = os.getenv("KFLOW_TOOL_AUTH_HEADER_NAME", "Authorization").strip()
    auth_header_value = os.getenv("KFLOW_TOOL_AUTH_HEADER_VALUE", "").strip()
    if not auth_header_value:
        auth_header_value = os.getenv("KFLOW_TOOL_AUTHORIZATION", "").strip()
    if not auth_header_value:
        api_key = os.getenv("KFLOW_TOOL_API_KEY", "").strip()
        if api_key:
            auth_header_value = (
                api_key if auth_header_name.lower() == "x-api-key" else f"Bearer {api_key}"
            )
    if not base_url or not auth_header_name or not auth_header_value:
        parser.error(
            "Set KFLOW_TEST_BASE_URL and KFLOW_TOOL_API_KEY, "
            "KFLOW_TOOL_AUTHORIZATION, or the auth header name/value pair. "
            "Credentials must be provided through environment variables; the runner "
            "does not prompt for or store them."
        )
    headers = {auth_header_name: auth_header_value}
    suite = LiveSuite(base_url, headers, args.timeout)
    admin_cookie = os.getenv("KFLOW_ADMIN_COOKIE", "").strip() or None
    supplied_ids = [value.strip() for value in
                    os.getenv("KFLOW_TEST_COURSE_IDS", "").split(",") if value.strip()]
    notes: list[str] = []

    suite.check(
        "POST /api/tools/ping",
        suite.run_ping,
        "authenticated diagnostic response",
    )
    if suite.results[-1][1] != "PASS":
        suite.skip(
            "Remaining API checks",
            "not run because the authenticated ping failed; resolve endpoint access "
            "or API-key configuration before retrying",
        )
        suite.report(args.report, notes)
        for name, state, detail in suite.results:
            print(f"{state:4} {name}: {detail}")
        print(f"\nReport: {args.report}")
        return 1

    auth_paths = {
        "courses": {"/api/tools/courses/search", "/api/tools/courses/get"},
        "demand": {"/api/tools/waitlist"},
        "refunds": {"/api/tools/create_refund_request", "/api/tools/refund_status"},
        "payments": {
            "/api/tools/enroll_learner",
            "/api/tools/create_order",
            "/api/tools/check_payment_status",
            "/api/tools/regenerate_payment_link",
        },
    }
    relevant_auth_cases = suite.auth_cases()
    if args.domain != "all":
        paths = auth_paths.get(args.domain, set())
        relevant_auth_cases = [
            (path, payload) for path, payload in relevant_auth_cases if path in paths
        ]
    for path, payload in relevant_auth_cases:
        suite.check(
            f"Unauthorized {path}",
            lambda path=path, payload=payload: suite.check_auth_rejection(path, payload),
            "rejects a request without credentials",
        )
    if args.domain == "ping":
        suite.check(
            "Ping without credentials",
            suite.check_ping_unauthorized,
            "reports authorized=false without a key",
        )
        suite.check(
            "Ping with invalid key",
            lambda: suite.check_ping_unauthorized(invalid_key=True),
            "reports authorized=false for an invalid key",
        )
    elif relevant_auth_cases:
        suite.check(
            "Invalid tool key",
            lambda: suite.check_invalid_key_rejection(relevant_auth_cases[0][0]),
            "rejects an invalid API key",
        )

    test_phone = os.getenv("KFLOW_TEST_PHONE", "").strip()
    test_course_id = os.getenv("KFLOW_TEST_COURSE_ID", "").strip()
    test_order_id = os.getenv("KFLOW_TEST_ORDER_ID", "").strip()
    courses: list[dict[str, Any]] = []
    admin_cookie = os.getenv("KFLOW_ADMIN_COOKIE", "").strip() or None

    if args.domain in {"all", "courses"}:
        supplied_ids = [
            value.strip() for value in os.getenv("KFLOW_TEST_COURSE_IDS", "").split(",")
            if value.strip()
        ]
        search_blocks, searched_ids = suite.check(
            "Course search",
            suite.run_course_search_cases,
            "broad and no-match search",
        ) or ([], set())
        if admin_cookie or searched_ids or supplied_ids:
            courses, exhaustive = suite.check(
                "Course discovery", lambda: suite.discover_courses(
                    searched_ids, admin_cookie, supplied_ids, search_blocks
                ), "read live course inventory",
            ) or ([], False)
            if not exhaustive:
                notes.append(
                    "Course enumeration is partial (search returns at most five); "
                    "set KFLOW_ADMIN_COOKIE for exhaustive live-course coverage."
                )
        if not courses:
            suite.skip("Course detail sections", "no live courses were discovered")
            suite.skip("Course search mode filters", "no live courses were discovered")
        else:
            for course in courses:
                if course.get("id"):
                    suite.test_course(course)
            suite.check("Course search mode filters",
                        lambda: suite.run_mode_filters(courses),
                        "hard-filter behavior for each discovered mode")
        suite.check(
            "Course input validation",
            suite.run_invalid_course_cases,
            "rejects missing IDs, unknown IDs, and invalid sections",
        )
        if args.update_test_course:
            if not admin_cookie or not test_course_id:
                suite.skip(
                    "Course attribute update",
                    "requires KFLOW_ADMIN_COOKIE and KFLOW_TEST_COURSE_ID",
                )
            else:
                suite.check(
                    "Course attribute update + restore",
                    lambda: suite.run_course_update(test_course_id, admin_cookie),
                    "PATCH attributes, verify via tools, restore original values",
                )
        elif args.domain == "all":
            suite.skip(
                "Course attribute update",
                "requires --update-test-course and a dedicated test course",
            )

    if args.domain in {"all", "demand"}:
        if args.include_write_tools:
            if not test_phone:
                suite.skip("Waitlist write", "set KFLOW_TEST_PHONE")
            else:
                suite.check(
                    "Waitlist write",
                    lambda: suite.run_waitlist_write(test_phone),
                    "creates then repeats a waitlist request; records persist",
                )
        else:
            suite.skip("Waitlist write", "requires --include-write-tools; record persists")

    if args.domain in {"all", "refunds"}:
        if test_phone:
            suite.check(
                "POST /api/tools/refund_status",
                lambda: suite.check_refund_status(test_phone),
                "phone-locked refund status lookup",
            )
        else:
            suite.skip("Refund status read", "set KFLOW_TEST_PHONE")
        if args.include_write_tools:
            if not test_phone:
                suite.skip("Refund request write", "set KFLOW_TEST_PHONE")
            else:
                suite.check(
                    "Refund request write",
                    lambda: suite.run_refund_write(test_phone),
                    "creates a refund request and verifies it in status; record persists",
                )
        else:
            suite.skip("Refund request write", "requires --include-write-tools; record persists")

    if args.domain in {"all", "payments"}:
        if test_phone and test_course_id:
            suite.check(
                "Payment status by course",
                lambda: suite.check_payment_status(test_phone, test_course_id),
                "phone-locked payment status lookup",
            )
        if test_phone and test_order_id:
            suite.check(
                "Payment status by order",
                lambda: suite.check_payment_status(test_phone, order_id=test_order_id),
                "phone-locked payment status lookup by order ID",
            )
        if not test_phone or not (test_course_id or test_order_id):
            suite.skip(
                "Payment status read",
                "set KFLOW_TEST_PHONE and KFLOW_TEST_COURSE_ID or KFLOW_TEST_ORDER_ID",
            )

        if args.include_payment_writes:
            payment_course = next(
                (course for course in courses if course.get("id") == test_course_id), {}
            )
            payment_batch_id = (
                os.getenv("KFLOW_TEST_BATCH_ID", "").strip()
                or payment_course.get("enrollingBatchId")
            )
            if test_course_id and not payment_batch_id:
                def discover_batch_id() -> str:
                    batches_text = suite.fetch_course_section(
                        {"id": test_course_id}, "batches"
                    )
                    batch_id = suite.find_enrolling_batch_id(batches_text)
                    if batch_id is None:
                        raise AssertionError(
                            "course details did not include an enrolling batch ID"
                        )
                    return batch_id

                payment_batch_id = suite.check(
                    "Payment batch discovery",
                    discover_batch_id,
                    "selects an enrolling batch from get_course",
                )
            if not test_course_id:
                suite.skip("Enrollment/order/payment-link writes", "set KFLOW_TEST_COURSE_ID")
            elif not test_phone:
                suite.skip("Enrollment/order/payment-link writes", "set KFLOW_TEST_PHONE")
            elif not os.getenv("KFLOW_TEST_EMAIL", "").strip():
                suite.skip("Enrollment/order/payment-link writes", "set KFLOW_TEST_EMAIL")
            elif not payment_batch_id:
                suite.skip(
                    "Enrollment/order/payment-link writes",
                    "no enrolling batch was found; set KFLOW_TEST_BATCH_ID or choose "
                    "a course with an enrolling batch",
                )
            else:
                suite.check(
                    "Enrollment/order/payment-link writes",
                    lambda: suite.run_payment_writes(
                        test_phone, test_course_id,
                        os.getenv("KFLOW_TEST_EMAIL", "").strip(),
                        os.getenv("KFLOW_TEST_NAME", "KFlow Integration Test"),
                        payment_batch_id,
                    ),
                    "creates enrollment/order, reads status, and regenerates payment link",
                )
        elif args.domain in {"all", "payments"}:
            suite.skip(
                "Enrollment/order/payment-link writes",
                "requires --include-payment-writes and explicit test data",
            )

    suite.report(args.report, notes)
    for name, state, detail in suite.results:
        print(f"{state:4} {name}: {detail}")
    print(f"\nReport: {args.report}")
    return 1 if suite.errors else 0


if __name__ == "__main__":
    sys.exit(main())
