use std::fs;
use std::path::{Path, PathBuf};

use indexmap::IndexMap;
use serde_json::{Map, Value};
use zeroize::Zeroizing;

use crate::crypto::{self, SALT_LEN};
use crate::error::VaultError;
use crate::fsutil::{atomic_write, atomic_write_new};
use crate::model::Credential;
use crate::paths::VaultPaths;

const MASTER_FILE_MISSING: &str = "Vault metadata file is missing";
const MASTER_FILE_UNREADABLE: &str = "Vault metadata file is unreadable";
const MASTER_FILE_MALFORMED: &str = "Vault metadata file is malformed";
const LEGACY_FILE_UNREADABLE: &str = "Legacy vault data is unreadable; refusing to migrate it";
const LEGACY_FILE_MALFORMED: &str = "Legacy vault data is malformed; refusing to migrate it";

#[derive(Debug)]
struct CollectionState {
    credentials: IndexMap<String, Credential>,
    order: Vec<String>,
}

/// An unlocked vault. The master password is kept in zeroizing memory and is
/// used only to derive file keys on demand.
pub struct Vault {
    paths: VaultPaths,
    master_password: Zeroizing<String>,
}

impl std::fmt::Debug for Vault {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("Vault")
            .field("paths", &self.paths)
            .field("master_password", &"<redacted>")
            .finish()
    }
}

impl Vault {
    /// Create a new vault. Refuses to overwrite any existing vault file.
    pub fn create(paths: &VaultPaths, master_password: &str) -> Result<Self, VaultError> {
        if paths.any_files_exist() {
            return Err(VaultError::AlreadyExists);
        }
        paths.ensure_data_dir()?;

        let salt = crypto::random_bytes(SALT_LEN)?;
        let file_salt = crypto::random_bytes(SALT_LEN)?;
        let record = serde_json::json!({
            "salt": crypto::hex_encode(&salt),
            "hash": crypto::hash_password(master_password, &salt),
            "file_salt": crypto::hex_encode(&file_salt),
        });
        let data = serde_json::to_vec(&record).map_err(|exc| {
            VaultError::Write(format!("could not serialize vault metadata: {exc}"))
        })?;
        atomic_write_new(&paths.master_file(), &data)?;

        Ok(Self {
            paths: paths.clone(),
            master_password: Zeroizing::new(master_password.to_owned()),
        })
    }

    /// Unlock an existing vault. Returns `Ok(None)` for a wrong master
    /// password and a typed error for unreadable or malformed metadata.
    pub fn login(paths: &VaultPaths, master_password: &str) -> Result<Option<Self>, VaultError> {
        if !paths.master_file().exists() {
            return Ok(None);
        }
        let record = read_master_record(paths)?;
        let salt_hex = record
            .get("salt")
            .and_then(Value::as_str)
            .ok_or_else(|| VaultError::Corrupt(MASTER_FILE_MALFORMED.into()))?;
        let salt = crypto::hex_decode(salt_hex)
            .ok_or_else(|| VaultError::Corrupt(MASTER_FILE_MALFORMED.into()))?;
        let expected_hash = record
            .get("hash")
            .and_then(Value::as_str)
            .ok_or_else(|| VaultError::Corrupt(MASTER_FILE_MALFORMED.into()))?;

        if crypto::verify_password(master_password, &salt, expected_hash) {
            Ok(Some(Self {
                paths: paths.clone(),
                master_password: Zeroizing::new(master_password.to_owned()),
            }))
        } else {
            Ok(None)
        }
    }

    pub fn is_master_created(paths: &VaultPaths) -> bool {
        paths.master_file().exists()
    }

    pub fn paths(&self) -> &VaultPaths {
        &self.paths
    }

    pub fn load_credentials(&self) -> Result<IndexMap<String, Credential>, VaultError> {
        self.load_state(&self.paths.passwords_file())
            .map(|state| state.credentials)
    }

    /// Return saved service order, falling back to credential insertion order.
    pub fn load_order(&self) -> Result<Vec<String>, VaultError> {
        self.load_state(&self.paths.passwords_file())
            .map(|state| state.order)
    }

    pub fn save_order(&self, order: &[String]) -> Result<(), VaultError> {
        let state = self.load_state(&self.paths.passwords_file())?;
        let ordered = build_order(order, &state.credentials);
        self.store_state(&self.paths.passwords_file(), &state.credentials, &ordered)
    }

    /// Return the legacy service-to-password mapping.
    pub fn load_passwords(&self) -> Result<IndexMap<String, String>, VaultError> {
        let credentials = self.load_credentials()?;
        Ok(credentials
            .into_iter()
            .map(|(service, credential)| (service, credential.password))
            .collect())
    }

