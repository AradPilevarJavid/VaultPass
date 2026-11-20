# Contributing to VaultPass

Thanks for your interest in improving VaultPass. Contributions should keep the app focused on local credential management and should avoid weakening the protection of stored secrets.

## Before you start

- Read the [Code of Conduct](CODE_OF_CONDUCT.md) and [Security Policy](SECURITY.md).
- For a substantial change, open an issue or discussion first so the scope and approach can be agreed on.
- Do not include real credentials, browser exports, vault files, activation passwords, access tokens, or other secrets in issues, pull requests, tests, or screenshots.

## Development setup

Use Python 3.10 or newer. From the repository root:

```bash
python -m venv .venv
```

Activate the environment and install project dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the app with:

```bash
python src/main.py
```

## Tests

Tests are under `src/tests` and use `pytest`-compatible test functions and `unittest` cases. Install pytest if it is not already available, then run from the repository root:

```bash
python -m pip install pytest
PYTHONPATH=src python -m pytest src/tests
```

UI tests configure Pygame's dummy video/audio drivers where needed. Add or update tests for behavior changes, especially around vault persistence, credential import, window events, and password handling. Do not use real vault data in tests.

## Pull request checklist

- Keep changes focused and consistent with nearby code.
- Explain the problem and the behavior change in the pull request description.
- Add tests for bug fixes and new behavior where practical.
- Update the README or relevant policy when user-facing behavior, setup, or security claims change.
- Run the relevant tests and report the exact command and result. If you cannot run them, say why.
- Review the diff for accidental secrets, generated files, and unrelated changes.

By submitting a contribution, you agree that it may be distributed under the project's [MIT License](LICENSE).
