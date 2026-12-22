import base64
import hashlib
import hmac
import json
import os
import secrets
import sys
import tempfile

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class VaultError(Exception):
    """Base class for vault persistence errors."""


class VaultCorruptError(VaultError):
    """Raised when vault metadata or legacy data is unreadable or malformed."""


class VaultDecryptionError(VaultError):
    """Raised when encrypted vault data cannot be authenticated or decoded."""


class VaultAlreadyExistsError(VaultError):
    """Raised when creating a vault would overwrite existing vault files."""


class VaultWriteError(VaultError):
    """Raised when vault files cannot be written atomically."""


def get_data_dir():
    if sys.platform == "win32":
        base = os.path.join(os.environ["APPDATA"], "VaultPass")
    else:
        base = os.path.join(os.path.expanduser("~"), ".vaultpass")
    os.makedirs(base, exist_ok=True)
    return base


DATA_DIR = get_data_dir()
PASSWORDS_FILE = os.path.join(DATA_DIR, "passwords.json")
IMPORTED_PASSWORDS_FILE = os.path.join(DATA_DIR, "imported_passwords.json")
MASTER_FILE = os.path.join(DATA_DIR, "master.json")


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000).hex()


def _atomic_write_bytes(path, data):
    """Write bytes atomically to path using a temporary file in the same directory."""
    dir_ = os.path.dirname(path)
    try:
        fd, tmp = tempfile.mkstemp(dir=dir_)
    except OSError as exc:
        raise VaultWriteError("Could not create a temporary vault file") from exc
    try:
        with os.fdopen(fd, "wb") as f:
            fd = -1
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception as exc:
        if fd != -1:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(tmp)
        except OSError:
            pass
        if isinstance(exc, OSError):
            raise VaultWriteError("Could not write vault file") from exc
        raise


def _atomic_write_text(path, text):
    """Atomic write of a string (encode to UTF-8 bytes)."""
    _atomic_write_bytes(path, text.encode("utf-8"))


def _read_master_record():
    try:
        with open(MASTER_FILE, encoding="utf-8") as f:
            record = json.load(f)
    except FileNotFoundError as exc:
        raise VaultCorruptError("Vault metadata file is missing") from exc
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise VaultCorruptError("Vault metadata file is unreadable") from exc
    if not isinstance(record, dict):
        raise VaultCorruptError("Vault metadata file is malformed")
    return record


