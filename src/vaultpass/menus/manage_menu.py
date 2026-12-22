"""Menu behavior mixin."""

import pyperclip

from ..links import open_service
from ..ui_theme import GREEN, RED, YELLOW
from ..vault import VaultError


class ManageMenuMixin:
    def refresh_delete_list(self):
        try:
            pwds = self.vault.load_credentials()
            self.del_all_items = self.vault.load_order()
            self.del_credentials = pwds
        except Exception:  # noqa: BLE001 - keep the UI usable if vault data is unreadable
            self.del_all_items = []
            self.del_credentials = {}
            self.set_message("Vault data is unreadable; changes are disabled", RED)
        self.del_search.clear()
        self.clear_manage_editor()
        self._del_last_query = ""
        self._apply_del_filter()

    def _apply_del_filter(self):
        query = self.del_search.get_text().strip().lower()
        if query:
            items = [
                service for service in self.del_all_items
                if query in self.del_credentials.get(service, {}).get("service", service).lower()
                or query in self.del_credentials.get(service, {}).get("username", "").lower()
            ]
        else:
            items = list(self.del_all_items)
        subtitles = {
            service: (
                f"Username: {self.del_credentials.get(service, {}).get('username', '') or '(none)'}"
            )
            for service in items
        }
        self.del_list.set_items(items, subtitles)
        self.clear_manage_editor()

    def reorder_saved_passwords(self, order):
        try:
            self.vault.save_order(order)
            self.del_all_items = self.vault.load_order()
            self.set_message("Password order saved", GREEN)
        except Exception:  # noqa: BLE001 - keep drag-and-drop usable if persistence fails
            self.set_message("Could not save password order", RED)

    def _open_service(self, service):
        opened, url = open_service(service)
        if url is None:
            self.set_message("This service does not contain a website address", YELLOW)
            return
        if opened:
            self.set_message(f"Opened {url}", GREEN)
        else:
            self.set_message("Could not open the website", RED)

    def open_saved_service(self, service):
        credential = self.del_credentials.get(service, {})
        self._open_service(credential.get("service", service))

    def open_imported_service(self, service):
        credential = self.import_del_credentials.get(service, {})
        self._open_service(credential.get("service", service))

    def clear_manage_editor(self):
        self._selected_service = None
        self.edit_service.clear()
        self.edit_username.clear()
        self.edit_password.clear()
        self.edit_password.password = True
        self.edit_show_pw_btn.text = "Show"

    def load_manage_editor(self, service):
        credential = self.del_credentials.get(service)
        if credential is None:
            return
        self._selected_service = service
        self.edit_service.text = credential.get("service", service)
        self.edit_username.text = credential.get("username", "")
        self.edit_password.text = credential.get("password", "")
        for field in (self.edit_service, self.edit_username, self.edit_password):
            field.cursor = len(field.text)
            field.active = False
            field.sel_anchor = None
        self.edit_password.password = True
        self.edit_show_pw_btn.text = "Show"

    def do_update(self):
        service = self.edit_service.get_text().strip()
        username = self.edit_username.get_text().strip()
        password = self.edit_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        try:
            if not self._selected_service:
                credentials = self.vault.load_credentials()
                duplicate = any(
                    credential.get("service", key).strip() == service
                    and credential.get("username", "").strip() == username
                    for key, credential in credentials.items()
                )
                if duplicate:
                    self.set_message("That service and username already exist", RED)
                    return
                self.vault.save_password(service, password, username)
                self.set_message(f"Saved '{service}'", GREEN)
                self.refresh_delete_list()
                saved_key = next(
                    (
                        key for key, credential in self.del_credentials.items()
                        if credential.get("service", key) == service
                        and credential.get("username", "").strip() == username
                    ),
                    service,
                )
                self._select_managed_service(saved_key)
                return
            updated_key = self.vault.update_password(
                self._selected_service, service, password, username
            )
        except VaultError:
            self.set_message("Vault data is unreadable; nothing was changed", RED)
            return
        if updated_key:
            self.set_message(f"Updated '{service}'", GREEN)
            self.refresh_delete_list()
            self._select_managed_service(updated_key)
        else:
            self.set_message("That service and username already exist", RED)

    def do_save_new(self):
        service = self.edit_service.get_text().strip()
        username = self.edit_username.get_text().strip()
        password = self.edit_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        try:
            credentials = self.vault.load_credentials()
            duplicate = any(
                credential.get("service", key).strip() == service
                and credential.get("username", "").strip() == username
                for key, credential in credentials.items()
            )
            if duplicate:
                self.set_message("That service and username already exist", RED)
                return
            self.vault.save_password(service, password, username)
        except VaultError:
            self.set_message("Vault data is unreadable; nothing was saved", RED)
            return
        self.set_message(f"Saved '{service}' as a new password", GREEN)
        self.refresh_delete_list()
        saved_key = next(
            (
                key for key, credential in self.del_credentials.items()
                if credential.get("service", key) == service
                and credential.get("username", "").strip() == username
            ),
            service,
        )
        self._select_managed_service(saved_key)

    def _select_managed_service(self, service):
        if service not in self.del_list.items:
            return
        self.del_list.selected_index = self.del_list.items.index(service)
        self.load_manage_editor(service)

    def do_delete(self):
        service = self._selected_service
        if not service:
            self.set_message("Select a service from the list", YELLOW)
            return
        try:
            deleted = self.vault.delete_password(service)
        except VaultError:
            self.set_message("Vault data is unreadable; nothing was deleted", RED)
            return
        if deleted:
            self.set_message(f"Deleted '{service}'", GREEN)
            self.refresh_delete_list()
        else:
            self.set_message("Error deleting service", RED)

    def do_copy_selected(self):
        service = self._selected_service
        if not service:
            self.set_message("Select a service from the list", YELLOW)
            return
        try:
            pwds = self.vault.load_credentials()
        except VaultError:
            self.set_message("Vault data is unreadable; nothing was copied", RED)
            return
        credential = pwds.get(service)
        if credential is None:
            self.set_message("Service not found", RED)
            return
        try:
            pyperclip.copy(credential["password"])
            username = credential.get("username", "").strip() or "(none)"
            self.set_message(
                f"Copied password for {service} service and {username} username",
                GREEN,
            )
        except pyperclip.PyperclipException:
            self.set_message("Clipboard unavailable", RED)
