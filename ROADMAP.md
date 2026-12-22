# VaultPass Roadmap

VaultPass is a local-only desktop password manager. Credentials live in an
encrypted local vault; there is no server, account, sync backend, or cloud
custody. This roadmap covers the migration from Python/Pygame to a Tauri desktop
application while preserving the existing vault format, security properties, and
user-facing behavior.

## Goals

- Ship a Linux desktop release with a native-quality UI and the same local vault
  functionality.
- Keep the on-disk vault format fully compatible so existing vaults open without
  migration.
- Preserve fail-closed vault behavior, constant-time master-password
  verification, atomic writes, and the separation between manual and
  browser-imported credentials.
- Reduce secret exposure in the UI layer by keeping decrypted vault state in the
  Rust core and sending plaintext to the frontend only when needed.
- Replace the Pygame UI and Python runtime with a single Tauri application.

## Non-goals

- Cloud sync, server accounts, online recovery, or passwordless unlock.
- Weakening cryptography or disabling fail-closed behavior for convenience.
- Reading browser profiles directly; browser import remains CSV-file based.
- Windows and macOS release artifacts in the first release. The architecture will
  remain portable, but those targets require platform-specific signing,
  packaging, and validation before being advertised.

## Decisions

| Area | Decision |
| --- | --- |
| Desktop shell | Tauri 2 |
| Core backend | Rust `vault-core` crate, independent of Tauri for direct testing |
| Frontend | React + TypeScript + Vite |
| First release platform | Linux (X11 and Wayland) |
| Linux artifacts | AppImage as the primary self-updating artifact; optional `.deb` without in-app auto-update |
| Updates | Signed Tauri updater for AppImage; release manifest and artifacts on public GitHub Releases |
| Activation gate | Retired; the existing frozen-Windows-only activation gate is not ported |
| Legacy updater | Retired; replaced by the signed Tauri updater |
| Secret handling | Rust owns unlocked vault state; the UI requests metadata and fetches/copies/reveals credentials on demand |
| Window behavior | OS-native snapping and window management; default 900×650, minimum 700×500 |
| Vault location | Existing `~/.vaultpass` on Linux; preserve the existing Windows path rule in the portable resolver for future use |
| Vault format | Unchanged; no data migration required |
| Verification | Rust tests, frontend component tests, cross-language compatibility fixtures, and Linux smoke tests |

## Trust and compatibility contract

The Rust implementation must match the existing vault behavior exactly:

- `master.json` stores the hex PBKDF2 salt, PBKDF2 verifier, and hex file salt.
- Master-password verification uses PBKDF2-HMAC-SHA256 with 100,000 iterations and
  a constant-time comparison.
- Password-file keys use PBKDF2-HMAC-SHA256 with 200,000 iterations and a
  separate file salt.
- Password files are Fernet-compatible authenticated ciphertext.
- `passwords.json` and `imported_passwords.json` remain separate encrypted
  collections, each with `credentials` and `order` metadata.
- New-vault creation refuses to overwrite any existing vault files.
- Unreadable, empty, malformed, or undecryptable vault data is an error, never an
  empty vault, and no save path may overwrite ciphertext that failed to decrypt.
- Writes use a temporary file in the destination directory followed by an atomic
  replace.
- Existing duplicate-key naming, ordering, legacy plaintext migration, and
  imported-credential behavior are preserved.
- Linux data directories and newly written vault files use restrictive
  permissions (`0700` directory, `0600` files) independent of process umask.
- No plaintext is written to `localStorage`, `sessionStorage`, URLs, logs, or
  telemetry.

## Target architecture

```text
desktop/
  src/                      React + TypeScript UI
  src-tauri/
    src/                    Tauri commands and window integration
    crates/vault-core/      Pure Rust vault, crypto, import, and generation logic
  package.json
  vite.config.ts
src/                        Python reference implementation until cutover
```

- `vault-core` has no Tauri dependency and can be tested directly.
- Tauri commands expose typed operations over IPC; capabilities are minimal and
  generated bindings are used instead of `withGlobalTauri`.
