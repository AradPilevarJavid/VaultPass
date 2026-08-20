"""VaultPass password manager."""

from .passwords import check_passwd_strength, generate_passwd
from .vault import Vault

__all__ = ["Vault", "check_passwd_strength", "generate_passwd"]
