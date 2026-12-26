# VaultPass

[![CI](https://github.com/AradPilevarJavid/VaultPass/actions/workflows/ci.yml/badge.svg)](https://github.com/AradPilevarJavid/VaultPass/actions/workflows/ci.yml)
[![Release](https://github.com/AradPilevarJavid/VaultPass/actions/workflows/release.yml/badge.svg)](https://github.com/AradPilevarJavid/VaultPass/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

VaultPass is a local-only desktop password manager for Linux. It keeps your
credentials in an encrypted vault on your computer, unlocked by one master
password. There is no account, server, cloud sync, telemetry, or remote key
custody.

![VaultPass unlock screen](docs/screenshots/auth.png)

## Download and install

Get the latest signed build from the
[Releases page](https://github.com/AradPilevarJavid/VaultPass/releases/latest).
Replace `0.1.1` below with the version you downloaded.

### AppImage (recommended)

The AppImage is the primary artifact and supports in-app updates. Each release
also includes a `.sig` minisign signature; verify it against the public key in
`desktop/src-tauri/tauri.conf.json` before running it.

```bash
chmod +x VaultPass_0.1.1_amd64.AppImage
./VaultPass_0.1.1_amd64.AppImage
```

No system installation is required. Keep the AppImage in a writable location so
the updater can replace it.

### Debian package (optional)

The `.deb` package is available for Debian and Ubuntu systems. It does not use
the in-app updater; update it with your package manager.

```bash
sudo apt install ./VaultPass_0.1.1_amd64.deb
```

### Arch Linux (AUR)

The `vaultpass` AUR package builds from the release source tag. It installs a
menu entry and updates through `pacman`, so the in-app updater does not apply.
The `PKGBUILD` is in `packaging/aur/`.

## Requirements

**Runtime:** Linux x86_64, an X11 or Wayland desktop session, GTK 3, and
WebKitGTK 4.1. See [Linux build and runtime baseline](docs/linux-build.md) for
distribution package names.

**Development:** Rust stable with `rustfmt` and `clippy`, Node.js 22, npm, and
the Linux build dependencies listed in
[Linux build and runtime baseline](docs/linux-build.md).

Windows and macOS release artifacts are not part of v1. The vault path and file
format are portable for future platform support.

## Features

- **Local encrypted vault.** Create or unlock a vault with a master password.
  Vault data stays on your machine in `~/.vaultpass`.
- **Credential management.** Add, search, edit, reorder, copy, open, and delete
  saved logins.
- **Password generator.** Choose the length and character sets, with a strength
  indicator.
- **Browser CSV import.** Import a Chrome or Firefox CSV export into a separate
  encrypted collection. VaultPass reads only the file you choose, not browser
  profiles.
- **Rust security core.** Cryptography, vault persistence, CSV parsing, URL
  validation, and password generation run in Rust. The UI receives secrets only
  when needed.
- **Signed updates.** The AppImage checks public GitHub Releases and verifies
  the update signature with the embedded public key before installing it. The
  optional `.deb` package updates through the system package manager.
- **Persian/RTL text.** Inputs and credential text use the system WebView's
  native bidirectional text support.
- **Keyboard-friendly desktop UI.** Forms support Tab, Shift+Tab, Enter, and
  Escape.

## Screenshots

| Main menu | Manage credentials | About and updates |
| --- | --- | --- |
| ![Main menu](docs/screenshots/main.png) | ![Manage credentials](docs/screenshots/manage.png) | ![About VaultPass](docs/screenshots/about.png) |

## First launch and everyday use

1. Start VaultPass and choose **Create Vault**. Set a strong master password.
2. On later launches, unlock the vault with that password.
3. Add credentials from the main menu, or manage saved entries from **Manage**.
4. Use **Generate** to create a password and copy it to the clipboard.
5. Use **Import** to load a Chrome or Firefox CSV export into its own encrypted
   collection.

VaultPass has no passwordless mode and no password recovery. If you lose the
master password, the encrypted credentials cannot be recovered by the app.
VaultPass also does not create automatic backups. See
[Security and limitations](#security-and-limitations).

Passwords copied to the clipboard may stay available to other applications or
clipboard managers. Clear the clipboard yourself when appropriate. Browser CSV
exports contain plaintext passwords; delete the export securely after import.

## Vault data

VaultPass stores data under the current user's home area:

| Platform | Directory |
| --- | --- |
| Linux | `~/.vaultpass` |
| Windows (reserved for future support) | `%APPDATA%\VaultPass` |

The directory contains:

- `master.json` — master-password verifier and key-derivation salts. It does
  not contain the master password.
- `passwords.json` — encrypted credentials saved from the regular vault
  screens.
- `imported_passwords.json` — separately encrypted credentials imported from
  browser CSV exports.

On Linux the vault directory uses `0700` permissions and vault files use `0600`
permissions, independent of the process umask. Back up the whole vault directory
while VaultPass is closed, and protect the backup as carefully as the original.
Do not share `master.json`, `passwords.json`, or `imported_passwords.json`.

To restore, close VaultPass and copy the directory back. To remove the app,
delete the AppImage or uninstall the `.deb` with your package manager;
`~/.vaultpass` is left untouched. Deleting `~/.vaultpass` permanently destroys
credentials.

### Migrating from the Python app

Existing vaults need no conversion. The legacy Python/Pygame app shared the same
vault directory and format; packaging leftovers at the repo root are not part of
the current Tauri app. Keep a backup before upgrading and do not run both apps
against the same vault directory.

## Security and limitations

- The master password is verified with PBKDF2-HMAC-SHA256 and a per-vault salt.
  Vault files are encrypted with a separately derived Fernet-compatible key
  (AES-128-CBC with HMAC-SHA256 authentication) and written atomically.
- The vault loader fails closed. Empty, malformed, or undecryptable data is an
  error, never an empty vault. Save paths do not overwrite ciphertext they could
  not decrypt.
- The Rust backend owns unlocked vault state. The UI receives a password only
  for the selected editor or explicit reveal. Copy operations read the secret
  in Rust and write it to the clipboard with `write_secret`.
- Website links are limited to validated `http` and `https` URLs. The UI has a
  strict Content Security Policy, loads no remote content, and stores no
  plaintext in browser storage, URLs, logs, or telemetry.
- Released builds do not embed a GitHub token or other long-lived credential.
- The app does not provide server-side accounts, multi-device sync, remote
  recovery, or a verified secure-memory boundary. Secrets may remain in process
  memory and operating-system-managed resources while in use.
- VaultPass has not undergone an independent security audit.

Read [SECURITY.md](SECURITY.md) for the full security policy, safe-use guidance,
and vulnerability reporting steps.

## Troubleshooting

- AppImage fails with a FUSE error: run it with `--appimage-extract-and-run` or
  install your distribution's FUSE package.
- Startup fails on missing libraries: install the runtime packages from
  [Linux build and runtime baseline](docs/linux-build.md).
- Unreadable vault data: stop, copy `~/.vaultpass` somewhere safe, and only then
  try a backup or an older compatible version.

## Updates

The AppImage checks the public update manifest at:

```text
https://github.com/AradPilevarJavid/VaultPass/releases/latest/download/latest.json
```

It verifies the signature with the embedded release public key. Signature
verification also requires the signature to name the version announced by the
manifest. Tampered artifacts, tampered manifests, and signatures from other
keys are rejected. The release build does not enable WebView developer tools.

To check for an update, open **About → Check for updates**. If a newer signed
version exists, choose **Install** to replace the AppImage and restart the app.

Only the public key is embedded in the app. The private signing key and its
password are stored in GitHub Actions secrets and must never be committed.
See [Linux releases and signed updates](docs/release.md) for key custody,
release steps, and the manual verification checklist.

## Build from source

Install the Linux dependencies from
[Linux build and runtime baseline](docs/linux-build.md), then:

```bash
git clone https://github.com/AradPilevarJavid/VaultPass.git
cd VaultPass/desktop
npm ci
npm run tauri dev
```

### Release build

A signed release build needs the Tauri updater signing key and password in the
environment:

```bash
cd desktop
TAURI_SIGNING_PRIVATE_KEY=/path/to/vaultpass-updater.key \
TAURI_SIGNING_PRIVATE_KEY_PASSWORD="$(cat /path/to/password)" \
npm run tauri build
```

Artifacts are written under
`desktop/src-tauri/target/release/bundle/appimage/` and
`desktop/src-tauri/target/release/bundle/deb/`, with `.sig` files next to them.
Pushing a `v*` tag runs the release workflow, which builds, signs, and publishes
the artifacts and `latest.json`.

## Tests and checks

Run the Rust checks from `desktop/src-tauri`:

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

The Rust tests use fixed synthetic vaults and synthetic credentials in
`fixtures/`. Never use real vault files or real credentials in tests, issues, or
pull requests. CI runs the same checks on pushes and pull requests.

## Project layout

```text
.github/workflows/              CI and signed release workflows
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
    tests/                      Configuration and updater-signature tests
    tauri.conf.json             Window, CSP, updater, and bundle configuration
  package.json
docs/                           Linux build guide, release guide, screenshots
fixtures/                       Frozen synthetic compatibility fixtures
```

## Documentation and community

- [Linux build and runtime baseline](docs/linux-build.md)
- [Linux releases and signed updates](docs/release.md)
- [Security policy](SECURITY.md)
- [Product scope](PRODUCT.md) and [roadmap](ROADMAP.md)
- [Contributing guide](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [MIT License](LICENSE)

## Author

Arad Pilevar Javid — [vaultpass.arad@gmail.com](mailto:vaultpass.arad@gmail.com)

VaultPass is built with Rust, Tauri 2, React, TypeScript, and Vite.
