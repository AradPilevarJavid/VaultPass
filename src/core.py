import os
import sys
import json
import hashlib
import secrets
import base64
import string
import tempfile
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes


def get_data_dir():
    if sys.platform == "win32":
        base = os.path.join(os.environ["APPDATA"], "VaultPass")
    else:
        base = os.path.join(os.path.expanduser("~"), ".vaultpass")
    os.makedirs(base, exist_ok=True)
    return base


DATA_DIR = get_data_dir()
PASSWORDS_FILE = os.path.join(DATA_DIR, "passwords.json")
MASTER_FILE = os.path.join(DATA_DIR, "master.json")


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000).hex()


def generate_passwd(
    length, use_upper=True, use_lower=True, use_digits=True, use_punctuation=True
):
    """Generate a password of given length from selected character sets."""
    chars = ""
    if use_upper:
        chars += string.ascii_uppercase
    if use_lower:
        chars += string.ascii_lowercase
    if use_digits:
        chars += string.digits
    if use_punctuation:
        chars += string.punctuation

    if not chars:
        chars = string.ascii_letters + string.digits

    return "".join(secrets.choice(chars) for _ in range(length))


def check_passwd_strength(passwd):
    if len(passwd) < 4:
        raise ValueError("length must be at least 4")
    points = 100
    if len(passwd) < 8:
        points -= (8 - len(passwd)) * 10
    if len(passwd) > 16:
        return 100
    seen = {}
    repetition = 0
    for ch in passwd:
        if ch in seen:
            repetition += 1
        seen[ch] = True
    points -= 5 * repetition
    return max(points, 0)


def _atomic_write_bytes(path, data):
    """Write bytes atomically to path using a temporary file in the same directory."""
    dir_ = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=dir_)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _atomic_write_text(path, text):
    """Atomic write of a string (encode to UTF-8 bytes)."""
    _atomic_write_bytes(path, text.encode("utf-8"))


class Vault:
    def __init__(self, master_password):
        self._master_password = master_password

    @classmethod
    def create(cls, master_password):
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
        with open(MASTER_FILE) as f:
            record = json.load(f)
        salt = bytes.fromhex(record["salt"])
        if hash_password(master_password, salt) == record["hash"]:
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
        with open(MASTER_FILE) as f:
            record = json.load(f)
        if "file_salt" not in record:
            record["file_salt"] = secrets.token_bytes(16).hex()
            _atomic_write_text(MASTER_FILE, json.dumps(record))
            if os.path.exists(PASSWORDS_FILE):
                try:
                    with open(PASSWORDS_FILE, "r") as pf:
                        plain = json.load(pf)
                    self._encrypt_passwords(plain, bytes.fromhex(record["file_salt"]))
                except (json.JSONDecodeError, UnicodeDecodeError):
                    pass
        return bytes.fromhex(record["file_salt"])

    def _encrypt_passwords(self, passwords, salt):
        key = self._derive_key(self._master_password, salt)
        fernet = Fernet(key)
        data = json.dumps(passwords).encode()
        token = fernet.encrypt(data)
        _atomic_write_bytes(PASSWORDS_FILE, token)

    def _decrypt_passwords(self, salt):
        try:
            with open(PASSWORDS_FILE, "rb") as f:
                token = f.read()
        except FileNotFoundError:
            return {}
        if not token:
            return {}
        key = self._derive_key(self._master_password, salt)
        fernet = Fernet(key)
        try:
            data = fernet.decrypt(token)
            return json.loads(data.decode())
        except (InvalidToken, json.JSONDecodeError, UnicodeDecodeError):
            return {}

    def load_credentials(self):
        salt = self._get_file_salt()
        passwords = self._decrypt_passwords(salt)
        normalized = {}
        for service, credential in passwords.items():
            if isinstance(credential, str):
                normalized[service] = {"username": "", "password": credential}
            elif isinstance(credential, dict):
                normalized[service] = {
                    "username": str(credential.get("username", "")),
                    "password": str(credential.get("password", "")),
                }
        return normalized

    def load_passwords(self):
        """Return the legacy service-to-password mapping."""
        return {
            service: credential["password"]
            for service, credential in self.load_credentials().items()
        }

    def save_password(self, service, password, username=""):
        passwords = self.load_credentials()
        passwords[service] = {"username": username, "password": password}
        salt = self._get_file_salt()
        self._encrypt_passwords(passwords, salt)

    def update_password(self, old_service, service, password, username=""):
        passwords = self.load_credentials()
        if old_service not in passwords:
            return False
        if service != old_service and service in passwords:
            return False
        if service != old_service:
            del passwords[old_service]
        passwords[service] = {"username": username, "password": password}
        salt = self._get_file_salt()
        self._encrypt_passwords(passwords, salt)
        return True

    def delete_password(self, service):
        passwords = self.load_credentials()
        if service not in passwords:
            return False
        del passwords[service]
        salt = self._get_file_salt()
        self._encrypt_passwords(passwords, salt)
        return True
