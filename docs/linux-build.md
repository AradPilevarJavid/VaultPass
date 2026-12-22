# Linux build and runtime baseline

This document records the supported Linux baseline for the VaultPass v1 desktop
application (Tauri 2, Rust core, React + TypeScript UI).

## Supported baseline

- Architecture: x86_64 Linux desktop.
- Release artifact: signed AppImage (primary, self-updating) and optional `.deb`
  (updates through the system package manager).
- CI runner: Ubuntu 24.04 LTS (GitHub-hosted `ubuntu-24.04`).
- Display servers: X11 and Wayland sessions using WebKitGTK 4.1.
- Toolchains: Rust stable (with `rustfmt` and `clippy`) and Node.js 22 LTS.

Other distributions are expected to work when they provide WebKitGTK 4.1 and
the GTK 3 stack, but they are not release-verified yet. Windows and macOS are
not part of v1.

## Build dependencies (Ubuntu 24.04 / Debian)

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  build-essential \
  curl \
  file \
  libayatana-appindicator3-dev \
  librsvg2-dev \
  libssl-dev \
  libwebkit2gtk-4.1-dev \
  libxdo-dev \
  wget
```

Fedora equivalents:

```bash
sudo dnf install -y \
  gcc gcc-c++ make curl file openssl-devel \
  webkit2gtk4.1-devel gtk3-devel libappindicator-gtk3-devel \
  librsvg2-devel libxdo-devel wget
```

## Runtime dependencies

The packaged desktop application expects the GTK 3 and WebKitGTK 4.1 runtime
libraries to be installed by the distribution (`webkit2gtk4.1`, `gtk3`,
`librsvg2`, and `libayatana-appindicator3` on Debian/Ubuntu). Clipboard access
uses the Tauri clipboard plugin; Wayland sessions may rely on compositor
clipboard support, so X11 and Wayland smoke tests are both required before a
release.

## Verification commands

Rust checks:

```bash
cd desktop/src-tauri
cargo fmt --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

Frontend checks:

```bash
cd desktop
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

Release build:

```bash
cd desktop
npm run tauri build
```

The Rust suite reads the frozen synthetic compatibility fixtures in `fixtures/`
and covers fail-closed vault behavior, ordering, duplicate rules, legacy
migration, permissions, CSV import, URL validation, and configuration
boundaries. The frontend suite covers screen state, form validation, keyboard
behavior, error states, and RTL attributes.