- The frontend has a strict CSP, loads no remote content, and avoids
  `dangerouslySetInnerHTML`.
- Clipboard writes and file dialogs use Tauri plugins; URL opening is limited to
  validated `http` and `https` URLs.
- Persian/RTL text uses the WebView's native bidi and text shaping with `dir="auto"`
  and is tested in the Linux WebKitGTK runtime.

## Phases

### Phase 0 — Baseline and characterization fixtures

- Keep the current Python app runnable and its tests passing during migration.
- Add synthetic test fixtures generated from the Python implementation covering:
  new and existing vaults, legacy migration, ordering, duplicate naming,
  imported collections, encrypted payloads, malformed records, and CSV parsing.
- Record fixture passwords and secrets as obviously synthetic test data; never use
  real vault data.
- Add Linux CI scaffolding: Rust formatting, clippy, tests, frontend checks, and
  dependency installation for WebKitGTK 4.1.
- Confirm the initial supported distro baseline and document runtime dependencies.

**Exit criteria:** fixtures are committed, CI starts from a clean Linux runner,
and the existing Python suite remains green.

### Phase 1 — Rust vault core

- Implement `vault-core` with:
  - PBKDF2-HMAC-SHA256 verification and Fernet-compatible encryption/decryption.
  - Constant-time verification and zeroizing key material.
  - Fail-closed loading and typed error mapping.
  - Atomic writes, overwrite refusal, legacy migration, and Linux permissions.
  - Manual and imported collections, ordering, update/delete behavior, and
    duplicate rules.
  - Password generation and strength scoring.
  - Chrome/Firefox CSV parsing, duplicate detection, and import result reporting.
  - URL validation for opening service websites.
  - Portable data-path resolution preserving `~/.vaultpass` and the existing
    Windows `%APPDATA%\VaultPass` rule.
- Port the behavior covered by `src/tests/test_vault.py`.
- Build bidirectional compatibility tests: Python decrypts Rust-written vaults
  and Rust decrypts Python-written vaults during the migration period.
- Add malformed-input, permission, and write-failure tests.

**Exit criteria:** Rust and Python pass the same compatibility matrix; corrupt or
undecryptable data never loads as empty and never gets overwritten.

### Phase 2 — Tauri shell and UI parity

- Scaffold the Tauri application and implement screens for login, vault setup,
  main menu, add credential, manage credentials, password generation, browser
  CSV import, imported-credential management, and About.
- Preserve:
  - Search/filter, select, edit, create-new, delete, copy, and reorder behavior.
  - Service and username fields, password show/hide, duplicate validation, and
    status messages.
  - Tab/Shift+Tab focus movement, Enter submit, and Escape focus/back behavior.
  - Native window resizing with the existing minimum size and default size.
  - Persian/RTL rendering and input behavior.
- Implement an on-demand secret flow:
  - Lists expose metadata only.
  - The selected editor or explicit reveal receives only that credential.
  - Copy operations read secrets in Rust and write to the clipboard through the
    Tauri clipboard plugin.
- Validate service URLs and reject non-HTTP(S) schemes before opening them.
- Add frontend tests for state transitions, form validation, keyboard behavior,
  and error states.

**Exit criteria:** feature parity checklist passes on Linux under X11 and
Wayland; no plaintext appears in browser storage, logs, or URLs.

### Phase 3 — Hardening and cross-checks

- Verify existing vault files open unchanged from the new application.
- Test unreadable master metadata, malformed decrypted payloads, empty ciphertext,
  invalid tokens, non-mapping payloads, and read-only directories.
- Confirm no save or ordering operation proceeds after a decryption error.
- Test CSV UTF-8 BOM handling, invalid rows, duplicate handling, Unicode case
  differences, and missing files.
- Test clipboard failure handling, URL rejection, RTL rendering, and high-DPI
  window sizing.
- Configure and review CSP, Tauri capabilities, release devtools settings, and
  release build flags.
