use thiserror::Error;

/// Typed vault persistence errors. Every failure category is fail-closed:
/// callers must not proceed with writes after any of these errors.
#[derive(Debug, Clone, PartialEq, Eq, Error)]
pub enum VaultError {
    #[error("vault metadata or legacy data is unreadable or malformed: {0}")]
    Corrupt(String),
    #[error("vault data could not be decrypted: {0}")]
    Decryption(String),
    #[error("vault files already exist; refusing to overwrite them")]
    AlreadyExists,
    #[error("vault write failed: {0}")]
    Write(String),
    #[error("vault configuration error: {0}")]
    Config(String),
    #[error("cryptographic operation failed: {0}")]
    Crypto(String),
}
