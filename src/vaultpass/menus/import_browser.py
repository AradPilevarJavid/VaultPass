"""Browser-password import and management menu definitions."""

from .base import MenuDefinition

IMPORT_MENU = MenuDefinition(
    "IMPORT", "Import Browser Passwords", shortcut="i", parent="MAIN"
)
MANAGE_MENU = MenuDefinition(
    "IMPORT_MANAGE", "Manage Imported Passwords", parent="IMPORT"
)

