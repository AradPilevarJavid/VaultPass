"""Menu behavior mixin."""

from ..ui_theme import GREEN, RED, YELLOW, MASTER_PASSWORD_MIN_LENGTH
from ..vault import Vault


class AuthMenuMixin:
    def do_login(self):
        pwd = self.master_input.get_text()
        if Vault.is_master_created():
            self.vault = Vault.login(pwd)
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
        self.vault = Vault.create(pwd)
        self.master_input.clear()
        self.confirm_input.clear()
        self.set_message("Vault created successfully", GREEN)
        self.goto("MAIN")
