"""Shared colors, dimensions, and fonts used by the pygame UI."""

import sys

import pygame


# Font objects are created at module import time below, so initialize the
# subsystem explicitly instead of relying on the caller to initialize Pygame.
if not pygame.font.get_init():
    pygame.font.init()


BG_DEEP = (24, 24, 38)
BG_CARD = (36, 36, 54)
FG_WHITE = (230, 230, 240)
FG_DIM = (140, 140, 160)
ACCENT_BLUE = (100, 140, 255)
ACCENT_HOVER = (130, 165, 255)
RED = (255, 70, 85)
GREEN = (80, 200, 120)
YELLOW = (255, 200, 50)
WHITE = (255, 255, 255)

WIDTH = 900
HEIGHT = 650
MIN_WIDTH = 700
MIN_HEIGHT = 500
FPS = 30
MASTER_PASSWORD_MIN_LENGTH = 4
MASTER_PASSWORD_MAX_LENGTH = 128
SNAP_THRESHOLD = 36
SNAP_SETTLE_DELAY = 0.14
SNAP_HYSTERESIS = 12
SNAP_EVENT_SUPPRESSION = 0.35
FOOTER_TEXT = "© 2026 Arad Pilevar Javid — vaultpass.arad@gmail.com"
FOOTER_COLOR = (125, 125, 145)
ABOUT_LINES = (
    ("title", "About VaultPass"),
    ("subtitle", "Internal Password Manager"),
    ("body", "VaultPass is an internal password management application developed"),
    ("body", "for Navid Morgh to provide a simple and secure way to store and"),
    ("body", "manage company credentials."),
    ("body", "All vault data is stored locally and encrypted. Credentials are"),
    ("body", "decrypted only while the vault is unlocked."),
    ("rule", ""),
    ("heading", "Developed for"),
    ("body", "Navid Morgh"),
    ("heading", "Developed by"),
    ("body", "Arad Pilevar Javid"),
    ("body", "Software Developer, Data scientist, Network engineer"),
    ("rule", ""),
    ("heading", "Security"),
    ("body", "• Local encrypted password storage"),
    ("body", "• Master password protection"),
    ("body", "• PBKDF2-SHA256 key derivation"),
    ("body", "• Fernet authenticated encryption"),
    ("body", "• Atomic file writes"),
    ("body", "• Passwords are not stored in plaintext"),
    ("rule", ""),
    ("heading", "Technology"),
    ("body", "Python   •   Pygame   •   Cryptography   •   Pyperclip"),
    ("rule", ""),
    ("heading", "Access"),
    ("body", "This application is intended exclusively for"),
    ("body", "authorized Navid Morgh personnel."),
    ("body", "Unauthorized distribution or use is not permitted."),
    ("rule", ""),
    ("heading", "Version"),
    ("body", "VaultPass v1.0.0"),
    ("body", "© 2026 Arad Pilevar Javid"),
    ("body", "Internal use — Navid Morgh"),
)


def get_font(size, bold=False):
    name = "Segoe UI" if sys.platform == "win32" else "Arial"
    try:
        return pygame.font.SysFont(name, size, bold=bold)
    except Exception:  # noqa: BLE001 - platform-specific font fallback
        return pygame.font.Font(None, size)


FONT_TITLE = get_font(36, bold=True)
FONT_HEADING = get_font(24, bold=True)
FONT_BODY = get_font(18)
FONT_SMALL = get_font(14)
FONT_MONO = pygame.font.SysFont("Consolas", 18) if sys.platform == "win32" else get_font(18)
