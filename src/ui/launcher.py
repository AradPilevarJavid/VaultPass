"""Executable GUI launcher helpers."""

from . import run_gui, run_update_helper


def main():
    run_update_helper()
    run_gui()


if __name__ == "__main__":
    main()
