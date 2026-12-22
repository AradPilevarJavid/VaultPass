"""Browser password import helpers.

The module intentionally has no GUI dependencies.  Chrome and Firefox both
export CSV files, but their column names differ slightly; the parser normalizes
both formats to ``service``, ``url``, ``username`` and ``password`` records.
"""

from __future__ import annotations

import csv
import hashlib
import os
from dataclasses import dataclass, field
from urllib.parse import urlparse


def default_csv_path() -> str:
    """Return a sensible, user-writable default browser export path."""
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    return os.path.join(downloads, "vaultpass-browser-passwords.csv")


@dataclass
class ImportResult:
    imported: int = 0
    duplicates: int = 0
    invalid: int = 0
    errors: list[str] = field(default_factory=list)
    entries: list[dict[str, str]] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.imported + self.duplicates + self.invalid


def _service_for(url: str, name: str = "") -> str:
    if name.strip():
        return name.strip()
    parsed = urlparse(url if "://" in url else f"https://{url}")
    return parsed.hostname or url.strip() or "Imported password"


def _value(row: dict[str, str], *names: str) -> str:
    lowered = {str(key).strip().lower(): (value or "") for key, value in row.items()}
    for name in names:
        value = lowered.get(name.lower())
        if value is not None:
            return str(value).strip()
    return ""


def parse_csv(path: str, browser: str | None = None) -> list[dict[str, str]]:
    """Parse a Chrome or Firefox password CSV into normalized records."""
    with open(path, "r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        return []
    records: list[dict[str, str]] = []
    for row in rows:
        url = _value(row, "url", "origin", "formactionorigin", "login_uri")
        username = _value(row, "username", "username_value", "login")
        password = _value(row, "password", "password_value", "password")
        name = _value(row, "name", "title", "service")
        # Firefox may include rows without a URL; they cannot be usefully
        # imported and are filtered by import_csv.
        records.append(
            {
                "service": _service_for(url, name),
                "url": url,
                "username": username,
                "password": password,
                "browser": (browser or "").strip().lower(),
            }
        )
    return records


def _key(service: str, username: str) -> tuple[str, str]:
    return service.strip().casefold(), username.strip().casefold()


def _load_imported(vault):
    return vault.load_imported_credentials() if hasattr(vault, "load_imported_credentials") else vault.load_credentials()


def _save_imported(vault, service, password, username):
    if hasattr(vault, "save_imported_password"):
        vault.save_imported_password(service, password, username)
    else:  # compatibility for lightweight callers/tests
        vault.save_password(service, password, username)


def import_csv(vault, path: str, browser: str | None = None) -> ImportResult:
    """Import new CSV records into ``vault`` with duplicate feedback."""
    result = ImportResult()
    try:
        records = parse_csv(path, browser)
    except FileNotFoundError:
        result.errors.append(f"CSV file not found: {path}")
        return result
    except (OSError, UnicodeError, csv.Error) as exc:
        result.errors.append(f"Could not read CSV: {exc}")
        return result

    try:
        credentials = _load_imported(vault)
    except Exception as exc:  # pragma: no cover - defensive for UI callers
        result.errors.append(f"Could not read vault: {exc}")
        return result
    existing = {
        _key(item.get("service", service), item.get("username", ""))
        for service, item in credentials.items()
    }
    seen: set[tuple[str, str]] = set()
    for record in records:
        service, username, password = (
            record["service"],
            record["username"],
            record["password"],
        )
        if not password or not service:
            result.invalid += 1
            continue
        key = _key(service, username)
        if key in existing or key in seen:
            result.duplicates += 1
            continue
        try:
            _save_imported(vault, service, password, username)
            seen.add(key)
            result.imported += 1
            result.entries.append(record)
        except Exception as exc:  # keep importing remaining rows
            result.errors.append(f"{service}: {exc}")
    return result


def file_signature(path: str) -> str | None:
    """Return a content signature used to detect changed export files."""
    try:
        with open(path, "rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
            return digest.hexdigest()
    except OSError:
        return None


def read_current_browser_passwords(browser: str | None = None) -> list[dict[str, str]]:
    """Read browser credentials through an optional helper library.

    ``browser_passwords`` is deliberately optional so VaultPass still works
    without extra native dependencies.  A few common helper-library APIs are
    supported; callers receive an empty list when unavailable.
    """
    try:
        import browser_passwords  # type: ignore
    except ImportError:
        return []
    browser_name = (browser or "").strip().lower() or None
    try:
        if hasattr(browser_passwords, "get_passwords"):
            rows = browser_passwords.get_passwords(browser=browser_name)
        elif hasattr(browser_passwords, "read_passwords"):
            rows = browser_passwords.read_passwords(browser_name)
        else:
            return []
    except Exception:
        return []
    normalized: list[dict[str, str]] = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        url = _value(row, "url", "origin", "login_uri")
        username = _value(row, "username", "login")
        password = _value(row, "password")
        if not password:
            continue
        normalized.append(
            {
                "service": _service_for(url, _value(row, "name", "title", "service")),
                "url": url,
                "username": username,
                "password": password,
                "browser": browser_name or "",
            }
        )
    return normalized


def import_records(vault, records: list[dict[str, str]]) -> ImportResult:
    """Import records returned by ``read_current_browser_passwords``."""
    result = ImportResult()
    try:
        credentials = _load_imported(vault)
    except Exception as exc:
        result.errors.append(f"Could not read vault: {exc}")
        return result
    existing = {
        _key(item.get("service", service), item.get("username", ""))
        for service, item in credentials.items()
    }
    for record in records:
        service = str(record.get("service", "")).strip()
        username = str(record.get("username", "")).strip()
        password = str(record.get("password", ""))
        if not service or not password:
            result.invalid += 1
            continue
        if _key(service, username) in existing:
            result.duplicates += 1
            continue
        try:
            _save_imported(vault, service, password, username)
        except Exception as exc:
            result.errors.append(f"{service}: {exc}")
            continue
        existing.add(_key(service, username))
        result.imported += 1
        result.entries.append(record)
    return result
