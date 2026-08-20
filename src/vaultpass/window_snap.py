"""Cross-platform window snap geometry and state management.

The geometry and debounce controller are deliberately independent from Pygame
so they can be tested without opening a desktop window.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class SnapZone(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    TOP = "top"
    BOTTOM = "bottom"
    TOP_LEFT = "top_left"
    TOP_RIGHT = "top_right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM_RIGHT = "bottom_right"
    FULL = "full"


@dataclass(frozen=True)
class ScreenRect:
    """A rectangle in the operating system's virtual-desktop coordinates."""

    x: int
    y: int
    width: int
    height: int

    @property
    def left(self) -> int:
        return self.x

    @property
    def top(self) -> int:
        return self.y

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2, self.y + self.height / 2

    def contains_point(self, point: tuple[float, float]) -> bool:
        x, y = point
        return self.left <= x < self.right and self.top <= y < self.bottom

    def intersection_area(self, other: ScreenRect) -> int:
        width = max(0, min(self.right, other.right) - max(self.left, other.left))
        height = max(0, min(self.bottom, other.bottom) - max(self.top, other.top))
        return width * height

    def distance_squared_to_point(self, point: tuple[float, float]) -> float:
        x, y = point
        dx = max(self.left - x, 0, x - self.right)
        dy = max(self.top - y, 0, y - self.bottom)
        return dx * dx + dy * dy


@dataclass(frozen=True)
class SnapTarget:
    zone: SnapZone
    monitor_index: int
    rect: ScreenRect


def select_monitor(
    window: ScreenRect,
    monitors: Sequence[ScreenRect],
    preferred_index: int | None = None,
) -> int | None:
    """Select the monitor containing most of the window.

    Ties prefer the monitor containing the window center, then SDL's current
    display index, then stable monitor order. Completely off-screen windows
    use the nearest monitor, which also handles negative/stacked coordinates.
    """
    if not monitors:
        return None

    center = window.center
    overlaps = [monitor.intersection_area(window) for monitor in monitors]
    largest_overlap = max(overlaps)
    if largest_overlap > 0:
        candidates = [
            index for index, overlap in enumerate(overlaps) if overlap == largest_overlap
        ]
        centered = [
            index for index in candidates if monitors[index].contains_point(center)
        ]
        if centered:
            candidates = centered
        if preferred_index in candidates:
            return preferred_index
        return candidates[0]

    distances = [
        monitor.distance_squared_to_point(center) for monitor in monitors
    ]
    nearest_distance = min(distances)
    candidates = [
        index for index, distance in enumerate(distances) if distance == nearest_distance
    ]
    if preferred_index in candidates:
        return preferred_index
    return candidates[0]


def detect_snap_zone(
    window: ScreenRect,
    monitor: ScreenRect,
    threshold: int,
    full_screen_band_ratio: float = 0.20,
) -> SnapZone | None:
    """Return the snap zone touched by ``window`` within ``threshold`` pixels.

    Corners take precedence over single edges. The top-center band selects
    full-screen; the remaining top edge selects top-half. This explicit split
    keeps both top-related zones reachable without platform-specific gestures.
    """
    if threshold < 0:
        raise ValueError("snap threshold cannot be negative")
    if not 0 < full_screen_band_ratio <= 1:
        raise ValueError("full-screen band ratio must be between 0 and 1")

    near_left = abs(window.left - monitor.left) <= threshold
    near_right = abs(window.right - monitor.right) <= threshold
    near_top = abs(window.top - monitor.top) <= threshold
    near_bottom = abs(window.bottom - monitor.bottom) <= threshold

    if near_top and near_left:
        return SnapZone.TOP_LEFT
    if near_top and near_right:
        return SnapZone.TOP_RIGHT
    if near_bottom and near_left:
        return SnapZone.BOTTOM_LEFT
    if near_bottom and near_right:
        return SnapZone.BOTTOM_RIGHT

    if near_top:
        monitor_center_x, _ = monitor.center
        band_half_width = monitor.width * full_screen_band_ratio / 2
        window_center_x, _ = window.center
        if abs(window_center_x - monitor_center_x) <= band_half_width:
            return SnapZone.FULL
        return SnapZone.TOP
    if near_bottom:
        return SnapZone.BOTTOM
    if near_left:
        return SnapZone.LEFT
    if near_right:
        return SnapZone.RIGHT
    return None


