import sys
import time

import pygame
import pyperclip

from .ui_theme import (
    ABOUT_LINES,
    ACCENT_BLUE,
    ACCENT_HOVER,
    BG_CARD,
    BG_DEEP,
    FOOTER_COLOR,
    FOOTER_TEXT,
    FONT_BODY,
    FONT_HEADING,
    FONT_MONO,
    FONT_SMALL,
    FONT_TITLE,
    FPS,
    FG_DIM,
    FG_WHITE,
    GREEN,
    HEIGHT,
    MASTER_PASSWORD_MAX_LENGTH,
    MASTER_PASSWORD_MIN_LENGTH,
    MIN_HEIGHT,
    MIN_WIDTH,
    RED,
    SNAP_EVENT_SUPPRESSION,
    SNAP_HYSTERESIS,
    SNAP_SETTLE_DELAY,
    SNAP_THRESHOLD,
    WHITE,
    WIDTH,
    YELLOW,
)
from .passwords import check_passwd_strength, generate_passwd
from .vault import Vault
from .links import open_service
from .window_snap import ScreenRect, SDLMonitorProvider, WindowSnapManager
from .updater import check_for_update, run_update_helper
from .activation import run_activation_gate, is_activated

try:
    from pygame._sdl2 import Window as SDLWindow
except ImportError:
    SDLWindow = None

pygame.init()


from .widgets import (
    Button, ScrollableList, SelectableList, Slider, StrengthMeter, TextInput,
    ToggleButton,
)

from .browser_menu import BrowserImportMenuMixin


from .menus.auth_menu import AuthMenuMixin
from .menus.add_menu import AddMenuMixin
from .menus.manage_menu import ManageMenuMixin
from .menus.generate_menu import GenerateMenuMixin


