# VaultPass

VaultPass is a desktop password manager built with Python and Pygame. It is currently intended for authorized Navid Morgh personnel. Credentials are stored locally in an encrypted vault; VaultPass does not currently synchronize passwords to a server or provide online account login.

![VaultPass demo](vaultpass_demo.gif)

## Features

- Create or unlock a vault with a master password.
- Add, search, edit, reorder, copy, and delete saved credentials.
- Generate passwords with configurable character sets and a strength indicator.
- Import passwords from a browser-exported CSV file, then manage imported entries separately from manually saved entries.
- Use the About screen and window-snapping behavior.
- Check for updates when running a frozen Windows build (see [Updates](#updates)).

## Requirements

- Python 3.10 or newer.
- Dependencies in `requirements.txt`.
- A graphical desktop environment supported by Pygame.
- On Linux, a clipboard helper such as `xclip` or `xsel` may be needed for clipboard operations.

## Run from source

From the repository root:

```bash
python -m venv .venv
```

Activate the virtual environment, then install dependencies and start the app:

```bash
python -m pip install -r requirements.txt
python src/main.py
```

You can also run the package entry point with `PYTHONPATH=src python -m vaultpass`.

## First launch and everyday use

On first launch, choose **Create Vault** and set a master password. On later launches, unlock the vault with that password. The app currently requires a master password; it has no passwordless mode or password recovery mechanism. If the master password is lost, the encrypted credentials cannot be recovered by the app.

Use the main menu to add credentials, manage saved entries, generate a password, import browser-exported CSV data, or open About. CSV imports are initiated by selecting a CSV export file; VaultPass does not directly read browser profiles. Exported browser CSV files contain plaintext passwords, so delete the export securely when it is no longer needed.

Common form controls support Tab and Shift+Tab for moving between fields, Enter to submit, and Escape to clear field focus. Passwords copied to the clipboard may remain available to other applications or clipboard managers; clear the clipboard yourself when appropriate.

## Vault files

VaultPass stores data in the current user's home/configuration area:

| Platform | Directory |
| --- | --- |
| Windows | `%APPDATA%\\VaultPass` |
| Linux and macOS | `~/.vaultpass` |

The directory contains:

- `master.json` — password-verification hash and key-derivation salt metadata. It does not contain the master password.
- `passwords.json` — encrypted credentials saved through the regular vault screens.
- `imported_passwords.json` — separately encrypted credentials imported from browser exports.
- `activation.json` — a local activation marker used by frozen builds.

Back up the vault directory while the app is closed and protect the backup as carefully as the original. Do not share `master.json` or either password file. See [Security](SECURITY.md) for implementation details and limitations.

## Updates

The updater is enabled only for frozen Windows builds. It checks the configured GitHub Releases endpoint for a newer release, downloads the `VaultPass.exe` asset, verifies the release's SHA-256 digest and a basic PE signature, then uses a helper process to replace the running executable. Source runs and non-Windows builds do not check for updates.

Updater settings are defined in `src/vaultpass/updater.py`. `VAULTPASS_VERSION`, `VAULTPASS_RELEASES_URL`, and `VAULTPASS_EXE_ASSET` are runtime overrides. The current updater makes unauthenticated requests; private GitHub releases are therefore not supported by the updater as currently implemented. Do not embed a GitHub personal access token in a distributed executable. The repository does not currently include the `passwordmanager.spec` packaging file referenced by older documentation, so packaging must be configured separately.

## Development and community

- Contribution workflow and local test commands: [CONTRIBUTING.md](CONTRIBUTING.md).
- Expected community behavior: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- Vulnerability reporting and security notes: [SECURITY.md](SECURITY.md).
- License: [LICENSE](LICENSE).

## Project layout

```text
src/
  main.py                 GUI entry point
  vaultpass/
    app.py                Pygame application and screens
    vault.py              Local encrypted storage
    passwords.py          Password generation and strength helpers
    browser_import.py     Browser CSV import helpers
    updater.py            Frozen Windows updater
    window_snap.py        Window snapping behavior
    menus/                Screen behavior mixins
  tests/                  Unit and UI behavior tests
requirements.txt
```
