#!/usr/bin/env python3
"""Boundary tests: execute the checker against a fake gh; never contact GitHub."""
import base64
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUN = os.environ.get("BUN") or shutil.which("bun")
if not BUN:
    raise RuntimeError("Bun is required; install the project's declared runtime first")
SHA = "a" * 40
REPO = "martinemde/example"
CANONICAL = """name: Workflow security
on:
  pull_request:
  push:
    branches: [main]
  merge_group:
  workflow_dispatch:
  schedule:
    - cron: '17 5 * * 1'
permissions: {}
jobs:
  zizmor:
    name: zizmor
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
        with:
          persist-credentials: false
      - uses: zizmorcore/zizmor-action@BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB
        with:
          advanced-security: false
          strict-collection: true
          annotations: true
          online-audits: ${{ github.event_name == 'schedule' || github.event_name == 'workflow_dispatch' }}
""".replace("A" * 40, "a" * 40).replace("B" * 40, "b" * 40)
FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
assert args[:3] == ['api', '--hostname', 'github.com'], args
assert args[args.index('--method') + 1] == 'GET', args
assert '--include' in args, args
assert not any(arg in args for arg in ['-f', '-F', '--input']), args
path = args[-1]
with open(os.environ['GH_CALLS'], 'a') as log: log.write(path + '\n')
fixtures = json.loads(Path(os.environ['GH_FIXTURES']).read_text())
if path not in fixtures:
    print('UNEXPECTED ENDPOINT: ' + path, file=sys.stderr)
    sys.exit(90)
