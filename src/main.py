"""GUI-only entry point for VaultPass."""

if __package__:
    from .ui import run_gui
else:
    from ui import run_gui


if __name__ == "__main__":
    run_gui()
