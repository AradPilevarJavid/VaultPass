"""Small, dependency-free Windows self-updater for the frozen VaultPass EXE.

The updater is intentionally a two-process operation: Windows keeps the running
EXE locked, so a helper waits for the app to exit, atomically replaces it, and
starts the new executable.  Update checks are no-ops when running from source
or on non-Windows platforms.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

APP_VERSION = os.environ.get("VAULTPASS_VERSION", "1.0.0")
RELEASES_URL = os.environ.get(
    "VAULTPASS_RELEASES_URL",
    "https://api.github.com/repos/AradPilevarJavid/VaultPass/releases/latest",
)
EXE_ASSET_NAME = os.environ.get("VAULTPASS_EXE_ASSET", "VaultPass.exe")
CHECK_TIMEOUT_SECONDS = 4
HELPER_WAIT_SECONDS = 120


def _version_tuple(version: str) -> tuple[int, ...]:
    """Parse simple semantic versions, tolerating a leading ``v``."""
    values = []
    for part in version.lstrip("vV").split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        values.append(int(digits or 0))
    return tuple(values or [0])


def _fetch_release() -> dict | None:
    request = Request(
        RELEASES_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "VaultPass-Updater",
        },
    )
    try:
        with urlopen(request, timeout=CHECK_TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError):
        return None


def _find_asset(release: dict) -> dict | None:
    for asset in release.get("assets", ()):
        if asset.get("name", "").lower() == EXE_ASSET_NAME.lower():
            return asset
    return None


def _download_and_verify(asset: dict, destination: Path) -> bool:
    url = asset.get("browser_download_url")
    if not url:
        return False
    digest = hashlib.sha256()
    try:
        request = Request(url, headers={"User-Agent": "VaultPass-Updater"})
        with urlopen(request, timeout=30) as response, destination.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
    except (HTTPError, URLError, TimeoutError, OSError):
        return False

    if destination.stat().st_size < 64 * 1024:
        return False
    # A PE executable starts with MZ. This catches HTML/error responses.
    try:
        with destination.open("rb") as executable:
            if executable.read(2) != b"MZ":
                return False
    except OSError:
        return False

    expected = str(asset.get("digest", ""))
    if not expected.startswith("sha256:"):
        return False
    return digest.hexdigest().lower() == expected[7:].lower()


def run_update_helper(argv: list[str] | None = None) -> None:
    """Run the replacement helper in a child copy of the frozen executable."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 4 or args[0] != "--vaultpass-update-helper":
        return
    pid, target, replacement = int(args[1]), Path(args[2]), Path(args[3])
    deadline = time.monotonic() + HELPER_WAIT_SECONDS
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError:
            break
        time.sleep(0.1)
    else:
        return

    backup = target.with_suffix(target.suffix + ".old")
    try:
        backup.unlink(missing_ok=True)
        os.replace(target, backup)
        os.replace(replacement, target)
        os.spawnv(os.P_NOWAIT, str(target), [str(target)])
        backup.unlink(missing_ok=True)
    except OSError:
        try:
            if backup.exists() and not target.exists():
                os.replace(backup, target)
        except OSError:
            pass
    finally:
        try:
            replacement.unlink(missing_ok=True)
            replacement.parent.rmdir()
        except OSError:
            pass


def _schedule_replacement(replacement: Path, target: Path) -> bool:
    try:
        subprocess.Popen(
            [str(target), "--vaultpass-update-helper", str(os.getpid()), str(target), str(replacement)],
            close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return True
    except OSError:
        return False


def check_for_update() -> bool:
    """Check, download, and schedule an update.

    Returns ``True`` only when an update helper was started; callers should
    close the current app immediately in that case.
    """
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False
    target = Path(sys.executable).resolve()
    release = _fetch_release()
    if not release:
        return False
    latest = str(release.get("tag_name") or release.get("name") or "")
    if not latest or _version_tuple(latest) <= _version_tuple(APP_VERSION):
        return False
    asset = _find_asset(release)
    if not asset:
        return False

    temp_dir = Path(tempfile.mkdtemp(prefix="vaultpass-update-"))
    replacement = temp_dir / EXE_ASSET_NAME
    if not _download_and_verify(asset, replacement):
        try:
            replacement.unlink(missing_ok=True)
            temp_dir.rmdir()
        except OSError:
            pass
        return False
    return _schedule_replacement(replacement, target)


__all__ = ["APP_VERSION", "check_for_update", "run_update_helper"]