    pub fn save_password(
        &self,
        service: &str,
        password: &str,
        username: &str,
    ) -> Result<(), VaultError> {
        let mut state = self.load_state(&self.paths.passwords_file())?;
        save_password_in_state(&mut state, service, password, username);
        self.store_state(
            &self.paths.passwords_file(),
            &state.credentials,
            &state.order,
        )
    }

    /// Update an existing credential. Returns the resulting key, or `None`
    /// when the source key is missing or the update would create a duplicate.
    pub fn update_password(
        &self,
        old_service: &str,
        service: &str,
        password: &str,
        username: &str,
    ) -> Result<Option<String>, VaultError> {
        let mut state = self.load_state(&self.paths.passwords_file())?;
        let result = update_password_in_state(&mut state, old_service, service, password, username);
        if result.is_some() {
            self.store_state(
                &self.paths.passwords_file(),
                &state.credentials,
                &state.order,
            )?;
        }
        Ok(result)
    }

    pub fn delete_password(&self, service: &str) -> Result<bool, VaultError> {
        let mut state = self.load_state(&self.paths.passwords_file())?;
        if !delete_password_in_state(&mut state, service) {
            return Ok(false);
        }
        self.store_state(
            &self.paths.passwords_file(),
            &state.credentials,
            &state.order,
        )?;
        Ok(true)
    }

    // Imported browser credentials live in their own encrypted collection and
    // share the same vault-derived key and file salt.
    pub fn load_imported_credentials(&self) -> Result<IndexMap<String, Credential>, VaultError> {
        self.load_state(&self.paths.imported_passwords_file())
            .map(|state| state.credentials)
    }

    pub fn load_imported_order(&self) -> Result<Vec<String>, VaultError> {
        self.load_state(&self.paths.imported_passwords_file())
            .map(|state| state.order)
    }

    pub fn save_imported_order(&self, order: &[String]) -> Result<(), VaultError> {
        let state = self.load_state(&self.paths.imported_passwords_file())?;
        let ordered = build_order(order, &state.credentials);
        self.store_state(
            &self.paths.imported_passwords_file(),
            &state.credentials,
            &ordered,
        )
    }

    pub fn save_imported_password(
        &self,
        service: &str,
        password: &str,
        username: &str,
    ) -> Result<(), VaultError> {
        let mut state = self.load_state(&self.paths.imported_passwords_file())?;
        save_password_in_state(&mut state, service, password, username);
        self.store_state(
            &self.paths.imported_passwords_file(),
            &state.credentials,
            &state.order,
        )
    }

    pub fn update_imported_password(
        &self,
        old_service: &str,
        service: &str,
        password: &str,
        username: &str,
    ) -> Result<Option<String>, VaultError> {
        let mut state = self.load_state(&self.paths.imported_passwords_file())?;
        let result = update_password_in_state(&mut state, old_service, service, password, username);
        if result.is_some() {
            self.store_state(
                &self.paths.imported_passwords_file(),
                &state.credentials,
                &state.order,
            )?;
        }
        Ok(result)
    }

    pub fn delete_imported_password(&self, service: &str) -> Result<bool, VaultError> {
        let mut state = self.load_state(&self.paths.imported_passwords_file())?;
        if !delete_password_in_state(&mut state, service) {
            return Ok(false);
        }
        self.store_state(
            &self.paths.imported_passwords_file(),
            &state.credentials,
            &state.order,
        )?;
        Ok(true)
    }

    fn load_state(&self, path: &Path) -> Result<CollectionState, VaultError> {
        let salt = self.file_salt()?;
        let payload = self.read_collection_payload(&salt, path)?;
        let label = file_label(path);
        let credentials = normalize_credentials(payload.as_ref(), &label)?;
        let order = extract_order(payload.as_ref(), &credentials);
        Ok(CollectionState { credentials, order })
    }

    fn store_state(
        &self,
        path: &Path,
        credentials: &IndexMap<String, Credential>,
        order: &[String],
    ) -> Result<(), VaultError> {
        let payload = serde_json::json!({
            "credentials": credentials,
            "order": order,
        });
        let plaintext = serde_json::to_vec(&payload)
            .map_err(|exc| VaultError::Write(format!("could not serialize vault data: {exc}")))?;
        let salt = self.file_salt()?;
        let encrypted = crypto::encrypt_payload(&self.master_password, &salt, &plaintext)?;
        atomic_write(path, &encrypted)
    }

