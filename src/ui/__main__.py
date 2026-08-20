"""Run the VaultPass GUI with ``python -m ui``."""

from . import run_gui, run_update_helper


if __name__ == "__main__":
    run_update_helper()
    run_gui()

