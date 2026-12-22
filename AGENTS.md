# AGENTS.md

## Project

VaultPass is a local-only desktop password manager: Tauri 2 shell, Rust
`vault-core` crate, React + TypeScript + Vite UI, and Fernet-compatible
encrypted vault files. Linux is the v1 release platform (X11 and Wayland). There
is no server, web UI, or sync backend.

## Commands

- Run from source: `cd desktop && npm run tauri dev`.
- Frontend checks (from `desktop`): `npm ci`, `npm run lint`, `npm run typecheck`,
  `npm test`, `npm run build`.
- Rust checks (from `desktop/src-tauri`): `cargo fmt --check`,
  `cargo clippy --workspace --all-targets -- -D warnings`, `cargo test --workspace`.
- Single Rust test: `cd desktop/src-tauri && cargo test -p vault-core --test fixtures csv_bom_casefold_duplicates_and_invalid_rows`.
- Build a release: `cd desktop && npm run tauri build`. Release/signing steps are
  in `docs/release.md`.
- Linux system dependencies and the CI baseline are in `docs/linux-build.md`.

## Architecture

- `desktop/src/` is the React UI: screens in `screens/`, shell/dial/banner/icons
  in `components/`, typed Tauri wrapper and shared types in `lib/`, component
  tests in `test/`, and styles in `styles.css`.
- `desktop/src-tauri/src/backend.rs` owns the unlock session and exposes typed
  operations over the vault. It is testable without Tauri. `lib.rs` wires Tauri
  commands, clipboard writes, URL opening, the updater, and plugins.
- `desktop/src-tauri/crates/vault-core/` is the pure Rust core: crypto, fail-closed
  vault I/O, import, password generation, URL validation, and paths. Keep it free
  of Tauri dependencies.
- `desktop/src-tauri/tauri.conf.json` holds window defaults, CSP, updater config,
  and bundle targets. `desktop/src-tauri/capabilities/default.json` holds the
  minimal webview permissions. `desktop/src-tauri/tests/config.rs` guards those
  boundaries.
- `fixtures/` holds frozen synthetic compatibility fixtures. The Rust fixture
  tests read them directly; do not regenerate them from real vault data.
- `docs/` holds the Linux baseline, release/key-custody guide, and screenshots.

## Data and security constraints

- Vault data lives in `~/.vaultpass` (Linux) or `%APPDATA%\VaultPass` (Windows
  path rule preserved for future use): `master.json`, `passwords.json`,
  `imported_passwords.json`. Never create, modify, or print real vault files in
  tests or commands; use temp directories, mocks, and synthetic credentials.
- `master.json` stores the PBKDF2-HMAC-SHA256 verifier (100k iterations) plus
  hex salts; file encryption derives a separate PBKDF2 key (200k iterations).
  Writes are atomic, and Linux vault directories use `0700` with `0600` files
  independent of umask.
- Unreadable, empty, malformed, malformed-decrypted, or undecryptable vault data
  is an error, never an empty vault. No save, update, delete, reorder, or import
  path may proceed after a decryption error. Preserve this fail-closed behavior
  and test vault I/O changes.
- The UI must never receive plaintext password lists, write secrets to browser
  storage, URLs, or logs, or use `dangerouslySetInnerHTML`. Secret fetches and
  clipboard writes go through Rust on demand; URLs opened from services must be
  validated `http`/`https`.
- Do not weaken crypto, add a passwordless mode, log or stash secrets, embed
  tokens, or broaden Tauri capabilities/CSP without updating tests and docs.
  README, SECURITY.md, and CONTRIBUTING.md contain user-facing constraints that
  changes may need to update.
- Any UI change must follow the project's impeccable design system guidance
  (`.agents/skills/impeccable/`), preserve `dir="auto"` for RTL/Persian input,
  and pass the responsive/frontend tests.
