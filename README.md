# oss-ready-check

A tiny, dependency-free CLI that checks whether a public GitHub repository is
ready for open-source contributors and maintainer programs.

It looks at the public signals a reviewer can verify in a minute: visibility,
description, topics, license, README, contributing guide, code of conduct,
security policy, issue/PR templates, a published release, a changelog, and
recent maintenance. It then prints a transparent 0–100 score with concrete
fixes.

> This tool measures public readiness signals only. A high score does not prove
> real-world adoption, code quality, or eligibility for any specific program.
> Empty commits and manufactured engagement do not make a project maintained.

## Quick start

Python 3.10 or newer is required. There are no runtime dependencies.

Run it from a clone:

```bash
git clone https://github.com/ko697/oss-ready-check.git
cd oss-ready-check
python -m oss_ready_check ko697/oss-ready-check
```

Or install it directly from GitHub:

```bash
pip install "git+https://github.com/ko697/oss-ready-check.git"
oss-ready-check https://github.com/ko697/oss-ready-check
```

## Usage

```bash
# Human-readable report
oss-ready-check owner/repository

# Markdown report for an issue, pull request, or release note
oss-ready-check owner/repository --format markdown

# Machine-readable report
oss-ready-check owner/repository --format json

# Fail CI when a repository drops below a chosen score
oss-ready-check owner/repository --min-score 85
```

Unauthenticated GitHub API requests are rate-limited. For frequent use, set a
token in the environment; the tool reads it but never prints or stores it:

```bash
export GITHUB_TOKEN="your-token"
oss-ready-check owner/repository
```

## Scoring

| Check | Points |
| --- | ---: |
| Public repository | 10 |
| Not archived | 5 |
| Clear description | 10 |
| At least three discovery topics | 5 |
| Recognized open-source license | 10 |
| README | 15 |
| Contributing guide | 10 |
| Code of conduct | 5 |
| Security policy | 5 |
| Issue and pull request templates | 5 |
| Published release | 5 |
| Changelog | 5 |
| Pushed within the last 90 days | 10 |
| **Total** | **100** |

Partial credit is given for a short description, one or two topics, one
template type, and pushes within 180 or 365 days.

## Development

```bash
python -m unittest discover -s tests -v
```

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md)
before opening a pull request.

## Roadmap

- Detect broken homepage links.
- Add an optional local-directory mode for pre-publish checks.
- Publish to PyPI once the CLI stabilizes.

## 中文说明

`oss-ready-check` 用来检查一个公开 GitHub 仓库是否具备开源项目的基本
门面：公开可见、有清楚的简介和主题、有许可证、README、贡献指南、
行为准则、安全政策、Issue/PR 模板、已发布的 Release 和 CHANGELOG，
并且最近仍在真实维护。

它只检查公开信号，不能证明项目真的有人使用，也不能保证通过任何维护者
计划。刷 Star、空提交、互相灌水都不是维护；真正有用、持续修问题才是。

## License

MIT © 2026 ko697. See [LICENSE](LICENSE).

This project is not affiliated with GitHub or OpenAI.
