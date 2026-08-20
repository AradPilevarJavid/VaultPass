from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from vaultpass import app as app_module
from vaultpass.window_snap import ScreenRect, SnapTarget, SnapZone


class FakeSurface:
    def __init__(self, size):
        self._size = size

    def get_size(self):
        return self._size


class FakeNativeWindow:
    def __init__(self, rect):
        self._position = (rect.x, rect.y)
        self._size = (rect.width, rect.height)
        self.display_index = 0
        self.assignments = []

    @property
    def position(self):
        return self._position

    @position.setter
    def position(self, value):
        self.assignments.append(("position", value))
        self._position = value

    @property
    def size(self):
        return self._size

    @size.setter
    def size(self, value):
        self.assignments.append(("size", value))
        self._size = value


def make_app():
    app = app_module.PasswordManagerApp.__new__(app_module.PasswordManagerApp)
    app.width = 900
    app.height = 650
    app.screen = FakeSurface((900, 650))
    app.layout = Mock()
    app._snap_events_suppressed_until = 0.0
    app._expected_snap_rect = None
    return app


class PasswordManagerSnapIntegrationTests(unittest.TestCase):
    def test_native_resize_reuses_surface_without_recreating_window(self):
        app = make_app()
        app._native_window = FakeNativeWindow(ScreenRect(960, 0, 960, 1080))
        app._snap_manager = Mock()
        resized_surface = FakeSurface((960, 1080))

        with (
            patch.object(
                app_module.pygame.display,
                "get_surface",
                return_value=resized_surface,
            ),
            patch.object(app_module.pygame.display, "set_mode") as set_mode,
        ):
            app._handle_video_resize(SimpleNamespace(w=960, h=1080))

        set_mode.assert_not_called()
        self.assertIs(app.screen, resized_surface)
        self.assertEqual((app.width, app.height), (960, 1080))
        app.layout.assert_called_once_with()

    def test_resize_below_minimum_recreates_window_at_minimum_size(self):
        app = make_app()
        app._native_window = FakeNativeWindow(ScreenRect(0, 0, 900, 650))
        app._snap_manager = Mock()
        minimum_surface = FakeSurface(
            (app_module.MIN_WIDTH, app_module.MIN_HEIGHT)
        )

        with (
            patch.object(
                app_module.pygame.display,
                "set_mode",
                return_value=minimum_surface,
            ) as set_mode,
            patch.object(
                app, "_get_native_window", return_value=app._native_window
            ),
        ):
            app._handle_video_resize(SimpleNamespace(w=500, h=300))

        set_mode.assert_called_once_with(
            (app_module.MIN_WIDTH, app_module.MIN_HEIGHT),
            app_module.pygame.RESIZABLE,
        )
        self.assertEqual(
            (app.width, app.height),
            (app_module.MIN_WIDTH, app_module.MIN_HEIGHT),
        )
        app.layout.assert_called_once_with()

    def test_move_event_is_forwarded_with_monitor_and_display_index(self):
        app = make_app()
        app._native_window = FakeNativeWindow(ScreenRect(10, 20, 900, 650))
        app._monitor_provider = Mock()
        app._monitor_provider.get_monitors.return_value = [
            ScreenRect(0, 0, 1920, 1080)
        ]
        app._snap_manager = Mock()
        event = SimpleNamespace(x=15, y=25)

        with patch.object(app_module.time, "monotonic", return_value=1.0):
            app._handle_window_moved(event)

        app._snap_manager.on_window_moved.assert_called_once_with(
            ScreenRect(15, 25, 900, 650),
            [ScreenRect(0, 0, 1920, 1080)],
            preferred_monitor=0,
        )

    def test_apply_snap_resizes_then_positions_and_updates_layout(self):
        app = make_app()
        app._native_window = FakeNativeWindow(ScreenRect(50, 60, 900, 650))
        target = SnapTarget(
            SnapZone.RIGHT, 0, ScreenRect(960, 0, 960, 1080)
        )
        app._snap_manager = Mock()
        app._snap_manager.poll.return_value = target
        surface = FakeSurface((960, 1080))

        with (
            patch.object(
                app_module.pygame.display, "get_surface", return_value=surface
            ),
            patch.object(app_module.time, "monotonic", return_value=5.0),
        ):
            app._apply_pending_snap()

        self.assertEqual(
            app._native_window.assignments,
            [("size", (960, 1080)), ("position", (960, 0))],
        )
        self.assertIs(app.screen, surface)
        self.assertEqual((app.width, app.height), (960, 1080))
        self.assertEqual(app._expected_snap_rect, target.rect)
        self.assertGreater(app._snap_events_suppressed_until, 5.0)
        app.layout.assert_called_once_with()

    def test_apply_failure_rolls_back_and_releases_latch(self):
        app = make_app()

        class FailingWindow(FakeNativeWindow):
            @FakeNativeWindow.position.setter
            def position(self, value):
                if value == (960, 0):
                    raise OSError("window manager rejected position")
                self.assignments.append(("position", value))
                self._position = value

        app._native_window = FailingWindow(ScreenRect(50, 60, 900, 650))
        app._snap_manager = Mock()
        app._snap_manager.poll.return_value = SnapTarget(
            SnapZone.RIGHT, 0, ScreenRect(960, 0, 960, 1080)
        )
        original_surface = FakeSurface((900, 650))

        with patch.object(
            app_module.pygame.display,
            "get_surface",
            return_value=original_surface,
        ):
            app._apply_pending_snap()

        self.assertEqual(app._native_window.size, (900, 650))
        self.assertEqual(app._native_window.position, (50, 60))
        app._snap_manager.release_latch.assert_called_once_with()
        self.assertIsNone(app._expected_snap_rect)
        app.layout.assert_called_once_with()

    def test_suppressed_native_move_event_is_ignored(self):
        app = make_app()
        app._native_window = FakeNativeWindow(ScreenRect(0, 0, 900, 650))
        app._monitor_provider = Mock()
        app._snap_manager = Mock()

        with patch.object(app_module.time, "monotonic", return_value=1.0):
            app._snap_events_suppressed_until = 2.0
            app._handle_window_moved(SimpleNamespace(x=0, y=0))

        app._monitor_provider.get_monitors.assert_not_called()
        app._snap_manager.on_window_moved.assert_not_called()


if __name__ == "__main__":
    unittest.main()