def target_rect_for_zone(
    monitor: ScreenRect,
    zone: SnapZone,
    min_width: int,
    min_height: int,
) -> ScreenRect | None:
    """Build a zone rectangle, rejecting targets below the application minimum."""
    left_width = monitor.width // 2
    right_width = monitor.width - left_width
    top_height = monitor.height // 2
    bottom_height = monitor.height - top_height

    targets = {
        SnapZone.LEFT: ScreenRect(
            monitor.x, monitor.y, left_width, monitor.height
        ),
        SnapZone.RIGHT: ScreenRect(
            monitor.x + left_width, monitor.y, right_width, monitor.height
        ),
        SnapZone.TOP: ScreenRect(
            monitor.x, monitor.y, monitor.width, top_height
        ),
        SnapZone.BOTTOM: ScreenRect(
            monitor.x, monitor.y + top_height, monitor.width, bottom_height
        ),
        SnapZone.TOP_LEFT: ScreenRect(
            monitor.x, monitor.y, left_width, top_height
        ),
        SnapZone.TOP_RIGHT: ScreenRect(
            monitor.x + left_width, monitor.y, right_width, top_height
        ),
        SnapZone.BOTTOM_LEFT: ScreenRect(
            monitor.x, monitor.y + top_height, left_width, bottom_height
        ),
        SnapZone.BOTTOM_RIGHT: ScreenRect(
            monitor.x + left_width,
            monitor.y + top_height,
            right_width,
            bottom_height,
        ),
        SnapZone.FULL: monitor,
    }
    target = targets[zone]
    if target.width < min_width or target.height < min_height:
        return None
    return target


class WindowSnapManager:
    """Debounce native move events and emit stable snap targets."""

    def __init__(
        self,
        min_width: int,
        min_height: int,
        threshold: int = 36,
        settle_delay: float = 0.14,
        hysteresis: int = 12,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if threshold < 0:
            raise ValueError("snap threshold cannot be negative")
        if settle_delay < 0:
            raise ValueError("settle delay cannot be negative")
        if hysteresis < 0:
            raise ValueError("snap hysteresis cannot be negative")

        self.min_width = min_width
        self.min_height = min_height
        self.threshold = threshold
        self.settle_delay = settle_delay
        self.hysteresis = hysteresis
        self.clock = clock
        self._pending: SnapTarget | None = None
        self._last_move_at = 0.0
        self._latched_key: tuple[int, SnapZone] | None = None

    def on_window_moved(
        self,
        window: ScreenRect,
        monitors: Sequence[ScreenRect],
        preferred_monitor: int | None = None,
    ) -> SnapTarget | None:
        """Record a move and return its candidate target for observability."""
        monitor_index = select_monitor(window, monitors, preferred_monitor)
        if monitor_index is None:
            self._pending = None
            return None

        monitor = monitors[monitor_index]
        zone = detect_snap_zone(window, monitor, self.threshold)
        if zone is None:
            # Require a little extra travel away from an edge before rearming.
            if (
                detect_snap_zone(
                    window, monitor, self.threshold + self.hysteresis
                )
                is None
            ):
                self._latched_key = None
            self._pending = None
            return None

        rect = target_rect_for_zone(
            monitor, zone, self.min_width, self.min_height
        )
        if rect is None:
            self._pending = None
            return None

        candidate = SnapTarget(zone, monitor_index, rect)
        if self._latched_key == (monitor_index, zone):
            self._pending = None
            return None

        self._pending = candidate
        self._last_move_at = self.clock()
        return candidate

    def poll(self) -> SnapTarget | None:
        """Return a target after movement has been quiet for ``settle_delay``."""
        if self._pending is None:
            return None
        if self.clock() - self._last_move_at < self.settle_delay:
            return None

        target = self._pending
        self._pending = None
        self._latched_key = (target.monitor_index, target.zone)
        return target

    def cancel_pending(self) -> None:
        self._pending = None

    def release_latch(self) -> None:
        """Allow a failed native snap to be attempted again."""
        self._latched_key = None


class _SDLRect(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_int),
        ("y", ctypes.c_int),
        ("w", ctypes.c_int),
        ("h", ctypes.c_int),
    ]


