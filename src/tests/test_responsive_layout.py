"""Exercise the actual Pygame hit boxes without reading or writing a real vault."""

import os
import unittest
from itertools import combinations
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from vaultpass.app import PasswordManagerApp, Vault


SIZES = [(700, 500), (900, 500), (960, 540), (700, 650), (900, 650), (960, 1080), (1280, 720)]

# Buttons come from the live event dispatch list; these widgets also occupy space.
FIELDS = {
    "LOGIN": ("master_input",),
    "SETUP": ("master_input", "confirm_input"),
    "MAIN": (),
    "ADD": ("add_service", "add_username", "add_password"),
    "DELETE": ("del_search", "del_list", "edit_service", "edit_username", "edit_password"),
    "GENERATE": ("slider", "strength_meter"),
    "IMPORT": ("import_path",),
    "IMPORT_MANAGE": (
        "import_del_search", "import_del_list", "import_edit_service",
        "import_edit_username", "import_edit_password",
    ),
    "ABOUT": (),
}


class ResponsiveLayoutTests(unittest.TestCase):
    def setUp(self):
        self.vault = Mock(spec=Vault)
        self.app = PasswordManagerApp(vault=self.vault)

    def resize(self, size):
        self.app.screen = pygame.display.set_mode(size, pygame.RESIZABLE)
        self.app.width, self.app.height = size
        self.app.layout()

    @patch.object(Vault, "is_master_created", return_value=False)
    def test_visible_controls_fit_without_sharing_hit_boxes(self, _):
        for size in SIZES:
            self.resize(size)
            for state, fields in FIELDS.items():
                with self.subTest(size=size, state=state):
                    self.app.state = state
                    rects = {name: getattr(self.app, name).rect for name in fields}
                    rects.update((b.text, b.rect) for b in self.app._state_buttons())
                    if state == "GENERATE":
                        rects.update((t.text, t.rect) for t in self.app.gen_toggles.values())
                        rects["slider"] = self.app.slider.rect.union(self.app.slider.handle_rect)
                    message_top = self.app.status_pos[1] - self.app.body_font.get_height() // 2 - 5
                    for name, rect in rects.items():
                        self.assertGreater(min(rect.size), 0, name)
                        self.assertTrue(self.app.screen.get_rect().contains(rect), f"{name}: {rect}")
                        self.assertLessEqual(rect.bottom, message_top, f"{name} covers the status message")
                    for (a, ra), (b, rb) in combinations(rects.items(), 2):
                        self.assertFalse(ra.colliderect(rb), f"{a} {ra} overlaps {b} {rb}")

    def test_generated_result_and_strength_fit_above_actions(self):
        for size in SIZES:
            with self.subTest(size=size):
                self.resize(size)
                self.app.state = "GENERATE"
                label_bottom = self.app.result_label_pos[1] + self.app.body_font.get_height()
                result_bottom = self.app.result_text_y + self.app.mono_font.get_height()
                meter = self.app.strength_meter.rect
                self.assertLessEqual(label_bottom, self.app.result_text_y)
                self.assertLessEqual(result_bottom, meter.top)
                self.assertLessEqual(meter.bottom, min(b.rect.top for b in self.app._state_buttons()))

    def test_back_click_preserves_selected_account(self):
        self.resize((700, 500))
        account = "example.test"
        credentials = {account: {"service": account, "username": "user", "password": "sample"}}
        self.vault.load_credentials.return_value = credentials
        self.vault.load_imported_credentials.return_value = credentials
        self.vault.load_order.return_value = [account]
        self.vault.load_imported_order.return_value = [account]
        cases = (
            ("DELETE", "del_list", "del_back", "del_confirm", "MAIN"),
            ("IMPORT_MANAGE", "import_del_list", "import_del_back", "import_del_confirm", "IMPORT"),
        )
        for state, listing, back, delete, destination in cases:
            with self.subTest(state=state):
                self.vault.reset_mock()
                self.app.goto(state)
                getattr(self.app, listing).selected_index = 0
                pos = getattr(self.app, back).rect.center
                # Recreate the old collision independently of current layout:
                # the visible Back button must receive this click exclusively.
                getattr(self.app, delete).rect.center = pos
                events = [
                    pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=pos),
                    pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=pos),
                    pygame.event.Event(pygame.QUIT),
                ]
                self.app.running = True
                with (
                    patch.object(pygame.event, "get", side_effect=[events]),
                    patch.object(pygame, "quit"),
                    patch("sys.exit"),
                ):
                    self.app.run()
                self.assertEqual(self.app.state, destination)
                self.vault.delete_password.assert_not_called()
                self.vault.delete_imported_password.assert_not_called()
