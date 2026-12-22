use std::io::Write;
use std::path::Path;

use crate::error::VaultError;

/// Write bytes atomically: create a temporary file in the destination
/// directory, force `0600` permissions on Unix, fsync it, then atomically
/// replace the destination.
pub fn atomic_write(path: &Path, data: &[u8]) -> Result<(), VaultError> {
    let parent = path
        .parent()
        .ok_or_else(|| VaultError::Write("vault file path has no parent directory".into()))?;
    let mut tmp = tempfile::NamedTempFile::new_in(parent).map_err(|exc| {
        VaultError::Write(format!("could not create temporary vault file: {exc}"))
    })?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        tmp.as_file()
            .set_permissions(std::fs::Permissions::from_mode(0o600))
            .map_err(|exc| {
                VaultError::Write(format!("could not secure temporary vault file: {exc}"))
            })?;
    }
    tmp.write_all(data)
        .map_err(|exc| VaultError::Write(format!("could not write vault file: {exc}")))?;
    tmp.as_file_mut()
        .sync_all()
        .map_err(|exc| VaultError::Write(format!("could not flush vault file: {exc}")))?;
    tmp.persist(path).map_err(|err| {
        if err.error.kind() == std::io::ErrorKind::AlreadyExists {
            VaultError::AlreadyExists
        } else {
            VaultError::Write(format!("could not replace vault file: {}", err.error))
        }
    })?;
    Ok(())
}

/// Create a new file atomically and refuse to overwrite an existing path.
pub fn atomic_write_new(path: &Path, data: &[u8]) -> Result<(), VaultError> {
    let parent = path
        .parent()
        .ok_or_else(|| VaultError::Write("vault file path has no parent directory".into()))?;
    let mut tmp = tempfile::NamedTempFile::new_in(parent).map_err(|exc| {
        VaultError::Write(format!("could not create temporary vault file: {exc}"))
    })?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        tmp.as_file()
            .set_permissions(std::fs::Permissions::from_mode(0o600))
            .map_err(|exc| {
                VaultError::Write(format!("could not secure temporary vault file: {exc}"))
            })?;
    }
    tmp.write_all(data)
        .map_err(|exc| VaultError::Write(format!("could not write vault file: {exc}")))?;
    tmp.as_file_mut()
        .sync_all()
        .map_err(|exc| VaultError::Write(format!("could not flush vault file: {exc}")))?;
    tmp.persist_noclobber(path).map_err(|err| {
        if err.error.kind() == std::io::ErrorKind::AlreadyExists {
            VaultError::AlreadyExists
        } else {
            VaultError::Write(format!("could not write vault file: {}", err.error))
        }
    })?;
    Ok(())
}
