# Product

<!-- impeccable:product-schema 1 -->

## Platform

adaptive

## Users

Privacy-focused individuals managing their own credentials on a personal Linux
desktop, typically offline and without wanting a cloud account or sync service.
Their job: keep logins in one encrypted local place they control, then retrieve,
copy, update, generate, or import them quickly from a lightweight desktop app.

## Product Purpose

VaultPass is a local-only desktop password manager built with Tauri 2, Rust, and
React. It creates or unlocks an encrypted vault with a master password, lets
users add, search, edit, reorder, copy, open, and delete credentials, generate
passwords with configurable character sets and a strength indicator, and import
browser-exported CSV passwords into a separately managed vault. Success means
the user can manage credentials entirely on their own machine, with data
encrypted at rest and no server dependency.

## Positioning

Fully local by design: no server, no online account, no sync backend, no cloud
custody, and no passwordless mode. VaultPass turns those constraints into its
core advantage: credentials stay on the user's machine, encrypted at rest, with
the master password as the sole unlock boundary. It is a native-quality desktop
application for Linux (X11 and Wayland), handles Persian/RTL credential text
through the WebView's native shaping, keeps browser-imported entries in their
own separate vault so automatic import never blends into manually curated
logins, and keeps decrypted vault state in the Rust core.

## Operating Context

- Linux v1 ships a signed AppImage as the primary release artifact and an
  optional `.deb` package; Windows and macOS artifacts are follow-up work.
- Desktop sessions are X11 or Wayland with GTK 3 and WebKitGTK 4.1.
- Vault data lives in `~/.vaultpass` on Linux. The Windows `%APPDATA%\VaultPass`
  rule is preserved in the portable resolver for future support. Files are
  `master.json`, `passwords.json`, and `imported_passwords.json`; the legacy
  `activation.json` marker is retired.
- Backups are manual: users copy the full vault directory while the app is
  closed and protect backups accordingly. Existing vaults need no conversion.
- Browser imports start from a user-selected CSV export (Chrome or Firefox
  columns). VaultPass does not read browser profiles directly. Exported CSV
  files contain plaintext passwords and must be deleted securely after import.
- Forms support Tab / Shift+Tab, Enter to submit, and Escape to clear focus or
  go back. The window is resizable with a default size of 900×650 and a minimum
  of 700×500; Linux window snapping is OS-native.
- The AppImage updates itself through the signed Tauri updater; the `.deb`
  updates through the system package manager. The legacy activation gate and
  Python updater are retired.

## Capabilities and Constraints

- Local encrypted vault: master password verified with PBKDF2-HMAC-SHA256 and a
  per-vault salt; file encryption uses a separately derived Fernet-compatible
  key (PBKDF2-HMAC-SHA256, 200,000 iterations) and atomic writes.
- Master-password-only access: there is no server-side account, passwordless
  mode, or recovery path. Losing the master password means the encrypted data
  cannot be recovered by the app; treat this as a hard encryption boundary, not
  a missing convenience.
- Fail-closed data integrity: unreadable, malformed, or undecryptable vault
  files must surface an error and must never be treated as empty or overwritten
  by later saves. Linux vault directories use `0700` and files use `0600`
  permissions independent of the process umask.
- Secret handling: the Rust backend owns unlocked vault state. Lists expose
  metadata only; the selected editor or explicit reveal receives only that
  credential. Copy operations read the secret in Rust and write it to the
  clipboard through the Tauri clipboard plugin.
- Separate collections: manually saved credentials live in `passwords.json`;
  browser-imported credentials live in `imported_passwords.json` and are
  managed from their own screen.
- Website opening is limited to validated `http` and `https` URLs. The UI has a
  strict CSP, loads no remote content, and stores no plaintext in browser
  storage, URLs, logs, or telemetry.
- Persian/RTL support: the WebView's native bidi and shaping are used with
  `dir="auto"` on credential text.
- No formal encrypted export/restore workflow, automatic backups, or
  independently verified secure-memory boundary is provided.
- Existing user-facing security and setup claims are documented in
  `README.md`, `SECURITY.md`, and `CONTRIBUTING.md`.

## Brand Commitments

- Product name: VaultPass.
- Author and maintainer: Arad Pilevar Javid, credited in the footer
  (`© 2026 Arad Pilevar Javid — vaultpass.arad@gmail.com`), About screen, and
  README/SECURITY docs.
- Version string shown in About: VaultPass 0.1.0.
- Voice: plain, direct, and honest about security boundaries and limitations;
  avoid marketing claims that imply cloud sync, recovery, or audited security.
- Visual identity: dark iron and brass vault ledger with a mechanical dial
  motif.
- Demo assets: screenshots in `docs/screenshots/`.
- License: MIT. Community expectations: `CODE_OF_CONDUCT.md`.

## Evidence on Hand

- Product and security documentation: `README.md`, `SECURITY.md`,
  `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `LICENSE`.
- Screenshots: `docs/screenshots/`.
- Source and tests: `desktop/src/`, `desktop/src-tauri/`, `fixtures/`.
- No testimonials, press coverage, benchmarks, pricing, or deployment claims
  exist; do not fabricate them.

## Product Principles

1. Local custody over convenience: no server, account, sync, or cloud dependency
   is an advantage, not a gap to close with a backend.
2. Security boundaries are explicit: no passwordless mode, no recovery backdoor,
   and no false claims about update signing or clipboard behavior.
3. Fail closed on integrity: unreadable vault data is an error state, never an
   empty vault, and no save path may overwrite ciphertext it could not decrypt.
4. Lightweight, inspectable desktop craft: a Rust core with a focused React UI
   and committed compatibility fixtures keeps behavior testable.
5. Inclusive and predictable interaction: RTL/Persian text, keyboard form flow,
   resizable windows, and clear separation between manual and imported
   collections.
6. Author-owned identity: keep the VaultPass name, author attribution, and
   honest documentation intact.

## Accessibility & Inclusion

- RTL/Arabic/Persian text uses the WebView's native bidi and shaping with
  `dir="auto"` on inputs and status messages.
- Keyboard navigation across forms (Tab / Shift+Tab), Enter to submit, Escape
  to clear focus or go back.
- Resizable window with a minimum size of 700×500.
- No formal accessibility standard (such as WCAG) has been established or
  audited for this desktop app.
