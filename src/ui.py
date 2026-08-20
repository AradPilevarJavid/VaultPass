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
    run_gui()
