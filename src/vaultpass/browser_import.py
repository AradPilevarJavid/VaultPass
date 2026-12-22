"""Browser password import helpers.

The UI can use this module for manual CSV imports and one-click browser
database synchronisation without knowing browser-specific column names.
"""

from __future__ import annotations

import csv
import importlib
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from .vault import DATA_DIR

SYNC_SETTINGS_FILE = os.path.join(DATA_DIR, "browser_sync.json")
DEFAULT_CSV_PATH = os.path.join(os.path.expanduser("~"), "Downloads", "browser-passwords.csv")


@dataclass
class ImportResult:
    imported: int = 0
    duplicates: int = 0
    invalid: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.imported + self.duplicates + self.invalid


def get_csv_path() -> str:
    """Return the configured CSV path, falling back to a sensible default."""
    try:
        import json

        with open(SYNC_SETTINGS_FILE, encoding="utf-8") as handle:
            value = json.load(handle).get("csv_path")
        if value:
            return os.path.expanduser(str(value))
    except (OSError, ValueError, TypeError):
        pass
    return DEFAULT_CSV_PATH


def set_csv_path(path: str | os.PathLike[str]) -> str:
    """Persist and return the configured CSV path."""
    import json

    value = os.path.abspath(os.path.expanduser(os.fspath(path)))
    os.makedirs(DATA_DIR, exist_ok=True)
    payload = {"csv_path": value}
    with open(SYNC_SETTINGS_FILE, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    return value


def _service_name(value: str) -> str:
    value = (value or "").strip()
    if not value:
        return ""
    parsed = urlparse(value if "://" in value else f"https://{value}")
    return parsed.hostname or value


def _field(row: dict[str, str], *names: str) -> str:
    lowered = {str(key).strip().lower(): value for key, value in row.items()}
    for name in names:
        if lowered.get(name) is not None:
            return str(lowered[name] or "").strip()
    return ""


def read_csv(path: str | os.PathLike[str], browser: str = "auto") -> list[dict[str, str]]:
    """Read Firefox or Chrome exported CSV rows into VaultPass credentials."""
    rows: list[dict[str, str]] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            return rows
        for raw in reader:
            url = _field(raw, "url", "origin", "website")
            username = _field(raw, "username", "user name", "login")
            password = _field(raw, "password", "pass")
            service = _field(raw, "name", "title", "service") or _service_name(url)
            if service and (username or password):
                rows.append({"service": service, "username": username, "password": password, "url": url})
    return rows


def import_csv(vault, path: str | os.PathLike[str], browser: str = "auto") -> ImportResult:
    """Import rows from *path* into ``vault`` with duplicate feedback."""
    result = ImportResult()
    try:
        rows = read_csv(path, browser)
    except (OSError, csv.Error, UnicodeError) as exc:
        result.errors.append(str(exc))
        return result

    existing = vault.load_credentials()
    keys = {
        (credential.get("service", key).strip().lower(), credential.get("username", "").strip().lower())
        for key, credential in existing.items()
    }
    for row in rows:
        key = (row["service"].strip().lower(), row["username"].strip().lower())
        if not row["password"]:
            result.invalid += 1
        elif key in keys:
            result.duplicates += 1
        else:
            vault.save_password(row["service"], row["password"], row["username"])
            keys.add(key)
            result.imported += 1
    return result


def read_browser_database(browser: str = "auto") -> list[dict[str, str]]:
    """Read current browser credentials through an optional helper library.

    VaultPass does not bundle browser decryption dependencies. If an installed
    helper exposes ``get_passwords(browser)``, its records are normalized here.
    """
    for module_name in ("browser_passwords", "browserpass"):
        try:
            module = importlib.import_module(module_name)
            getter = getattr(module, "get_passwords", None)
            if getter is None:
                continue
            records = getter(browser)
            return [
                {
                    "service": str(item.get("service") or item.get("name") or _service_name(item.get("url", ""))),
                    "username": str(item.get("username") or ""),
                    "password": str(item.get("password") or ""),
                    "url": str(item.get("url") or ""),
                }
                for item in records
            ]
        except (ImportError, OSError, RuntimeError, ValueError, TypeError):
            continue
    raise RuntimeError("Browser database helper is not installed")


def import_records(vault, records: list[dict[str, str]]) -> ImportResult:
    """Import normalized browser records and report duplicates."""
    result = ImportResult()
    existing = vault.load_credentials()
    keys = {(c.get("service", k).lower(), c.get("username", "").lower()) for k, c in existing.items()}
    for row in records:
        service, username, password = (str(row.get(k, "")).strip() for k in ("service", "username", "password"))
        if not service or not password:
            result.invalid += 1
        elif (service.lower(), username.lower()) in keys:
            result.duplicates += 1
        else:
            vault.save_password(service, password, username)
            keys.add((service.lower(), username.lower()))
            result.imported += 1
    return result


def csv_changed(path: str | os.PathLike[str], previous_mtime: float | None) -> bool:
    """Return whether a watched CSV has appeared or changed since last sync."""
    try:
        return previous_mtime is None or os.path.getmtime(path) > previous_mtime
    except OSError:
        return False
