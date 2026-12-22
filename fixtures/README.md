# VaultPass synthetic compatibility fixtures

These fixtures are **fake test data** that preserve the on-disk vault format
and behavior of the original Python reference implementation. Never replace
them with real vault data, real browser exports, or real passwords.

- `vaults/` contains complete synthetic vault directories.
- `csv/` contains synthetic Chrome and Firefox CSV exports.
- `manifest.json` records the synthetic master passwords and the exact expected
  credentials, ordering, imported collection state, errors, and CSV results.

The fixtures are frozen reference data committed during the migration. They are
read directly by the Rust tests in
`desktop/src-tauri/crates/vault-core/tests/fixtures.rs` and must not be
regenerated from real vault files. Existing user vaults keep the same format
and open unchanged in the desktop application.

The committed fixtures include:

- `new_vault`: freshly created empty vault.
- `existing_vault`: manual credentials after duplicate naming, update,
  reorder, and delete operations.
- `imported_vault`: separate imported collection with duplicate naming,
  update, reorder, and delete operations.
- `legacy_vault`: pre-`file_salt` metadata with plaintext `passwords.json`,
  migrated on first load.
- `malformed_master_json`, `malformed_master_fields`,
  `corrupt_passwords_token`, `empty_passwords`, `malformed_payload`,
  `malformed_legacy`, and `corrupt_imported`: fail-closed negative cases.
- `csv/chrome_export.csv`, `csv/firefox_export.csv` (UTF-8 BOM), and
  `csv/chrome_unicode_case.csv`: CSV parsing and import characterization.
