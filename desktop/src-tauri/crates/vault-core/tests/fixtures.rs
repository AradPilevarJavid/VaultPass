use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use indexmap::IndexMap;
use serde_json::Value;
use tempfile::TempDir;

use vault_core::crypto;
use vault_core::import::{file_signature, import_csv, parse_csv};
use vault_core::password::{check_password_strength, PasswordStrengthError};
use vault_core::paths::{resolve_data_dir_for, Platform};
use vault_core::{Credential, ImportRecord, Vault, VaultError, VaultPaths};

fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../../..")
        .canonicalize()
        .unwrap()
}

fn fixtures_dir() -> PathBuf {
    repo_root().join("fixtures")
}

fn manifest() -> Value {
    let text = fs::read_to_string(fixtures_dir().join("manifest.json")).unwrap();
    serde_json::from_str(&text).unwrap()
}

fn copy_dir_all(source: &Path, destination: &Path) {
    fs::create_dir_all(destination).unwrap();
    for entry in fs::read_dir(source).unwrap() {
        let entry = entry.unwrap();
        let target = destination.join(entry.file_name());
        if entry.file_type().unwrap().is_dir() {
            copy_dir_all(&entry.path(), &target);
        } else {
            fs::copy(entry.path(), target).unwrap();
        }
    }
}

fn copy_fixture_vault(name: &str, tmp: &TempDir) -> PathBuf {
    let target = tmp.path().join(name);
    copy_dir_all(&fixtures_dir().join("vaults").join(name), &target);
    target
}

fn expected_credentials(value: &Value) -> IndexMap<String, Credential> {
    let mut result = IndexMap::new();
    for (key, item) in value.as_object().unwrap() {
        let service = item
            .get("service")
            .and_then(Value::as_str)
            .unwrap_or(key)
            .to_string();
        let username = item
            .get("username")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        let password = item
            .get("password")
            .and_then(Value::as_str)
            .unwrap_or("")
            .to_string();
        result.insert(
            key.clone(),
            Credential {
                service,
                username,
                password,
            },
        );
    }
    result
}

fn expected_order(value: &Value) -> Vec<String> {
    value
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item.as_str().unwrap().to_string())
        .collect()
}

fn error_matches(error: &VaultError, expected: &str) -> bool {
    matches!(
        (error, expected),
        (VaultError::Corrupt(_), "VaultCorruptError")
            | (VaultError::Decryption(_), "VaultDecryptionError")
    )
}

