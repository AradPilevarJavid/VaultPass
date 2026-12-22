"""Run VaultPass with ``python -m vaultpass``."""

from .app import run_gui
from .updater import run_update_helper

if __name__ == "__main__":
    run_update_helper()
    run_gui()