- Perform a security review against `SECURITY.md` and update documentation for
  changed boundaries, including removal of the activation gate and legacy updater.

**Exit criteria:** interoperability and negative-path suites pass; security review
findings are resolved or documented with explicit acceptance.

### Phase 4 — Linux packaging and signed updates

- Produce the signed AppImage as the primary release artifact.
- Offer an optional `.deb` package documented as updating through the system
  package manager rather than the in-app updater.
- Configure Tauri updater signing with a minisign keypair stored in CI secrets;
  only the public key is embedded in the application.
- Publish versioned update manifests and artifacts to public GitHub Releases.
- Never embed a GitHub token or other long-lived credential in the application.
- Test installation, update discovery, signature verification, rejection of a
  bad signature, and update application on X11 and Wayland.

**Exit criteria:** a signed AppImage installs, updates, and refuses an invalid
update; release steps and key custody are documented.

### Phase 5 — Cutover and cleanup

- Make the Tauri application the primary runnable application.
- Remove the Python UI/backend, Pygame widget code, frozen activation gate, and
  legacy updater after parity and compatibility gates pass.
- Keep committed synthetic compatibility fixtures and their Rust tests.
- Replace Python test coverage with Rust and frontend equivalents.
- Update `README.md`, `SECURITY.md`, `CONTRIBUTING.md`, `PRODUCT.md`, `AGENTS.md`,
  and project screenshots/demo assets for the new stack and Linux v1 scope.
- Document that both implementations share the same vault directory and should
  not be run concurrently against it during migration.
- Document that existing vaults need no conversion and that users should keep
  backups before upgrading.

**Exit criteria:** Linux CI is green from a clean checkout, release artifacts are
published, existing synthetic vaults open in the new app, and stale Python paths
and documentation are removed.

### Phase 6 — Windows and macOS follow-up

Windows and macOS are not part of v1. Add them only when the following are
available:

- Windows and macOS CI runners and per-OS smoke testing.
- A Windows code-signing certificate and installer/updater validation with an
  NSIS-based package.
- An Apple Developer ID certificate, notarization credentials, and a signed
  macOS application update artifact.
- Explicit verification of the existing data-path rules, clipboard behavior, file
  dialogs, WebView behavior, and RTL rendering on each platform.
- Updated release documentation and security notes for each platform.

Until these gates are met, builds for these platforms are not advertised as
supported releases.

## Verification strategy

During migration, run both suites:

```bash
PYTHONPATH=src python -m pytest src/tests
```

Target Rust/frontend verification commands once scaffolded:

```bash
cargo fmt --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
npm ci
npm run lint
npm run typecheck
npm test
npm run build
npm run tauri build
```

Manual release smoke checklist:

1. Create a new vault and reject overwrite of an existing vault.
2. Log in with the correct and incorrect master password.
3. Add, edit, delete, search, reorder, copy, and open saved credentials.
4. Generate passwords with each character-set combination and check strength.
5. Import Chrome and Firefox CSV exports, including duplicate and invalid rows.
6. Manage, search, edit, delete, reorder, and copy imported credentials.
7. Verify corrupt vault files produce errors and leave vault data unchanged.
8. Verify RTL/Persian text rendering and keyboard navigation.
9. Verify window resizing at the minimum size and native Linux window behavior.
10. Verify signed update installation and rejection of a tampered update.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Rust crypto differs from Python behavior | Committed synthetic fixtures and bidirectional compatibility tests before UI work |
| Fail-open regression | Negative tests for every load path and write-failure tests |
| Secrets leak into the webview | On-demand secret commands, no browser storage/logging, strict CSP and capabilities |
| WebKitGTK/Wayland variability | Test on X11 and Wayland, document runtime dependencies, include clipboard and RTL checks |
| Update signing key loss or misuse | Store private key outside the repo, restrict CI access, publish only the public key |
| Scope creep into all platforms | Linux v1 exit gates; defer Windows/macOS until signing and test infrastructure exist |
| Users running old and new apps concurrently | Document the shared vault directory and migration guidance |