#[test]
fn rust_reads_all_python_characterization_fixtures() {
    let manifest = manifest();
    let vaults = manifest["vaults"].as_object().unwrap();
    for (name, case) in vaults {
        let tmp = TempDir::new().unwrap();
        let data = copy_fixture_vault(name, &tmp);
        let paths = VaultPaths::new(&data);
        let password = case["master_password"].as_str().unwrap();

        if let Some(login_error) = case.get("login_error") {
            let error = Vault::login(&paths, password).unwrap_err();
            assert!(
                error_matches(&error, login_error.as_str().unwrap()),
                "{name}: unexpected error {error:?}"
            );
            continue;
        }

        if let Some(load_error) = case.get("load_credentials_error") {
            let vault = Vault::login(&paths, password).unwrap().unwrap();
            let error = vault.load_credentials().unwrap_err();
            assert!(
                error_matches(&error, load_error.as_str().unwrap()),
                "{name}: unexpected error {error:?}"
            );
            if case["legacy_migration"].as_bool().unwrap() {
                let master: Value =
                    serde_json::from_str(&fs::read_to_string(paths.master_file()).unwrap())
                        .unwrap();
                assert!(master.get("file_salt").is_none(), "{name}");
            }
            if let Some(preserved) = case.get("preserved_plaintext").and_then(Value::as_str) {
                assert_eq!(
                    fs::read_to_string(paths.passwords_file()).unwrap(),
                    preserved,
                    "{name}"
                );
            }
            continue;
        }

        let vault = Vault::login(&paths, password).unwrap().unwrap();
        assert!(
            Vault::login(&paths, &format!("{password}-wrong"))
                .unwrap()
                .is_none(),
            "{name}: wrong password must not unlock"
        );

        let expected = &case["expected"];
        assert_eq!(
            vault.load_credentials().unwrap(),
            expected_credentials(&expected["credentials"]),
            "{name}: credentials"
        );
        assert_eq!(
            vault.load_order().unwrap(),
            expected_order(&expected["order"]),
            "{name}: order"
        );

        if let Some(load_error) = case.get("load_imported_error") {
            assert!(
                error_matches(
                    &vault.load_imported_credentials().unwrap_err(),
                    load_error.as_str().unwrap()
                ),
                "{name}: imported credentials"
            );
            assert!(
                error_matches(
                    &vault.load_imported_order().unwrap_err(),
                    load_error.as_str().unwrap()
                ),
                "{name}: imported order"
            );
            continue;
        }

        assert_eq!(
            vault.load_imported_credentials().unwrap(),
            expected_credentials(&expected["imported"]),
            "{name}: imported credentials"
        );
        assert_eq!(
            vault.load_imported_order().unwrap(),
            expected_order(&expected["imported_order"]),
            "{name}: imported order"
        );

        if case["legacy_migration"].as_bool().unwrap() {
            let master: Value =
                serde_json::from_str(&fs::read_to_string(paths.master_file()).unwrap()).unwrap();
            assert!(master.get("file_salt").is_some(), "{name}");
            let encrypted = fs::read(paths.passwords_file()).unwrap();
            let encrypted_text = String::from_utf8_lossy(&encrypted);
            assert!(!encrypted_text.contains("synthetic-legacy-pw"), "{name}");
            assert_eq!(
                vault.load_credentials().unwrap(),
                expected_credentials(&expected["credentials"]),
                "{name}: reload after migration"
            );
        }
    }
}

#[test]
fn rust_reads_all_python_csv_fixtures_and_imports_them() {
    let manifest = manifest();
    let csv_cases = manifest["csv"].as_object().unwrap();
    for (file_name, case) in csv_cases {
        let browser = case["browser"].as_str().unwrap();
        let path = fixtures_dir().join("csv").join(file_name);
        let parsed = parse_csv(&path, Some(browser)).unwrap();
        let expected_parsed: Vec<ImportRecord> =
            serde_json::from_value(case["parsed"].clone()).unwrap();
        assert_eq!(parsed, expected_parsed, "{file_name}: parsed");

        let tmp = TempDir::new().unwrap();
        let paths = VaultPaths::new(tmp.path().join("vault"));
        let vault = Vault::create(&paths, "synthetic-import-master-password").unwrap();
        let result = import_csv(&vault, &path, Some(browser));
        assert_eq!(
            result.imported,
            case["imported"].as_u64().unwrap() as usize,
            "{file_name}: imported"
        );
        assert_eq!(
            result.duplicates,
            case["duplicates"].as_u64().unwrap() as usize,
            "{file_name}: duplicates"
        );
        assert_eq!(
            result.invalid,
            case["invalid"].as_u64().unwrap() as usize,
            "{file_name}: invalid"
        );
        let expected_entries: Vec<ImportRecord> =
            serde_json::from_value(case["entries"].clone()).unwrap();
        assert_eq!(result.entries, expected_entries, "{file_name}: entries");
        let expected_errors: Vec<String> = serde_json::from_value(case["errors"].clone()).unwrap();
        assert_eq!(result.errors, expected_errors, "{file_name}: errors");
        let imported_service_order: Vec<String> = result
            .entries
            .iter()
            .map(|entry| entry.service.clone())
            .collect();
        assert_eq!(
            vault.load_imported_order().unwrap(),
            imported_service_order,
            "{file_name}: stored order"
        );
    }
}

