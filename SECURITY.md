# Security Policy

VaultPass handles highly sensitive information. This document describes the current design, its limits, how to reduce risk while using the app, and how to report a vulnerability. It is not a claim that the application has undergone an independent security audit.

## Supported versions

There is no formal support matrix or guaranteed security-update schedule yet. Use the latest release made available by the project, and do not assume that an old executable will receive updates. The automatic updater currently operates only in frozen Windows builds and checks the configured GitHub Releases endpoint.

## Reporting a vulnerability

Please do not publish an exploitable vulnerability, proof-of-concept, or sensitive vault data in a public issue. Email **vaultpass.arad@gmail.com** with the subject `VaultPass security report`. Include:

- The affected version, operating system, and whether it is a source run or frozen build.
- A concise description of the vulnerability and its possible impact.
- Reproduction steps or a minimal proof of concept, if safe to share.
- Any suggested mitigation, if you have one.

Never attach a real vault, browser password export, master password, activation password, or live token. Use synthetic data. The maintainer will acknowledge reports as soon as practical, investigate them, and coordinate a fix and disclosure with the reporter. There is currently no published bug-bounty program or guaranteed response-time commitment.

## Current security design

- The master password is verified using PBKDF2-HMAC-SHA256 with a per-vault random salt and 100,000 iterations. Its verifier and salt are stored in `master.json`.
- Vault encryption uses a separately derived Fernet key, PBKDF2-HMAC-SHA256 with a random file salt and 200,000 iterations. Fernet provides authenticated encryption using AES-128-CBC and HMAC-SHA256.
- Regular credentials and browser-imported credentials are stored in separate encrypted files: `passwords.json` and `imported_passwords.json`.
- Writes use a temporary file followed by a replace operation. This reduces the chance of a partial file write, but is not a backup system and does not protect against disk failure, malware, or a compromised user account.
- The app decrypts credentials in process memory while the vault is unlocked. Clipboard contents are copied through the operating system clipboard and may be observed or retained by other software.
- Frozen builds have a one-time activation gate. Its shared verifier is embedded in the client, and the local activation marker can be modified. It is a distribution deterrent, **not** robust authentication, licensing enforcement, or protection against someone who can inspect or patch the executable.

## Important limitations

- VaultPass is a local desktop application. It does not provide server-side accounts, cloud synchronization, multi-device sync, or remote recovery.
- The master password cannot be recovered by the app. Losing it means the encrypted credentials cannot be decrypted.
- The vault loader fails closed: unreadable, malformed, or undecryptable encrypted data raises an error instead of being treated as an empty vault, and no save path overwrites ciphertext that could not be decrypted. If the app reports that vault data is unreadable, it refuses changes; make a copy of the entire data directory before attempting recovery from a backup or an older compatible version.
- The app does not currently provide a formal encrypted export/restore workflow or automatic backups. Make protected backups of the complete vault directory while the app is closed, and periodically verify that the backup can be restored. Keep backups offline or in storage protected to at least the same standard as the original.
- The application does not establish an independently verified secure-memory boundary. Secrets may remain in process memory and operating-system-managed resources while in use.
- No passwordless vault mode is implemented. Removing the master password would remove an important encryption boundary; do not treat a shared activation password as a substitute.
- The updater verifies a SHA-256 digest provided by the release service and checks for a PE header. A digest helps detect transfer corruption or mismatched assets, but because the digest comes from the same release service, it is not an independent signature or defense against compromise of that service/account. The updater currently has no authentication support for private GitHub releases; never embed a personal access token in the executable.
- File-system permissions and full-disk encryption are controlled by the operating system and are not configured by VaultPass. Someone with access to your logged-in account or an unlocked machine may be able to access data or memory.

## Safe-use guidance

1. Choose a unique, strong master password and do not reuse it for other accounts. VaultPass currently accepts passwords as short as four characters; use a much longer passphrase.
2. Lock or log out of your operating-system account when leaving the computer unattended. Keep the app and operating system updated.
3. Protect the vault directory and every backup. Do not commit those files or copy them into issue trackers, shared folders, or untrusted cloud storage.
4. Browser CSV exports contain plaintext passwords. Import only from a trusted local file, avoid leaving exports in shared/download folders, and remove them promptly using an appropriate secure-deletion process for your operating system and storage medium.
5. Treat copied passwords as exposed to clipboard managers and other software running in your user session. Clear the clipboard after use where appropriate.
6. Download executable builds only from a release channel you trust. Do not bypass operating-system warnings unless you have independently verified the build's source and integrity.

## Security updates

Security fixes should be described in release notes when practical. If a report affects active users, the maintainer may request that details remain private until users have had a reasonable opportunity to update. Please coordinate publication timing with the maintainer rather than disclosing exploit details before a fix is available.