class PasswordManagerApp(AuthMenuMixin, AddMenuMixin, ManageMenuMixin, GenerateMenuMixin, BrowserImportMenuMixin):
    def __init__(self, vault=None):
        pygame.init()
        self.width = WIDTH
        self.height = HEIGHT
        self.screen = pygame.display.set_mode((self.width, self.height), pygame.RESIZABLE)
        pygame.display.set_caption(" VaultPass")
        self.clock = pygame.time.Clock()
        self.running = True
        self.vault = vault
        self.state = "LOGIN"
        self.message = ""
        self.message_timer = 0
        self.message_color = FG_WHITE
        self._native_window = self._get_native_window()
        self._monitor_provider = SDLMonitorProvider(pygame)
        self._snap_manager = WindowSnapManager(
            MIN_WIDTH,
            MIN_HEIGHT,
            threshold=SNAP_THRESHOLD,
            settle_delay=SNAP_SETTLE_DELAY,
            hysteresis=SNAP_HYSTERESIS,
        )
        self._snap_events_suppressed_until = 0.0
        self._expected_snap_rect = None

        self.build_widgets()
        self.layout()
        # Make the login form ready for immediate typing when the app opens.
        self.master_input.focus()

    def _get_native_window(self):
        """Return Pygame's SDL2 window adapter when the backend supports it."""
        if SDLWindow is None:
            return None
        try:
            return SDLWindow.from_display_module()
        except (AttributeError, pygame.error, TypeError):
            return None

    def _window_rect(self, event=None):
        """Read the current window rectangle in virtual-desktop coordinates."""
        if self._native_window is None:
            return None
        try:
            if event is not None and hasattr(event, "x") and hasattr(event, "y"):
                position = int(event.x), int(event.y)
            else:
                position = tuple(map(int, self._native_window.position))
            width, height = map(int, self._native_window.size)
        except (AttributeError, pygame.error, TypeError, ValueError):
            return None
        if width <= 0 or height <= 0:
            return None
        return ScreenRect(position[0], position[1], width, height)

    def _active_monitor_index(self):
        if self._native_window is None:
            return None
        try:
            return int(self._native_window.display_index)
        except (AttributeError, pygame.error, TypeError, ValueError):
            return None

    def _handle_window_moved(self, event):
        """Collect native move events; snapping occurs after movement settles."""
        now = time.monotonic()
        if now < self._snap_events_suppressed_until:
            return
        self._expected_snap_rect = None

        window_rect = self._window_rect(event)
        if window_rect is None:
            return
        try:
            monitors = self._monitor_provider.get_monitors()
        except (AttributeError, OSError, pygame.error):
            # Window movement must remain usable even if monitor discovery fails.
            self._snap_manager.cancel_pending()
            return
        self._snap_manager.on_window_moved(
            window_rect,
            monitors,
            preferred_monitor=self._active_monitor_index(),
        )

    def _apply_pending_snap(self):
        if self._native_window is None:
            self._snap_manager.cancel_pending()
            return
        target = self._snap_manager.poll()
        if target is None:
            return

        old_rect = self._window_rect()
        try:
            # Resize first because some window managers adjust the position when
            # constraining a newly sized window; setting position last produces
            # a stable final edge alignment.
            self._native_window.size = (target.rect.width, target.rect.height)
            self._native_window.position = (target.rect.x, target.rect.y)

            # SDL replaces the display Surface after a native resize.
            current_surface = pygame.display.get_surface()
            if current_surface is None:
                raise pygame.error("display surface unavailable after snapping")
            self.screen = current_surface
            self.width, self.height = current_surface.get_size()
            if (self.width, self.height) != (
                target.rect.width,
                target.rect.height,
            ):
                raise pygame.error("window manager rejected snap dimensions")
            self.layout()
            self._expected_snap_rect = target.rect
            self._snap_events_suppressed_until = (
                time.monotonic() + SNAP_EVENT_SUPPRESSION
            )
        except (AttributeError, OSError, pygame.error, TypeError, ValueError):
            self._snap_manager.release_latch()
            self._expected_snap_rect = None
            if old_rect is not None:
                try:
                    self._native_window.size = (old_rect.width, old_rect.height)
                    self._native_window.position = (old_rect.x, old_rect.y)
                except (AttributeError, OSError, pygame.error, TypeError, ValueError):
                    pass
            current_surface = pygame.display.get_surface()
            if current_surface is not None:
                self.screen = current_surface
                self.width, self.height = current_surface.get_size()
                self.layout()

    def _handle_video_resize(self, event):
        """Synchronize the UI after the compositor resizes the native window.

        Pygame 2 updates the display Surface automatically for a resizable
        window. Calling ``set_mode`` again here recreates the SDL window on some
        Linux compositors, including KDE, which can discard KWin's snapped
        position and recenter the window.
        """
        requested_size = int(event.w), int(event.h)
        clamped_size = (
            max(requested_size[0], MIN_WIDTH),
            max(requested_size[1], MIN_HEIGHT),
        )

        if clamped_size != requested_size:
            # Recreating the window is only necessary when enforcing the
            # application's minimum dimensions.
            self.screen = pygame.display.set_mode(
                clamped_size, pygame.RESIZABLE
            )
            self._native_window = self._get_native_window()
            self.width, self.height = clamped_size
        else:
            current_surface = pygame.display.get_surface()
            if current_surface is None:
                return
            self.screen = current_surface
            self.width, self.height = current_surface.get_size()

        self._snap_manager.cancel_pending()
        self._expected_snap_rect = None
        self.layout()

    def build_widgets(self):
        self.title_font = FONT_TITLE
        self.heading_font = FONT_HEADING
        self.body_font = FONT_BODY
        self.small_font = FONT_SMALL
        self.mono_font = FONT_MONO

        self.master_input = TextInput(
            0, 0, 300, 44, "Master Password", password=True,
            font=self.body_font, max_length=MASTER_PASSWORD_MAX_LENGTH
        )
        self.confirm_input = TextInput(
            0, 0, 300, 44, "Confirm Password", password=True,
            font=self.body_font, max_length=MASTER_PASSWORD_MAX_LENGTH
        )
        self.login_btn = Button(0, 0, 150, 44, "Unlock", callback=self.do_login, font=self.body_font)
        self.setup_btn = Button(0, 0, 150, 44, "Create Vault", callback=self.do_setup, font=self.body_font)
        self.create_shortcut_btn = Button(0, 0, 150, 44, "Create Vault", color=BG_CARD, text_color=ACCENT_BLUE,
                                          callback=lambda: self.goto("SETUP"), font=self.body_font)

        self.del_btn = Button(0, 0, 240, 50, "Manage Passwords", callback=lambda: self.goto("DELETE"),
                              font=self.body_font)
        self.gen_btn = Button(0, 0, 240, 50, "Generate Password", callback=lambda: self.goto("GENERATE"),
                              font=self.body_font)
        self.import_btn = Button(
            0, 0, 240, 50, "Import Browser Passwords",
            callback=lambda: self.goto("IMPORT"), font=self.body_font
        )
        self.about_btn = Button(0, 0, 240, 50, "About", callback=lambda: self.goto("ABOUT"),
                                font=self.body_font)
        self.quit_btn = Button(0, 0, 240, 50, "Quit", color=RED, callback=self.quit, font=self.body_font)

        self.add_service = TextInput(0, 0, 320, 44, "Service name", font=self.body_font)
        self.add_username = TextInput(0, 0, 320, 44, "Username", font=self.body_font)
        self.add_password = TextInput(0, 0, 320, 44, "Password", password=True, font=self.body_font)
        self.add_save = Button(0, 0, 140, 44, "Save", callback=self.do_add, font=self.body_font)
        self.add_back = Button(0, 0, 140, 44, "Back", color=BG_CARD, text_color=FG_WHITE,
                               callback=lambda: self.goto("MAIN"), font=self.body_font)
        self.add_show_pw_btn = Button(0, 0, 60, 44, "Show", color=BG_CARD, text_color=FG_WHITE,
                                      callback=self.toggle_add_password_visibility, font=self.body_font)

        self.del_search = TextInput(0, 0, 400, 36, placeholder="Search accounts...", font=self.body_font)
        self.del_list = SelectableList(0, 0, 400, 270, item_height=56,
                                       body_font=self.body_font, mono_font=self.mono_font,
                                       on_reorder=self.reorder_saved_passwords,
                                       on_open=self.open_saved_service)
        self.edit_service = TextInput(0, 0, 320, 44, "Service name", font=self.body_font)
        self.edit_username = TextInput(0, 0, 320, 44, "Username", font=self.body_font)
        self.edit_password = TextInput(0, 0, 320, 44, "Password", password=True, font=self.body_font)
        self.edit_save = Button(0, 0, 150, 44, "Save", callback=self.do_update, font=self.body_font)
        self.edit_save_new = Button(
            0, 0, 150, 44, "Save New",
            callback=self.do_save_new, font=self.body_font
        )
        self.edit_show_pw_btn = Button(0, 0, 60, 44, "Show", color=BG_CARD, text_color=FG_WHITE,
                                       callback=self.toggle_edit_password_visibility, font=self.body_font)
        self.del_confirm = Button(0, 0, 140, 44, "Delete", color=RED, callback=self.do_delete, font=self.body_font)
        self.del_copy = Button(0, 0, 150, 44, "Copy Pass", callback=self.do_copy_selected, font=self.body_font)
        self.del_back = Button(0, 0, 140, 44, "Back", color=BG_CARD, text_color=FG_WHITE,
                               callback=lambda: self.goto("MAIN"), font=self.body_font)
        self.del_all_items = []
        self.del_credentials = {}
        self._selected_service = None
        self._del_last_query = ""
        self.import_del_search = TextInput(0, 0, 400, 36, placeholder="Search imported accounts...", font=self.body_font)
        self.import_del_list = SelectableList(
            0, 0, 400, 270, item_height=56,
            body_font=self.body_font, mono_font=self.mono_font,
            on_reorder=self.reorder_imported_passwords,
            on_open=self.open_imported_service,
        )
        self.import_del_all_items = []
        self.import_del_credentials = {}
        self._selected_import_service = None
        self._import_del_last_query = ""
        self.import_edit_service = TextInput(0, 0, 320, 44, "Service name", font=self.body_font)
        self.import_edit_username = TextInput(0, 0, 320, 44, "Username", font=self.body_font)
        self.import_edit_password = TextInput(0, 0, 320, 44, "Password", password=True, font=self.body_font)
        self.import_edit_save = Button(0, 0, 150, 44, "Save", callback=self.do_imported_update, font=self.body_font)
        self.import_edit_show_pw_btn = Button(0, 0, 60, 44, "Show", color=BG_CARD, text_color=FG_WHITE,
                                              callback=self.toggle_imported_edit_password_visibility, font=self.body_font)
        self.import_del_confirm = Button(0, 0, 140, 44, "Delete", color=RED, callback=self.do_imported_delete, font=self.body_font)
        self.import_del_copy = Button(0, 0, 150, 44, "Copy Pass", callback=self.do_copy_imported_selected, font=self.body_font)
        self.import_del_back = Button(0, 0, 140, 44, "Back", color=BG_CARD, text_color=FG_WHITE,
                                      callback=lambda: self.goto("IMPORT"), font=self.body_font)

        self.slider = Slider(0, 0, 400, min_val=4, max_val=32, init_val=16)
        self.gen_toggles = {
            "upper": ToggleButton(0, 0, 110, 34, "ABC", active=True, font=self.small_font),
            "lower": ToggleButton(0, 0, 110, 34, "abc", active=True, font=self.small_font),
            "digits": ToggleButton(0, 0, 110, 34, "123", active=True, font=self.small_font),
            "punctuation": ToggleButton(0, 0, 110, 34, "!@#", active=True, font=self.small_font),
        }
        self.gen_display = ""
        self.strength_meter = StrengthMeter(0, 0, 400, 20)
        self.gen_button = Button(0, 0, 130, 44, "Generate", callback=self.do_generate, font=self.body_font)
        self.gen_copy = Button(0, 0, 110, 44, "Copy", callback=self.do_copy_generated, font=self.body_font)
        self.gen_save = Button(0, 0, 150, 44, "Save to Vault", color=GREEN, callback=self.do_save_generated,
                               font=self.body_font)
        self.gen_back = Button(0, 0, 100, 44, "Back", color=BG_CARD, text_color=FG_WHITE,
                               callback=lambda: self.goto("MAIN"), font=self.body_font)
        self.import_browser = "chrome"
        self.import_chrome = Button(
            0, 0, 150, 40, "Chrome", callback=lambda: self.select_import_browser("chrome"),
            font=self.body_font
        )
        self.import_firefox = Button(
            0, 0, 150, 40, "Firefox", color=BG_CARD, text_color=FG_WHITE,
            callback=lambda: self.select_import_browser("firefox"), font=self.body_font
        )
        self.import_path = TextInput(
            0, 0, 520, 44, "Path to exported CSV file",
            font=self.body_font, max_length=1024
        )
        self.import_browse = Button(
            0, 0, 110, 44, "Browse", color=BG_CARD, text_color=FG_WHITE,
            callback=self.choose_import_file, font=self.body_font
        )
        self.import_run = Button(
            0, 0, 150, 44, "Import", color=GREEN,
            callback=self.do_import, font=self.body_font
        )
        self.import_back = Button(
            0, 0, 120, 44, "Back", color=BG_CARD, text_color=FG_WHITE,
            callback=lambda: self.goto("MAIN"), font=self.body_font
        )
        self.import_manage = Button(
            600, 0, 220, 44, "Manage Imported", color=BG_CARD,
            text_color=FG_WHITE, callback=lambda: self.goto("IMPORT_MANAGE"),
            font=self.body_font
        )
        self.about_back = Button(0, 0, 140, 44, "Back", color=BG_CARD, text_color=FG_WHITE,
                                 callback=lambda: self.goto("MAIN"), font=self.body_font)
        self.about_scroll = 0

    def layout(self):
        w, h = self.width, self.height
        cx = w // 2
        margin = 40
        gap = 55

        card_w, card_h = 400, 320
        self.card_rect = pygame.Rect(cx - card_w // 2, 200, card_w, card_h)
        self.title_pos = (cx, 30 + self.title_font.get_height() // 2)
        self.subtitle_y = self.card_rect.top + 10

        self.master_input.rect.size = (300, 44)
        self.master_input.rect.centerx = cx
        self.master_input.rect.top = self.card_rect.top + 55

        self.confirm_input.rect.size = (300, 44)
        self.confirm_input.rect.centerx = cx
        self.confirm_input.rect.top = self.master_input.rect.bottom + 15

        self.login_btn.rect.size = (150, 44)
        self.login_btn.rect.centerx = cx
        self.login_btn.rect.top = self.master_input.rect.bottom + 20

        self.setup_btn.rect.size = (150, 44)
        self.setup_btn.rect.centerx = cx
        self.setup_btn.rect.top = self.confirm_input.rect.bottom + 15

        self.create_shortcut_btn.rect.size = (150, 44)
        self.create_shortcut_btn.rect.centerx = cx
        self.create_shortcut_btn.rect.top = self.login_btn.rect.bottom + 5

        btn_w, btn_h = 240, 50
        start_y = 180
        spacing = 25
        btns = [self.del_btn, self.gen_btn, self.import_btn, self.about_btn, self.quit_btn]
        for i, btn in enumerate(btns):
            btn.rect.size = (btn_w, btn_h)
            btn.rect.centerx = cx
            btn.rect.top = start_y + i * (btn_h + spacing)

        left_col = cx - 200
        self.add_service.rect.topleft = (left_col, 180)
        self.add_service.rect.size = (320, 44)

        self.add_username.rect.topleft = (left_col, self.add_service.rect.bottom + 16)
        self.add_username.rect.size = (320, 44)

        self.add_password.rect.topleft = (left_col, self.add_username.rect.bottom + 16)
        self.add_password.rect.size = (320, 44)

        self.add_show_pw_btn.rect.midleft = (self.add_password.rect.right + 10, self.add_password.rect.centery)
        self.add_show_pw_btn.rect.size = (60, 44)

        self.add_save.rect.topleft = (left_col, self.add_password.rect.bottom + 30)
        self.add_save.rect.size = (140, 44)

        self.add_back.rect.topleft = (left_col + 160, self.add_password.rect.bottom + 30)
        self.add_back.rect.size = (140, 44)

        manage_top = 140
        manage_gap = 24
        list_w = max(230, int((w - 2 * margin - manage_gap) * 0.38))
        editor_x = margin + list_w + manage_gap
        editor_w = w - margin - editor_x

        self.del_search.rect.topleft = (margin, manage_top)
        self.del_search.rect.size = (list_w, 36)

        list_top = self.del_search.rect.bottom + 10
        list_height = h - list_top - 70
        self.del_list.rect = pygame.Rect(margin, list_top, list_w, list_height)
        self.del_list.item_height = 56

        field_w = max(220, editor_w - 20)
        field_x = editor_x + 10
        field_y = manage_top + 35
        self.edit_service.rect = pygame.Rect(field_x, field_y, field_w, 44)
        self.edit_username.rect = pygame.Rect(field_x, self.edit_service.rect.bottom + 14, field_w, 44)
        self.edit_password.rect = pygame.Rect(
            field_x, self.edit_username.rect.bottom + 14, max(140, field_w - 70), 44
        )
        self.edit_show_pw_btn.rect = pygame.Rect(
            self.edit_password.rect.right + 10, self.edit_password.rect.y, 60, 44
        )

        action_y = self.edit_password.rect.bottom + 24
        self.edit_save.rect = pygame.Rect(field_x, action_y, 150, 44)
        self.edit_save_new.rect = pygame.Rect(field_x + 165, action_y, 150, 44)
        self.del_copy.rect = pygame.Rect(field_x, action_y + 58, 150, 44)
        self.del_confirm.rect = pygame.Rect(field_x + 165, action_y + 58, 140, 44)

        by = h - margin - 44
        self.del_back.rect.size = (140, 44)
        self.del_back.rect.topright = (w - margin, by)

        y = 110

        self.length_label_pos = (margin, y + 25)
        y += 25
        self.slider.rect.topleft = (margin, y + 25)
        self.slider.rect.size = (w - 2 * margin - 90, 16)
        self.slider.update_handle_pos()
        y = self.slider.rect.bottom + gap

        self.include_label_pos = (margin, y)
        y += 25
        toggle_w, toggle_gap = 110, 15
        for i, key in enumerate(["upper", "lower", "digits", "punctuation"]):
            btn = self.gen_toggles[key]
            btn.rect.size = (toggle_w, 34)
            btn.rect.topleft = (margin + i * (toggle_w + toggle_gap), y)
        y += 34 + gap

        self.result_label_pos = (margin, y)
        y += 25
        self.result_text_y = y
        y += self.body_font.get_height() + gap

        self.strength_meter.rect.topleft = (margin, y)
        self.strength_meter.rect.size = (w - 2 * margin - 90, 20)

        by = h - margin - 44
        self.gen_button.rect.topleft = (margin, by)
        self.gen_copy.rect.topleft = (self.gen_button.rect.right + 15, by)
        self.gen_save.rect.topleft = (self.gen_copy.rect.right + 15, by)
        self.gen_back.rect.topright = (w - margin, by)
        import_panel_w = min(760, w - 2 * margin)
        import_panel_left = (w - import_panel_w) // 2
        import_top = 155
        import_selector_w = min(320, import_panel_w - 40)
        selector_gap = 16
        browser_btn_w = (import_selector_w - selector_gap) // 2
        self.import_chrome.rect.size = (browser_btn_w, 40)
        self.import_firefox.rect.size = (browser_btn_w, 40)
        self.import_chrome.rect.topleft = (
            cx - (browser_btn_w * 2 + selector_gap) // 2, import_top
        )
        self.import_firefox.rect.topleft = (
            self.import_chrome.rect.right + selector_gap, import_top
        )
        path_gap = 12
        browse_w = 110
        path_width = max(220, import_panel_w - 40 - browse_w - path_gap)
        self.import_path.rect.topleft = (import_panel_left + 20, import_top + 78)
        self.import_path.rect.size = (path_width, 44)
        self.import_browse.rect.topleft = (self.import_path.rect.right + 12, self.import_path.rect.top)
        self.import_run.rect.topleft = (import_panel_left + 60, self.import_path.rect.bottom + 30)
        self.import_run.rect.centerx = cx
        self.import_back.rect.size = (120, 44)
        self.import_back.rect.bottomright = (w - margin, h - margin)
        self.import_manage.rect.size = (self.import_manage.rect.width, 44)
        self.import_manage.rect.bottomleft = (margin, self.import_back.rect.bottom)
        self.about_back.rect.size = (140, 44)
        self.about_back.rect.bottomright = (w - margin, h - margin)

        self.status_pos = (cx, h - 40)

        self.del_list._clamp_scroll()
        self.import_del_search.rect.topleft = (margin, manage_top)
        self.import_del_search.rect.size = (list_w, 36)
        import_list_top = self.import_del_search.rect.bottom + 10
        self.import_del_list.rect = pygame.Rect(margin, import_list_top, list_w, list_height)
        self.import_del_list.item_height = 56
        import_editor_x = editor_x
        import_field_x = import_editor_x + 10
        import_field_w = max(220, editor_w - 20)
        import_field_y = manage_top + 35
        self.import_edit_service.rect = pygame.Rect(import_field_x, import_field_y, import_field_w, 44)
        self.import_edit_username.rect = pygame.Rect(import_field_x, self.import_edit_service.rect.bottom + 14, import_field_w, 44)
        self.import_edit_password.rect = pygame.Rect(import_field_x, self.import_edit_username.rect.bottom + 14, max(140, import_field_w - 70), 44)
        self.import_edit_show_pw_btn.rect = pygame.Rect(self.import_edit_password.rect.right + 10, self.import_edit_password.rect.y, 60, 44)
        import_action_y = self.import_edit_password.rect.bottom + 24
        self.import_edit_save.rect = pygame.Rect(import_field_x, import_action_y, 150, 44)
        self.import_del_copy.rect = pygame.Rect(import_field_x, import_action_y + 58, 150, 44)
        self.import_del_confirm.rect = pygame.Rect(import_field_x + 165, import_action_y + 58, 140, 44)
        self.import_del_back.rect.size = (140, 44)
        self.import_del_back.rect.topright = (w - margin, by)
        self.import_del_list._clamp_scroll()

    def goto(self, state):
        self.state = state
        self.message = ""
        if state == "ABOUT":
            self.about_scroll = 0
        if state == "IMPORT":
            self.select_import_browser(self.import_browser)
        if state == "IMPORT_MANAGE":
            self.refresh_imported_list()
        if state == "DELETE":
            self.refresh_delete_list()
        elif state == "GENERATE":
            self.gen_display = ""
            self.strength_meter.set_value(0)
            for tog in self.gen_toggles.values():
                tog.reset_hover()
        for btn in self._state_buttons():
            btn.reset_hover()

    def toggle_add_password_visibility(self):
        self.add_password.toggle_password_visibility()
        self.add_show_pw_btn.text = "Hide" if not self.add_password.password else "Show"

    def toggle_edit_password_visibility(self):
        self.edit_password.toggle_password_visibility()
        self.edit_show_pw_btn.text = "Hide" if not self.edit_password.password else "Show"

    def toggle_imported_edit_password_visibility(self):
        self.import_edit_password.toggle_password_visibility()
        self.import_edit_show_pw_btn.text = "Hide" if not self.import_edit_password.password else "Show"

    def set_message(self, msg, color=FG_WHITE):
        self.message = msg
        self.message_color = color
        self.message_timer = 90

    def quit(self):
        self.running = False

    def _focus_order(self):
        if self.state == "LOGIN":
            return [self.master_input]
        if self.state == "SETUP":
            return [self.master_input, self.confirm_input]
        if self.state == "ADD":
            return [self.add_service, self.add_username, self.add_password]
        if self.state == "IMPORT":
            return [self.import_path]
        if self.state == "IMPORT_MANAGE":
            return [self.import_del_search, self.import_edit_service, self.import_edit_username, self.import_edit_password]
        if self.state == "DELETE":
            return [self.del_search, self.edit_service, self.edit_username, self.edit_password]
        return []

    def _cycle_focus(self, reverse=False):
        fields = self._focus_order()
        if not fields:
            return
        active_index = next((i for i, field in enumerate(fields) if field.active), -1)
        if active_index >= 0:
            next_index = (active_index + (-1 if reverse else 1)) % len(fields)
        else:
            next_index = len(fields) - 1 if reverse else 0
        for field in fields:
            field.blur()
        fields[next_index].focus()

    def _clear_focus(self):
        for field in self._focus_order():
            field.blur()

    def _handle_escape(self):
        back_buttons = {
            "ADD": self.add_back,
            "DELETE": self.del_back,
            "GENERATE": self.gen_back,
            "IMPORT": self.import_back,
            "IMPORT_MANAGE": self.import_del_back,
            "ABOUT": self.about_back,
        }
        button = back_buttons.get(self.state)
        if button is not None and button.callback:
            button.callback()
            return
        self._clear_focus()

    def _handle_main_menu_shortcut(self, event):
        if (
            self.state != "MAIN"
            or event.type != pygame.KEYDOWN
            or not (event.mod & pygame.KMOD_ALT)
        ):
            return False

        shortcut_key = pygame.key.name(event.key).lower()
        target_state = {"m": "DELETE", "g": "GENERATE", "i": "IMPORT", "a": "ABOUT"}.get(shortcut_key)
        buttons = {
            "DELETE": self.del_btn,
            "GENERATE": self.gen_btn,
            "IMPORT": self.import_btn,
            "ABOUT": self.about_btn,
        }
        button = buttons.get(target_state)
        if event.key == pygame.K_q:
            button = self.quit_btn
        if button is None:
            return False
        if button.callback:
            button.callback()
        return True

    def run(self):
        while self.running:
            self.clock.tick(FPS)
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    self.running = False

                elif event.type == pygame.VIDEORESIZE:
                    self._handle_video_resize(event)

                elif event.type == pygame.WINDOWMOVED:
                    self._handle_window_moved(event)

                elif self.state == "ABOUT" and event.type == pygame.MOUSEWHEEL:
                    self.about_scroll -= event.y * 28
                    self.about_scroll = max(0, self.about_scroll)

                if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                    self._cycle_focus(reverse=bool(event.mod & pygame.KMOD_SHIFT))
                    continue
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self._handle_escape()
                    continue
                if self._handle_main_menu_shortcut(event):
                    continue

                if self.state in ("LOGIN", "SETUP"):
                    self.master_input.handle_event(event)
                    if self.state == "SETUP":
                        self.confirm_input.handle_event(event)
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                        self.do_login() if self.state == "LOGIN" else self.do_setup()
                elif self.state == "ADD":
                    self.add_service.handle_event(event)
                    self.add_username.handle_event(event)
                    self.add_password.handle_event(event)
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                        self.do_add()
                elif self.state == "DELETE":
                    self.del_search.handle_event(event)
                    if self.del_search.get_text() != self._del_last_query:
                        self._del_last_query = self.del_search.get_text()
                        self._apply_del_filter()
                    self.del_list.handle_event(event)
                    selected = self.del_list.get_selected_item()
                    if selected and selected != self._selected_service:
                        self.load_manage_editor(selected)
                    self.edit_service.handle_event(event)
                    self.edit_username.handle_event(event)
                    self.edit_password.handle_event(event)
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                        self.do_update()
                elif self.state == "IMPORT_MANAGE":
                    self.import_del_search.handle_event(event)
                    if self.import_del_search.get_text() != self._import_del_last_query:
                        self._import_del_last_query = self.import_del_search.get_text()
                        self._apply_imported_filter()
                    self.import_del_list.handle_event(event)
                    selected = self.import_del_list.get_selected_item()
                    if selected and selected != self._selected_import_service:
                        self.load_imported_editor(selected)
                    self.import_edit_service.handle_event(event)
                    self.import_edit_username.handle_event(event)
                    self.import_edit_password.handle_event(event)
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                        self.do_imported_update()
                elif self.state == "GENERATE":
                    self.slider.handle_event(event)
                    for tog in self.gen_toggles.values():
                        tog.handle_event(event)
                elif self.state == "IMPORT":
                    self.import_path.handle_event(event)
                    if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                        self.do_import()

                for btn in self._state_buttons():
                    btn.handle_event(event)

            self._apply_pending_snap()

            self.master_input.update()
            self.confirm_input.update()
            self.add_service.update()
            self.add_username.update()
            self.add_password.update()
            self.del_search.update()
            self.edit_service.update()
            self.edit_username.update()
            self.edit_password.update()
            self.import_path.update()
            self.import_del_search.update()
            self.import_edit_service.update()
            self.import_edit_username.update()
            self.import_edit_password.update()

            if self.message_timer > 0:
                self.message_timer -= 1
                if self.message_timer == 0:
                    self.message = ""

            self.draw()
            pygame.display.flip()
        pygame.quit()
        sys.exit()

    def _state_buttons(self):
        if self.state == "LOGIN":
            btns = [self.login_btn]
            if not Vault.is_master_created():
                btns.append(self.create_shortcut_btn)
            return btns
        if self.state == "SETUP":
            return [self.setup_btn]
        if self.state == "MAIN":
            return [self.del_btn, self.gen_btn, self.import_btn, self.about_btn, self.quit_btn]
        if self.state == "ADD":
            return [self.add_save, self.add_back, self.add_show_pw_btn]
        if self.state == "DELETE":
            return [
                self.edit_save, self.edit_show_pw_btn,
                self.edit_save_new, self.del_confirm, self.del_copy, self.del_back
            ]
        if self.state == "GENERATE":
            return [self.gen_button, self.gen_copy, self.gen_save, self.gen_back]
        if self.state == "IMPORT":
            return [
                self.import_chrome, self.import_firefox, self.import_browse,
                self.import_run, self.import_manage, self.import_back,
            ]
        if self.state == "IMPORT_MANAGE":
            return [
                self.import_edit_save, self.import_edit_show_pw_btn,
                self.import_del_confirm, self.import_del_copy, self.import_del_back,
            ]
        if self.state == "ABOUT":
            return [self.about_back]
        return []

    def draw_centered(self, surface, text, font, color, center):
        surf = font.render(text, True, color)
        rect = surf.get_rect(center=center)
        surface.blit(surf, rect)

    def draw(self):
        self.screen.fill(BG_DEEP)
        margin = 40

        self.draw_centered(self.screen, " VaultPass", self.title_font, ACCENT_BLUE, self.title_pos)

        if self.state in ("LOGIN", "SETUP"):
            pygame.draw.rect(self.screen, BG_CARD, self.card_rect, border_radius=16)

            sub = "Enter master password" if self.state == "LOGIN" else "Create master password"
            self.draw_centered(self.screen, sub, self.heading_font, FG_WHITE,
                               (self.width // 2, self.card_rect.top + 30))

            self.master_input.draw(self.screen)
            if self.state == "SETUP":
                self.confirm_input.draw(self.screen)

            if self.state == "LOGIN":
                self.login_btn.draw(self.screen)
                if not Vault.is_master_created():
                    hint = self.small_font.render("No vault found.", True, FG_DIM)
                    hint_rect = hint.get_rect(center=(self.width // 2, self.create_shortcut_btn.rect.bottom + 20))
                    self.screen.blit(hint, hint_rect)
                    self.create_shortcut_btn.draw(self.screen)
            else:
                self.setup_btn.draw(self.screen)

        elif self.state == "MAIN":
            for b in [self.del_btn, self.gen_btn, self.import_btn, self.about_btn, self.quit_btn]:
                b.draw(self.screen)

        elif self.state == "ADD":
            self.draw_centered(self.screen, "Add New Password", self.heading_font, FG_WHITE,
                               (self.width // 2, 120))
            self.add_service.draw(self.screen)
            self.add_username.draw(self.screen)
            self.add_password.draw(self.screen)
            self.add_show_pw_btn.draw(self.screen)
            self.add_save.draw(self.screen)
            self.add_back.draw(self.screen)

        elif self.state == "DELETE":
            self.draw_centered(self.screen, "Manage Saved Passwords", self.heading_font, FG_WHITE,
                               (self.width // 2, 110))
            self.del_search.draw(self.screen)
            self.del_list.draw(self.screen)
            editor_card = pygame.Rect(
                self.edit_service.rect.x - 10,
                self.del_search.rect.y,
                self.width - margin - self.edit_service.rect.x + 10,
                self.del_confirm.rect.bottom - self.del_search.rect.y + 16,
            )
            pygame.draw.rect(self.screen, BG_CARD, editor_card, border_radius=12)
            edit_title = self.body_font.render(
                "Account details" if self._selected_service else "Select an account to edit",
                True, FG_WHITE if self._selected_service else FG_DIM
            )
            self.screen.blit(edit_title, (self.edit_service.rect.x, self.del_search.rect.y + 8))
            self.edit_service.draw(self.screen)
            self.edit_username.draw(self.screen)
            self.edit_password.draw(self.screen)
            self.edit_show_pw_btn.draw(self.screen)
            self.edit_save.draw(self.screen)
            self.edit_save_new.draw(self.screen)
            self.del_confirm.draw(self.screen)
            self.del_copy.draw(self.screen)
            self.del_back.draw(self.screen)

        elif self.state == "GENERATE":
            self.draw_centered(self.screen, "Generate Password", self.heading_font, FG_WHITE,
                               (self.width // 2, 120))

            self.screen.blit(self.body_font.render("Length:", True, FG_WHITE), self.length_label_pos)
            self.slider.draw(self.screen)

            self.screen.blit(self.body_font.render("Include:", True, FG_WHITE), self.include_label_pos)
            for tog in self.gen_toggles.values():
                tog.draw(self.screen)

            self.screen.blit(self.body_font.render("Result:", True, FG_WHITE), self.result_label_pos)
            if self.gen_display:
                result_text = self.mono_font.render(self.gen_display, True, FG_WHITE)
                self.screen.blit(result_text, (margin, self.result_text_y))
                self.strength_meter.draw(self.screen)

            self.gen_button.draw(self.screen)
            self.gen_copy.draw(self.screen)
            self.gen_save.draw(self.screen)
            self.gen_back.draw(self.screen)

        elif self.state == "IMPORT":
            import_panel = pygame.Rect(
                (self.width - min(760, self.width - 80)) // 2,
                92,
                min(760, self.width - 80),
                340,
            )
            pygame.draw.rect(self.screen, BG_CARD, import_panel, border_radius=14)
            self.draw_centered(
                self.screen, "Import Browser Passwords", self.heading_font, FG_WHITE,
                (self.width // 2, 110)
            )
            hint = self.small_font.render(
                "Export passwords as CSV from Chrome or Firefox, then select the file.",
                True, FG_DIM,
            )
            self.screen.blit(hint, hint.get_rect(center=(self.width // 2, 140)))
            self.import_chrome.draw(self.screen)
            self.import_firefox.draw(self.screen)
            self.import_path.draw(self.screen)
            self.import_browse.draw(self.screen)
            self.import_run.draw(self.screen)
            self.import_manage.draw(self.screen)
            self.import_back.draw(self.screen)

        elif self.state == "IMPORT_MANAGE":
            self.draw_centered(self.screen, "Manage Imported Passwords", self.heading_font, FG_WHITE,
                               (self.width // 2, 110))
            self.import_del_search.draw(self.screen)
            self.import_del_list.draw(self.screen)
            editor_card = pygame.Rect(
                self.import_edit_service.rect.x - 10,
                self.import_del_search.rect.y,
                self.width - margin - self.import_edit_service.rect.x + 10,
                self.import_del_confirm.rect.bottom - self.import_del_search.rect.y + 16,
            )
            pygame.draw.rect(self.screen, BG_CARD, editor_card, border_radius=12)
            edit_title = self.body_font.render(
                "Account details" if self._selected_import_service else "Select an account to edit",
                True, FG_WHITE if self._selected_import_service else FG_DIM
            )
            self.screen.blit(edit_title, (self.import_edit_service.rect.x, self.import_del_search.rect.y + 8))
            self.import_edit_service.draw(self.screen)
            self.import_edit_username.draw(self.screen)
            self.import_edit_password.draw(self.screen)
            self.import_edit_show_pw_btn.draw(self.screen)
            self.import_edit_save.draw(self.screen)
            self.import_del_confirm.draw(self.screen)
            self.import_del_copy.draw(self.screen)
            self.import_del_back.draw(self.screen)

        elif self.state == "ABOUT":
            panel = pygame.Rect(70, 82, self.width - 140, self.height - 145)
            pygame.draw.rect(self.screen, BG_CARD, panel, border_radius=14)
            content_top = panel.top + 16
            content_bottom = panel.bottom - 62
            y = content_top - self.about_scroll
            old_clip = self.screen.get_clip()
            self.screen.set_clip(
                pygame.Rect(panel.left, panel.top, panel.width, panel.height - 52)
            )
            for kind, text in ABOUT_LINES:
                if kind == "rule":
                    pygame.draw.line(
                        self.screen, (75, 75, 100),
                        (panel.left + 28, y + 5),
                        (panel.right - 28, y + 5),
                        1,
                    )
                    y += 14
                    continue
                if kind == "title":
                    font, color, gap = self.heading_font, ACCENT_BLUE, 6
                elif kind == "subtitle":
                    font, color, gap = self.body_font, FG_DIM, 8
                elif kind == "heading":
                    font, color, gap = self.body_font, ACCENT_HOVER, 3
                else:
                    font, color, gap = self.small_font, FG_WHITE, 2
                rendered = font.render(text, True, color)
                self.screen.blit(rendered, (panel.left + 28, y))
                y += rendered.get_height() + gap
            self.screen.set_clip(old_clip)

            content_height = y - (content_top - self.about_scroll)
            max_scroll = max(0, content_height - (content_bottom - content_top))
            self.about_scroll = min(self.about_scroll, max_scroll)
            if max_scroll:
                track = pygame.Rect(panel.right - 16, content_top, 6, content_bottom - content_top)
                pygame.draw.rect(self.screen, (60, 60, 80), track, border_radius=3)
                thumb_height = max(28, int(track.height * track.height / (track.height + max_scroll)))
                thumb_y = track.top + int((track.height - thumb_height) * self.about_scroll / max_scroll)
                pygame.draw.rect(
                    self.screen, FG_DIM,
                    pygame.Rect(track.left, thumb_y, track.width, thumb_height),
                    border_radius=3,
                )
            self.about_back.draw(self.screen)

        if self.message and self.message_timer > 0:
            msg_surf = self.body_font.render(self.message, True, self.message_color)
            bg_rect = msg_surf.get_rect(center=self.status_pos)
            bg_rect.inflate_ip(20, 10)
            pygame.draw.rect(self.screen, (0, 0, 0), bg_rect, border_radius=8)
            self.screen.blit(msg_surf, msg_surf.get_rect(center=self.status_pos))

        footer = self.small_font.render(FOOTER_TEXT, True, FOOTER_COLOR)
        footer_rect = footer.get_rect(center=(self.width // 2, self.height - 16))
        self.screen.blit(footer, footer_rect)


def run_gui(vault=None):
    if any(arg == "--vaultpass-update-helper" for arg in sys.argv):
        return
    # Public/frozen EXE builds require a one-time activation.  The marker is
    # stored in the per-user data directory and therefore survives updates.
    if getattr(sys, "frozen", False) and not is_activated():
        if not run_activation_gate():
            return
    # In a frozen Windows build, download and stage a complete replacement
    # before opening the UI.  The helper process waits for this process to
    # exit, replaces the locked executable, and launches the new version.
    if vault is None and check_for_update():
        return
    app = PasswordManagerApp(vault)
    app.run()