#[test]
fn create_refuses_to_overwrite_any_existing_vault_file() {
    let tmp = TempDir::new().unwrap();
    let data = tmp.path().join("vault");
    let paths = VaultPaths::new(&data);
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();
    vault
        .save_password("example.com", "synthetic-pw", "ada")
        .unwrap();
    let master_before = fs::read(paths.master_file()).unwrap();
    let passwords_before = fs::read(paths.passwords_file()).unwrap();

    assert!(matches!(
        Vault::create(&paths, "another-password"),
        Err(VaultError::AlreadyExists)
    ));
    assert_eq!(fs::read(paths.master_file()).unwrap(), master_before);
    assert_eq!(fs::read(paths.passwords_file()).unwrap(), passwords_before);

    for orphan in ["passwords.json", "imported_passwords.json", "master.json"] {
        let sub_tmp = TempDir::new().unwrap();
        let sub_data = sub_tmp.path().join("vault");
        fs::create_dir_all(&sub_data).unwrap();
        fs::write(sub_data.join(orphan), b"orphaned").unwrap();
        let orphan_paths = VaultPaths::new(&sub_data);
        assert!(matches!(
            Vault::create(&orphan_paths, "synthetic-master-password"),
            Err(VaultError::AlreadyExists)
        ));
        if orphan != "master.json" {
            assert!(!orphan_paths.master_file().exists());
        }
        assert_eq!(fs::read(sub_data.join(orphan)).unwrap(), b"orphaned");
    }
}

#[test]
fn save_update_delete_and_order_rules_match_reference() {
    let tmp = TempDir::new().unwrap();
    let paths = VaultPaths::new(tmp.path().join("vault"));
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();

    vault
        .save_password("site.example", "synthetic-pw-1", "ada")
        .unwrap();
    vault
        .save_password("site.example", "synthetic-pw-2", "ada")
        .unwrap();
    vault
        .save_password("site.example", "synthetic-pw-3", "")
        .unwrap();
    assert_eq!(
        vault
            .load_credentials()
            .unwrap()
            .keys()
            .cloned()
            .collect::<Vec<_>>(),
        vec![
            "site.example".to_string(),
            "site.example (ada)".to_string(),
            "site.example (no username)".to_string()
        ]
    );

    vault
        .save_order(&[
            "missing.example".to_string(),
            "site.example (ada)".to_string(),
            "site.example".to_string(),
            "site.example (ada)".to_string(),
        ])
        .unwrap();
    assert_eq!(
        vault.load_order().unwrap(),
        vec![
            "site.example (ada)".to_string(),
            "site.example".to_string(),
            "site.example (ada)".to_string(),
            "site.example (no username)".to_string()
        ]
    );

    vault.save_order(&["site.example".to_string()]).unwrap();
    assert_eq!(
        vault.load_order().unwrap(),
        vec![
            "site.example".to_string(),
            "site.example (ada)".to_string(),
            "site.example (no username)".to_string()
        ]
    );

    assert_eq!(
        vault
            .update_password("site.example", "site.example", "new", "ada")
            .unwrap(),
        None,
        "duplicate service/username updates must be rejected"
    );
    assert_eq!(
        vault
            .update_password("missing", "x.example", "pw", "ada")
            .unwrap(),
        None
    );

    let new_key = vault
        .update_password("site.example", "site.example", "synthetic-pw-4", "grace")
        .unwrap();
    assert_eq!(new_key.as_deref(), Some("site.example (grace)"));
    assert_eq!(
        vault.load_order().unwrap(),
        vec![
            "site.example (grace)".to_string(),
            "site.example (ada)".to_string(),
            "site.example (no username)".to_string()
        ]
    );

    assert!(!vault.delete_password("missing.example").unwrap());
    assert!(vault.delete_password("site.example (ada)").unwrap());
    assert!(vault.delete_password("site.example (grace)").unwrap());
    assert!(vault.delete_password("site.example (no username)").unwrap());
    assert!(vault.load_credentials().unwrap().is_empty());
    assert!(vault.load_order().unwrap().is_empty());
}

