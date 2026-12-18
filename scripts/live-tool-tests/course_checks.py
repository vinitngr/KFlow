from __future__ import annotations

import re
import uuid
from typing import Any


SECTIONS = ("overview", "batches", "syllabus", "demo", "all")


class CourseChecks:
    def run_invalid_course_cases(self) -> None:
        missing = self.expect_json(
            "POST", "/api/tools/courses/get", {}, status=422
        )
        self.require(
            missing.get("error", {}).get("code") == "VALIDATION_ERROR",
            "missing courseId did not return a validation error",
        )
        unknown = self.expect_json(
            "POST", "/api/tools/courses/get", {"courseId": "NO-SUCH-COURSE-ID"},
            status=404,
        )
        self.require(
            unknown.get("error", {}).get("code") == "NOT_FOUND",
            "unknown courseId did not return NOT_FOUND",
        )
        invalid_section = self.expect_json(
            "POST", "/api/tools/courses/get",
            {"courseId": "CRS-05", "section": "bogus"},
            status=422,
        )
        self.require(
            invalid_section.get("error", {}).get("code") == "VALIDATION_ERROR",
            "invalid section did not return a validation error",
        )

    def run_course_search_cases(self) -> tuple[list[dict[str, Any]], set[str]]:
        body = self.expect_json("POST", "/api/tools/courses/search", {})
        self.require(body.get("ok") is True and isinstance(body.get("result"), str),
                     "course search response shape is invalid")
        blocks = [part for part in body["result"].split("\n\n") if part.strip()]
        ids = set()
        if not blocks:
            self.require("No live courses are available" in body["result"],
                         "empty course search did not explain that no live courses exist")
        else:
            self.require(len(blocks) <= 5, "course search returned more than five results")
            for block in blocks:
                first_line = block.splitlines()[0]
                match = re.match(r"^([A-Za-z0-9_-]+) — (.+)$", first_line)
                self.require(match is not None, "course search result is missing its course ID/title")
                ids.add(match.group(1))

        no_match = self.expect_json(
            "POST", "/api/tools/courses/search",
            {"query": f"zzqvnohit{uuid.uuid4().hex}"},
        )
        self.require("No live courses match" in no_match.get("result", ""),
                     "unknown course search did not return the no-match result")
        return blocks, ids

    def discover_courses(self, searched_ids: set[str], admin_cookie: str | None,
                         supplied_ids: list[str], search_blocks: list[str]
                         ) -> tuple[list[dict[str, Any]], bool]:
        if admin_cookie:
            body = self.expect_json(
                "GET", "/api/admin/courses", extra_headers={"Cookie": admin_cookie}
            )
            courses = body.get("courses")
            self.require(isinstance(courses, list), "admin course list response is invalid")
            return [course for course in courses if course.get("status") == "Live"], True

        search_data: dict[str, dict[str, Any]] = {}
        for block in search_blocks:
            lines = block.splitlines()
            match = re.match(r"^([A-Za-z0-9_-]+) — (.+)$", lines[0])
            if not match:
                continue
            course: dict[str, Any] = {
                "id": match.group(1),
                "title": match.group(2),
                "status": "Live",
            }
            if len(lines) > 1:
                details = lines[1]
                mode = re.search(r"(?:^|\|)\s*Mode:\s*([^|]+)", details)
                level = re.search(r"(?:^|\|)\s*Level:\s*([^|]+)", details)
                price = re.search(r"(?:^|\|)\s*Price:\s*₹([\d,]+)", details)
                duration = re.search(r"(?:^|\|)\s*Duration:\s*(\d+)\s+weeks", details)
                if mode:
                    course["mode"] = mode.group(1).strip()
                if level:
                    course["level"] = level.group(1).strip()
                if price:
                    course["price"] = int(price.group(1).replace(",", ""))
                if duration:
                    course["durationWeeks"] = int(duration.group(1))
            search_data[course["id"]] = course

        ids = sorted(searched_ids.union(supplied_ids))
        courses = [
            search_data.get(course_id, {"id": course_id, "status": "Live"})
            for course_id in ids
        ]
        return courses, False

    def fetch_course_section(self, course: dict[str, Any], section: str) -> str:
        course_id = course["id"]
        body = self.expect_json(
            "POST", "/api/tools/courses/get",
            {"courseId": course_id, "section": section},
        )
        self.require(body.get("ok") is True and isinstance(body.get("result"), str),
                     f"{section} response shape is invalid")
        text = body["result"]
        self.require(bool(text.strip()), f"{section} result is empty")
        private_urls = []
        for batch in course.get("batches", []):
            url = (batch.get("schedule") or {}).get("meetUrl")
            if url:
                private_urls.append(url)
        demo_url = (course.get("demo") or {}).get("meetUrl")
        if demo_url:
            private_urls.append(demo_url)
        private_urls.extend(asset.get("url") for asset in course.get("files", [])
                            if asset.get("url"))
        self.require("meet.google.com" not in text.lower(),
                     f"{section} exposes a Google Meet link")
        self.require(not any(url in text for url in private_urls),
                     f"{section} exposes a private course URL")
        return text

    def test_course(self, course: dict[str, Any]) -> None:
        course_id = course["id"]
        outputs = {
            section: self.check(
                f"Course {course_id} / {section}",
                lambda section=section: self.fetch_course_section(course, section),
                "get_course result and sensitive URL checks",
            )
            for section in SECTIONS
        }
        overview_text = outputs["overview"]
        if overview_text is not None:
            def verify_overview() -> None:
                self.require(course_id in overview_text, "overview omits course ID")
                title = course.get("title")
                if title:
                    self.require(title in overview_text, "overview omits current course title")
                self.verify_overview_attributes(course, overview_text)

            self.check(f"Course {course_id} overview attributes", verify_overview,
                       "compare displayed values with admin data")

        batches_text = outputs["batches"]
        batches = course.get("batches")
        if batches_text is not None:
            course["enrollingBatchId"] = self.find_enrolling_batch_id(batches_text)
        if batches_text is not None and isinstance(batches, list) and batches:
            def verify_batches() -> None:
                for batch in batches:
                    if batch.get("name"):
                        self.require(batch["name"] in batches_text,
                                     f"batches section omits {batch['name']}")

            self.check(f"Course {course_id} batch values", verify_batches,
                       "compare batch names with admin data")

        syllabus_text = outputs["syllabus"]
        modules = course.get("syllabus")
        if syllabus_text is not None and isinstance(modules, list) and modules:
            def verify_syllabus() -> None:
                for module in modules:
                    if module.get("title"):
                        self.require(module["title"] in syllabus_text,
                                     f"syllabus section omits {module['title']}")

            self.check(f"Course {course_id} syllabus values", verify_syllabus,
                       "compare module names with admin data")

        demo_text = outputs["demo"]
        demo = course.get("demo")
        if demo_text is not None and isinstance(demo, dict):
            expected_demo = "Demo class: available" if demo.get("enabled") else \
                "No demo class is available"
            self.check(
                f"Course {course_id} demo values",
                lambda: self.require(expected_demo in demo_text,
                                     "demo section disagrees with admin data"),
                "compare demo availability with admin data",
            )

        title = course.get("title")
        if title:
            for key, payload_key in (("cat", "category"), ("level", "level")):
                hint = course.get(key)
                if hint:
                    self.check(
                        f"Course {course_id} {payload_key} search",
                        lambda hint=hint, payload_key=payload_key: self.search_course_hint(
                            course, title, payload_key, hint
                        ),
                        "find course using its category/level hint",
                    )

    @staticmethod
    def find_enrolling_batch_id(batches_text: str) -> str | None:
        for line in batches_text.splitlines():
            if "(enrolling)" not in line:
                continue
            match = re.search(r"\bBatch ID:\s*([A-Za-z0-9_-]+)\b", line)
            if not match:
                continue
            seats = re.search(r"\|\s*(\d+)/(\d+) seats left(?:\s*\||$)", line)
            if seats and int(seats.group(1)) == 0:
                continue
            return match.group(1)
        return None

    def verify_overview_attributes(self, course: dict[str, Any], overview_text: str) -> None:
        for key in ("mode", "price"):
            value = course.get(key)
            if value is not None:
                rendered = f"Mode: {value}" if key == "mode" else f"Price: ₹{value}"
                self.require(rendered in overview_text,
                             f"overview does not reflect current {key}")
        if "level" in course:
            expected_level = course.get("level") or "all levels"
            self.require(f"Level: {expected_level}" in overview_text,
                         "overview level differs from admin data")
        if course.get("durationWeeks") is not None:
            weeks = course["durationWeeks"]
            expected = f"{weeks} weeks" if weeks else "duration not set"
            self.require(expected in overview_text, "overview duration differs from admin data")

    def search_course_hint(self, course: dict[str, Any], title: str, payload_key: str,
                           hint: str) -> None:
        result = self.expect_json(
            "POST", "/api/tools/courses/search",
            {"query": title, "mode": course.get("mode"), payload_key: hint},
        )
        self.require(course["id"] in result.get("result", ""),
                     f"search did not find course using its {payload_key} attribute")

    def run_mode_filters(self, courses: list[dict[str, Any]]) -> None:
        modes = sorted({course["mode"] for course in courses if course.get("mode")})
        for mode in modes:
            body = self.expect_json("POST", "/api/tools/courses/search", {"mode": mode})
            result = body.get("result", "")
            self.require(body.get("ok") is True, f"mode={mode} response is invalid")
            self.require(bool(result.strip()), f"mode={mode} returned no results")
            returned_modes = re.findall(r"^Mode: ([^|]+)", result, re.MULTILINE)
            self.require(bool(returned_modes), f"mode={mode} result has no mode labels")
            self.require(all(value.strip().lower() == mode.lower() for value in returned_modes),
                         f"mode={mode} returned a course with a different mode")

    def run_course_update(self, course_id: str, admin_cookie: str) -> None:
        before = self.expect_json(
            "GET", f"/api/admin/courses/{course_id}",
            extra_headers={"Cookie": admin_cookie},
        )["course"]
        self.require(before.get("status") == "Live",
                     "attribute update target must be an existing live test course")
        original_fields = {
            "title": before["title"],
            "mode": before["mode"],
            "level": before.get("level"),
            "price": before["price"],
            "category": before["cat"],
        }
        test_title = f"{before['title']} [live-test-{uuid.uuid4().hex[:8]}]"
        test_mode = f"Live Test {uuid.uuid4().hex[:6]}"
        test_category = "Live Test Category"
        update_fields = {
            "title": test_title,
            "mode": test_mode,
            "level": "Live Test Level",
            "price": before["price"] + 1,
            "category": test_category,
        }
        restore_needed = False
        try:
            restore_needed = True
            result = self.expect_json(
                "PATCH", f"/api/admin/courses/{course_id}", update_fields,
                extra_headers={"Cookie": admin_cookie},
            )
            for key, expected in update_fields.items():
                output_key = "cat" if key == "category" else key
                self.require(result["course"].get(output_key) == expected,
                             f"admin PATCH did not persist {key}")
            lookup = self.expect_json(
                "POST", "/api/tools/courses/get",
                {"courseId": course_id, "section": "overview"},
            )
            result_text = lookup.get("result", "")
            for expected in (test_title, test_mode, "Live Test Level",
                             f"Price: ₹{before['price'] + 1}"):
                self.require(expected in result_text,
                             f"course tool did not reflect updated attribute {expected}")
            found = self.expect_json(
                "POST", "/api/tools/courses/search",
                {"query": test_title, "mode": test_mode, "category": test_category},
            )
            self.require(course_id in found.get("result", ""),
                         "course search did not reflect the updated title/mode")
        finally:
            if restore_needed:
                restored = self.expect_json(
                    "PATCH", f"/api/admin/courses/{course_id}", original_fields,
                    extra_headers={"Cookie": admin_cookie},
                )
                self.require(
                    all(restored["course"].get("cat" if key == "category" else key) == value
                        for key, value in original_fields.items()),
                    "could not restore the original course attributes",
                )
