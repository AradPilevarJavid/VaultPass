#![cfg(unix)]

use std::fs;
use std::os::unix::fs::PermissionsExt;

use vault_core::{Vault, VaultPaths};

struct UmaskGuard(libc::mode_t);

impl UmaskGuard {
    fn set(mask: libc::mode_t) -> Self {
        Self(unsafe { libc::umask(mask) })
    }
}

impl Drop for UmaskGuard {
    fn drop(&mut self) {
        unsafe {
            libc::umask(self.0);
        }
    }
}

#[test]
fn vault_permissions_ignore_process_umask() {
    let _guard = UmaskGuard::set(0);
    let tmp = tempfile::tempdir().unwrap();
    let data = tmp.path().join("vault");
    let paths = VaultPaths::new(&data);
    let vault = Vault::create(&paths, "synthetic-master-password").unwrap();
    vault
        .save_password("example.com", "synthetic-pw", "ada")
        .unwrap();
    vault
        .save_imported_password("imported.example", "synthetic-imported", "bob")
        .unwrap();

    assert_eq!(
        fs::metadata(&data).unwrap().permissions().mode() & 0o777,
        0o700
    );
    for path in [
        paths.master_file(),
        paths.passwords_file(),
        paths.imported_passwords_file(),
    ] {
        assert_eq!(
            fs::metadata(path).unwrap().permissions().mode() & 0o777,
            0o600
        );
    }
}
