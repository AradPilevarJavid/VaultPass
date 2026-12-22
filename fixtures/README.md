# VaultPass synthetic compatibility fixtures

These fixtures are **fake test data** for verifying compatibility between the
Python reference implementation and the Rust `vault-core` crate. Never replace
them with real vault data, real browser exports, or real passwords.

- `vaults/` contains complete synthetic vault directories.
- `csv/` contains synthetic Chrome and Firefox CSV exports.
- `manifest.json` records the synthetic master passwords and the exact expected
  credentials, ordering, imported collection state, errors, and CSV results.
- `generate.py` regenerates every fixture from the Python implementation. It
  patches `os.urandom` for reproducible output and writes only inside
  `fixtures/`.

Regenerate from the repository root:

```bash
PYTHONPATH=src venv/bin/python fixtures/generate.py
```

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
