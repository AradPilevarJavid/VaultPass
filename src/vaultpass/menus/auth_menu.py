"""Menu behavior mixin."""

from ..ui_theme import GREEN, RED, YELLOW, MASTER_PASSWORD_MIN_LENGTH
from ..vault import Vault, VaultError


class AuthMenuMixin:
    def do_login(self):
        pwd = self.master_input.get_text()
        if Vault.is_master_created():
            try:
                self.vault = Vault.login(pwd)
            except VaultError:
                self.vault = None
                self.set_message("Vault files are unreadable; nothing was modified", RED)
                return
            if self.vault:
                self.goto("MAIN")
                self.master_input.clear()
                self.set_message("Login successful", GREEN)
            else:
                self.set_message("Wrong master password", RED)
        else:
            self.set_message("No vault found. Create one.", YELLOW)

    def do_setup(self):
        pwd = self.master_input.get_text()
        confirm = self.confirm_input.get_text()
        if len(pwd) < MASTER_PASSWORD_MIN_LENGTH:
            self.set_message(
                f"Master password must be at least {MASTER_PASSWORD_MIN_LENGTH} characters",
                RED,
            )
            return
        if pwd != confirm:
            self.set_message("Passwords do not match", RED)
            return
        try:
            self.vault = Vault.create(pwd)
        except VaultError:
            self.set_message(
                "Vault files already exist or are unreadable; refusing to overwrite",
                RED,
            )
            return
        self.master_input.clear()
        self.confirm_input.clear()
        self.set_message("Vault created successfully", GREEN)
        self.goto("MAIN")
