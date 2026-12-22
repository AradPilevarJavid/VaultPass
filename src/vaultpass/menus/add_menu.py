"""Menu behavior mixin."""

from ..ui_theme import GREEN, RED
from ..vault import VaultError


class AddMenuMixin:
    def do_add(self):
        service = self.add_service.get_text().strip()
        username = self.add_username.get_text().strip()
        password = self.add_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        try:
            self.vault.save_password(service, password, username)
        except VaultError:
            self.set_message("Vault data is unreadable; nothing was saved", RED)
            return
        self.add_service.clear()
        self.add_username.clear()
        self.add_password.clear()
        self.add_password.password = True
        self.add_show_pw_btn.text = "Show"
        self.set_message(f"Saved '{service}'", GREEN)
