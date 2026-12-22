use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use thiserror::Error;
use unicode_casefold::UnicodeCaseFold;
use url::Url;

use crate::crypto;
use crate::vault::Vault;

#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum CsvImportError {
    #[error("CSV file not found: {0}")]
    NotFound(String),
    #[error("Could not read CSV: {0}")]
    Read(String),
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportRecord {
    pub service: String,
    pub url: String,
    pub username: String,
    pub password: String,
    pub browser: String,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportResult {
    pub imported: usize,
    pub duplicates: usize,
    pub invalid: usize,
    pub errors: Vec<String>,
    pub entries: Vec<ImportRecord>,
}

impl ImportResult {
    pub fn total(&self) -> usize {
        self.imported + self.duplicates + self.invalid
    }
}

pub fn default_csv_path() -> PathBuf {
    let home = std::env::var_os("HOME")
        .map(PathBuf::from)
        .or_else(|| std::env::var_os("USERPROFILE").map(PathBuf::from))
        .unwrap_or_else(|| PathBuf::from("."));
    home.join("Downloads")
        .join("vaultpass-browser-passwords.csv")
}

fn folded(value: &str) -> String {
    value.chars().case_fold().collect()
}

fn key(service: &str, username: &str) -> (String, String) {
    (folded(service.trim()), folded(username.trim()))
}

fn service_for(url: &str, name: &str) -> String {
    let trimmed_name = name.trim();
    if !trimmed_name.is_empty() {
        return trimmed_name.to_string();
    }
    let trimmed_url = url.trim();
    let candidate = if trimmed_url.contains("://") {
        trimmed_url.to_string()
    } else {
        format!("https://{trimmed_url}")
    };
    if let Ok(parsed) = Url::parse(&candidate) {
        if let Some(host) = parsed.host_str() {
            if !host.is_empty() {
                return host.to_string();
            }
        }
    }
    if trimmed_url.is_empty() {
        "Imported password".to_string()
    } else {
        trimmed_url.to_string()
    }
}

/// Parse a Chrome or Firefox CSV export into normalized records. UTF-8 BOM
/// headers are stripped; column names are matched case-insensitively.
pub fn parse_csv(
    path: impl AsRef<Path>,
    browser: Option<&str>,
) -> Result<Vec<ImportRecord>, CsvImportError> {
    let path = path.as_ref();
    let bytes = fs::read(path).map_err(|exc| {
        if exc.kind() == std::io::ErrorKind::NotFound {
            CsvImportError::NotFound(path.display().to_string())
        } else {
            CsvImportError::Read(exc.to_string())
        }
    })?;
    let bytes = bytes.strip_prefix(&[0xEF, 0xBB, 0xBF]).unwrap_or(&bytes);
    let text = std::str::from_utf8(bytes).map_err(|exc| CsvImportError::Read(exc.to_string()))?;

    let mut reader = csv::ReaderBuilder::new()
        .has_headers(true)
        .flexible(true)
        .from_reader(text.as_bytes());
    let headers_record = reader
        .headers()
        .map_err(|exc| CsvImportError::Read(exc.to_string()))?;
    if headers_record.is_empty() {
        return Ok(Vec::new());
    }
    let headers: Vec<String> = headers_record
        .iter()
        .map(|header| header.trim().to_lowercase())
        .collect();

    let browser_name = browser
        .map(|value| value.trim().to_lowercase())
        .unwrap_or_default();
    let mut records = Vec::new();
    for record in reader.records() {
        let record = record.map_err(|exc| CsvImportError::Read(exc.to_string()))?;
        let mut lookup: HashMap<String, String> = HashMap::new();
        for (index, header) in headers.iter().enumerate() {
            let value = record.get(index).map(str::trim).unwrap_or("").to_string();
            lookup.insert(header.clone(), value);
        }
        let value = |names: &[&str]| -> String {
            for name in names {
                if let Some(found) = lookup.get(*name) {
                    return found.clone();
                }
            }
            String::new()
        };
        let url = value(&["url", "origin", "formactionorigin", "login_uri"]);
        let username = value(&["username", "username_value", "login"]);
        let password = value(&["password", "password_value", "password"]);
        let name = value(&["name", "title", "service"]);
        let service = service_for(&url, &name);
        records.push(ImportRecord {
            service,
            url,
            username,
            password,
            browser: browser_name.clone(),
        });
    }
    Ok(records)
}

fn existing_keys(vault: &Vault) -> Result<HashSet<(String, String)>, crate::VaultError> {
    let credentials = vault.load_imported_credentials()?;
    Ok(credentials
        .into_iter()
        .map(|(service, credential)| {
            let effective_service = if credential.service.is_empty() {
                service
            } else {
                credential.service
            };
            key(&effective_service, &credential.username)
        })
        .collect())
}

/// Import normalized records into the vault's separate imported collection.
pub fn import_records(vault: &Vault, records: &[ImportRecord]) -> ImportResult {
    let mut result = ImportResult::default();
    let mut existing = match existing_keys(vault) {
        Ok(keys) => keys,
        Err(exc) => {
            result.errors.push(format!("Could not read vault: {exc}"));
            return result;
        }
    };
    for record in records {
        let service = record.service.trim().to_string();
        let username = record.username.trim().to_string();
        let password = record.password.clone();
        if service.is_empty() || password.is_empty() {
            result.invalid += 1;
            continue;
        }
        let item_key = key(&service, &username);
        if existing.contains(&item_key) {
            result.duplicates += 1;
            continue;
        }
        match vault.save_imported_password(&service, &password, &username) {
            Ok(()) => {
                existing.insert(item_key);
                result.imported += 1;
                result.entries.push(record.clone());
            }
            Err(exc) => result.errors.push(format!("{service}: {exc}")),
        }
    }
    result
}

/// Parse a CSV export and import new records into the vault's imported
/// collection with duplicate and invalid-row reporting.
pub fn import_csv(vault: &Vault, path: impl AsRef<Path>, browser: Option<&str>) -> ImportResult {
    match parse_csv(path, browser) {
        Ok(records) => import_records(vault, &records),
        Err(exc) => ImportResult {
            errors: vec![exc.to_string()],
            ..ImportResult::default()
        },
    }
}

/// Return a SHA-256 hex content signature for detecting changed CSV exports.
pub fn file_signature(path: impl AsRef<Path>) -> Option<String> {
    let mut file = fs::File::open(path).ok()?;
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 1024 * 1024];
    loop {
        let read = file.read(&mut buffer).ok()?;
        if read == 0 {
            break;
        }
        hasher.update(&buffer[..read]);
    }
    Some(crypto::hex_encode(&hasher.finalize()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn service_selection_matches_reference_rules() {
        assert_eq!(service_for("https://github.com/login", ""), "github.com");
        assert_eq!(
            service_for("https://github.com/login", " GitHub "),
            "GitHub"
        );
        assert_eq!(service_for("not a url", ""), "not a url");
        assert_eq!(service_for("", ""), "Imported password");
    }

    #[test]
    fn casefold_matches_python_semantics() {
        assert_eq!(folded("Straße"), "strasse");
        assert_eq!(folded("STRASSE"), "strasse");
        assert_eq!(folded("İstanbul"), folded("i\u{307}stanbul"));
    }
}
