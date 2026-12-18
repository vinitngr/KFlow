#!/usr/bin/env python3
"""Read-only tests for KFlow course endpoints. Uses env vars, prints a report at the end.

Run:
  KFLOW_TEST_BASE_URL='https://kflowb.orcn.dev' \
  KFLOW_TOOL_AUTH_HEADER_NAME='Authorization' \
  KFLOW_TOOL_AUTH_HEADER_VALUE='Bearer <key>' \
  KFLOW_TEST_COURSE_ID='CRS-05' \
  python3 test_courses.py
"""
import json, os, sys, time, urllib.request, urllib.error

BASE = os.environ.get("KFLOW_TEST_BASE_URL", "https://kflowb.orcn.dev").rstrip("/")
HNAME = os.environ.get("KFLOW_TOOL_AUTH_HEADER_NAME", "Authorization")
HVAL = os.environ.get("KFLOW_TOOL_AUTH_HEADER_VALUE", "Bearer kflow_live_GGCLotUJjzYi-D9-W11mbvG_NwMaIh1N")
COURSE = os.environ.get("KFLOW_TEST_COURSE_ID", "CRS-05")


def call(path, body, auth=True):
    headers = {"Content-Type": "application/json", "User-Agent": "curl/8.5.0", "Accept": "*/*"}
    if auth is True:
        headers[HNAME] = HVAL
    elif auth:
        headers[HNAME] = auth
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), headers, method="POST")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            code, raw = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read().decode()
    except Exception as e:
        code, raw = 0, str(e)
    ms = int((time.time() - t0) * 1000)
    try:
        data = json.loads(raw)
    except Exception:
        data = None
    return code, data, raw, ms


S, G = "/api/tools/courses/search", "/api/tools/courses/get"
# (name, path, body, expect) expect: "ok" = 200 + ok:true ; "reject" = 4xx or ok:false
tests = [
    ("search: no args (all courses)", S, {}, "ok"),
    ("search: query=python", S, {"query": "python"}, "ok"),
    ("search: mode=online", S, {"mode": "online"}, "ok"),
    ("search: mode=offline", S, {"mode": "offline"}, "ok"),
    ("search: level=beginner", S, {"level": "beginner"}, "ok"),
    ("search: level=advanced", S, {"level": "advanced"}, "ok"),
    ("search: category=programming", S, {"category": "programming"}, "ok"),
    ("search: all filters combined", S, {"query": "data", "mode": "online", "level": "beginner", "category": "programming"}, "ok"),
    ("search: nonsense query (graceful empty)", S, {"query": "zzzxxyy"}, "ok"),
    ("get: no section", G, {"courseId": COURSE}, "ok"),
    *[(f"get: section={s}", G, {"courseId": COURSE, "section": s}, "ok")
      for s in ["overview", "batches", "syllabus", "demo", "all"]],
    ("get: invalid courseId", G, {"courseId": "CRS-999"}, "reject"),
    ("get: missing courseId", G, {}, "reject"),
    ("get: invalid section", G, {"courseId": COURSE, "section": "bogus"}, "reject"),
]

results = []
full_log = []
first_search_raw = None
for name, path, body, expect in tests:
    code, data, raw, ms = call(path, body)
    ok_flag = isinstance(data, dict) and data.get("ok") is True
    passed = (code == 200 and ok_flag) if expect == "ok" else (code >= 400 or (data and data.get("ok") is False))
    if raw.startswith("error code:"):  # Cloudflare block, not a real backend answer
        passed = False
    results.append((name, passed, code, ms, raw[:200].replace("\n", " ")))
    full_log.append((name, path, body, code, raw))
    if name.startswith("search: no args"):
        first_search_raw = raw

# auth checks
for name, auth in [("auth: missing header", False), ("auth: wrong key", "Bearer wrong")]:
    code, data, raw, ms = call(S, {}, auth=auth)
    results.append((name, code in (401, 403) and not raw.startswith("error code:"), code, ms, raw[:200].replace("\n", " ")))
    full_log.append((name, S, {}, code, raw))

print("\n=== FULL RESULT OF EVERY CALL ===")
for i, (name, path, body, code, raw) in enumerate(full_log, 1):
    print(f"\n--- #{i} {name}")
    print(f"REQUEST : POST {path}  body={json.dumps(body)}")
    print(f"HTTP    : {code}")
    try:
        print("RESPONSE:\n" + json.dumps(json.loads(raw), indent=2, ensure_ascii=False))
    except Exception:
        print("RESPONSE:\n" + raw)

# save everything to a file so it can be pasted/uploaded easily
with open("test_results.txt", "w", encoding="utf-8") as f:
    for i, (name, path, body, code, raw) in enumerate(full_log, 1):
        f.write(f"#{i} {name}\nPOST {path} body={json.dumps(body)}\nHTTP {code}\n{raw}\n\n")

print("\n=== REPORT ===")
for name, passed, code, ms, snip in results:
    print(f"[{'PASS' if passed else 'FAIL'}] {name:45} HTTP {code} {ms}ms")
    if not passed:
        print(f"        -> {snip}")
p = sum(1 for r in results if r[1])
print(f"\nWORKED: {p}/{len(results)}   FAILED: {len(results) - p}/{len(results)}")
print("Full raw results also saved to test_results.txt (send me that file)")
sys.exit(0 if p == len(results) else 1)