class SDLMonitorProvider:
    """Read usable monitor bounds from the SDL library used by Pygame."""

    def __init__(self, pygame_module) -> None:
        self.pygame = pygame_module
        self._sdl = self._load_sdl()

    def _library_candidates(self) -> Iterable[str]:
        discovered = ctypes.util.find_library("SDL2")
        if discovered:
            yield discovered

        pygame_dir = Path(self.pygame.__file__).resolve().parent
        if sys.platform == "win32":
            yield str(pygame_dir / "SDL2.dll")
        elif sys.platform == "darwin":
            yield "SDL2.framework/SDL2"
            yield str(pygame_dir / ".dylibs" / "libSDL2-2.0.0.dylib")
        else:
            yield "libSDL2-2.0.so.0"

    def _load_sdl(self):
        for candidate in self._library_candidates():
            try:
                library = ctypes.CDLL(candidate)
                library.SDL_GetDisplayBounds.argtypes = [
                    ctypes.c_int,
                    ctypes.POINTER(_SDLRect),
                ]
                library.SDL_GetDisplayBounds.restype = ctypes.c_int
                if hasattr(library, "SDL_GetDisplayUsableBounds"):
                    library.SDL_GetDisplayUsableBounds.argtypes = [
                        ctypes.c_int,
                        ctypes.POINTER(_SDLRect),
                    ]
                    library.SDL_GetDisplayUsableBounds.restype = ctypes.c_int
                return library
            except (AttributeError, OSError):
                continue
        return None

    def get_monitors(self) -> list[ScreenRect]:
        try:
            count = max(0, self.pygame.display.get_num_displays())
            monitors = self._get_sdl_bounds(count)
        except (
            AttributeError,
            OSError,
            TypeError,
            ValueError,
            ctypes.ArgumentError,
            self.pygame.error,
        ):
            monitors = []
        if monitors:
            return monitors
        return self._fallback_bounds()

    def _get_sdl_bounds(self, count: int) -> list[ScreenRect]:
        if self._sdl is None:
            return []

        monitors = []
        usable_bounds = getattr(self._sdl, "SDL_GetDisplayUsableBounds", None)
        for index in range(count):
            rect = _SDLRect()
            result = -1
            if usable_bounds is not None:
                result = usable_bounds(index, ctypes.byref(rect))
            if result != 0:
                result = self._sdl.SDL_GetDisplayBounds(index, ctypes.byref(rect))
            if result != 0 or rect.w <= 0 or rect.h <= 0:
                return []
            monitors.append(ScreenRect(rect.x, rect.y, rect.w, rect.h))
        return monitors

    def _fallback_bounds(self) -> list[ScreenRect]:
        """Graceful fallback when SDL bounds are unavailable.

        Pygame exposes monitor sizes but not their origins. We retain all
        monitors in stable horizontal order rather than failing window moves;
        the active SDL display index still resolves common multi-monitor setups.
        """
        try:
            sizes = self.pygame.display.get_desktop_sizes()
        except self.pygame.error:
            sizes = []
        monitors = []
        x = 0
        for width, height in sizes:
            if width > 0 and height > 0:
                monitors.append(ScreenRect(x, 0, width, height))
                x += width
        return monitors
