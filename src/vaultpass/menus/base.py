"""Shared menu metadata used by the VaultPass UI."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MenuDefinition:
    state: str
    title: str
    shortcut: str | None = None
    parent: str | None = None

