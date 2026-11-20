"""Window-manager event sequences exercised through the real application loop."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from vaultpass.app import PasswordManagerApp
from vaultpass.window_snap import ScreenRect


event = pygame.event.Event


class WindowLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.app = PasswordManagerApp(vault=Mock())
        self.app.state = "ADD"
        self.app.add_service.text = "unfinished draft"
        self.app.add_service.focus()
        self.app.clock = Mock()
        self.start_pos = (85, 120)
        self.window = SimpleNamespace(position=self.start_pos, size=self.app.screen.get_size(), display_index=0)
        self.app._native_window = self.window
        self.app._monitor_provider = Mock()
        self.app._monitor_provider.get_monitors.return_value = [ScreenRect(0, 0, 1920, 1080)]
        self.frame = -1
        self.draws = {}
        self.flips = []
        self.snap_polls = []
        self.relayouts = []
        self.app._snap_manager.clock = lambda: self.frame

    def run_frames(self, frames):
        # Supply the surface the compositor would expose on each event poll;
        # it need not be ready in the same frame as WINDOWRESTORED.
        def get_events():
            self.frame += 1
            self.surface, events = frames[self.frame]
            if self.surface is not None:
                self.window.size = self.surface.get_size()
            return events

        layout, poll = self.app.layout, self.app._snap_manager.poll

        def track_layout():
            self.relayouts.append(self.frame)
            return layout()

        def track_snap():
            self.snap_polls.append(self.frame)
            return poll()

        def track_draw():
            self.draws[self.frame] = (self.app.width, self.app.height)

        with (
            patch.object(pygame.event, "get", side_effect=get_events),
            patch.object(pygame.display, "get_surface", side_effect=lambda: self.surface),
            patch.object(pygame.display, "set_mode", return_value=self.app.screen) as set_mode,
            patch.object(self.app, "_get_native_window", return_value=self.window),
            patch.object(self.app, "layout", side_effect=track_layout),
            patch.object(self.app, "draw", side_effect=track_draw),
            patch.object(self.app._snap_manager, "poll", side_effect=track_snap),
            patch.object(pygame.display, "flip", side_effect=lambda: self.flips.append(self.frame)),
            patch.object(pygame, "quit"),
            patch("sys.exit"),
        ):
            self.app.run()
        set_mode.assert_not_called()
        self.assertEqual(self.window.position, self.start_pos)
        self.assertEqual(self.app.add_service.text, "unfinished draft")
        self.assertEqual(self.app.add_service.cursor, len("unfinished draft"))
        self.assertEqual(self.app.state, "ADD")

    def test_repeated_minimize_restore_ignores_transient_geometry(self):
        original = self.app.screen
        resized = pygame.Surface((960, 730))
        last = pygame.Surface((800, 600))
        move = event(pygame.WINDOWMOVED, x=0, y=200)
        minimize = event(pygame.WINDOWMINIMIZED)
        restore = event(pygame.WINDOWRESTORED)
        zero_resize = event(pygame.VIDEORESIZE, w=0, h=0)
        self.run_frames([
            (original, [move]),  # Arms a snap which would fire on the next frame.
            (None, [minimize, move, zero_resize]),
            (None, []),
            (resized, [restore, event(pygame.VIDEORESIZE, w=960, h=730)]),
            (None, [minimize, zero_resize, move]),
            (None, []),
            (last, [restore, event(pygame.WINDOWSIZECHANGED, x=800, y=600)]),
            (last, [event(pygame.QUIT)]),
        ])
        for frame in (1, 2, 4, 5):
            self.assertNotIn(frame, self.draws)
            self.assertNotIn(frame, self.flips)
            self.assertNotIn(frame, self.snap_polls)
            self.assertNotIn(frame, self.relayouts)
        self.assertEqual(self.draws[3], resized.get_size())
        self.assertEqual(self.draws[6], last.get_size())
        self.assertEqual(self.relayouts.count(3), 1)
        self.assertEqual(self.relayouts.count(6), 1)

    def test_restore_with_delayed_drawable_and_size_notification(self):
        final = pygame.Surface((980, 700))
        self.run_frames([
            (None, [event(pygame.WINDOWMINIMIZED)]),
            (None, [event(pygame.WINDOWRESTORED)]),
            (final, [event(pygame.WINDOWSIZECHANGED, x=980, y=700)]),
            (final, []),
            (final, [event(pygame.QUIT)]),
        ])
        self.assertNotIn(0, self.flips)
        self.assertNotIn(1, self.flips)
        self.assertEqual(self.draws[3], final.get_size())
        self.assertIs(self.app.screen, final)
        self.assertEqual(self.relayouts.count(2), 1)
