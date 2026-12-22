"""Helpers for opening credential service websites."""

from __future__ import annotations

import webbrowser


def service_url(service: str) -> str | None:
    """Return a usable HTTPS/HTTP URL for a service label, or ``None``."""
    value = str(service or "").strip()
    if not value:
        return None
    url = value if "://" in value else f"https://{value}"
    host = url.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
    if "." not in host and host.lower() not in {"localhost", "127.0.0.1", "::1"}:
        return None
    return url


def open_service(service: str) -> tuple[bool, str | None]:
    """Open a service website in the default browser.

    Returns ``(opened, url)``. ``url`` is ``None`` when the service is not a
    recognizable website address.
    """
    url = service_url(service)
    if url is None:
        return False, None
    try:
        return bool(webbrowser.open_new_tab(url)), url
    except webbrowser.Error:
        return False, url
