# Security Policy

VaultPass handles highly sensitive information. This document describes the current design, its limits, how to reduce risk while using the app, and how to report a vulnerability. It is not a claim that the application has undergone an independent security audit.

## Supported versions

VaultPass v1 is a Linux desktop application (X11 and Wayland). The signed AppImage is the primary release artifact and updates itself through the signed Tauri updater; the optional `.deb` package updates through the system package manager. Releases are published on public GitHub Releases. Windows and macOS builds are not part of the v1 release and are not advertised as supported.

There is no formal security-update schedule yet. Use the latest release and do not assume that an old build will receive fixes.

## Reporting a vulnerability

Please do not publish an exploitable vulnerability, proof-of-concept, or sensitive vault data in a public issue. Email **vaultpass.arad@gmail.com** with the subject `VaultPass security report`. Include:

- The affected version, operating system, and whether it is an AppImage, a `.deb`, or a source run.
- A concise description of the vulnerability and its possible impact.
- Reproduction steps or a minimal proof of concept, if safe to share.
- Any suggested mitigation, if you have one.

Never attach a real vault, browser password export, master password, or live token. Use synthetic data. The maintainer will acknowledge reports as practical, investigate them, and coordinate a fix and disclosure with the reporter. There is currently no published bug-bounty program or guaranteed response-time commitment.

## Current security design

- The application is a Tauri 2 shell with a React/TypeScript UI and a Rust `vault-core` crate. Vault logic, cryptography, CSV parsing, password generation, and URL validation run in Rust. The UI has no direct access to vault files.
- The master password is verified using PBKDF2-HMAC-SHA256 with a per-vault random salt and 100,000 iterations. Its verifier and salt are stored in `master.json`, and comparison is constant time.
- Vault encryption uses a separately derived Fernet-compatible key: PBKDF2-HMAC-SHA256 with a random file salt and 200,000 iterations, then AES-128-CBC with PKCS7 padding and HMAC-SHA256 authentication.
- Regular credentials and browser-imported credentials are stored in separate encrypted files: `passwords.json` and `imported_passwords.json`. Each file has its own `credentials` and `order` metadata.
- Writes use a temporary file in the destination directory, force `0600` permissions, fsync, and atomically replace the destination. New-vault creation refuses to overwrite any existing vault file.
- The vault loader fails closed: unreadable, empty, malformed, or undecryptable data is an error and never loads as an empty vault. No save, update, delete, reorder, or import path proceeds after a decryption error, so corrupt ciphertext cannot be overwritten.
- On Linux the vault directory is created with `0700` permissions and vault files with `0600` permissions, independent of the process umask.
- Unlocked vault state lives in the Rust backend only. The UI lists credentials as metadata (key, service, username); a password is fetched only for the selected editor or explicit reveal. Copy operations read the secret in Rust and write it to the clipboard through the Tauri clipboard plugin with `write_secret`.
- Service website opening is limited to validated `http` and `https` URLs. Other schemes, embedded credentials, and bare non-website labels are rejected before the opener is called.
- The UI ships a strict Content Security Policy with no remote content, loads no remote scripts, and does not use `dangerouslySetInnerHTML`. Tauri capabilities are minimal: the main window can invoke app commands, open the CSV file picker, and open `http`/`https` URLs only. No clipboard read permission is granted to the webview.
- No plaintext is written to `localStorage`, `sessionStorage`, URLs, logs, or telemetry.
- Browser imports read a user-selected CSV export only; VaultPass does not read browser profiles directly.
- The legacy frozen-Windows activation gate and the Python updater are retired and are not part of the desktop application. Release AppImages update through the signed Tauri updater: the minisign public key is embedded in the application, the private key is stored only in CI secrets, and tampered or incorrectly signed updates are rejected. The updater also requires the signature to name the version announced by the update manifest (`requireSignedVersion`), so a tampered manifest cannot pair a new version number with an older signed artifact.

## Important limitations

- VaultPass is a local desktop application. It does not provide server-side accounts, cloud synchronization, multi-device sync, or remote recovery.
- The master password cannot be recovered by the app. Losing it means the encrypted credentials cannot be decrypted.
- If the app reports that vault data is unreadable, it refuses changes; make a copy of the entire data directory before attempting recovery from a backup or an older compatible version.
- The app does not currently provide a formal encrypted export/restore workflow or automatic backups. Make protected backups of the complete vault directory while the app is closed, and periodically verify that the backup can be restored. Keep backups offline or in storage protected to at least the same standard as the original.
- The application does not establish an independently verified secure-memory boundary. Secrets may remain in process memory and operating-system-managed resources while in use.
- Clipboard contents are copied through the operating system clipboard and may be observed or retained by other software. There is no automatic clipboard clearing.
- No passwordless vault mode is implemented. Removing the master password would remove an important encryption boundary.
- The updater verifies update signatures against the embedded public key, but it still relies on the release channel being available and on the private signing key remaining secret. Never embed a GitHub token or other long-lived credential in the application; releases are public.
- Disk-level encryption and operating-system account security are controlled by the operating system. Someone with access to your logged-in account or an unlocked machine may be able to access data or memory.

## Safe-use guidance

1. Choose a unique, strong master password and do not reuse it for other accounts. VaultPass accepts master passwords as short as four characters; use a much longer passphrase.
2. Lock or log out of your operating-system account when leaving the computer unattended. Keep the app and operating system updated.
3. Protect the vault directory and every backup. Do not commit those files or copy them into issue trackers, shared folders, or untrusted cloud storage.
4. Browser CSV exports contain plaintext passwords. Import only from a trusted local file, avoid leaving exports in shared/download folders, and remove them promptly using an appropriate secure-deletion process for your operating system and storage medium.
5. Treat copied passwords as exposed to clipboard managers and other software running in your user session. Clear the clipboard after use where appropriate.
6. Download builds only from the public release channel and let the updater verify signatures. Do not bypass operating-system warnings unless you have independently verified the build's source and integrity.

## Security updates

Security fixes should be described in release notes when practical. If a report affects active users, the maintainer may request that details remain private until users have had a reasonable opportunity to update. Please coordinate publication timing with the maintainer rather than disclosing exploit details before a fix is available.
