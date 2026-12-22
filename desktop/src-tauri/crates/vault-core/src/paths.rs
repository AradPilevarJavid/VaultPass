use std::env;
use std::fs;
use std::path::{Path, PathBuf};

use crate::error::VaultError;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Platform {
    Windows,
    Unix,
}

/// Resolve the data directory for an explicit platform and environment values.
/// Windows uses `%APPDATA%\\VaultPass`; POSIX uses `~/.vaultpass`.
pub fn resolve_data_dir_for(
    platform: Platform,
    home: Option<&Path>,
    appdata: Option<&Path>,
) -> Result<PathBuf, VaultError> {
    match platform {
        Platform::Windows => appdata
            .map(|base| base.join("VaultPass"))
            .ok_or_else(|| VaultError::Config("APPDATA environment variable is not set".into())),
        Platform::Unix => home
            .map(|base| base.join(".vaultpass"))
            .ok_or_else(|| VaultError::Config("HOME environment variable is not set".into())),
    }
}

/// Resolve the current platform's VaultPass data directory.
pub fn resolve_data_dir() -> Result<PathBuf, VaultError> {
    #[cfg(windows)]
    {
        let appdata = env::var_os("APPDATA").map(PathBuf::from);
        resolve_data_dir_for(Platform::Windows, None, appdata.as_deref())
    }
    #[cfg(not(windows))]
    {
        let home = env::var_os("HOME").map(PathBuf::from);
        resolve_data_dir_for(Platform::Unix, home.as_deref(), None)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VaultPaths {
    data_dir: PathBuf,
}

impl VaultPaths {
    pub fn new(data_dir: impl Into<PathBuf>) -> Self {
        Self {
            data_dir: data_dir.into(),
        }
    }

    pub fn resolve_default() -> Result<Self, VaultError> {
        Ok(Self::new(resolve_data_dir()?))
    }

    pub fn data_dir(&self) -> &Path {
        &self.data_dir
    }

    pub fn master_file(&self) -> PathBuf {
        self.data_dir.join("master.json")
    }

    pub fn passwords_file(&self) -> PathBuf {
        self.data_dir.join("passwords.json")
    }

    pub fn imported_passwords_file(&self) -> PathBuf {
        self.data_dir.join("imported_passwords.json")
    }

    /// Ensure the data directory exists with restrictive Linux permissions
    /// (`0700`) independent of the process umask.
    pub fn ensure_data_dir(&self) -> Result<(), VaultError> {
        #[cfg(unix)]
        {
            use std::os::unix::fs::{DirBuilderExt, PermissionsExt};
            let mut builder = fs::DirBuilder::new();
            builder.recursive(true).mode(0o700);
            builder.create(&self.data_dir).map_err(|exc| {
                VaultError::Write(format!("could not create vault directory: {exc}"))
            })?;
            fs::set_permissions(&self.data_dir, fs::Permissions::from_mode(0o700)).map_err(
                |exc| VaultError::Write(format!("could not secure vault directory: {exc}")),
            )?;
        }
        #[cfg(not(unix))]
        {
            fs::create_dir_all(&self.data_dir).map_err(|exc| {
                VaultError::Write(format!("could not create vault directory: {exc}"))
            })?;
        }
        Ok(())
    }

    pub fn any_files_exist(&self) -> bool {
        self.master_file().exists()
            || self.passwords_file().exists()
            || self.imported_passwords_file().exists()
    }
}