    /// Return the file salt from `master.json`, migrating the legacy plaintext
    /// format by adding a file salt and encrypting `passwords.json`.
    fn file_salt(&self) -> Result<Vec<u8>, VaultError> {
        let mut record = read_master_record(&self.paths)?;
        if let Some(value) = record.get("file_salt") {
            let salt_hex = value
                .as_str()
                .ok_or_else(|| VaultError::Corrupt(MASTER_FILE_MALFORMED.into()))?;
            return crypto::hex_decode(salt_hex)
                .ok_or_else(|| VaultError::Corrupt(MASTER_FILE_MALFORMED.into()));
        }

        let passwords_path = self.paths.passwords_file();
        let legacy_payload = match fs::read(&passwords_path) {
            Ok(bytes) => {
                let text = String::from_utf8(bytes)
                    .map_err(|_| VaultError::Corrupt(LEGACY_FILE_UNREADABLE.into()))?;
                let value: Value = serde_json::from_str(&text)
                    .map_err(|_| VaultError::Corrupt(LEGACY_FILE_UNREADABLE.into()))?;
                if !value.is_object() {
                    return Err(VaultError::Corrupt(LEGACY_FILE_MALFORMED.into()));
                }
                Some(value)
            }
            Err(exc) if exc.kind() == std::io::ErrorKind::NotFound => None,
            Err(_) => return Err(VaultError::Corrupt(LEGACY_FILE_UNREADABLE.into())),
        };

        let file_salt = crypto::random_bytes(SALT_LEN)?;
        record.insert(
            "file_salt".to_string(),
            Value::String(crypto::hex_encode(&file_salt)),
        );
        let master_data = serde_json::to_vec(&Value::Object(record)).map_err(|exc| {
            VaultError::Write(format!("could not serialize vault metadata: {exc}"))
        })?;
        atomic_write(&self.paths.master_file(), &master_data)?;

        if let Some(payload) = legacy_payload {
            let plaintext = serde_json::to_vec(&payload).map_err(|exc| {
                VaultError::Write(format!("could not serialize legacy vault data: {exc}"))
            })?;
            let encrypted = crypto::encrypt_payload(&self.master_password, &file_salt, &plaintext)?;
            atomic_write(&passwords_path, &encrypted)?;
        }

        Ok(file_salt)
    }

    fn read_collection_payload(
        &self,
        salt: &[u8],
        path: &Path,
    ) -> Result<Option<Value>, VaultError> {
        let label = file_label(path);
        let token = match fs::read(path) {
            Ok(bytes) => bytes,
            Err(exc) if exc.kind() == std::io::ErrorKind::NotFound => return Ok(None),
            Err(_) => {
                return Err(VaultError::Decryption(format!(
                    "Vault data file '{label}' is unreadable"
                )))
            }
        };
        if token.is_empty() {
            return Err(VaultError::Decryption(format!(
                "Vault data file '{label}' is empty"
            )));
        }
        let decrypted =
            crypto::decrypt_payload(&self.master_password, salt, &token).map_err(|_| {
                VaultError::Decryption(format!("Could not decrypt vault data file '{label}'"))
            })?;
        let text = String::from_utf8(decrypted).map_err(|_| {
            VaultError::Decryption(format!("Decrypted vault data file '{label}' is malformed"))
        })?;
        let payload: Value = serde_json::from_str(&text).map_err(|_| {
            VaultError::Decryption(format!("Decrypted vault data file '{label}' is malformed"))
        })?;
        if !payload.is_object() {
            return Err(VaultError::Decryption(format!(
                "Decrypted vault data file '{label}' is malformed"
            )));
        }
        Ok(Some(payload))
    }
}

fn file_label(path: &Path) -> String {
    path.file_name()
        .map(|name| name.to_string_lossy().into_owned())
        .unwrap_or_else(|| path.display().to_string())
}

fn read_master_record(paths: &VaultPaths) -> Result<Map<String, Value>, VaultError> {
    let path = paths.master_file();
    let bytes = fs::read(&path).map_err(|exc| {
        if exc.kind() == std::io::ErrorKind::NotFound {
            VaultError::Corrupt(MASTER_FILE_MISSING.into())
        } else {
            VaultError::Corrupt(MASTER_FILE_UNREADABLE.into())
        }
    })?;
    let text =
        String::from_utf8(bytes).map_err(|_| VaultError::Corrupt(MASTER_FILE_UNREADABLE.into()))?;
    let value: Value = serde_json::from_str(&text)
        .map_err(|_| VaultError::Corrupt(MASTER_FILE_UNREADABLE.into()))?;
    match value {
        Value::Object(record) => Ok(record),
        _ => Err(VaultError::Corrupt(MASTER_FILE_MALFORMED.into())),
    }
}

