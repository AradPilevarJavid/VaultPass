"""Menu definitions for the VaultPass application.

Behavior remains coordinated by :class:`PasswordManagerApp`; these modules
provide explicit ownership and metadata for each menu/state.
"""

from .about import MENU as ABOUT_MENU
from .add import MENU as ADD_MENU
from .generate import MENU as GENERATE_MENU
from .import_browser import IMPORT_MENU, MANAGE_MENU
from .login import MENU as LOGIN_MENU
from .main import MENU as MAIN_MENU
from .manage import MENU as MANAGE_SAVED_MENU
from .setup import MENU as SETUP_MENU

MENU_DEFINITIONS = {
    item.state: item
    for item in (
        LOGIN_MENU,
        SETUP_MENU,
        MAIN_MENU,
        ADD_MENU,
        MANAGE_SAVED_MENU,
        GENERATE_MENU,
        IMPORT_MENU,
        MANAGE_MENU,
        ABOUT_MENU,
    )
}

MAIN_SHORTCUTS = {
    item.shortcut: item.state
    for item in MENU_DEFINITIONS.values()
    if item.parent == "MAIN" and item.shortcut
}

