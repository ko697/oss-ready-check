import unittest
from datetime import datetime, timezone

from oss_ready_check.cli import (
    evaluate,
    fetch_report,
    parse_repo_ref,
    render_markdown,
    render_text,
)


def full_repo():
    return {
        "full_name": "ko697/oss-ready-check",
        "html_url": "https://github.com/ko697/oss-ready-check",
        "private": False,
        "archived": False,
        "description": "Check whether a public GitHub repository is ready for contributors.",
        "topics": ["github", "open-source", "cli"],
        "license": {"spdx_id": "MIT"},
        "stargazers_count": 3,
        "forks_count": 1,
        "open_issues_count": 2,
        "pushed_at": "2026-12-20T00:00:00Z",
    }


def full_community():
    return {
        "files": {
            "readme": {"name": "README.md"},
            "contributing": {"name": "CONTRIBUTING.md"},
            "code_of_conduct": {"name": "CODE_OF_CONDUCT.md"},
            "issue_template": {"name": "bug.yml"},
            "pull_request_template": {"name": "pull_request_template.md"},
        }
    }


class ParseRepoRefTests(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(parse_repo_ref("ko697/oss-ready-check"), "ko697/oss-ready-check")

    def test_https_url_with_extra_path(self):
        self.assertEqual(
            parse_repo_ref("https://github.com/ko697/oss-ready-check/issues"),
            "ko697/oss-ready-check",
        )

    def test_ssh_remote(self):
        self.assertEqual(
            parse_repo_ref("git@github.com:ko697/oss-ready-check.git"),
            "ko697/oss-ready-check",
        )

    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse_repo_ref("not a repository")


class EvaluateTests(unittest.TestCase):
    def test_full_score(self):
        report = evaluate(
            full_repo(),
            full_community(),
            True,
            latest_release="v0.2.0",
            has_changelog=True,
            now=datetime(2026, 12, 22, tzinfo=timezone.utc),
        )
        self.assertEqual(report.score, 100)
        self.assertEqual(report.grade, "A")
        self.assertEqual(report.latest_release, "v0.2.0")
        self.assertIn("100/100", render_text(report))
        self.assertIn("| README | 15/15 |", render_markdown(report))
        self.assertIn("| Published release | 5/5 |", render_markdown(report))
        self.assertIn("| Changelog | 5/5 |", render_markdown(report))

    def test_missing_release_and_changelog_lose_ten_points(self):
        report = evaluate(
            full_repo(),
            full_community(),
            True,
            now=datetime(2026, 12, 22, tzinfo=timezone.utc),
        )
        self.assertEqual(report.score, 90)
        self.assertIsNone(report.latest_release)
        fixes = {check.name for check in report.checks if check.advice}
        self.assertEqual(fixes, {"Published release", "Changelog"})

    def test_empty_private_repo_scores_low(self):
        repo = {
            "full_name": "someone/empty",
            "html_url": "https://github.com/someone/empty",
            "private": True,
            "archived": True,
            "description": None,
            "topics": [],
            "license": None,
            "pushed_at": "2020-01-01T00:00:00Z",
        }
        report = evaluate(
            repo,
            {"files": {}},
            False,
            now=datetime(2026, 12, 22, tzinfo=timezone.utc),
        )
        self.assertEqual(report.score, 0)
        self.assertEqual(report.grade, "D")

    def test_partial_credit(self):
        repo = full_repo()
        repo["description"] = "Short"
        repo["topics"] = ["github"]
        repo["pushed_at"] = "2026-01-01T00:00:00Z"
        report = evaluate(
            repo,
            full_community(),
            True,
            latest_release="v0.1.0",
            has_changelog=True,
            now=datetime(2026, 12, 22, tzinfo=timezone.utc),
        )
        # 10 public + 5 active + 5 short description + 3 one topic + 10 license
        # + 15 README + 10 contributing + 5 conduct + 5 security + 5 templates
        # + 5 release + 5 changelog + 3 pushed within a year = 86.
        self.assertEqual(report.score, 86)


class FakeClient:
    """Minimal stand-in for GitHubClient with canned responses."""

    def __init__(self, responses):
        self.responses = responses
        self.requested = []

    def get_json(self, path):
        self.requested.append(path)
        return self.responses[path]

    def get_optional_json(self, path):
        self.requested.append(path)
        return self.responses.get(path)


class FetchReportTests(unittest.TestCase):
    def test_fetch_includes_release_and_changelog(self):
        slug = "ko697/oss-ready-check"
        client = FakeClient(
            {
                f"/repos/{slug}": full_repo(),
                f"/repos/{slug}/community/profile": full_community(),
                f"/repos/{slug}/contents/SECURITY.md": {"name": "SECURITY.md"},
                f"/repos/{slug}/releases?per_page=1": [{"tag_name": "v0.2.0"}],
                f"/repos/{slug}/contents/CHANGELOG.md": {"name": "CHANGELOG.md"},
            }
        )
        report = fetch_report(client, slug)
        self.assertEqual(report.latest_release, "v0.2.0")
        by_name = {check.name: check for check in report.checks}
        self.assertTrue(by_name["Published release"].passed)
        self.assertTrue(by_name["Changelog"].passed)

    def test_fetch_without_release_or_changelog(self):
        slug = "ko697/oss-ready-check"
        client = FakeClient(
            {
                f"/repos/{slug}": full_repo(),
                f"/repos/{slug}/community/profile": full_community(),
                f"/repos/{slug}/contents/SECURITY.md": {"name": "SECURITY.md"},
                f"/repos/{slug}/releases?per_page=1": [],
            }
        )
        report = fetch_report(client, slug)
        self.assertIsNone(report.latest_release)
        by_name = {check.name: check for check in report.checks}
        self.assertFalse(by_name["Published release"].passed)
        self.assertFalse(by_name["Changelog"].passed)


if __name__ == "__main__":
    unittest.main()
