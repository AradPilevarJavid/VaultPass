"""GUI-only entry point for VaultPass."""

try:
    from .vaultpass.app import run_gui
except ImportError:
    from vaultpass.app import run_gui


if __name__ == "__main__":
    run_gui()
