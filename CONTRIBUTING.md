# Contributing to VaultPass

Thanks for your interest in improving VaultPass. Contributions should keep the
app focused on local credential management and should avoid weakening the
protection of stored secrets.

## Before you start

- Read the [Code of Conduct](CODE_OF_CONDUCT.md) and [Security Policy](SECURITY.md).
- For a substantial change, open an issue or discussion first so the scope and
  approach can be agreed on.
- Do not include real credentials, browser exports, vault files, access tokens,
  or other secrets in issues, pull requests, tests, or screenshots.

## Development setup

VaultPass is a Tauri 2 desktop application with a React/TypeScript UI and a
Rust core.

- Rust stable with `rustfmt` and `clippy`.
- Node.js 22.
- Linux system dependencies listed in [docs/linux-build.md](docs/linux-build.md).

Install frontend dependencies:

```bash
cd desktop
npm ci
```

Run the app from source:

```bash
cd desktop
npm run tauri dev
```

## Tests

Run the Rust workspace checks from `desktop/src-tauri`:

```bash
cargo fmt --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

Run the frontend checks from `desktop`:

```bash
npm run lint
npm run typecheck
npm test
npm run build
```

The Rust tests use the frozen synthetic fixtures in `fixtures/`. Do not replace
them with real vault data, and do not write real vault data into tests. Add or
update tests for behavior changes, especially around vault persistence,
encryption, CSV import, and UI error states.

## Pull request checklist

- Keep changes focused and consistent with nearby code.
- Explain the problem and the behavior change in the pull request description.
- Add tests for bug fixes and new behavior where practical.
- Update the README or relevant policy when user-facing behavior, setup, or
  security claims change.
- Run the relevant checks and report the exact commands and results. If you
  cannot run them, say why.
- Review the diff for accidental secrets, generated files, and unrelated changes.

By submitting a contribution, you agree that it may be distributed under the
project's [MIT License](LICENSE).
