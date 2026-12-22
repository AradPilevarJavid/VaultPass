"""Backward-compatible imports for the old ``core`` module."""

try:
    from .vaultpass.passwords import check_passwd_strength, generate_passwd
    from .vaultpass.vault import Vault, get_data_dir, hash_password
except ImportError:
    from vaultpass.passwords import check_passwd_strength, generate_passwd
    from vaultpass.vault import Vault, get_data_dir, hash_password

__all__ = [
    "Vault",
    "check_passwd_strength",
    "generate_passwd",
    "get_data_dir",
    "hash_password",
]
