# Linux build and runtime baseline

This document records the supported Linux baseline for the migration from the
Python/Pygame application to the Tauri 2 desktop application described in
`ROADMAP.md`. The Python reference suite remains runnable during migration.

## Supported baseline

- Architecture: x86_64 Linux desktop.
- CI runner: Ubuntu 24.04 LTS (GitHub-hosted `ubuntu-24.04`).
- Display servers: X11 and Wayland sessions using WebKitGTK 4.1.
- Toolchains: Rust stable (with `rustfmt` and `clippy`) and Node.js 22 LTS.
- Python reference implementation: Python 3.10+ (CI uses Python 3.12).

Other distributions are expected to work when they provide WebKitGTK 4.1 and
the GTK 3 stack, but they are not release-verified yet.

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

Python reference suite:

```bash
python -m pip install -r requirements.txt pytest
PYTHONPATH=src python -m pytest src/tests -q
```

Rust core and Tauri workspace (once `desktop/src-tauri` is scaffolded):

```bash
cargo fmt --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

Frontend workspace (once `desktop` is scaffolded):

```bash
npm ci
npm run lint
npm run typecheck
npm test
npm run build
```

CI runs the same commands from `.github/workflows/ci.yml` on a clean Linux
runner.
