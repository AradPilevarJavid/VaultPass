"""GUI-only entry point for VaultPass."""

try:
    from .vaultpass.app import run_gui
    from .vaultpass.updater import run_update_helper
except ImportError:
    from vaultpass.app import run_gui
    from vaultpass.updater import run_update_helper


if __name__ == "__main__":
    run_update_helper()
    run_gui()