class Vault:
    def __init__(self, master_password):
        self._master_password = master_password

    @classmethod
    def create(cls, master_password):
        for path in (MASTER_FILE, PASSWORDS_FILE, IMPORTED_PASSWORDS_FILE):
            if os.path.exists(path):
                raise VaultAlreadyExistsError(
                    "Vault files already exist; refusing to overwrite them"
                )
        salt = secrets.token_bytes(16)
        file_salt = secrets.token_bytes(16)
        record = {
            "salt": salt.hex(),
            "hash": hash_password(master_password, salt),
            "file_salt": file_salt.hex(),
        }
        _atomic_write_text(MASTER_FILE, json.dumps(record))
        return cls(master_password)

    @classmethod
    def login(cls, master_password):
        if not os.path.exists(MASTER_FILE):
            return None
        record = _read_master_record()
        try:
            salt = bytes.fromhex(record["salt"])
            expected_hash = record["hash"]
        except (KeyError, TypeError, ValueError) as exc:
            raise VaultCorruptError("Vault metadata file is malformed") from exc
        if not isinstance(expected_hash, str):
            raise VaultCorruptError("Vault metadata file is malformed")
        if hmac.compare_digest(hash_password(master_password, salt), expected_hash):
            return cls(master_password)
        return None

    @staticmethod
    def is_master_created():
        return os.path.exists(MASTER_FILE)

    @staticmethod
    def _derive_key(master_password, salt):
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=200000,
        )
        return base64.urlsafe_b64encode(kdf.derive(master_password.encode()))

    def _get_file_salt(self):
        record = _read_master_record()
        if "file_salt" in record:
            try:
                return bytes.fromhex(record["file_salt"])
            except (TypeError, ValueError) as exc:
                raise VaultCorruptError("Vault metadata file is malformed") from exc
        file_salt = secrets.token_bytes(16)
        legacy_payload = None
        if os.path.exists(PASSWORDS_FILE):
            try:
                with open(PASSWORDS_FILE, encoding="utf-8") as pf:
                    legacy_payload = json.load(pf)
            except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise VaultCorruptError(
                    "Legacy vault data is unreadable; refusing to migrate it"
                ) from exc
            if not isinstance(legacy_payload, dict):
                raise VaultCorruptError(
                    "Legacy vault data is malformed; refusing to migrate it"
                )
        record["file_salt"] = file_salt.hex()
        _atomic_write_text(MASTER_FILE, json.dumps(record))
        if legacy_payload is not None:
            self._encrypt_passwords(legacy_payload, file_salt)
        return file_salt

    def _encrypt_passwords(self, passwords, salt, path=None):
        path = PASSWORDS_FILE if path is None else path
        key = self._derive_key(self._master_password, salt)
        fernet = Fernet(key)
        data = json.dumps(passwords).encode()
        token = fernet.encrypt(data)
        _atomic_write_bytes(path, token)

    def _decrypt_passwords(self, salt, path=None):
        path = PASSWORDS_FILE if path is None else path
        try:
            with open(path, "rb") as f:
                token = f.read()
        except FileNotFoundError:
            return {}
        except OSError as exc:
            raise VaultDecryptionError(
                f"Vault data file '{os.path.basename(path)}' is unreadable"
            ) from exc
        if not token:
            raise VaultDecryptionError(
                f"Vault data file '{os.path.basename(path)}' is empty"
            )
        key = self._derive_key(self._master_password, salt)
        fernet = Fernet(key)
        try:
            data = fernet.decrypt(token)
        except InvalidToken as exc:
            raise VaultDecryptionError(
                f"Could not decrypt vault data file '{os.path.basename(path)}'"
            ) from exc
        try:
            payload = json.loads(data.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise VaultDecryptionError(
                f"Decrypted vault data file '{os.path.basename(path)}' is malformed"
            ) from exc
        if not isinstance(payload, dict):
            raise VaultDecryptionError(
                f"Decrypted vault data file '{os.path.basename(path)}' is malformed"
            )
        return payload

    def load_credentials(self):
        salt = self._get_file_salt()
        return self._normalize_credentials(self._decrypt_passwords(salt))

    def load_order(self):
        """Return saved service order, falling back to credential insertion order."""
        salt = self._get_file_salt()
        payload = self._decrypt_passwords(salt)
        credentials = self._normalize_credentials(payload)
        order = payload.get("order", [])
        if not isinstance(order, list):
            order = []
        order = [service for service in order if isinstance(service, str)]
        return [service for service in order if service in credentials] + [
            service for service in credentials if service not in order
        ]

    def save_order(self, order):
        credentials = self.load_credentials()
        ordered = [service for service in order if service in credentials]
        ordered.extend(service for service in credentials if service not in ordered)
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": credentials, "order": ordered}, salt)

    def load_passwords(self):
        """Return the legacy service-to-password mapping."""
        return {
            service: credential["password"]
            for service, credential in self.load_credentials().items()
        }

    def save_password(self, service, password, username=""):
        passwords = self.load_credentials()
        key = service
        if key in passwords:
            suffix = username or "no username"
            key = f"{service} ({suffix})"
            counter = 2
            while key in passwords:
                key = f"{service} ({suffix} {counter})"
                counter += 1
        passwords[key] = {
            "service": service,
            "username": username,
            "password": password,
        }
        order = self.load_order()
        if key not in order:
            order.append(key)
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": passwords, "order": order}, salt)

    def update_password(self, old_service, service, password, username=""):
        passwords = self.load_credentials()
        if old_service not in passwords:
            return False
        for key, credential in passwords.items():
            if key == old_service:
                continue
            if (
                credential.get("service", key) == service
                and credential.get("username", "").strip() == username
            ):
                return False
        old_record = passwords.pop(old_service)
        new_key = old_service
        if service != old_record.get("service", old_service):
            new_key = service
        elif username != old_record.get("username", ""):
            new_key = f"{service} ({username or 'no username'})"
        while new_key in passwords:
            new_key = f"{service} ({username or 'no username'})"
            counter = 2
            while new_key in passwords:
                new_key = f"{service} ({username or 'no username'} {counter})"
                counter += 1
        passwords[new_key] = {
            "service": service,
            "username": username,
            "password": password,
        }
        order = self.load_order()
        if old_service in order:
            order[order.index(old_service)] = new_key
        elif new_key not in order:
            order.append(new_key)
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": passwords, "order": order}, salt)
        return new_key

    def delete_password(self, service):
        passwords = self.load_credentials()
        if service not in passwords:
            return False
        del passwords[service]
        order = [item for item in self.load_order() if item != service]
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": passwords, "order": order}, salt)
        return True

    # Imported browser credentials are intentionally stored in a separate
    # encrypted payload/file from manually saved offline credentials.  The
    # same vault-derived key and file salt protect both files, while keeping
    # the two collections independent for UI and lifecycle purposes.
    def _normalize_credentials(self, passwords):
        if isinstance(passwords, dict) and "credentials" in passwords:
            passwords = passwords.get("credentials", {})
        normalized = {}
        if not isinstance(passwords, dict):
            return normalized
        for service, credential in passwords.items():
            if isinstance(credential, str):
                normalized[service] = {"username": "", "password": credential}
            elif isinstance(credential, dict):
                normalized[service] = {
                    "service": str(credential.get("service", service)),
                    "username": str(credential.get("username", "")),
                    "password": str(credential.get("password", "")),
                }
        return normalized

    def _load_collection(self, path):
        salt = self._get_file_salt()
        return self._normalize_credentials(self._decrypt_passwords(salt, path))

    def _load_collection_order(self, path):
        salt = self._get_file_salt()
        payload = self._decrypt_passwords(salt, path)
        credentials = self._normalize_credentials(payload)
        order = payload.get("order", [])
        if not isinstance(order, list):
            order = []
        order = [service for service in order if isinstance(service, str)]
        return [service for service in order if service in credentials] + [
            service for service in credentials if service not in order
        ]

    def _save_collection_order(self, path, order):
        credentials = self._load_collection(path)
        ordered = [service for service in order if service in credentials]
        ordered.extend(service for service in credentials if service not in ordered)
        salt = self._get_file_salt()
        self._encrypt_passwords(
            {"credentials": credentials, "order": ordered}, salt, path
        )

    def _save_collection_password(self, path, service, password, username=""):
        passwords = self._load_collection(path)
        key = service
        if key in passwords:
            suffix = username or "no username"
            key = f"{service} ({suffix})"
            counter = 2
            while key in passwords:
                key = f"{service} ({suffix} {counter})"
                counter += 1
        passwords[key] = {
            "service": service,
            "username": username,
            "password": password,
        }
        order = self._load_collection_order(path)
        if key not in order:
            order.append(key)
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": passwords, "order": order}, salt, path)

    def _update_collection_password(self, path, old_service, service, password, username=""):
        passwords = self._load_collection(path)
        if old_service not in passwords:
            return False
        for key, credential in passwords.items():
            if key == old_service:
                continue
            if (
                credential.get("service", key) == service
                and credential.get("username", "").strip() == username
            ):
                return False
        old_record = passwords.pop(old_service)
        new_key = old_service
        if service != old_record.get("service", old_service):
            new_key = service
        elif username != old_record.get("username", ""):
            new_key = f"{service} ({username or 'no username'})"
        while new_key in passwords:
            new_key = f"{service} ({username or 'no username'})"
            counter = 2
            while new_key in passwords:
                new_key = f"{service} ({username or 'no username'} {counter})"
                counter += 1
        passwords[new_key] = {
            "service": service,
            "username": username,
            "password": password,
        }
        order = self._load_collection_order(path)
        if old_service in order:
            order[order.index(old_service)] = new_key
        elif new_key not in order:
            order.append(new_key)
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": passwords, "order": order}, salt, path)
        return new_key

    def _delete_collection_password(self, path, service):
        passwords = self._load_collection(path)
        if service not in passwords:
            return False
        del passwords[service]
        order = [item for item in self._load_collection_order(path) if item != service]
        salt = self._get_file_salt()
        self._encrypt_passwords({"credentials": passwords, "order": order}, salt, path)
        return True

    def load_imported_credentials(self):
        return self._load_collection(IMPORTED_PASSWORDS_FILE)

    def load_imported_order(self):
        return self._load_collection_order(IMPORTED_PASSWORDS_FILE)

    def save_imported_order(self, order):
        self._save_collection_order(IMPORTED_PASSWORDS_FILE, order)

    def save_imported_password(self, service, password, username=""):
        self._save_collection_password(
            IMPORTED_PASSWORDS_FILE, service, password, username
        )

    def update_imported_password(self, old_service, service, password, username=""):
        return self._update_collection_password(
            IMPORTED_PASSWORDS_FILE, old_service, service, password, username
        )

    def delete_imported_password(self, service):
        return self._delete_collection_password(IMPORTED_PASSWORDS_FILE, service)
