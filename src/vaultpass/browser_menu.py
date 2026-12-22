"""Import Browser Passwords menu behavior."""

import pyperclip

from .online_passwords import default_csv_path, import_csv
from .ui_theme import ACCENT_BLUE, BG_CARD, FG_WHITE, GREEN, RED, WHITE, YELLOW
from .vault import VaultError


class BrowserImportMenuMixin:
    def select_import_browser(self, browser):
        self.import_browser = browser
        self.import_chrome.color = ACCENT_BLUE if browser == "chrome" else BG_CARD
        self.import_chrome.text_color = WHITE if browser == "chrome" else FG_WHITE
        self.import_firefox.color = ACCENT_BLUE if browser == "firefox" else BG_CARD
        self.import_firefox.text_color = WHITE if browser == "firefox" else FG_WHITE

    def choose_import_file(self):
        """Open a native chooser when tkinter is available; path entry remains manual."""
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = filedialog.askopenfilename(
                title=f"Select {self.import_browser.title()} password export",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            )
            root.destroy()
        except Exception:  # noqa: BLE001 - chooser is optional
            path = ""
        if path:
            self.import_path.text = path
            self.import_path.cursor = len(path)

    def do_import(self):
        path = self.import_path.get_text().strip() or default_csv_path()
        result = import_csv(self.vault, path, self.import_browser)
        if result.errors:
            self.set_message(result.errors[0], RED)
        elif result.imported:
            self.set_message(
                f"Imported {result.imported} {self.import_browser.title()} password"
                f"{'' if result.imported == 1 else 's'}"
                + (
                    f" ({result.duplicates} duplicate"
                    f"{'s' if result.duplicates != 1 else ''} skipped"
                    + (
                        f", {result.invalid} invalid"
                        if result.invalid else ""
                    )
                    + ")"
                    if result.duplicates or result.invalid else ""
                ),
                GREEN,
            )
        elif result.duplicates:
            self.set_message(f"All {result.duplicates} entries were already in the vault", YELLOW)
        else:
            self.set_message("No valid passwords found in that CSV file", YELLOW)

    def refresh_imported_list(self):
        try:
            self.import_del_credentials = self.vault.load_imported_credentials()
            self.import_del_all_items = self.vault.load_imported_order()
        except Exception:
            self.import_del_credentials, self.import_del_all_items = {}, []
            self.set_message("Imported vault data is unreadable; changes are disabled", RED)
        self.import_del_search.clear()
        self._import_del_last_query = ""
        self._apply_imported_filter()

    def _apply_imported_filter(self):
        query = self.import_del_search.get_text().strip().lower()
        items = [service for service in self.import_del_all_items if not query or
                 query in self.import_del_credentials.get(service, {}).get("service", service).lower() or
                 query in self.import_del_credentials.get(service, {}).get("username", "").lower()]
        subtitles = {service: f"Username: {self.import_del_credentials.get(service, {}).get('username', '') or '(none)'}"
                     for service in items}
        self.import_del_list.set_items(items, subtitles)
        self.clear_imported_editor()

    def clear_imported_editor(self):
        self._selected_import_service = None
        for field in (self.import_edit_service, self.import_edit_username, self.import_edit_password):
            field.clear()
        self.import_edit_password.password = True
        self.import_edit_show_pw_btn.text = "Show"

    def load_imported_editor(self, service):
        credential = self.import_del_credentials.get(service)
        if credential is None:
            return
        self._selected_import_service = service
        self.import_edit_service.text = credential.get("service", service)
        self.import_edit_username.text = credential.get("username", "")
        self.import_edit_password.text = credential.get("password", "")
        for field in (self.import_edit_service, self.import_edit_username, self.import_edit_password):
            field.cursor, field.active, field.sel_anchor = len(field.text), False, None
        self.import_edit_password.password = True
        self.import_edit_show_pw_btn.text = "Show"

    def reorder_imported_passwords(self, order):
        try:
            self.vault.save_imported_order(order)
            self.import_del_all_items = self.vault.load_imported_order()
            self.set_message("Imported password order saved", GREEN)
        except Exception:
            self.set_message("Could not save imported password order", RED)

    def do_imported_update(self):
        if not self._selected_import_service:
            self.set_message("Select an account from the list", YELLOW)
            return
        service = self.import_edit_service.get_text().strip()
        username = self.import_edit_username.get_text().strip()
        password = self.import_edit_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        updated = None
        try:
            updated = self.vault.update_imported_password(self._selected_import_service, service, password, username)
        except VaultError:
            self.set_message("Imported vault data is unreadable; nothing was changed", RED)
            return
        if not updated:
            self.set_message("That service and username already exist", RED)
            return
        self.set_message(f"Updated '{service}'", GREEN)
        self.refresh_imported_list()
        self._selected_import_service = updated
        self.load_imported_editor(updated)

    def do_imported_delete(self):
        if not self._selected_import_service:
            self.set_message("Select a service from the list", YELLOW)
            return
        service = self._selected_import_service
        try:
            deleted = self.vault.delete_imported_password(service)
        except VaultError:
            self.set_message("Imported vault data is unreadable; nothing was deleted", RED)
            return
        if deleted:
            self.set_message(f"Deleted '{service}'", GREEN)
            self.refresh_imported_list()
        else:
            self.set_message("Error deleting imported service", RED)

    def do_copy_imported_selected(self):
        if not self._selected_import_service:
            self.set_message("Select a service from the list", YELLOW)
            return
        credential = self.import_del_credentials.get(self._selected_import_service)
        if credential is None:
            self.set_message("Imported account not found", RED)
            return
        try:
            pyperclip.copy(credential["password"])
            self.set_message("Copied password to clipboard", GREEN)
        except (pyperclip.PyperclipException, TypeError, KeyError):
            self.set_message("Clipboard unavailable", RED)
