import json

import pytest

from vaultpass import vault as vault_module
from vaultpass.online_passwords import import_csv
from vaultpass.vault import (
    Vault,
    VaultAlreadyExistsError,
    VaultCorruptError,
    VaultDecryptionError,
)


@pytest.fixture
def vault_files(tmp_path, monkeypatch):
    data = tmp_path / "vault"
    data.mkdir()
    monkeypatch.setattr(vault_module, "MASTER_FILE", str(data / "master.json"))
    monkeypatch.setattr(vault_module, "PASSWORDS_FILE", str(data / "passwords.json"))
    monkeypatch.setattr(
        vault_module,
        "IMPORTED_PASSWORDS_FILE",
        str(data / "imported_passwords.json"),
    )
    return data


def test_create_login_and_refuse_overwrite(vault_files):
    vault = Vault.create("correct horse battery")
    assert Vault.login("correct horse battery") is not None
    assert Vault.login("wrong password") is None

    with pytest.raises(VaultAlreadyExistsError):
        Vault.create("another password")

    assert json.loads((vault_files / "master.json").read_text())["hash"]
    assert vault.load_credentials() == {}


def test_create_refuses_orphaned_password_file(vault_files):
    (vault_files / "passwords.json").write_bytes(b"orphaned")
    with pytest.raises(VaultAlreadyExistsError):
        Vault.create("correct horse battery")
    assert not (vault_files / "master.json").exists()


def test_malformed_master_file_raises_corrupt(vault_files):
    (vault_files / "master.json").write_text("not json")
    with pytest.raises(VaultCorruptError):
        Vault.login("any password")

    (vault_files / "master.json").write_text(json.dumps({"salt": "zz"}))
    with pytest.raises(VaultCorruptError):
        Vault.login("any password")


def test_corrupt_ciphertext_never_loads_as_empty_or_overwrites(vault_files):
    vault = Vault.create("correct horse battery")
    vault.save_password("github", "pw1", "ada")
    saved = (vault_files / "passwords.json").read_bytes()
    corrupted = saved[:-1] + bytes([saved[-1] ^ 0xFF])
    (vault_files / "passwords.json").write_bytes(corrupted)

    with pytest.raises(VaultDecryptionError):
        vault.load_credentials()
    with pytest.raises(VaultDecryptionError):
        vault.load_order()
    with pytest.raises(VaultDecryptionError):
        vault.save_password("other", "pw2", "")
    with pytest.raises(VaultDecryptionError):
        vault.update_password("github", "github", "pw3", "ada")
    with pytest.raises(VaultDecryptionError):
        vault.delete_password("github")
    with pytest.raises(VaultDecryptionError):
        vault.save_order(["github"])

    assert (vault_files / "passwords.json").read_bytes() == corrupted


def test_empty_or_malformed_decrypted_payload_is_an_error(vault_files):
    vault = Vault.create("correct horse battery")
    (vault_files / "passwords.json").write_bytes(b"")
    with pytest.raises(VaultDecryptionError):
        vault.load_credentials()

    salt = vault._get_file_salt()
    vault._encrypt_passwords(["not", "a", "mapping"], salt)
    with pytest.raises(VaultDecryptionError):
        vault.load_credentials()


def test_legacy_plaintext_vault_is_migrated(vault_files):
    salt = bytes(16)
    (vault_files / "master.json").write_text(
        json.dumps(
            {
                "salt": salt.hex(),
                "hash": vault_module.hash_password("legacy pass", salt),
            }
        )
    )
    (vault_files / "passwords.json").write_text(
        json.dumps({"legacy": "old-password"})
    )

    vault = Vault.login("legacy pass")
    assert vault.load_credentials()["legacy"]["password"] == "old-password"
    record = json.loads((vault_files / "master.json").read_text())
    assert "file_salt" in record
    assert (vault_files / "passwords.json").read_bytes() != (
        json.dumps({"legacy": "old-password"}).encode()
    )


def test_malformed_legacy_vault_refuses_migration(vault_files):
    salt = bytes(16)
    master = {
        "salt": salt.hex(),
        "hash": vault_module.hash_password("legacy pass", salt),
    }
    (vault_files / "master.json").write_text(json.dumps(master))
    (vault_files / "passwords.json").write_text("not-json")

    vault = Vault.login("legacy pass")
    with pytest.raises(VaultCorruptError):
        vault.load_credentials()
    assert "file_salt" not in json.loads((vault_files / "master.json").read_text())
    assert (vault_files / "passwords.json").read_text() == "not-json"


def test_imported_collection_is_separate_and_fail_closed(vault_files):
    vault = Vault.create("correct horse battery")
    vault.save_imported_password("site", "imported-pw", "bob")
    assert vault.load_credentials() == {}
    assert vault.load_imported_credentials()["site"]["password"] == "imported-pw"

    saved = (vault_files / "imported_passwords.json").read_bytes()
    corrupted = saved[:-1] + bytes([saved[-1] ^ 0xFF])
    (vault_files / "imported_passwords.json").write_bytes(corrupted)

    with pytest.raises(VaultDecryptionError):
        vault.load_imported_credentials()
    with pytest.raises(VaultDecryptionError):
        vault.load_imported_order()
    with pytest.raises(VaultDecryptionError):
        vault.save_imported_password("other", "pw2", "")
    with pytest.raises(VaultDecryptionError):
        vault.delete_imported_password("site")
    assert (vault_files / "imported_passwords.json").read_bytes() == corrupted


def test_delete_last_credential_leaves_no_ghost_order(vault_files):
    vault = Vault.create("correct horse battery")
    vault.save_password("site", "pw", "ada")
    assert vault.delete_password("site") is True
    assert vault.load_credentials() == {}
    assert vault.load_order() == []


def test_csv_import_refuses_corrupt_imported_file(vault_files, tmp_path):
    vault = Vault.create("correct horse battery")
    corrupt_path = vault_files / "imported_passwords.json"
    corrupt_path.write_bytes(b"corrupt")
    csv_path = tmp_path / "chrome.csv"
    csv_path.write_text(
        "name,url,username,password\nGitHub,https://github.com,ada,secret\n"
    )

    result = import_csv(vault, str(csv_path), "chrome")

    assert result.imported == 0
    assert result.errors
    assert corrupt_path.read_bytes() == b"corrupt"
