# Changelog

All notable changes to this project will be documented here.

## Unreleased

## 0.2.0 - 2026-12-28

- Added a published-release check (5 points) that reports the latest release
  tag, and a changelog check (5 points) that looks for `CHANGELOG.md`,
  `CHANGELOG`, `HISTORY.md`, or `NEWS.md`.
- Rebalanced scoring to keep the 100-point total: license 15 → 10 and recent
  maintenance 15 → 10 (partial credit now 6 within 180 days, 3 within a year).
  Scores from 0.1.0 are not directly comparable.
- The JSON report now includes `latest_release`.

## 0.1.0 - 2026-12-22

- Initial release.
- Score public GitHub repositories from 0 to 100 across visibility,
  description, topics, license, README, community files, templates, security
  policy, and recent maintenance.
- Text, Markdown, and JSON output.
- Optional `GITHUB_TOKEN` support for higher GitHub API rate limits.
- `--min-score` exit status for CI.
