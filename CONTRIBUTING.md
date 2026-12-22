# Contributing

Thanks for helping make `oss-ready-check` more useful.

## Before you start

- Search existing issues before opening a new one.
- For a bug, include the repository you checked, the command you ran, and the
  full output with any token removed.
- For a new check, explain who it helps and how GitHub exposes the signal.

## Development

Python 3.10 or newer is required. The tool uses only the standard library.

```bash
git clone https://github.com/ko697/oss-ready-check.git
cd oss-ready-check
python -m unittest discover -s tests -v
python -m oss_ready_check ko697/oss-ready-check
```

## Pull requests

- Keep each pull request focused on one change.
- Add or update tests for scoring and parsing changes.
- Update the README scoring table when points change.
- Do not add runtime dependencies without discussing it in an issue first.

By contributing, you agree that your contribution is licensed under the MIT
License in this repository.