entry = fixtures[path]
status = entry.get('status', 200)
print('HTTP/2 ' + str(status))
print('Content-Type: application/json')
if entry.get('next'): print('Link: <https://api.github.com/unused>; rel="next"')
print()
print(json.dumps(entry['body']))
sys.exit(0 if status == 200 else 1)
'''

def paged(path, page=1):
    return path + ("&" if "?" in path else "?") + f"per_page=100&page={page}"

def content(path):
    return f"/repos/{REPO}/contents/{path}?ref={SHA}"

def file_body(path, text):
    return {"type": "file", "path": path, "encoding": "base64", "content": base64.b64encode(text.encode()).decode()}

def fixtures():
    rows = [
        {"full_name": REPO, "owner": {"login": "martinemde"}, "private": True, "fork": True, "archived": False, "default_branch": "main"},
        {"full_name": "martinemde/archived", "owner": {"login": "martinemde"}, "archived": True},
        {"full_name": "someone/foreign", "owner": {"login": "someone"}},
    ]
    f = {
        "/user": {"body": {"login": "martinemde"}},
        paged("/user/repos?affiliation=owner&visibility=all&sort=full_name&direction=asc"): {"body": rows},
        f"/repos/{REPO}/branches/main": {"body": {"commit": {"sha": SHA}, "protected": True}},
        content(".github/workflows"): {"body": [{"type": "file", "path": ".github/workflows/zizmor.yml"}]},
        content(".github/workflows/zizmor.yml"): {"body": file_body(".github/workflows/zizmor.yml", CANONICAL)},
        paged(f"/repos/{REPO}/actions/workflows"): {"body": {"workflows": [{"path": ".github/workflows/zizmor.yml", "state": "active"}]}},
        paged(f"/repos/{REPO}/rules/branches/main"): {"body": [{"type": "pull_request"}, {"type": "required_status_checks", "ruleset_id": 42,
            "parameters": {"required_status_checks": [{"context": "zizmor", "integration_id": None}]}}]},
        f"/repos/{REPO}/branches/main/protection": {"body": {"required_status_checks": None, "enforce_admins": {"enabled": False}}},
        content(""): {"body": [{"type": "dir", "path": ".github"}]},
        content(".github"): {"body": [{"type": "file", "path": ".github/dependabot.yml"}]},
        content(".github/dependabot.yml"): {"body": file_body(".github/dependabot.yml", "version: 2\nupdates:\n  - package-ecosystem: github-actions\n    directory: /\n    schedule:\n      interval: weekly\n")},
    }
    return f

class Coverage(unittest.TestCase):
    def run_checker(self, f):
        with tempfile.TemporaryDirectory(prefix="coverage-fixture-") as d:
            p = Path(d)
            (p / "gh").write_text(FAKE_GH)
            (p / "gh").chmod(0o755)
            (p / "fixtures.json").write_text(json.dumps(f))
            env = dict(os.environ, PATH=d + os.pathsep + os.environ["PATH"], GH_FIXTURES=str(p / "fixtures.json"), GH_CALLS=str(p / "calls"))
            result = subprocess.run([BUN, str(ROOT / "bin/check-workflow-security-coverage"), "--json"], env=env, text=True, capture_output=True)
            self.assertTrue(result.stdout, result.stderr)
            body = json.loads(result.stdout)
            calls = (p / "calls").read_text().splitlines()
            self.assertNotIn("UNEXPECTED ENDPOINT", result.stderr)
            self.assertNotIn("HTTP 0", body.get("error", ""), result.stderr)
            return result.returncode, body, calls

    def test_configured_private_fork_and_inventory_filter(self):
        code, body, calls = self.run_checker(fixtures())
        self.assertEqual(code, 0, body)
        self.assertEqual(len(body["repositories"]), 1)
        row = body["repositories"][0]
        self.assertTrue(row["private"])
        self.assertTrue(row["fork"])
        self.assertEqual(row["scanner"]["status"], "adequate")
        self.assertEqual(row["required_check"]["status"], "required")
        self.assertEqual(row["updates"]["status"], "configured")
        self.assertTrue(row["required_check"]["admin_bypass"])
        self.assertEqual(body["skipped_archived"], 1)
        self.assertTrue(all("someone/" not in c and "/archived/" not in c for c in calls))

    def test_missing_scanner(self):
        f = fixtures()
        f[content(".github/workflows/zizmor.yml")]["body"] = file_body(".github/workflows/zizmor.yml", "on: push\njobs:\n  test:\n    steps:\n      - run: echo test\n")
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 1, body)
        self.assertEqual(body["repositories"][0]["scanner"]["status"], "missing")

    def test_unsafe_or_incomplete_scanner_variants(self):
        changes = [
            ("  pull_request:", "  pull_request:\n    paths: ['src/**']"),
            ("advanced-security: false", "advanced-security: true"),
            ("strict-collection: true", "strict-collection: false"),
            ("branches: [main]", "branches: [other]"),
            ("branches: [main]", 'branches: [main, "!main"]'),
            ("'schedule'", "'sche dule'"),
            ("annotations: true", 'annotations: true\n          fail-on-no-inputs: "false"'),
            ("cron: '17 5 * * 1'", "cron: '99 5 * * 1'"),
            ("annotations: true", "annotations: true\n          min-severity: high"),
            ("    name: zizmor", "    name: zizmor\n    continue-on-error: true"),
            ("zizmorcore/zizmor-action@" + "b" * 40, "zizmorcore/zizmor-action@v0.9.2"),
            ("      - uses: zizmorcore/", "      - uses: actions/checkout@" + "a" * 40 + "\n        with:\n          path: alternate\n      - uses: zizmorcore/"),
            ("      - uses: zizmorcore/", "      - uses: actions/checkout@v4\n        with:\n          path: alternate\n          persist-credentials: false\n      - uses: zizmorcore/"),
        ]
        for old, new in changes:
            with self.subTest(new=new):
                f = fixtures()
                f[content(".github/workflows/zizmor.yml")]["body"] = file_body(".github/workflows/zizmor.yml", CANONICAL.replace(old, new))
                code, body, _ = self.run_checker(f)
                self.assertEqual(code, 2, body)
                self.assertEqual(body["repositories"][0]["scanner"]["status"], "review")

    def test_existing_pr_gate_without_required_scanner(self):
        f = fixtures()
        f[paged(f"/repos/{REPO}/rules/branches/main")]["body"] = [{"type": "pull_request"}]
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 1, body)
        self.assertEqual(body["repositories"][0]["required_check"]["status"], "missing")

    def test_direct_main_observe_only(self):
        f = fixtures()
        f[paged(f"/repos/{REPO}/rules/branches/main")]["body"] = []
        f[f"/repos/{REPO}/branches/main"]["body"]["protected"] = False
        f[f"/repos/{REPO}/branches/main/protection"] = {"status": 404, "body": {"message": "Branch not protected"}}
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 0, body)
        self.assertEqual(body["repositories"][0]["required_check"]["status"], "observe_only")

    def test_other_required_checks_do_not_imply_pr_gate(self):
        f = fixtures()
        f[paged(f"/repos/{REPO}/rules/branches/main")]["body"] = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "test"}]}}]
        f[f"/repos/{REPO}/branches/main/protection"] = {"status": 404, "body": {"message": "Branch not protected"}}
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 0, body)
        self.assertEqual(body["repositories"][0]["required_check"]["status"], "observe_only")

    def test_generic_404_is_unknown(self):
        f = fixtures()
        f[paged(f"/repos/{REPO}/rules/branches/main")]["body"] = []
        f[f"/repos/{REPO}/branches/main/protection"] = {"status": 404, "body": {"message": "Not Found"}}
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 2, body)
        self.assertEqual(body["repositories"][0]["required_check"]["status"], "unknown")

    def test_unreadable_protection_unknown_not_missing(self):
        f = fixtures()
        f[paged(f"/repos/{REPO}/rules/branches/main")]["body"] = []
        f[f"/repos/{REPO}/branches/main/protection"] = {"status": 403, "body": {"message": "Resource not accessible"}}
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 2, body)
        self.assertEqual(body["repositories"][0]["required_check"]["status"], "unknown")

    def test_positive_rule_survives_unreadable_legacy(self):
        f = fixtures()
        f[f"/repos/{REPO}/branches/main/protection"] = {"status": 403, "body": {"message": "Forbidden"}}
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 0, body)
        self.assertEqual(body["repositories"][0]["required_check"]["status"], "required")

    def test_wrong_account_stops_before_inventory(self):
        f = {"/user": {"body": {"login": "someone"}}}
        code, body, calls = self.run_checker(f)
        self.assertEqual(code, 2)
        self.assertEqual(body["inventory"], "incomplete")
        self.assertEqual(calls, ["/user"])

    def test_invalid_auth_stops_before_inventory(self):
        code, body, calls = self.run_checker({"/user": {"status": 401, "body": {"message": "Bad credentials"}}})
        self.assertEqual(code, 2)
        self.assertEqual(calls, ["/user"])

    def test_inventory_page_failure_is_incomplete(self):
        f = fixtures()
        path = "/user/repos?affiliation=owner&visibility=all&sort=full_name&direction=asc"
        f[paged(path)]["next"] = True
        f[paged(path, 2)] = {"status": 403, "body": {"message": "API rate limit exceeded"}}
        code, body, calls = self.run_checker(f)
        self.assertEqual(code, 2)
        self.assertEqual(body["inventory"], "incomplete")
        self.assertEqual(len(calls), 3)

    def test_devcontainer_updates_do_not_count_as_actions(self):
        f = fixtures()
        f[content(".github/dependabot.yml")]["body"] = file_body(".github/dependabot.yml", "version: 2\nupdates:\n  - package-ecosystem: devcontainers\n    directory: /\n    schedule:\n      interval: weekly\n")
        code, body, _ = self.run_checker(f)
        self.assertEqual(code, 1, body)
        self.assertEqual(body["repositories"][0]["updates"]["status"], "missing")

if __name__ == "__main__":
    unittest.main(verbosity=2)
