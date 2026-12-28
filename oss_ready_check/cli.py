"""Command-line interface and scoring logic for oss-ready-check.

The tool intentionally uses only the Python standard library so maintainers can
run it anywhere Python 3.10+ is available, without installing dependencies.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from . import __version__

DEFAULT_API_BASE = "https://api.github.com"
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass
class Check:
    """One scored readiness check."""

    name: str
    points: int
    max_points: int
    detail: str
    advice: str = ""

    @property
    def passed(self) -> bool:
        return self.points == self.max_points


@dataclass
class Report:
    repository: str
    url: str
    score: int
    grade: str
    stars: int
    forks: int
    open_issues: int
    pushed_at: str | None
    checks: list[Check]
    latest_release: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        for check in data["checks"]:
            check["passed"] = check["points"] == check["max_points"]
        return data


class GitHubError(RuntimeError):
    """Raised when GitHub cannot return the data needed for a report."""


def parse_repo_ref(value: str) -> str:
    """Return ``owner/repo`` from a slug, HTTPS URL, or SSH remote."""

    text = value.strip()
    text = re.sub(r"^git@github\.com:", "", text)
    text = re.sub(r"^https?://github\.com/", "", text)
    text = text.removesuffix(".git").strip("/")
    # Allow users to paste a deeper GitHub URL such as /owner/repo/issues.
    parts = [part for part in text.split("/") if part]
    if len(parts) >= 2:
        text = "/".join(parts[:2])
    if not _REPO_RE.match(text):
        raise ValueError(
            "Repository must look like owner/repo or https://github.com/owner/repo"
        )
    return text


class GitHubClient:
    """Minimal read-only GitHub REST API client."""

    def __init__(
        self,
        api_base: str = DEFAULT_API_BASE,
        token: str | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.api_base = api_base.rstrip("/")
        self.token = token
        self.timeout = timeout

    def get_json(self, path: str) -> Any:
        request = urllib.request.Request(
            f"{self.api_base}{path}",
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"oss-ready-check/{__version__}",
                "X-GitHub-Api-Version": "2022-11-28",
                **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise GitHubError("Repository or file not found (404).") from exc
            if exc.code in {403, 429}:
                raise GitHubError(
                    "GitHub rate limit reached. Set GITHUB_TOKEN and try again."
                ) from exc
            raise GitHubError(f"GitHub API returned HTTP {exc.code}.") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            raise GitHubError(f"Could not reach GitHub API: {exc}") from exc

    def get_optional_json(self, path: str) -> Any | None:
        try:
            return self.get_json(path)
        except GitHubError as exc:
            if "404" in str(exc):
                return None
            raise


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def evaluate(
    repo: dict[str, Any],
    community: dict[str, Any] | None,
    has_security_policy: bool,
    latest_release: str | None = None,
    has_changelog: bool = False,
    *,
    now: datetime | None = None,
) -> Report:
    """Score repository metadata returned by the GitHub API.

    The score measures public readiness signals only. It does not measure code
    quality, real-world adoption, or eligibility for any specific program.
    """

    now = now or datetime.now(timezone.utc)
    files = (community or {}).get("files") or {}
    checks: list[Check] = []

    is_public = not bool(repo.get("private"))
    checks.append(
        Check(
            "Public repository",
            10 if is_public else 0,
            10,
            "Repository is public." if is_public else "Repository is private.",
            "" if is_public else "Make the repository public before applying.",
        )
    )

    archived = bool(repo.get("archived"))
    checks.append(
        Check(
            "Not archived",
            0 if archived else 5,
            5,
            "Repository is archived." if archived else "Repository is active.",
            "Unarchive it or choose an actively maintained repository."
            if archived
            else "",
        )
    )

    description = (repo.get("description") or "").strip()
    if len(description) >= 20:
        desc_points = 10
    elif description:
        desc_points = 5
    else:
        desc_points = 0
    checks.append(
        Check(
            "Clear description",
            desc_points,
            10,
            description or "No description set.",
            "" if desc_points == 10 else "Add a one-sentence description of who it helps.",
        )
    )

    topics = repo.get("topics") or []
    topic_points = 5 if len(topics) >= 3 else 3 if topics else 0
    checks.append(
        Check(
            "Discovery topics",
            topic_points,
            5,
            ", ".join(topics) if topics else "No topics set.",
            "" if topic_points == 5 else "Add at least three relevant GitHub topics.",
        )
    )

    license_info = repo.get("license") or {}
    spdx = license_info.get("spdx_id")
    has_license = bool(spdx and spdx != "NOASSERTION")
    checks.append(
        Check(
            "Open-source license",
            10 if has_license else 0,
            10,
            f"Detected license: {spdx}." if has_license else "No recognized license detected.",
            "" if has_license else "Add a LICENSE file such as MIT or Apache-2.0.",
        )
    )

    has_readme = bool(files.get("readme"))
    checks.append(
        Check(
            "README",
            15 if has_readme else 0,
            15,
            "README detected." if has_readme else "No README detected.",
            "" if has_readme else "Add installation, usage, and contribution examples.",
        )
    )

    has_contributing = bool(files.get("contributing"))
    checks.append(
        Check(
            "Contributing guide",
            10 if has_contributing else 0,
            10,
            "CONTRIBUTING guide detected."
            if has_contributing
            else "No contributing guide detected.",
            ""
            if has_contributing
            else "Explain setup, tests, and how to open a pull request.",
        )
    )

    has_code_of_conduct = bool(files.get("code_of_conduct"))
    checks.append(
        Check(
            "Code of conduct",
            5 if has_code_of_conduct else 0,
            5,
            "Code of conduct detected."
            if has_code_of_conduct
            else "No code of conduct detected.",
            "" if has_code_of_conduct else "Add a short CODE_OF_CONDUCT.md.",
        )
    )

    checks.append(
        Check(
            "Security policy",
            5 if has_security_policy else 0,
            5,
            "SECURITY.md detected." if has_security_policy else "No SECURITY.md detected.",
            ""
            if has_security_policy
            else "Add SECURITY.md with a private reporting path.",
        )
    )

    template_count = sum(
        bool(files.get(key)) for key in ("issue_template", "pull_request_template")
    )
    template_points = 5 if template_count == 2 else 3 if template_count == 1 else 0
    checks.append(
        Check(
            "Issue and PR templates",
            template_points,
            5,
            f"{template_count} of 2 template types detected.",
            ""
            if template_points == 5
            else "Add issue forms/templates and a pull request template.",
        )
    )

    checks.append(
        Check(
            "Published release",
            5 if latest_release else 0,
            5,
            f"Latest release: {latest_release}."
            if latest_release
            else "No published release detected.",
            ""
            if latest_release
            else "Publish a tagged release so users can pin a known version.",
        )
    )

    checks.append(
        Check(
            "Changelog",
            5 if has_changelog else 0,
            5,
            "Changelog detected." if has_changelog else "No changelog detected.",
            ""
            if has_changelog
            else "Add CHANGELOG.md so users can see what changed between versions.",
        )
    )

    pushed_at = repo.get("pushed_at")
    pushed = _parse_time(pushed_at)
    if pushed is None:
        recent_points, recent_detail = 0, "Last push time is unavailable."
    else:
        age_days = max(0, (now - pushed).days)
        if age_days <= 90:
            recent_points = 10
        elif age_days <= 180:
            recent_points = 6
        elif age_days <= 365:
            recent_points = 3
        else:
            recent_points = 0
        recent_detail = f"Last pushed {age_days} day(s) ago ({pushed_at})."
    checks.append(
        Check(
            "Recent maintenance",
            recent_points,
            10,
            recent_detail,
            ""
            if recent_points == 10
            else "Ship a real fix or improvement; do not make empty commits.",
        )
    )

    score = sum(check.points for check in checks)
    grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 50 else "D"
    return Report(
        repository=repo.get("full_name") or "unknown/repository",
        url=repo.get("html_url") or "",
        score=score,
        grade=grade,
        stars=int(repo.get("stargazers_count") or 0),
        forks=int(repo.get("forks_count") or 0),
        open_issues=int(repo.get("open_issues_count") or 0),
        pushed_at=pushed_at,
        checks=checks,
        latest_release=latest_release,
    )


_CHANGELOG_PATHS = ("CHANGELOG.md", "CHANGELOG", "HISTORY.md", "NEWS.md")


def _latest_release_tag(client: GitHubClient, slug: str) -> str | None:
    releases = client.get_optional_json(f"/repos/{slug}/releases?per_page=1")
    if isinstance(releases, list) and releases and isinstance(releases[0], dict):
        tag = releases[0].get("tag_name")
        if isinstance(tag, str) and tag.strip():
            return tag.strip()
    return None


def _has_changelog(client: GitHubClient, slug: str) -> bool:
    for path in _CHANGELOG_PATHS:
        if client.get_optional_json(f"/repos/{slug}/contents/{path}") is not None:
            return True
    return False


def fetch_report(client: GitHubClient, repo_ref: str) -> Report:
    slug = parse_repo_ref(repo_ref)
    repo = client.get_json(f"/repos/{slug}")
    community = client.get_optional_json(f"/repos/{slug}/community/profile")
    security = client.get_optional_json(f"/repos/{slug}/contents/SECURITY.md")
    if security is None:
        security = client.get_optional_json(f"/repos/{slug}/contents/.github/SECURITY.md")
    return evaluate(
        repo,
        community,
        security is not None,
        latest_release=_latest_release_tag(client, slug),
        has_changelog=_has_changelog(client, slug),
    )


def render_text(report: Report) -> str:
    lines = [
        f"{report.repository} — {report.score}/100 ({report.grade})",
        report.url,
        f"Stars: {report.stars}  Forks: {report.forks}  Open issues: {report.open_issues}",
        "",
    ]
    for check in report.checks:
        mark = "✓" if check.passed else "•"
        lines.append(f"{mark} {check.name}: {check.points}/{check.max_points} — {check.detail}")
        if check.advice:
            lines.append(f"  Fix: {check.advice}")
    lines.extend(
        [
            "",
            "Note: this score checks public readiness signals only; it does not prove",
            "adoption, code quality, or eligibility for any maintainer program.",
        ]
    )
    return "\n".join(lines)


def render_markdown(report: Report) -> str:
    lines = [
        f"# OSS readiness: {report.repository}",
        "",
        f"**Score:** {report.score}/100 ({report.grade})  ",
        f"**Repository:** {report.url}  ",
        f"**Stars:** {report.stars} · **Forks:** {report.forks} · "
        f"**Open issues:** {report.open_issues}",
        "",
        "| Check | Points | Detail |",
        "| --- | ---: | --- |",
    ]
    for check in report.checks:
        detail = check.detail.replace("|", "\\|")
        lines.append(f"| {check.name} | {check.points}/{check.max_points} | {detail} |")
    fixes = [check for check in report.checks if check.advice]
    if fixes:
        lines.extend(["", "## Suggested fixes", ""])
        lines.extend(f"- **{check.name}:** {check.advice}" for check in fixes)
    lines.extend(
        [
            "",
            "> This score checks public readiness signals only; it does not prove",
            "> adoption, code quality, or eligibility for any maintainer program.",
        ]
    )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="oss-ready-check",
        description="Score a public GitHub repository's open-source readiness.",
    )
    parser.add_argument("repository", help="owner/repo or a github.com repository URL")
    parser.add_argument(
        "--format",
        choices=("text", "markdown", "json"),
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--min-score",
        type=int,
        default=0,
        metavar="N",
        help="Exit with status 1 when the score is below N (useful in CI)",
    )
    parser.add_argument(
        "--api-base",
        default=DEFAULT_API_BASE,
        help="GitHub API base URL (for GitHub Enterprise or testing)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = GitHubClient(api_base=args.api_base, token=os.environ.get("GITHUB_TOKEN"))
    try:
        report = fetch_report(client, args.repository)
    except (ValueError, GitHubError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
    elif args.format == "markdown":
        print(render_markdown(report))
    else:
        print(render_text(report))
    return 1 if report.score < args.min_score else 0


if __name__ == "__main__":
    raise SystemExit(main())
