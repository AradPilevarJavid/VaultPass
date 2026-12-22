# VaultPass

VaultPass is a local-only desktop password manager for Linux. Credentials are
stored in an encrypted local vault unlocked with a master password. There is no
server, account, sync backend, or cloud custody.

![VaultPass unlock screen](docs/screenshots/auth.png)

## Features

- Create or unlock a vault with a master password.
- Add, search, edit, reorder, copy, open, and delete saved credentials.
- Generate passwords with configurable character sets and a strength indicator.
- Import passwords from a Chrome or Firefox CSV export, then manage imported
  entries separately from manually saved entries.
- Keep decrypted vault state in the Rust core and request secrets on demand.
- Signed in-app updates for the AppImage.
- Persian/RTL text input and display through the system WebView.

## Requirements

Running a release build on Linux needs a desktop session (X11 or Wayland) with
GTK 3 and WebKitGTK 4.1. Development also needs Rust stable and Node.js 22.
See [Linux build and runtime baseline](docs/linux-build.md) for distribution
packages and verification commands.

## Run from source

```bash
cd desktop
npm ci
npm run tauri dev
```

## Build a release

```bash
cd desktop
npm run tauri build
```

The signed AppImage is the primary release artifact. An optional `.deb` package
is also produced; it updates through the system package manager. See
[Linux releases and signed updates](docs/release.md) for signing keys, release
steps, and the manual smoke checklist.

## First launch and everyday use

On first launch, choose **Create Vault** and set a master password. On later
launches, unlock the vault with that password. VaultPass requires a master
password; it has no passwordless mode and no recovery mechanism. If the master
password is lost, the encrypted credentials cannot be recovered by the app.

Use the sidebar or the main menu to add credentials, manage saved entries,
generate a password, import browser-exported CSV data, or open About. CSV
imports start from a user-selected export file; VaultPass does not read browser
profiles directly. Exported browser CSV files contain plaintext passwords, so
delete the export securely when it is no longer needed.

Forms support Tab and Shift+Tab, Enter to submit, and Escape to clear focus or
go back. Passwords copied to the clipboard may remain available to other
applications or clipboard managers; clear the clipboard yourself when
appropriate.

## Migrating from the Python app

Existing vaults need no conversion. VaultPass keeps the same on-disk format:
`master.json`, `passwords.json`, and `imported_passwords.json` open unchanged.
Keep a backup of the vault directory before upgrading.

The legacy Python/Pygame application has been removed from the repository. It
shared the same vault directory as the Tauri app. If you still have an older
Python checkout, do not run both applications against the same vault directory
at the same time.

## Vault files

VaultPass stores data in the current user's home area:

| Platform | Directory |
| --- | --- |
| Linux | `~/.vaultpass` |
| Windows (reserved for future support) | `%APPDATA%\VaultPass` |

The directory contains:

- `master.json` — password-verification hash and key-derivation salts. It does
  not contain the master password.
- `passwords.json` — encrypted credentials saved through the regular vault
  screens.
- `imported_passwords.json` — separately encrypted credentials imported from
  browser exports.

On Linux the directory uses `0700` permissions and vault files use `0600`
permissions, independent of the process umask. Back up the vault directory while
the app is closed and protect the backup as carefully as the original. Do not
share `master.json` or either password file. See [Security](SECURITY.md) for
implementation details and limitations.

## Updates

The AppImage updates itself through the signed Tauri updater. It checks the
public update manifest on GitHub Releases, verifies the update signature with
the embedded public key, and refuses an invalid update. The `.deb` package is
updated through the system package manager instead. No GitHub token or other
long-lived credential is embedded in the application. See
[Linux releases and signed updates](docs/release.md).

Windows and macOS release artifacts are not part of v1. The vault path and
format rules remain portable for future platform support.

## Development and community

- Linux build and runtime baseline: [docs/linux-build.md](docs/linux-build.md)
- Release and signing guide: [docs/release.md](docs/release.md)
- Contribution workflow: [CONTRIBUTING.md](CONTRIBUTING.md)
- Expected community behavior: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Vulnerability reporting and security notes: [SECURITY.md](SECURITY.md)
- License: [LICENSE](LICENSE)

## Project layout

```text
desktop/
  src/                          React + TypeScript UI
    screens/                    Auth, main menu, add, manage, generate, import, about
    components/                 Shell, dial, status banner, icons
    lib/                        Typed Tauri API wrapper and shared types
    test/                       Frontend component tests
  src-tauri/
    src/                        Tauri commands and app backend
    crates/vault-core/          Rust vault, crypto, import, and generation logic
    capabilities/               Minimal Tauri permissions
    tauri.conf.json             Window, CSP, updater, and bundle configuration
  package.json
fixtures/                       Frozen synthetic compatibility fixtures
docs/                           Linux build, release, and screenshots
```
