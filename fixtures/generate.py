"""Generate synthetic VaultPass compatibility fixtures.

All passwords, usernames, and services in these fixtures are obviously
synthetic test data. Never run this script against real vault files; it
writes only under ``fixtures/`` in this repository.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO / "src"))

from vaultpass import vault as vault_module  # noqa: E402
from vaultpass.online_passwords import import_csv, parse_csv  # noqa: E402
from vaultpass.vault import Vault  # noqa: E402


class _DeterministicRandom:
    def __init__(self):
        self.counter = 0

    def __call__(self, size):
        self.counter += 1
        return bytes((self.counter * 31 + index * 17) % 256 for index in range(size))


def _write_csv(path: Path, text: str, *, bom: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8-sig" if bom else "utf-8")


def _use_vault_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    vault_module.MASTER_FILE = str(path / "master.json")
    vault_module.PASSWORDS_FILE = str(path / "passwords.json")
    vault_module.IMPORTED_PASSWORDS_FILE = str(path / "imported_passwords.json")


def _snapshot(vault: Vault) -> dict:
    return {
        "credentials": vault.load_credentials(),
        "order": vault.load_order(),
        "imported": vault.load_imported_credentials(),
        "imported_order": vault.load_imported_order(),
    }


def _fresh_dir(path: Path) -> Path:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    return path


def _generate_vaults(manifest: dict) -> None:
    base = _fresh_dir(ROOT / "vaults")

    # new_vault: freshly created, empty vault with no password files yet.
    path = _fresh_dir(base / "new_vault")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-1")
    manifest["vaults"]["new_vault"] = {
        "master_password": "synthetic-master-password-1",
        "expected": _snapshot(vault),
        "legacy_migration": False,
    }

    # existing_vault: duplicate naming, update, reorder, and delete.
    path = _fresh_dir(base / "existing_vault")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-2")
    vault.save_password("github.com", "synthetic-pw-a", "ada")
    vault.save_password("github.com", "synthetic-pw-b", "ada")
    vault.save_password("github.com", "synthetic-pw-c", "grace")
    vault.save_password("shop.example", "synthetic-pw-d", "")
    vault.update_password("shop.example", "shop.example", "synthetic-pw-e", "bob")
    vault.update_password("github.com", "gitlab.com", "synthetic-pw-f", "ada")
    vault.save_order(
        [
            "github.com (grace)",
            "gitlab.com",
            "shop.example (bob)",
            "github.com (ada)",
        ]
    )
    vault.delete_password("github.com (ada)")
    manifest["vaults"]["existing_vault"] = {
        "master_password": "synthetic-master-password-2",
        "expected": _snapshot(vault),
        "legacy_migration": False,
    }

    # imported_vault: independent imported collection with duplicate naming,
    # update, reorder, and delete.
    path = _fresh_dir(base / "imported_vault")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-3")
    vault.save_password("manual.example", "synthetic-manual-pw", "alice")
    vault.save_imported_password("imported.example", "synthetic-imported-pw-1", "bob")
    vault.save_imported_password("imported.example", "synthetic-imported-pw-2", "bob")
    vault.save_imported_password("imported.example", "synthetic-imported-pw-3", "bob")
    vault.update_imported_password(
        "imported.example (bob)",
        "imported.example",
        "synthetic-imported-pw-updated",
        "robert",
    )
    vault.save_imported_order(
        ["imported.example (robert)", "imported.example", "imported.example (bob 2)"]
    )
    vault.delete_imported_password("imported.example (bob 2)")
    manifest["vaults"]["imported_vault"] = {
        "master_password": "synthetic-master-password-3",
        "expected": _snapshot(vault),
        "legacy_migration": False,
    }

    # legacy_vault: pre-file_salt master metadata and plaintext passwords file.
    path = _fresh_dir(base / "legacy_vault")
    _use_vault_dir(path)
    legacy_salt = bytes(range(16))
    (path / "master.json").write_text(
        json.dumps(
            {
                "salt": legacy_salt.hex(),
                "hash": vault_module.hash_password("synthetic-master-password-4", legacy_salt),
            }
        ),
        encoding="utf-8",
    )
    (path / "passwords.json").write_text(
        json.dumps(
            {
                "legacy.example": {
                    "service": "legacy.example",
                    "username": "old-user",
                    "password": "synthetic-legacy-pw",
                },
                "legacy-string.example": "synthetic-legacy-string-pw",
            }
        ),
        encoding="utf-8",
    )
    manifest["vaults"]["legacy_vault"] = {
        "master_password": "synthetic-master-password-4",
        "expected": {
            "credentials": {
                "legacy.example": {
                    "service": "legacy.example",
                    "username": "old-user",
                    "password": "synthetic-legacy-pw",
                },
                "legacy-string.example": {
                    "username": "",
                    "password": "synthetic-legacy-string-pw",
                },
            },
            "order": ["legacy.example", "legacy-string.example"],
            "imported": {},
            "imported_order": [],
        },
        "legacy_migration": True,
    }

    # malformed_master_json: undecodable master metadata.
    path = _fresh_dir(base / "malformed_master_json")
    (path / "master.json").write_text("not json", encoding="utf-8")
    manifest["vaults"]["malformed_master_json"] = {
        "master_password": "synthetic-master-password-5",
        "login_error": "VaultCorruptError",
        "legacy_migration": False,
    }

    # malformed_master_fields: invalid salt encoding in metadata.
    path = _fresh_dir(base / "malformed_master_fields")
    (path / "master.json").write_text(
        json.dumps({"salt": "zz", "hash": "not-a-hash"}), encoding="utf-8"
    )
    manifest["vaults"]["malformed_master_fields"] = {
        "master_password": "synthetic-master-password-5",
        "login_error": "VaultCorruptError",
        "legacy_migration": False,
    }

    # corrupt_passwords_token: authenticated ciphertext with a flipped bit.
    path = _fresh_dir(base / "corrupt_passwords_token")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-6")
    vault.save_password("corrupt.example", "synthetic-pw", "ada")
    token = (path / "passwords.json").read_bytes()
    (path / "passwords.json").write_bytes(token[:-1] + bytes([token[-1] ^ 0xFF]))
    manifest["vaults"]["corrupt_passwords_token"] = {
        "master_password": "synthetic-master-password-6",
        "load_credentials_error": "VaultDecryptionError",
        "legacy_migration": False,
    }

    # empty_passwords: zero-byte encrypted payload must not load as empty.
    path = _fresh_dir(base / "empty_passwords")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-7")
    (path / "passwords.json").write_bytes(b"")
    manifest["vaults"]["empty_passwords"] = {
        "master_password": "synthetic-master-password-7",
        "load_credentials_error": "VaultDecryptionError",
        "legacy_migration": False,
    }

    # malformed_payload: valid Fernet token whose JSON is a list, not a mapping.
    path = _fresh_dir(base / "malformed_payload")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-8")
    salt = vault._get_file_salt()
    vault._encrypt_passwords(["not", "a", "mapping"], salt)
    manifest["vaults"]["malformed_payload"] = {
        "master_password": "synthetic-master-password-8",
        "load_credentials_error": "VaultDecryptionError",
        "legacy_migration": False,
    }

    # malformed_legacy: legacy plaintext passwords file is not JSON.
    path = _fresh_dir(base / "malformed_legacy")
    _use_vault_dir(path)
    legacy_salt = bytes(range(1, 17))
    (path / "master.json").write_text(
        json.dumps(
            {
                "salt": legacy_salt.hex(),
                "hash": vault_module.hash_password("synthetic-master-password-9", legacy_salt),
            }
        ),
        encoding="utf-8",
    )
    (path / "passwords.json").write_text("not-json", encoding="utf-8")
    manifest["vaults"]["malformed_legacy"] = {
        "master_password": "synthetic-master-password-9",
        "load_credentials_error": "VaultCorruptError",
        "legacy_migration": True,
        "preserved_plaintext": "not-json",
    }

    # corrupt_imported: manual collection fine, imported collection corrupt.
    path = _fresh_dir(base / "corrupt_imported")
    _use_vault_dir(path)
    vault = Vault.create("synthetic-master-password-10")
    vault.save_password("manual.example", "synthetic-manual-pw", "alice")
    vault.save_imported_password("imported.example", "synthetic-imported-pw", "bob")
    token = (path / "imported_passwords.json").read_bytes()
    (path / "imported_passwords.json").write_bytes(
        token[:-1] + bytes([token[-1] ^ 0xFF])
    )
    manifest["vaults"]["corrupt_imported"] = {
        "master_password": "synthetic-master-password-10",
        "expected": {
            "credentials": {
                "manual.example": {
                    "service": "manual.example",
                    "username": "alice",
                    "password": "synthetic-manual-pw",
                }
            },
            "order": ["manual.example"],
        },
        "load_imported_error": "VaultDecryptionError",
        "legacy_migration": False,
    }


def _generate_csv(manifest: dict, tmp: Path) -> None:
    csv_dir = _fresh_dir(ROOT / "csv")
    cases = [
        (
            "chrome_export.csv",
            "chrome",
            "name,url,username,password\n"
            "GitHub,https://github.com,ada,synthetic-csv-pw-1\n"
            "GitHub,https://github.com,ada,synthetic-csv-duplicate\n"
            "Example Mail,https://mail.example.com/inbox,grace,synthetic-csv-pw-2\n"
            "NoPassword,https://nopass.example.com,bob,\n",
            False,
            {"imported": 2, "duplicates": 1, "invalid": 1},
        ),
        (
            "firefox_export.csv",
            "firefox",
            "url,username,password\n"
            "https://news.example.com,linus,synthetic-ff-pw-1\n"
            "https://news.example.com/,linus,synthetic-ff-pw-2\n"
            "https://empty.example,ghost,\n",
            True,
            {"imported": 1, "duplicates": 1, "invalid": 1},
        ),
        (
            "chrome_unicode_case.csv",
            "chrome",
            "name,url,username,password\n"
            "Straße,https://strasse.example,ada,synthetic-unicode-pw-1\n"
            "STRASSE,https://strasse.example,ada,synthetic-unicode-pw-2\n"
            "İstanbul,https://istanbul.example,ada,synthetic-unicode-pw-3\n"
            "i̇stanbul,https://istanbul.example,ada,synthetic-unicode-pw-4\n",
            False,
            {"imported": 2, "duplicates": 2, "invalid": 0},
        ),
    ]
    manifest["csv"] = {}
    for file_name, browser, content, bom, expected_counts in cases:
        target = csv_dir / file_name
        _write_csv(target, content, bom=bom)

        parsed = parse_csv(str(target), browser)
        preview_path = _fresh_dir(tmp / "preview") / file_name
        shutil.copyfile(target, preview_path)
        _use_vault_dir(_fresh_dir(tmp / f"import-{file_name}"))
        preview_vault = Vault.create("synthetic-import-master-password")
        result = import_csv(preview_vault, str(preview_path), browser)
        assert result.imported == expected_counts["imported"], file_name
        assert result.duplicates == expected_counts["duplicates"], file_name
        assert result.invalid == expected_counts["invalid"], file_name
        manifest["csv"][file_name] = {
            "browser": browser,
            "bom": bom,
            "parsed": parsed,
            "imported": result.imported,
            "duplicates": result.duplicates,
            "invalid": result.invalid,
            "entries": result.entries,
            "errors": result.errors,
        }


def main() -> None:
    real_urandom = os.urandom
    random_source = _DeterministicRandom()

    def deterministic_urandom(size):
        return random_source(size)

    os.urandom = deterministic_urandom
    try:
        manifest = {
            "description": (
                "Synthetic VaultPass fixtures generated from the Python reference "
                "implementation. All credentials are fake test data."
            ),
            "vaults": {},
            "csv": {},
        }
        tmp = ROOT / ".tmp"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir()
        try:
            _generate_vaults(manifest)
            _generate_csv(manifest, tmp)
        finally:
            shutil.rmtree(tmp)
    finally:
        os.urandom = real_urandom

    # Keep the manifest deterministic in key ordering.
    (ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
