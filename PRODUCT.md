# Product

<!-- impeccable:product-schema 1 -->

## Platform

adaptive

## Users

Privacy-focused individuals managing their own credentials on a personal desktop
(Windows, Linux, or macOS), typically offline and without wanting a cloud
account or sync service. Their job: keep logins in one encrypted local place
they control, then retrieve, copy, update, generate, or import them quickly from
a lightweight desktop app.

## Product Purpose

VaultPass is a local-only desktop password manager built with Python and
Pygame. It creates or unlocks an encrypted vault with a master password, lets
users add, search, edit, reorder, copy, and delete credentials, generate
passwords with configurable character sets and a strength indicator, and import
browser-exported CSV passwords into a separately managed vault. Success means
the user can manage credentials entirely on their own machine, with data
encrypted at rest and no server dependency.

## Positioning

Fully local by design: no server, no online account, no sync backend, no cloud
custody, and no passwordless mode. VaultPass turns those constraints into its
core advantage: credentials stay on the user's machine, encrypted at rest, with
the master password as the sole unlock boundary. It is also intentionally
lightweight (Python + Pygame, runnable from source), handles Persian/RTL
credential text natively, and keeps browser-imported entries in their own
separate vault so automatic import never blends into manually curated logins.

## Operating Context

- Run from source with Python 3.10+ and the dependencies in `requirements.txt`;
  entry points are `src/main.py` and `PYTHONPATH=src python -m vaultpass`.
- Desktop environment supported by Pygame; on Linux a clipboard helper such as
  `xclip` or `xsel` may be needed. Clipboard transfers go through the OS
  clipboard and may be observed by other local software.
- Vault data lives in `%APPDATA%\VaultPass` on Windows and `~/.vaultpass` on
  Linux/macOS. Files are `master.json`, `passwords.json`,
  `imported_passwords.json`, and (in frozen builds) `activation.json`.
- Backups are manual: users are expected to copy the full vault directory while
  the app is closed and protect backups accordingly.
- Browser imports start from a user-selected CSV export (Chrome or Firefox
  columns). VaultPass does not read browser profiles directly. Exported CSV
  files contain plaintext passwords and must be deleted securely after import.
- Form controls support Tab / Shift+Tab, Enter to submit, and Escape to clear
  focus. The window is resizable with snap behavior, and shortcuts on the main
  menu cover Alt+M, Alt+G, Alt+I, Alt+A, and Alt+Q.
- Frozen Windows builds run a one-time activation gate and can check a GitHub
  Releases endpoint for self-updates; source runs and non-Windows builds do not.

## Capabilities and Constraints

- Local encrypted vault: master password verified with PBKDF2-HMAC-SHA256 and a
  per-vault salt; file encryption uses a separately derived Fernet key
  (PBKDF2-HMAC-SHA256, 200,000 iterations) and atomic writes.
- Master-password-only access: there is no server-side account, passwordless
  mode, or recovery path. Losing the master password means the encrypted data
  cannot be recovered by the app; treat this as a hard encryption boundary, not
  a missing convenience.
- Fail-closed data integrity: unreadable, malformed, or undecryptable vault
  files must surface an error and must never be treated as empty or overwritten
  by later saves.
- Separate collections: manually saved credentials live in `passwords.json`;
  browser-imported credentials live in `imported_passwords.json` and are
  managed from their own screen.
- Persian/RTL support: Arabic/Persian and other RTL text is shaped and displayed
  correctly when optional `arabic-reshaper` / `python-bidi` are installed,
  with graceful fallback when they are absent.
- Desktop scope: cross-platform Pygame application; only frozen Windows builds
  include the activation gate and updater. The activation marker is a
  distribution deterrent, not robust authentication. The updater verifies a
  SHA-256 digest and a basic PE signature from the same release service and does
  not support private repositories; it is not an independent signing authority.
- No formal encrypted export/restore workflow, automatic backups, or
  independently verified secure-memory boundary is provided.
- Existing user-facing security and setup claims are documented in
  `README.md`, `SECURITY.md`, and `CONTRIBUTING.md`.

## Brand Commitments

- Product name: VaultPass.
- Author and maintainer: Arad Pilevar Javid, credited in the footer
  (`© 2026 Arad Pilevar Javid — vaultpass.arad@gmail.com`), About screen, and
  README/SECURITY docs.
- Version string shown in About: VaultPass v1.0.0.
- Voice: plain, direct, and honest about security boundaries and limitations;
  avoid marketing claims that imply cloud sync, recovery, or audited security.
- Existing demo assets: `vaultpass_demo.gif` and `VaultPass_demo.mp4`.
- License: MIT. Community expectations: `CODE_OF_CONDUCT.md`.

## Evidence on Hand

- Product and security documentation: `README.md`, `SECURITY.md`,
  `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `LICENSE`.
- Demo media: `vaultpass_demo.gif`, `VaultPass_demo.mp4`.
- Source and tests: `src/vaultpass/`, `src/tests/`.
- No testimonials, press coverage, benchmarks, pricing, or deployment claims
  exist; do not fabricate them.

## Product Principles

1. Local custody over convenience: no server, account, sync, or cloud dependency
   is an advantage, not a gap to close with a backend.
2. Security boundaries are explicit: no passwordless mode, no recovery backdoor,
   and no false claims that the activation gate or updater are stronger than
   they are.
3. Fail closed on integrity: unreadable vault data is an error state, never an
   empty vault, and no save path may overwrite ciphertext it could not decrypt.
4. Lightweight, inspectable desktop craft: Python and Pygame keep the app
   small, hackable, and runnable from source.
5. Inclusive and predictable interaction: RTL/Persian text, keyboard form flow,
   resizable windows, and clear separation between manual and imported
   collections.
6. Author-owned identity: keep the VaultPass name, author attribution, and
   honest documentation intact.

## Accessibility & Inclusion

- RTL/Arabic/Persian text shaping and cursor handling in input widgets, with
  optional dependencies and graceful fallback.
- Keyboard navigation across forms (Tab / Shift+Tab), Enter to submit, Escape
  to clear focus or go back.
- Resizable window with minimum dimensions and snap behavior.
- No formal accessibility standard (such as WCAG) has been established or
  audited for this desktop app.
