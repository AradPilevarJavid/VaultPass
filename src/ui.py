"""Backward-compatible GUI launcher."""

try:
    from .vaultpass.app import (
        Button,
        PasswordManagerApp,
        ScrollableList,
        SelectableList,
        Slider,
        StrengthMeter,
        TextInput,
        ToggleButton,
        run_gui,
    )
    from .vaultpass.updater import run_update_helper
except ImportError:
    from vaultpass.app import (
        Button,
        PasswordManagerApp,
        ScrollableList,
        SelectableList,
        Slider,
        StrengthMeter,
        TextInput,
        ToggleButton,
        run_gui,
    )
    from vaultpass.updater import run_update_helper

__all__ = [
    "Button",
    "PasswordManagerApp",
    "ScrollableList",
    "SelectableList",
    "Slider",
    "StrengthMeter",
    "TextInput",
    "ToggleButton",
    "run_gui",
]


if __name__ == "__main__":
    run_update_helper()
    run_gui()
