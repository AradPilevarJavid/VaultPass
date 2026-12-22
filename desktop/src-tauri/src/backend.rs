use std::fmt;
use std::sync::{Mutex, MutexGuard};

use serde::{Deserialize, Serialize};
use vault_core::{
    check_password_strength, default_csv_path, generate_password, import_csv, service_url,
    Credential, ImportResult, PasswordOptions, Vault, VaultError, VaultPaths,
};
use zeroize::Zeroizing;

const UNLOCKED_REQUIRED: &str = "Vault is locked. Unlock it to continue.";
const SESSION_UNAVAILABLE: &str = "Vault session is unavailable.";

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ApiError {
    pub code: String,
    pub message: String,
}

impl ApiError {
    pub fn new(code: impl Into<String>, message: impl Into<String>) -> Self {
        Self {
            code: code.into(),
            message: message.into(),
        }
    }

    fn validation(message: impl Into<String>) -> Self {
        Self::new("VALIDATION", message)
    }

    fn locked() -> Self {
        Self::new("LOCKED", UNLOCKED_REQUIRED)
    }
}

impl fmt::Display for ApiError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.message)
    }
}

impl std::error::Error for ApiError {}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct VaultStatus {
    pub vault_exists: bool,
    pub unlocked: bool,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CredentialSummary {
    pub key: String,
    pub service: String,
    pub username: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct CredentialDetail {
    pub key: String,
    pub service: String,
    pub username: String,
    pub password: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct GeneratedPassword {
    pub password: String,
    pub strength: i32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Scope {
    Manual,
    Imported,
}

impl Scope {
    pub fn parse(value: &str) -> Result<Self, ApiError> {
        match value {
            "manual" => Ok(Self::Manual),
            "imported" => Ok(Self::Imported),
            _ => Err(ApiError::validation("Unknown credential collection.")),
        }
    }

    fn is_imported(self) -> bool {
        matches!(self, Self::Imported)
    }

    fn load(self, vault: &Vault) -> Result<indexmap::IndexMap<String, Credential>, VaultError> {
        if self.is_imported() {
            vault.load_imported_credentials()
        } else {
            vault.load_credentials()
        }
    }

    fn load_order(self, vault: &Vault) -> Result<Vec<String>, VaultError> {
        if self.is_imported() {
            vault.load_imported_order()
        } else {
            vault.load_order()
        }
    }

    fn save(
        self,
        vault: &Vault,
        service: &str,
        password: &str,
        username: &str,
    ) -> Result<(), VaultError> {
        if self.is_imported() {
            vault.save_imported_password(service, password, username)
        } else {
            vault.save_password(service, password, username)
        }
    }

    fn update(
        self,
        vault: &Vault,
        old_key: &str,
        service: &str,
        password: &str,
        username: &str,
    ) -> Result<Option<String>, VaultError> {
        if self.is_imported() {
            vault.update_imported_password(old_key, service, password, username)
        } else {
            vault.update_password(old_key, service, password, username)
        }
    }

    fn delete(self, vault: &Vault, key: &str) -> Result<bool, VaultError> {
        if self.is_imported() {
            vault.delete_imported_password(key)
        } else {
            vault.delete_password(key)
        }
    }

    fn save_order(self, vault: &Vault, order: &[String]) -> Result<(), VaultError> {
        if self.is_imported() {
            vault.save_imported_order(order)
        } else {
            vault.save_order(order)
        }
    }

    fn unreadable_prefix(self) -> &'static str {
        if self.is_imported() {
            "Imported vault data is unreadable"
        } else {
            "Vault data is unreadable"
        }
    }
}

fn summary_for(key: String, credential: &Credential) -> CredentialSummary {
    let service = if credential.service.is_empty() {
        key.clone()
    } else {
        credential.service.clone()
    };
    CredentialSummary {
        key,
        service,
        username: credential.username.clone(),
    }
}

pub struct AppBackend {
    paths: VaultPaths,
    session: Mutex<Option<Vault>>,
}

impl AppBackend {
    pub fn new(paths: VaultPaths) -> Self {
        Self {
            paths,
            session: Mutex::new(None),
        }
    }

    fn lock_session(&self) -> Result<MutexGuard<'_, Option<Vault>>, ApiError> {
        self.session
            .lock()
            .map_err(|_| ApiError::new("INTERNAL", SESSION_UNAVAILABLE))
    }

    fn with_vault<T>(
        &self,
        unreadable_message: &str,
        action: impl FnOnce(&Vault) -> Result<T, VaultError>,
    ) -> Result<T, ApiError> {
        let guard = self.lock_session()?;
        let vault = guard.as_ref().ok_or_else(ApiError::locked)?;
        action(vault).map_err(|_| ApiError::new("VAULT_UNREADABLE", unreadable_message))
    }

    pub fn status(&self) -> Result<VaultStatus, ApiError> {
        let guard = self.lock_session()?;
        Ok(VaultStatus {
            vault_exists: Vault::is_master_created(&self.paths),
            unlocked: guard.is_some(),
        })
    }

    pub fn create_vault(&self, master_password: &str) -> Result<VaultStatus, ApiError> {
        let length = master_password.chars().count();
        if length < 4 {
            return Err(ApiError::validation(format!(
                "Master password must be at least {min} characters",
                min = 4
            )));
        }
        if length > 128 {
            return Err(ApiError::validation(
                "Master password must be at most 128 characters",
            ));
        }
        let mut guard = self.lock_session()?;
        let vault = Vault::create(&self.paths, master_password).map_err(|error| match error {
            VaultError::AlreadyExists => ApiError::new(
                "ALREADY_EXISTS",
                "Vault files already exist or are unreadable; refusing to overwrite",
            ),
            _ => ApiError::new(
                "CREATE_FAILED",
                "Vault files already exist or are unreadable; refusing to overwrite",
            ),
        })?;
        *guard = Some(vault);
        Ok(VaultStatus {
            vault_exists: true,
            unlocked: true,
        })
    }

    pub fn unlock_vault(&self, master_password: &str) -> Result<bool, ApiError> {
        let mut guard = self.lock_session()?;
        if !Vault::is_master_created(&self.paths) {
            *guard = None;
            return Err(ApiError::new("NO_VAULT", "No vault found. Create one."));
        }
        match Vault::login(&self.paths, master_password) {
            Ok(Some(vault)) => {
                *guard = Some(vault);
                Ok(true)
            }
            Ok(None) => {
                *guard = None;
                Ok(false)
            }
            Err(_) => {
                *guard = None;
                Err(ApiError::new(
                    "VAULT_UNREADABLE",
                    "Vault files are unreadable; nothing was modified",
                ))
            }
        }
    }

    pub fn lock_vault(&self) -> Result<(), ApiError> {
        let mut guard = self.lock_session()?;
        *guard = None;
        Ok(())
    }

    pub fn list_credentials(&self, scope: Scope) -> Result<Vec<CredentialSummary>, ApiError> {
        let message = format!("{}; changes are disabled", scope.unreadable_prefix());
        self.with_vault(&message, |vault| {
            let credentials = scope.load(vault)?;
            let order = scope.load_order(vault)?;
            let mut items = Vec::with_capacity(credentials.len());
            let mut seen = std::collections::HashSet::new();
            for key in order {
                if let Some(credential) = credentials.get(&key) {
                    seen.insert(key.clone());
                    items.push(summary_for(key, credential));
                }
            }
            for (key, credential) in &credentials {
                if !seen.contains(key) {
                    items.push(summary_for(key.clone(), credential));
                }
            }
            Ok(items)
        })
    }

    pub fn get_credential(&self, scope: Scope, key: &str) -> Result<CredentialDetail, ApiError> {
        let message = format!("{}; could not load account", scope.unreadable_prefix());
        let credentials = self.with_vault(&message, |vault| scope.load(vault))?;
        let credential = credentials
            .get(key)
            .ok_or_else(|| ApiError::new("NOT_FOUND", "Account not found"))?;
        let service = if credential.service.is_empty() {
            key.to_string()
        } else {
            credential.service.clone()
        };
        Ok(CredentialDetail {
            key: key.to_string(),
            service,
            username: credential.username.clone(),
            password: credential.password.clone(),
        })
    }

    pub fn save_credential(
        &self,
        scope: Scope,
        service: &str,
        username: &str,
        password: &str,
    ) -> Result<(), ApiError> {
        let service = service.trim();
        let username = username.trim();
        if service.is_empty() || password.is_empty() {
            return Err(ApiError::validation("Service and password are required"));
        }
        let message = format!("{}; nothing was saved", scope.unreadable_prefix());
        self.with_vault(&message, |vault| {
            scope.save(vault, service, password, username)
        })
    }

    pub fn save_new_credential(
        &self,
        scope: Scope,
        service: &str,
        username: &str,
        password: &str,
    ) -> Result<CredentialSummary, ApiError> {
        let service = service.trim();
        let username = username.trim();
        if service.is_empty() || password.is_empty() {
            return Err(ApiError::validation("Service and password are required"));
        }
        let unreadable = format!("{}; nothing was saved", scope.unreadable_prefix());
        let guard = self.lock_session()?;
        let vault = guard.as_ref().ok_or_else(ApiError::locked)?;
        let credentials = scope
            .load(vault)
            .map_err(|_| ApiError::new("VAULT_UNREADABLE", &unreadable))?;
        let duplicate = credentials.iter().any(|(key, credential)| {
            let effective_service = if credential.service.is_empty() {
                key.as_str()
            } else {
                credential.service.as_str()
            };
            effective_service.trim() == service && credential.username.trim() == username
        });
        if duplicate {
            return Err(ApiError::new(
                "DUPLICATE",
                "That service and username already exist",
            ));
        }
        scope
            .save(vault, service, password, username)
            .map_err(|_| ApiError::new("VAULT_UNREADABLE", &unreadable))?;
        let saved = scope
            .load(vault)
            .map_err(|_| ApiError::new("VAULT_UNREADABLE", &unreadable))?;
        let (key, credential) = saved
            .iter()
            .find(|(key, credential)| {
                let effective_service = if credential.service.is_empty() {
                    key.as_str()
                } else {
                    credential.service.as_str()
                };
                effective_service.trim() == service && credential.username.trim() == username
            })
            .ok_or_else(|| ApiError::new("WRITE_FAILED", "Could not save account"))?;
        Ok(summary_for(key.clone(), credential))
    }

    pub fn update_credential(
        &self,
        scope: Scope,
        old_key: &str,
        service: &str,
        username: &str,
        password: &str,
    ) -> Result<Option<String>, ApiError> {
        let service = service.trim();
        let username = username.trim();
        if service.is_empty() || password.is_empty() {
            return Err(ApiError::validation("Service and password are required"));
        }
        let message = format!("{}; nothing was changed", scope.unreadable_prefix());
        self.with_vault(&message, |vault| {
            scope.update(vault, old_key, service, password, username)
        })
    }

    pub fn delete_credential(&self, scope: Scope, key: &str) -> Result<bool, ApiError> {
        let message = format!("{}; nothing was deleted", scope.unreadable_prefix());
        self.with_vault(&message, |vault| scope.delete(vault, key))
    }

    pub fn reorder_credentials(&self, scope: Scope, order: &[String]) -> Result<(), ApiError> {
        let message = if scope.is_imported() {
            "Could not save imported password order"
        } else {
            "Could not save password order"
        };
        self.with_vault(message, |vault| scope.save_order(vault, order))
    }

    pub fn password_for_copy(
        &self,
        scope: Scope,
        key: &str,
    ) -> Result<Zeroizing<String>, ApiError> {
        let credentials = self.with_vault(
            &format!("{}; nothing was copied", scope.unreadable_prefix()),
            |vault| scope.load(vault),
        )?;
        credentials
            .get(key)
            .map(|credential| Zeroizing::new(credential.password.clone()))
            .ok_or_else(|| ApiError::new("NOT_FOUND", "Account not found"))
    }

    pub fn service_for_open(&self, scope: Scope, key: &str) -> Result<String, ApiError> {
        let credentials = self.with_vault(
            &format!("{}; changes are disabled", scope.unreadable_prefix()),
            |vault| scope.load(vault),
        )?;
        let credential = credentials
            .get(key)
            .ok_or_else(|| ApiError::new("NOT_FOUND", "Account not found"))?;
        Ok(if credential.service.is_empty() {
            key.to_string()
        } else {
            credential.service.clone()
        })
    }

    pub fn open_service(&self, scope: Scope, key: &str) -> Result<String, ApiError> {
        let service = self.service_for_open(scope, key)?;
        service_url(&service).ok_or_else(|| {
            ApiError::new(
                "INVALID_URL",
                "This service does not contain a website address",
            )
        })
    }

    pub fn generate_password_static(
        length: usize,
        options: PasswordOptions,
    ) -> Result<GeneratedPassword, ApiError> {
        if !(4..=128).contains(&length) {
            return Err(ApiError::validation(
                "Password length must be between 4 and 128",
            ));
        }
        let password = generate_password(length, options);
        let strength = check_password_strength(&password)
            .map_err(|_| ApiError::new("INTERNAL", "Could not evaluate password strength"))?;
        Ok(GeneratedPassword { password, strength })
    }

    pub fn import_csv(&self, path: &str, browser: &str) -> Result<ImportResult, ApiError> {
        let path = path.trim();
        let resolved;
        let path = if path.is_empty() {
            resolved = default_csv_path();
            resolved.as_path()
        } else {
            std::path::Path::new(path)
        };
        let browser = browser.trim().to_lowercase();
        let browser = if browser.is_empty() {
            None
        } else {
            Some(browser.as_str())
        };
        let guard = self.lock_session()?;
        let vault = guard.as_ref().ok_or_else(ApiError::locked)?;
        Ok(import_csv(vault, path, browser))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;
    use tempfile::TempDir;

    fn backend() -> (TempDir, AppBackend) {
        let temp = tempfile::tempdir().unwrap();
        let paths = VaultPaths::new(temp.path().join("vault"));
        let backend = AppBackend::new(paths);
        (temp, backend)
    }

    #[test]
    fn create_unlock_lock_flow_is_fail_closed() {
        let (_temp, backend) = backend();
        assert!(!backend.status().unwrap().vault_exists);
        assert_eq!(
            backend.unlock_vault("synthetic-master").unwrap_err().code,
            "NO_VAULT"
        );
        assert_eq!(
            backend.create_vault("abc").unwrap_err().message,
            "Master password must be at least 4 characters"
        );
        let status = backend.create_vault("synthetic-master").unwrap();
        assert!(status.vault_exists && status.unlocked);
        assert_eq!(
            backend.create_vault("other-master").unwrap_err().code,
            "ALREADY_EXISTS"
        );
        backend.lock_vault().unwrap();
        assert!(!backend.status().unwrap().unlocked);
        assert!(!backend.unlock_vault("wrong-master").unwrap());
        assert!(backend.unlock_vault("synthetic-master").unwrap());
        assert!(backend.status().unwrap().unlocked);
    }

    #[test]
    fn lists_metadata_only_and_reads_detail_on_demand() {
        let (_temp, backend) = backend();
        backend.create_vault("synthetic-master").unwrap();
        backend
            .save_credential(Scope::Manual, " example.test ", " ada ", "secret-one")
            .unwrap();
        backend
            .save_credential(Scope::Manual, "example.test", "grace", "secret-two")
            .unwrap();

        let summaries = backend.list_credentials(Scope::Manual).unwrap();
        assert_eq!(summaries.len(), 2);
        let encoded = serde_json::to_value(&summaries).unwrap();
        let text = encoded.to_string();
        assert!(!text.contains("secret-one"));
        assert!(!text.contains("secret-two"));
        assert_eq!(summaries[0].key, "example.test");
        assert_eq!(summaries[1].username, "grace");

        let detail = backend
            .get_credential(Scope::Manual, "example.test")
            .unwrap();
        assert_eq!(detail.password, "secret-one");
        assert_eq!(
            backend
                .get_credential(Scope::Manual, "missing")
                .unwrap_err()
                .code,
            "NOT_FOUND"
        );
    }

    #[test]
    fn duplicate_rules_and_update_delete_reorder() {
        let (_temp, backend) = backend();
        backend.create_vault("synthetic-master").unwrap();
        backend
            .save_new_credential(Scope::Manual, "Mail", "ada", "secret-one")
            .unwrap();
        let duplicate = backend
            .save_new_credential(Scope::Manual, "Mail", "ada", "secret-two")
            .unwrap_err();
        assert_eq!(duplicate.code, "DUPLICATE");
        backend
            .save_credential(Scope::Manual, "Chat", "grace", "secret-three")
            .unwrap();

        let updated = backend
            .update_credential(Scope::Manual, "Mail", "Mailbox", "ada", "secret-four")
            .unwrap();
        assert_eq!(updated.as_deref(), Some("Mailbox"));
        assert_eq!(
            backend
                .update_credential(Scope::Manual, "Mailbox", "Chat", "grace", "x")
                .unwrap(),
            None
        );

        backend
            .reorder_credentials(Scope::Manual, &["Chat".into(), "Mailbox".into()])
            .unwrap();
        let ordered = backend.list_credentials(Scope::Manual).unwrap();
        assert_eq!(ordered[0].key, "Chat");
        assert_eq!(ordered[1].key, "Mailbox");

        assert!(backend.delete_credential(Scope::Manual, "Chat").unwrap());
        assert!(!backend.delete_credential(Scope::Manual, "Chat").unwrap());
        assert_eq!(
            backend
                .password_for_copy(Scope::Manual, "Mailbox")
                .unwrap()
                .as_str(),
            "secret-four"
        );
    }

    #[test]
    fn imported_collection_stays_separate_and_generator_matches() {
        let (temp, backend) = backend();
        backend.create_vault("synthetic-master").unwrap();
        let csv_path = temp.path().join("export.csv");
        std::fs::write(
            &csv_path,
            "name,url,username,password\nExample,https://example.test,ada,synthetic-csv-secret\n",
        )
        .unwrap();
        let result = backend
            .import_csv(csv_path.to_str().unwrap(), "chrome")
            .unwrap();
        assert_eq!(result.imported, 1);
        assert!(backend.list_credentials(Scope::Manual).unwrap().is_empty());
        let imported = backend.list_credentials(Scope::Imported).unwrap();
        assert_eq!(imported.len(), 1);
        assert_eq!(imported[0].service, "Example");

        let generated = AppBackend::generate_password_static(
            24,
            PasswordOptions {
                upper: false,
                lower: false,
                digits: true,
                punctuation: false,
            },
        )
        .unwrap();
        assert_eq!(generated.password.len(), 24);
        assert!(generated.password.chars().all(|ch| ch.is_ascii_digit()));
        assert!(generated.strength > 0);
    }

    #[test]
    fn service_url_rejects_non_web_targets_and_accepts_hosts() {
        let (_temp, backend) = backend();
        backend.create_vault("synthetic-master").unwrap();
        backend
            .save_credential(Scope::Manual, "example.com", "ada", "secret-one")
            .unwrap();
        assert_eq!(
            backend.open_service(Scope::Manual, "example.com").unwrap(),
            "https://example.com"
        );
        backend
            .save_credential(
                Scope::Manual,
                "javascript://example.com",
                "ada",
                "secret-two",
            )
            .unwrap();
        let key = backend.list_credentials(Scope::Manual).unwrap()[1]
            .key
            .clone();
        assert_eq!(
            backend.open_service(Scope::Manual, &key).unwrap_err().code,
            "INVALID_URL"
        );
    }

    #[test]
    fn unreadable_vault_files_do_not_load_as_empty_or_overwrite() {
        let (_temp, backend) = backend();
        backend.create_vault("synthetic-master").unwrap();
        backend
            .save_credential(Scope::Manual, "example.com", "ada", "secret-one")
            .unwrap();
        let password_path = backend.paths.passwords_file();
        let original = std::fs::read(&password_path).unwrap();
        std::fs::write(&password_path, b"not-a-valid-fernet-token").unwrap();

        let list_error = backend.list_credentials(Scope::Manual).unwrap_err();
        assert_eq!(list_error.code, "VAULT_UNREADABLE");
        let save_error = backend
            .save_credential(Scope::Manual, "new.example", "ada", "secret-two")
            .unwrap_err();
        assert_eq!(save_error.code, "VAULT_UNREADABLE");
        assert_eq!(
            std::fs::read(&password_path).unwrap(),
            b"not-a-valid-fernet-token"
        );
        assert_ne!(original, b"not-a-valid-fernet-token");

        let raw: Value =
            serde_json::from_slice(&std::fs::read(&password_path).unwrap()).unwrap_or(Value::Null);
        assert!(raw.is_null());
    }
}
