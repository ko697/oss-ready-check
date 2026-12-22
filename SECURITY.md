# Security Policy

## Supported versions

Only the latest release on the `main` branch is supported.

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability. Use GitHub's
private vulnerability reporting for this repository when it is enabled. If it
is not available, open an issue that says only that you need a private security
contact, without including exploit details.

Include the affected version, reproduction steps, and impact. Maintainers will
acknowledge the report, investigate, and coordinate a fix and disclosure.

## Token safety

`oss-ready-check` reads `GITHUB_TOKEN` from the environment only to call the
GitHub API. It does not print, store, or send the token anywhere else. Never
paste a real token into an issue, pull request, or log.