#[test]
fn corrupt_collections_block_every_write_path() {
    let tmp = TempDir::new().unwrap();
    let paths = VaultPaths::new(tmp.path().join("vault"));
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();
    vault
        .save_password("example.com", "synthetic-pw", "ada")
        .unwrap();
    let saved = fs::read(paths.passwords_file()).unwrap();
    let mut corrupted = saved.clone();
    let last = corrupted.len() - 1;
    corrupted[last] ^= 0xFF;
    fs::write(paths.passwords_file(), &corrupted).unwrap();

    assert!(matches!(
        vault.load_credentials(),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(vault.load_order(), Err(VaultError::Decryption(_))));
    assert!(matches!(
        vault.save_password("other.example", "pw", ""),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(
        vault.update_password("example.com", "example.com", "pw", "ada"),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(
        vault.delete_password("example.com"),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(
        vault.save_order(&["example.com".to_string()]),
        Err(VaultError::Decryption(_))
    ));
    assert_eq!(fs::read(paths.passwords_file()).unwrap(), corrupted);

    fs::write(paths.passwords_file(), &saved).unwrap();
    vault
        .save_imported_password("imported.example", "synthetic-imported", "bob")
        .unwrap();
    let imported_saved = fs::read(paths.imported_passwords_file()).unwrap();
    let mut imported_corrupted = imported_saved.clone();
    let last = imported_corrupted.len() - 1;
    imported_corrupted[last] ^= 0xFF;
    fs::write(paths.imported_passwords_file(), &imported_corrupted).unwrap();

    assert!(matches!(
        vault.load_imported_credentials(),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(
        vault.save_imported_password("other.example", "pw", ""),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(
        vault.delete_imported_password("imported.example"),
        Err(VaultError::Decryption(_))
    ));
    assert!(matches!(
        vault.save_imported_order(&["imported.example".to_string()]),
        Err(VaultError::Decryption(_))
    ));
    assert_eq!(
        fs::read(paths.imported_passwords_file()).unwrap(),
        imported_corrupted
    );
}

#[test]
fn empty_and_malformed_payloads_are_errors() {
    let tmp = TempDir::new().unwrap();
    let paths = VaultPaths::new(tmp.path().join("vault"));
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();

    fs::write(paths.passwords_file(), b"").unwrap();
    assert!(matches!(
        vault.load_credentials(),
        Err(VaultError::Decryption(_))
    ));

    for invalid_token in [
        &b"not-a-valid-fernet-token"[..],
        &b"@@@not-base64@@@"[..],
        &[0xff, 0xfe, 0x00][..],
    ] {
        fs::write(paths.passwords_file(), invalid_token).unwrap();
        assert!(matches!(
            vault.load_credentials(),
            Err(VaultError::Decryption(_))
        ));
    }

    let master: Value =
        serde_json::from_str(&fs::read_to_string(paths.master_file()).unwrap()).unwrap();
    let salt = crypto::hex_decode(master["file_salt"].as_str().unwrap()).unwrap();

    let token = crypto::encrypt_payload(
        "synthetic-master-password",
        &salt,
        br#"["not","a","mapping"]"#,
    )
    .unwrap();
    fs::write(paths.passwords_file(), token).unwrap();
    assert!(matches!(
        vault.load_credentials(),
        Err(VaultError::Decryption(_))
    ));

    let token = crypto::encrypt_payload(
        "synthetic-master-password",
        &salt,
        br#"{"credentials":[],"order":[]}"#,
    )
    .unwrap();
    fs::write(paths.passwords_file(), token).unwrap();
    assert!(matches!(
        vault.load_credentials(),
        Err(VaultError::Decryption(_))
    ));

    let token = crypto::encrypt_payload(
        "synthetic-master-password",
        &salt,
        br#"{"credentials":{"x":{"service":1,"username":"","password":""}}}"#,
    )
    .unwrap();
    fs::write(paths.passwords_file(), token).unwrap();
    assert!(matches!(
        vault.load_credentials(),
        Err(VaultError::Decryption(_))
    ));
}

#[test]
fn malformed_master_metadata_and_legacy_files_are_fail_closed() {
    let tmp = TempDir::new().unwrap();
    let data = tmp.path().join("vault");
    fs::create_dir_all(&data).unwrap();
    let paths = VaultPaths::new(&data);

    assert!(!Vault::is_master_created(&paths));
    assert!(Vault::login(&paths, "pw").unwrap().is_none());

    fs::write(paths.master_file(), b"[]").unwrap();
    assert!(matches!(
        Vault::login(&paths, "pw"),
        Err(VaultError::Corrupt(_))
    ));

    fs::write(paths.master_file(), br#"{"salt":"00","hash":7}"#).unwrap();
    assert!(matches!(
        Vault::login(&paths, "pw"),
        Err(VaultError::Corrupt(_))
    ));

    let salt = [0u8; 16];
    let hash = crypto::hash_password("synthetic-master-password", &salt);
    fs::write(
        paths.master_file(),
        format!(
            r#"{{"salt":"{}","hash":"{}","file_salt":"zz"}}"#,
            crypto::hex_encode(&salt),
            hash
        ),
    )
    .unwrap();
    let vault = Vault::login(&paths, "synthetic-master-password")
        .unwrap()
        .unwrap();
    assert!(matches!(
        vault.load_credentials(),
        Err(VaultError::Corrupt(_))
    ));

    let legacy_dir = tmp.path().join("legacy");
    fs::create_dir_all(&legacy_dir).unwrap();
    fs::write(
        legacy_dir.join("master.json"),
        format!(
            r#"{{"salt":"{}","hash":"{}"}}"#,
            crypto::hex_encode(&salt),
            hash
        ),
    )
    .unwrap();
    fs::write(legacy_dir.join("passwords.json"), b"[]").unwrap();
    let legacy_paths = VaultPaths::new(&legacy_dir);
    let legacy_vault = Vault::login(&legacy_paths, "synthetic-master-password")
        .unwrap()
        .unwrap();
    assert!(matches!(
        legacy_vault.load_credentials(),
        Err(VaultError::Corrupt(_))
    ));
    let master: Value =
        serde_json::from_str(&fs::read_to_string(legacy_paths.master_file()).unwrap()).unwrap();
    assert!(master.get("file_salt").is_none());
    assert_eq!(fs::read(legacy_paths.passwords_file()).unwrap(), b"[]");

    let missing_passwords_dir = tmp.path().join("missing-passwords");
    fs::create_dir_all(&missing_passwords_dir).unwrap();
    fs::write(
        missing_passwords_dir.join("master.json"),
        format!(
            r#"{{"salt":"{}","hash":"{}","extra":"kept"}}"#,
            crypto::hex_encode(&salt),
            hash
        ),
    )
    .unwrap();
    let missing_paths = VaultPaths::new(&missing_passwords_dir);
    let missing_vault = Vault::login(&missing_paths, "synthetic-master-password")
        .unwrap()
        .unwrap();
    assert!(missing_vault.load_credentials().unwrap().is_empty());
    let master: Value =
        serde_json::from_str(&fs::read_to_string(missing_paths.master_file()).unwrap()).unwrap();
    assert!(master.get("file_salt").is_some());
    assert_eq!(master["extra"], "kept");
    assert!(!missing_paths.passwords_file().exists());
}

#[cfg(unix)]
#[test]
fn linux_permissions_and_read_only_directory_failure() {
    use std::os::unix::fs::PermissionsExt;

    let tmp = TempDir::new().unwrap();
    let data = tmp.path().join("vault");
    let paths = VaultPaths::new(&data);
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();
    assert_eq!(
        fs::metadata(&data).unwrap().permissions().mode() & 0o777,
        0o700
    );
    assert_eq!(
        fs::metadata(paths.master_file())
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o600
    );
    vault
        .save_password("example.com", "synthetic-pw", "ada")
        .unwrap();
    assert_eq!(
        fs::metadata(paths.passwords_file())
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o600
    );
    vault
        .save_imported_password("imported.example", "synthetic-imported", "bob")
        .unwrap();
    assert_eq!(
        fs::metadata(paths.imported_passwords_file())
            .unwrap()
            .permissions()
            .mode()
            & 0o777,
        0o600
    );

    let is_root = Command::new("id")
        .arg("-u")
        .output()
        .map(|output| String::from_utf8_lossy(&output.stdout).trim() == "0")
        .unwrap_or(false);
    if is_root {
        return;
    }

    let saved = fs::read(paths.passwords_file()).unwrap();
    fs::set_permissions(&data, fs::Permissions::from_mode(0o500)).unwrap();
    let attempt = vault.save_password("other.example", "pw", "bob");
    let order_attempt = vault.save_order(&["example.com".to_string()]);
    let imported_attempt = vault.delete_imported_password("imported.example");
    fs::set_permissions(&data, fs::Permissions::from_mode(0o700)).unwrap();

    assert!(matches!(attempt, Err(VaultError::Write(_))));
    assert!(matches!(order_attempt, Err(VaultError::Write(_))));
    assert!(matches!(imported_attempt, Err(VaultError::Write(_))));
    assert_eq!(fs::read(paths.passwords_file()).unwrap(), saved);
}

#[test]
fn paths_preserve_platform_rules() {
    let home = Path::new("/home/synthetic-user");
    let appdata = Path::new(r"C:\Users\synthetic\AppData\Roaming");
    assert_eq!(
        resolve_data_dir_for(Platform::Unix, Some(home), None).unwrap(),
        home.join(".vaultpass")
    );
    assert_eq!(
        resolve_data_dir_for(Platform::Windows, None, Some(appdata)).unwrap(),
        appdata.join("VaultPass")
    );
    assert!(matches!(
        resolve_data_dir_for(Platform::Unix, None, None),
        Err(VaultError::Config(_))
    ));
    assert!(matches!(
        resolve_data_dir_for(Platform::Windows, None, None),
        Err(VaultError::Config(_))
    ));
}

#[test]
fn csv_bom_casefold_duplicates_and_invalid_rows() {
    let tmp = TempDir::new().unwrap();
    let paths = VaultPaths::new(tmp.path().join("vault"));
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();
    vault
        .save_imported_password("Straße", "synthetic-existing", "ada")
        .unwrap();

    let csv_path = tmp.path().join("bom-export.csv");
    let content = "\u{feff}NAME,URL,USERNAME,PASSWORD\r\n\
Straße,https://example.test,ADA,synthetic-dup-one\r\n\
STRASSE,https://example.test,Ada,synthetic-dup-two\r\n\
Empty Password,https://example.test,bob,\r\n\
New Site,https://new.example,linus,synthetic-new\r\n";
    fs::write(&csv_path, content).unwrap();

    let parsed = parse_csv(&csv_path, Some("firefox")).unwrap();
    assert_eq!(parsed.len(), 4);
    assert_eq!(parsed[0].service, "Straße");
    assert_eq!(parsed[0].browser, "firefox");
    assert_eq!(parsed[3].service, "New Site");

    let result = import_csv(&vault, &csv_path, Some("firefox"));
    assert_eq!(result.imported, 1);
    assert_eq!(result.duplicates, 2);
    assert_eq!(result.invalid, 1);
    assert!(result.errors.is_empty());
    assert_eq!(result.entries[0].service, "New Site");
    assert_eq!(result.total(), 4);

    let credentials = vault.load_imported_credentials().unwrap();
    assert_eq!(credentials.len(), 2);
    assert_eq!(credentials["Straße"].password, "synthetic-existing");
    assert_eq!(credentials["New Site"].password, "synthetic-new");
}

#[test]
fn csv_missing_invalid_utf8_duplicate_and_corrupt_vault_cases() {
    let tmp = TempDir::new().unwrap();
    let paths = VaultPaths::new(tmp.path().join("vault"));
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();

    let missing = import_csv(&vault, tmp.path().join("missing.csv"), Some("chrome"));
    assert_eq!(missing.imported, 0);
    assert!(missing.errors[0].starts_with("CSV file not found:"));
    assert_eq!(missing.total(), 0);

    let invalid = tmp.path().join("invalid.csv");
    fs::write(&invalid, [0xff, 0xfe, 0x00]).unwrap();
    let result = import_csv(&vault, &invalid, None);
    assert_eq!(result.imported, 0);
    assert!(result.errors[0].starts_with("Could not read CSV:"));

    vault
        .save_imported_password("GitHub", "synthetic-existing", "ada")
        .unwrap();
    let chrome = fixtures_dir().join("csv").join("chrome_export.csv");
    let result = import_csv(&vault, &chrome, Some("chrome"));
    assert_eq!(result.imported, 1);
    assert_eq!(result.duplicates, 2);
    assert_eq!(result.invalid, 1);
    assert_eq!(result.entries[0].service, "Example Mail");

    let corrupt_dir = tmp.path().join("corrupt");
    fs::create_dir_all(&corrupt_dir).unwrap();
    fs::write(corrupt_dir.join("imported_passwords.json"), b"corrupt").unwrap();
    fs::write(
        corrupt_dir.join("master.json"),
        fs::read(paths.master_file()).unwrap(),
    )
    .unwrap();
    let corrupt_paths = VaultPaths::new(&corrupt_dir);
    let corrupt_vault = Vault::login(&corrupt_paths, "synthetic-master-password")
        .unwrap()
        .unwrap();
    let before = fs::read(corrupt_dir.join("imported_passwords.json")).unwrap();
    let result = import_csv(&corrupt_vault, &chrome, Some("chrome"));
    assert_eq!(result.imported, 0);
    assert!(result.errors[0].starts_with("Could not read vault:"));
    assert_eq!(
        fs::read(corrupt_dir.join("imported_passwords.json")).unwrap(),
        before
    );
}

#[test]
fn strength_and_signature_helpers() {
    assert_eq!(
        check_password_strength("abc"),
        Err(PasswordStrengthError::TooShort)
    );
    assert_eq!(
        check_password_strength("\u{1f600}\u{1f600}\u{1f600}\u{1f600}"),
        Ok(45)
    );

    let tmp = TempDir::new().unwrap();
    let path = tmp.path().join("abc.txt");
    fs::write(&path, b"abc").unwrap();
    assert_eq!(
        file_signature(&path).as_deref(),
        Some("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    );
    assert!(file_signature(tmp.path().join("missing.txt")).is_none());
}

fn python_executable(repo: &Path) -> PathBuf {
    if let Some(value) = std::env::var_os("VAULTPASS_PYTHON") {
        return PathBuf::from(value);
    }
    let venv = repo.join("venv").join("bin").join("python");
    if venv.exists() {
        venv
    } else {
        PathBuf::from("python3")
    }
}

fn run_python(repo: &Path, home: &Path, script: &str, args: &[&Path]) -> std::process::Output {
    let mut command = Command::new(python_executable(repo));
    command
        .arg("-c")
        .arg(script)
        .current_dir(repo)
        .env("PYTHONPATH", repo.join("src"))
        .env("HOME", home);
    for arg in args {
        command.arg(arg);
    }
    command.output().unwrap()
}

#[test]
fn python_reads_rust_written_vault() {
    let tmp = TempDir::new().unwrap();
    let data = tmp.path().join("vault");
    let paths = VaultPaths::new(&data);
    let vault = Vault::create(&paths, "synthetic-cross-master").unwrap();
    vault
        .save_password("rust.example", "synthetic-rust-pw-1", "ada")
        .unwrap();
    vault
        .save_password("rust.example", "synthetic-rust-pw-2", "bob")
        .unwrap();
    vault
        .save_order(&["rust.example (bob)".to_string(), "rust.example".to_string()])
        .unwrap();
    vault
        .save_imported_password("imported.example", "synthetic-imported-pw", "carol")
        .unwrap();

    let home = tmp.path().join("home");
    fs::create_dir_all(&home).unwrap();
    let script = r#"
import sys
from vaultpass import vault as vm
from vaultpass.vault import Vault
data = sys.argv[1]
vm.MASTER_FILE = data + "/master.json"
vm.PASSWORDS_FILE = data + "/passwords.json"
vm.IMPORTED_PASSWORDS_FILE = data + "/imported_passwords.json"
vault = Vault.login("synthetic-cross-master")
assert vault is not None
credentials = vault.load_credentials()
assert list(credentials) == ["rust.example", "rust.example (bob)"], credentials
assert credentials["rust.example"]["password"] == "synthetic-rust-pw-1"
assert credentials["rust.example (bob)"]["username"] == "bob"
assert vault.load_order() == ["rust.example (bob)", "rust.example"]
imported = vault.load_imported_credentials()
assert imported["imported.example"]["password"] == "synthetic-imported-pw"
assert vault.load_imported_order() == ["imported.example"]
"#;
    let output = run_python(&repo_root(), &home, script, &[&data]);
    assert!(
        output.status.success(),
        "python failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn rust_reads_python_written_vault() {
    let tmp = TempDir::new().unwrap();
    let data = tmp.path().join("vault");
    fs::create_dir_all(&data).unwrap();
    let home = tmp.path().join("home");
    fs::create_dir_all(&home).unwrap();
    let script = r#"
import sys
from vaultpass import vault as vm
from vaultpass.vault import Vault
data = sys.argv[1]
vm.MASTER_FILE = data + "/master.json"
vm.PASSWORDS_FILE = data + "/passwords.json"
vm.IMPORTED_PASSWORDS_FILE = data + "/imported_passwords.json"
vault = Vault.create("synthetic-python-master")
vault.save_password("python.example", "synthetic-python-pw", "dora")
vault.save_password("python.example", "synthetic-python-pw-2", "dora")
vault.save_imported_password("imported.py", "synthetic-py-imported", "erin")
vault.save_imported_order(["imported.py"])
"#;
    let output = run_python(&repo_root(), &home, script, &[&data]);
    assert!(
        output.status.success(),
        "python failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );

    let paths = VaultPaths::new(&data);
    let vault = Vault::login(&paths, "synthetic-python-master")
        .unwrap()
        .unwrap();
    let credentials = vault.load_credentials().unwrap();
    assert_eq!(
        credentials.keys().cloned().collect::<Vec<_>>(),
        vec![
            "python.example".to_string(),
            "python.example (dora)".to_string()
        ]
    );
    assert_eq!(
        credentials["python.example"].password,
        "synthetic-python-pw"
    );
    assert_eq!(
        vault.load_order().unwrap(),
        vec![
            "python.example".to_string(),
            "python.example (dora)".to_string()
        ]
    );
    let imported = vault.load_imported_credentials().unwrap();
    assert_eq!(imported["imported.py"].password, "synthetic-py-imported");
    assert_eq!(
        vault.load_imported_order().unwrap(),
        vec!["imported.py".to_string()]
    );

    let all_keys: BTreeSet<_> = credentials.keys().cloned().collect();
    assert_eq!(all_keys.len(), credentials.len());
}
