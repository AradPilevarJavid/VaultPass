# AGENTS.md

## Project

VaultPass is a local-only desktop password manager: Python 3.10+, Pygame UI, cryptography/Fernet encrypted vault files. There is no server, web UI, or sync backend.

## Commands

- Run from source: `python src/main.py` (also `PYTHONPATH=src python -m vaultpass`; `python -m ui` is a legacy shim).
- Tests: `PYTHONPATH=src python -m pytest src/tests`. Tests import `vaultpass.*`, so `PYTHONPATH=src` is required.
- Single test: `PYTHONPATH=src python -m pytest src/tests/test_online_passwords.py::test_parse_chrome_csv -q`.
- Install deps: `python -m pip install -r requirements.txt`; tests additionally need `pytest` (not in `requirements.txt`). A gitignored `venv/` exists with runtime deps under Python 3.14 but no pytest.
- No lint/typecheck config is committed; tests are the verification gate. UI/window tests use dummy SDL drivers set at test-module import.

## Architecture

- Canonical package: `src/vaultpass/`. `src/main.py`, `src/vaultpass/__main__.py`, and the legacy `src/ui/` package all call `run_gui()`.
- `src/vaultpass/app.py` owns `PasswordManagerApp` and `run_gui`; screen behavior is split into mixins in `menus/` (`auth`, `add`, `manage`, `generate`) and `browser_menu.py`. `widgets.py`, `ui_theme.py`, and `window_snap.py` hold reusable UI/geometry code.
- Adding a screen/widget usually requires updating `app.py` (`build_widgets`, `layout`, `draw`, `run`, button dispatch) and the fixed state/field tables in `src/tests/test_responsive_layout.py`, which asserts hitboxes do not overlap at all tested window sizes.
- `src/vaultpass/vault.py` handles all persistence: manual credentials in `passwords.json`, imported credentials in `imported_passwords.json`, both encrypted with a vault-derived Fernet key and separate `order` metadata. `order` controls UI ordering.
- The browser import UI uses `online_passwords.py` (tested in `test_online_passwords.py`). `browser_import.py` is a separate, unused helper with a different API; do not assume edits there affect the app.
- `src/core.py` and `src/ui/` are backward-compatibility shims for the former `src/core.py` / `src/ui.py` modules. Root `passwordmanager.spec` (gitignored/untracked) points at the removed `src/ui.py`; do not treat it as current packaging truth.
- Frozen builds only: `activation.py` gates startup with a local `activation.json` marker, and `updater.py` performs Windows-only self-update. Updater overrides: `VAULTPASS_VERSION`, `VAULTPASS_RELEASES_URL`, `VAULTPASS_EXE_ASSET`.

## Data and security constraints

- Vault data lives in `~/.vaultpass` (POSIX) or `%APPDATA%\VaultPass` (Windows): `master.json`, `passwords.json`, `imported_passwords.json`, `activation.json` (and legacy `browser_sync.json` settings path). Never create, modify, or print real vault files in tests or commands; use `tmp_path`, `Mock`, and synthetic credentials.
- `master.json` stores a PBKDF2-HMAC-SHA256 verifier (100k iterations) plus salts; file encryption derives a separate PBKDF2 key (200k iterations). Writes are atomic via temp file + `os.replace`.
- `Vault._decrypt_passwords` raises `VaultDecryptionError` for empty, invalid, malformed, or non-mapping ciphertext instead of returning `{}`. All load/save paths propagate `VaultError` subclasses, so failed decryption blocks writes; `Vault.create` refuses to overwrite existing vault files and `Vault.login` compares hashes in constant time. Preserve this fail-closed behavior and test vault I/O changes.
- Do not weaken crypto, add a passwordless mode, log/stash secrets, or embed tokens. README, SECURITY.md, and CONTRIBUTING.md contain user-facing constraints that changes may need to update.
- UI includes RTL/Persian text handling via optional `arabic_reshaper`/`python-bidi` in `widgets.py`; keep text rendering compatible with that path.
