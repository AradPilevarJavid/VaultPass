# Linux releases and signed updates

VaultPass v1 ships a signed AppImage as the primary release artifact and an
optional `.deb` package. Release artifacts and the Tauri update manifest
(`latest.json`) are published to public GitHub Releases.

Tauri generates the `.desktop` menu entry from `desktop/src-tauri/tauri.conf.json`
and includes it inside the AppImage. Copying the AppImage to disk does not add
it to the desktop application menu. To get a menu entry, install an AppImage
integration helper such as AppImageLauncher, or install the `.deb` package,
which places the `.desktop` file in `/usr/share/applications`.

## Update signing keys

Tauri uses a minisign keypair to sign AppImage updates.

1. Generate a keypair once on a trusted machine:

   ```bash
   cd desktop
   npm run tauri signer generate -- -w ~/.vaultpass-updater.key
   ```

2. Store the private key and its password as GitHub Actions secrets:
   - `TAURI_SIGNING_PRIVATE_KEY`: the full private key file content (or a path
     when running locally).
   - `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`: the password chosen at generation.

3. Replace `plugins.updater.pubkey` in `desktop/src-tauri/tauri.conf.json` with
   the generated `.pub` file content and commit only the public key.

> **Important:** the committed public key is the VaultPass release key. Its
> private key and password must be stored in GitHub Actions secrets and in an
> offline backup. Never commit the private key or its password. If the private
> key or password is lost, or is not available in CI secrets, generate a new
> keypair, replace `plugins.updater.pubkey` in the next release, and treat
> releases signed with the old key as untrusted.

Only the public key is embedded in the application. The release workflow gets the private key from GitHub secrets; no GitHub token or other long-lived credential is embedded in the build.

Keep `plugins.updater.requireSignedVersion` set to `true`. The release build
signs each artifact with the release version in the signature, and the updater
rejects an update whose signature does not name the version in the manifest.
This blocks a tampered manifest from pairing a newer version with an older,
validly signed artifact. Releases signed before this setting was enabled must
be re-signed before users can update from them.

## Release steps

1. Bump the version in `desktop/package.json`, `desktop/src-tauri/Cargo.toml`,
   `desktop/src-tauri/tauri.conf.json`, and the version text shown in the UI.
   Also update `pkgver`, `pkgrel`, the source tarball checksum, and `.SRCINFO`
   in `packaging/aur/`.
2. Run the verification commands in `docs/linux-build.md`.
3. Commit the version bump and tag it: `git tag vX.Y.Z && git push origin vX.Y.Z`.
4. The `Release` workflow (`.github/workflows/release.yml`) builds, signs, and
   publishes:
   - `VaultPass_X.Y.Z_amd64.AppImage` and its `.sig` signature.
   - `VaultPass_X.Y.Z_amd64.deb` (optional package; it updates through the
     system package manager and does not use the in-app updater).
   - `latest.json`, the versioned update manifest consumed by the AppImage.

## Key custody

- The private signing key belongs in GitHub Actions secrets only.
- Restrict who can modify the repository's secrets and the `Release` workflow.
- If a key is exposed, generate a new keypair, embed the new public key in the
  next release, and treat releases signed with the old key as untrusted.
- The updater endpoint is public: `https://github.com/AradPilevarJavid/VaultPass/releases/latest/download/latest.json`.

## Verification checklist

These checks require a Linux desktop session with X11 and Wayland.

1. Install the AppImage, launch it, create a vault, and add a synthetic
   credential.
2. Publish a newer signed release and confirm **About → Check for updates**
   finds it and **Install** replaces the AppImage and restarts the app.
3. Tamper with a release artifact or manifest signature and confirm the update
   is rejected and the app is unchanged.
4. Repeat on X11 and Wayland.
5. Install the `.deb` and confirm it runs and updates through the package
   manager.

## Arch Linux (AUR)

`packaging/aur/` holds the source `PKGBUILD`, the `.desktop` menu entry, and
`.SRCINFO` for the `vaultpass` AUR package. The package builds the app with
`--no-bundle` and installs the binary, icons, and menu entry under `/usr`. It
does not sign or install AppImage update artifacts, because Arch users update
through `pacman`.

To publish a release to the AUR, copy `PKGBUILD` and `.SRCINFO` from
`packaging/aur/` into a clone of `ssh://aur@aur.archlinux.org/vaultpass.git` and
push it after the GitHub release tag exists. The source tarball URL must resolve
and its checksum must match before you push.