fn normalize_credentials(
    payload: Option<&Value>,
    label: &str,
) -> Result<IndexMap<String, Credential>, VaultError> {
    let mut normalized = IndexMap::new();
    let Some(payload) = payload else {
        return Ok(normalized);
    };
    let map = payload.as_object().ok_or_else(|| {
        VaultError::Decryption(format!("Decrypted vault data file '{label}' is malformed"))
    })?;
    let entries = match map.get("credentials") {
        Some(Value::Object(inner)) => inner,
        Some(_) => {
            return Err(VaultError::Decryption(format!(
                "Decrypted vault data file '{label}' is malformed"
            )))
        }
        None => map,
    };

    for (key, value) in entries {
        let credential = match value {
            Value::String(password) => Credential {
                service: key.clone(),
                username: String::new(),
                password: password.clone(),
            },
            Value::Object(fields) => {
                let service = string_field(fields, "service", key, label)?;
                let username = string_field(fields, "username", "", label)?;
                let password = string_field(fields, "password", "", label)?;
                Credential {
                    service,
                    username,
                    password,
                }
            }
            _ => {
                return Err(VaultError::Decryption(format!(
                    "Decrypted vault data file '{label}' is malformed"
                )))
            }
        };
        normalized.insert(key.clone(), credential);
    }
    Ok(normalized)
}

fn string_field(
    fields: &Map<String, Value>,
    name: &str,
    default: &str,
    label: &str,
) -> Result<String, VaultError> {
    match fields.get(name) {
        None => Ok(default.to_string()),
        Some(Value::String(value)) => Ok(value.clone()),
        Some(_) => Err(VaultError::Decryption(format!(
            "Decrypted vault data file '{label}' is malformed"
        ))),
    }
}

fn extract_order(
    payload: Option<&Value>,
    credentials: &IndexMap<String, Credential>,
) -> Vec<String> {
    let mut requested: Vec<String> = Vec::new();
    if let Some(Value::Object(map)) = payload {
        if let Some(Value::Array(items)) = map.get("order") {
            requested = items
                .iter()
                .filter_map(Value::as_str)
                .map(str::to_owned)
                .collect();
        }
    }
    let mut order: Vec<String> = requested
        .into_iter()
        .filter(|service| credentials.contains_key(service))
        .collect();
    for service in credentials.keys() {
        if !order.contains(service) {
            order.push(service.clone());
        }
    }
    order
}

fn build_order(order: &[String], credentials: &IndexMap<String, Credential>) -> Vec<String> {
    let mut ordered: Vec<String> = order
        .iter()
        .filter(|service| credentials.contains_key(service.as_str()))
        .cloned()
        .collect();
    for service in credentials.keys() {
        if !ordered.contains(service) {
            ordered.push(service.clone());
        }
    }
    ordered
}

fn duplicate_key(service: &str, username: &str, existing: &IndexMap<String, Credential>) -> String {
    let suffix = if username.is_empty() {
        "no username"
    } else {
        username
    };
    let mut key = format!("{service} ({suffix})");
    let mut counter = 2;
    while existing.contains_key(&key) {
        key = format!("{service} ({suffix} {counter})");
        counter += 1;
    }
    key
}

fn save_password_in_state(
    state: &mut CollectionState,
    service: &str,
    password: &str,
    username: &str,
) {
    let mut key = service.to_string();
    if state.credentials.contains_key(&key) {
        key = duplicate_key(service, username, &state.credentials);
    }
    state
        .credentials
        .insert(key.clone(), Credential::new(service, username, password));
    if !state.order.contains(&key) {
        state.order.push(key);
    }
}

fn update_password_in_state(
    state: &mut CollectionState,
    old_service: &str,
    service: &str,
    password: &str,
    username: &str,
) -> Option<String> {
    if !state.credentials.contains_key(old_service) {
        return None;
    }
    for (key, credential) in &state.credentials {
        if key == old_service {
            continue;
        }
        if credential.service == service && credential.username.trim() == username {
            return None;
        }
    }
    let old_record = state.credentials.shift_remove(old_service)?;
    let mut new_key = old_service.to_string();
    if service != old_record.service {
        new_key = service.to_string();
    } else if username != old_record.username {
        let suffix = if username.is_empty() {
            "no username"
        } else {
            username
        };
        new_key = format!("{service} ({suffix})");
    }
    while state.credentials.contains_key(&new_key) {
        new_key = duplicate_key(service, username, &state.credentials);
    }
    state.credentials.insert(
        new_key.clone(),
        Credential::new(service, username, password),
    );
    if let Some(index) = state.order.iter().position(|item| item == old_service) {
        state.order[index] = new_key.clone();
    } else if !state.order.contains(&new_key) {
        state.order.push(new_key.clone());
    }
    Some(new_key)
}

fn delete_password_in_state(state: &mut CollectionState, service: &str) -> bool {
    if state.credentials.shift_remove(service).is_none() {
        return false;
    }
    state.order.retain(|item| item != service);
    true
}

pub fn default_data_dir() -> Result<PathBuf, VaultError> {
    crate::paths::resolve_data_dir()
}
