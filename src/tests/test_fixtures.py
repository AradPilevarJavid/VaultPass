import json
import shutil
from pathlib import Path

import pytest

from vaultpass import vault as vault_module
from vaultpass.online_passwords import import_csv, parse_csv
from vaultpass.vault import Vault, VaultCorruptError, VaultDecryptionError

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "fixtures"
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
ERROR_TYPES = {
    "VaultCorruptError": VaultCorruptError,
    "VaultDecryptionError": VaultDecryptionError,
}


def _copy_vault(name, tmp_path, monkeypatch):
    source = FIXTURES / "vaults" / name
    target = tmp_path / name
    shutil.copytree(source, target)
    monkeypatch.setattr(vault_module, "MASTER_FILE", str(target / "master.json"))
    monkeypatch.setattr(vault_module, "PASSWORDS_FILE", str(target / "passwords.json"))
    monkeypatch.setattr(
        vault_module,
        "IMPORTED_PASSWORDS_FILE",
        str(target / "imported_passwords.json"),
    )
    return target


@pytest.mark.parametrize("name", sorted(MANIFEST["vaults"]))
def test_python_reads_characterization_fixtures(name, tmp_path, monkeypatch):
    case = MANIFEST["vaults"][name]
    target = _copy_vault(name, tmp_path, monkeypatch)
    password = case["master_password"]

    if "login_error" in case:
        with pytest.raises(ERROR_TYPES[case["login_error"]]):
            Vault.login(password)
        return

    if "load_credentials_error" in case:
        vault = Vault.login(password)
        with pytest.raises(ERROR_TYPES[case["load_credentials_error"]]):
            vault.load_credentials()
        if case.get("legacy_migration"):
            assert "file_salt" not in json.loads(
                (target / "master.json").read_text(encoding="utf-8")
            )
        preserved = case.get("preserved_plaintext")
        if preserved is not None:
            assert (target / "passwords.json").read_text(encoding="utf-8") == preserved
        return

    vault = Vault.login(password)
    assert vault is not None
    assert Vault.login(password + "-wrong") is None

    expected = case["expected"]
    assert vault.load_credentials() == expected["credentials"]
    assert vault.load_order() == expected["order"]

    if "load_imported_error" in case:
        with pytest.raises(ERROR_TYPES[case["load_imported_error"]]):
            vault.load_imported_credentials()
        with pytest.raises(ERROR_TYPES[case["load_imported_error"]]):
            vault.load_imported_order()
        return

    assert vault.load_imported_credentials() == expected["imported"]
    assert vault.load_imported_order() == expected["imported_order"]

    if case.get("legacy_migration"):
        record = json.loads((target / "master.json").read_text(encoding="utf-8"))
        assert "file_salt" in record
        assert "synthetic-legacy-pw" not in (target / "passwords.json").read_text(
            encoding="utf-8", errors="ignore"
        )


@pytest.mark.parametrize("file_name", sorted(MANIFEST["csv"]))
def test_csv_characterization_fixtures(file_name, tmp_path, monkeypatch):
    case = MANIFEST["csv"][file_name]
    path = FIXTURES / "csv" / file_name
    assert parse_csv(str(path), case["browser"]) == case["parsed"]

    data_dir = tmp_path / "vault"
    data_dir.mkdir()
    monkeypatch.setattr(vault_module, "MASTER_FILE", str(data_dir / "master.json"))
    monkeypatch.setattr(
        vault_module, "PASSWORDS_FILE", str(data_dir / "passwords.json")
    )
    monkeypatch.setattr(
        vault_module,
        "IMPORTED_PASSWORDS_FILE",
        str(data_dir / "imported_passwords.json"),
    )
    vault = Vault.create("synthetic-import-master-password")
    result = import_csv(vault, str(path), case["browser"])
    assert result.imported == case["imported"]
    assert result.duplicates == case["duplicates"]
    assert result.invalid == case["invalid"]
    assert result.entries == case["entries"]
    assert result.errors == case["errors"]
    assert list(vault.load_imported_credentials()) == [
        entry["service"] for entry in case["entries"]
    ]
