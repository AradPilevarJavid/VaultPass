"""One-time distribution activation for frozen VaultPass builds.

This is intentionally a lightweight deterrent for publicly shared executables.
The activation record lives in the per-user data directory, so replacing the
EXE during an update does not require activation again.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path
import tempfile

import pygame

from .vault import get_data_dir

ACTIVATION_FILE = os.path.join(get_data_dir(), "activation.json")
_ACTIVATION_SALT = b"VaultPass-install-auth-v1"
_ACTIVATION_HASH = "53c25453295e95449a0ff1a32ce7a982094bea48b0faa4749d8be39f49a3ba55"
_PBKDF2_ITERATIONS = 200_000
_FOOTER_TEXT = "© 2026 Arad Pilevar Javid — vaultpass.arad@gmail.com"


def _password_hash(password: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        _ACTIVATION_SALT,
        _PBKDF2_ITERATIONS,
    ).hex()


def is_activated(path: str | os.PathLike[str] = ACTIVATION_FILE) -> bool:
    try:
        with Path(path).open(encoding="utf-8") as marker:
            payload = json.load(marker)
        return hmac.compare_digest(str(payload.get("status", "")), "activated")
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def activate(password: str, path: str | os.PathLike[str] = ACTIVATION_FILE) -> bool:
    if not hmac.compare_digest(_password_hash(password), _ACTIVATION_HASH):
        return False
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as marker:
            json.dump({"status": "activated", "version": 1}, marker)
            marker.flush()
            os.fsync(marker.fileno())
        os.replace(temporary, target)
    except OSError:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        return False
    return True


def run_activation_gate() -> bool:
    """Show the activation window and return True once activation succeeds."""
    if is_activated():
        return True

    pygame.init()
    screen = pygame.display.set_mode((620, 360), pygame.RESIZABLE)
    pygame.display.set_caption("VaultPass Activation")
    clock = pygame.time.Clock()
    font_name = "Segoe UI" if os.name == "nt" else "Arial"
    try:
        title_font = pygame.font.SysFont(font_name, 30, bold=True)
        body_font = pygame.font.SysFont(font_name, 18)
        small_font = pygame.font.SysFont(font_name, 15)
    except Exception:
        title_font = pygame.font.Font(None, 30)
        body_font = pygame.font.Font(None, 18)
        small_font = pygame.font.Font(None, 15)

    background = (24, 24, 38)
    card = (36, 36, 54)
    white = (230, 230, 240)
    dim = (140, 140, 160)
    blue = (100, 140, 255)
    red = (255, 70, 85)
    title = title_font.render("VaultPass", True, blue)
    heading = body_font.render("Enter activation password to continue", True, white)
    error = small_font.render("Incorrect activation password", True, red)
    footer = small_font.render(_FOOTER_TEXT, True, (125, 125, 145))
    label = body_font.render("Activate", True, white)
    title_rect, heading_rect = title.get_rect(), heading.get_rect()
    error_rect, footer_rect = error.get_rect(), footer.get_rect()
    field = pygame.Rect(0, 0, 400, 46)
    button = pygame.Rect(0, 0, 180, 46)

    def layout() -> None:
        width, height = screen.get_size()
        footer_rect.midbottom = (width // 2, height - 8)
        field.width = min(400, width - 48)
        # Reserve the error row even before a failed attempt so the button stays put.
        rows = (title_rect, heading_rect, field, button, error_rect)
        available = footer_rect.top - 8
        row_height = sum(rect.height for rect in rows)
        gap = min(20, max(0, (available - row_height) // (len(rows) + 1)))
        y = (available - row_height - gap * (len(rows) - 1)) // 2
        for rect in rows:
            rect.midtop = (width // 2, y)
            y = rect.bottom + gap

    layout()
    password = ""
    active = True
    show_error = False
    running = True

    while running:
        clock.tick(30)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                screen = pygame.display.set_mode(
                    (max(500, event.w), max(300, event.h)), pygame.RESIZABLE
                )
                layout()
            elif event.type == pygame.MOUSEBUTTONDOWN:
                active = field.collidepoint(event.pos)
                if button.collidepoint(event.pos):
                    if activate(password):
                        return True
                    show_error = True
            elif event.type == pygame.KEYDOWN and active:
                if event.key == pygame.K_BACKSPACE:
                    password = password[:-1]
                elif event.key == pygame.K_RETURN:
                    if activate(password):
                        return True
                    show_error = True
                elif event.unicode and event.unicode.isprintable() and len(password) < 128:
                    password += event.unicode

        screen.fill(background)
        screen.blit(title, title_rect)
        screen.blit(heading, heading_rect)
        pygame.draw.rect(screen, card, field, border_radius=8)
        pygame.draw.rect(screen, blue if active else dim, field, 2, border_radius=8)
        masked = body_font.render("•" * len(password) or "Activation password", True,
                                  white if password else dim)
        visible = masked.get_rect()
        visible.width = min(visible.width, field.width - 20)
        visible.right = masked.get_width()
        screen.blit(masked, (field.x + 10, field.centery - visible.height // 2), visible)
        pygame.draw.rect(screen, blue, button, border_radius=8)
        screen.blit(label, label.get_rect(center=button.center))
        if show_error:
            screen.blit(error, error_rect)
        screen.blit(footer, footer_rect)
        pygame.display.flip()

    pygame.quit()
    return False


__all__ = ["ACTIVATION_FILE", "activate", "is_activated", "run_activation_gate"]
