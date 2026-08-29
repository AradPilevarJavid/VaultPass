import sys
import time
import webbrowser

import pygame
import pyperclip

from .passwords import check_passwd_strength, generate_passwd
from .vault import Vault
from .online_passwords import default_csv_path, import_csv
from .window_snap import ScreenRect, SDLMonitorProvider, WindowSnapManager
from .updater import check_for_update, run_update_helper
from .activation import run_activation_gate, is_activated

try:
    from pygame._sdl2 import Window as SDLWindow
except ImportError:
    SDLWindow = None

pygame.init()

BG_DEEP = (24, 24, 38)
BG_CARD = (36, 36, 54)
FG_WHITE = (230, 230, 240)
FG_DIM = (140, 140, 160)
ACCENT_BLUE = (100, 140, 255)
ACCENT_HOVER = (130, 165, 255)
RED = (255, 70, 85)
GREEN = (80, 200, 120)
YELLOW = (255, 200, 50)
WHITE = (255, 255, 255)

WIDTH = 900
HEIGHT = 650
MIN_WIDTH = 700
MIN_HEIGHT = 500
FPS = 30
MASTER_PASSWORD_MIN_LENGTH = 4
MASTER_PASSWORD_MAX_LENGTH = 128
SNAP_THRESHOLD = 36
SNAP_SETTLE_DELAY = 0.14
SNAP_HYSTERESIS = 12
SNAP_EVENT_SUPPRESSION = 0.35
FOOTER_TEXT = "© 2026 Arad Pilevar Javid — vaultpass.arad@gmail.com"
FOOTER_COLOR = (125, 125, 145)
ABOUT_LINES = (
    ("title", "About VaultPass"),
    ("subtitle", "Internal Password Manager"),
    ("body", "VaultPass is an internal password management application developed"),
    ("body", "for Navid Morgh to provide a simple and secure way to store and"),
    ("body", "manage company credentials."),
    ("body", "All vault data is stored locally and encrypted. Credentials are"),
    ("body", "decrypted only while the vault is unlocked."),
    ("rule", ""),
    ("heading", "Developed for"),
    ("body", "Navid Morgh"),
    ("heading", "Developed by"),
    ("body", "Arad Pilevar Javid"),
    ("body", "Software Developer, Data scientist, Network engineer"),
    ("rule", ""),
    ("heading", "Security"),
    ("body", "• Local encrypted password storage"),
    ("body", "• Master password protection"),
    ("body", "• PBKDF2-SHA256 key derivation"),
    ("body", "• Fernet authenticated encryption"),
    ("body", "• Atomic file writes"),
    ("body", "• Passwords are not stored in plaintext"),
    ("rule", ""),
    ("heading", "Technology"),
    ("body", "Python   •   Pygame   •   Cryptography   •   Pyperclip"),
    ("rule", ""),
    ("heading", "Access"),
    ("body", "This application is intended exclusively for"),
    ("body", "authorized Navid Morgh personnel."),
    ("body", "Unauthorized distribution or use is not permitted."),
    ("rule", ""),
    ("heading", "Version"),
    ("body", "VaultPass v1.0.0"),
    ("body", "© 2026 Arad Pilevar Javid"),
    ("body", "Internal use — Navid Morgh"),
)


def get_font(size, bold=False):
    name = "Segoe UI" if sys.platform == "win32" else "Arial"
    try:
        return pygame.font.SysFont(name, size, bold=bold)
    except Exception:  # noqa: BLE001 - fall back for platform-specific font failures
        return pygame.font.Font(None, size)


FONT_TITLE = get_font(36, bold=True)
FONT_HEADING = get_font(24, bold=True)
FONT_BODY = get_font(18)
FONT_SMALL = get_font(14)
FONT_MONO = pygame.font.SysFont("Consolas", 18) if sys.platform == "win32" else get_font(18)


class TextInput:
    def __init__(
        self, x, y, w, h, placeholder="", password=False, font=FONT_BODY, max_length=None
    ):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = ""
        self.placeholder = placeholder
        self.active = False
        self.password = password
        self.cursor_visible = True
        self.cursor_timer = 0
        self.cursor = 0
        self.sel_anchor = None
        self.font = font
        self.max_length = max_length

    def _display_string(self):
        if self.password:
            return "•" * len(self.text)
        return self.text

    def _selection_range(self):
        if self.sel_anchor is None:
            return None
        lo = min(self.sel_anchor, self.cursor)
        hi = max(self.sel_anchor, self.cursor)
        if lo == hi:
            return None
        return lo, hi

    def _reset_blink(self):
        self.cursor_visible = True
        self.cursor_timer = 0

    def _delete_selection(self):
        rng = self._selection_range()
        if rng is None:
            return False
        lo, hi = rng
        self.text = self.text[:lo] + self.text[hi:]
        self.cursor = lo
        self.sel_anchor = None
        return True

    def _index_from_x(self, mouse_x):
        display = self._display_string()
        rel = mouse_x - (self.rect.x + 8)
        best_i = 0
        best_dist = abs(rel)
        for i in range(1, len(display) + 1):
            x = self.font.size(display[:i])[0]
            dist = abs(rel - x)
            if dist < best_dist:
                best_dist = dist
                best_i = i
        return best_i

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            self.active = self.rect.collidepoint(event.pos)
            if self.active:
                self.cursor = self._index_from_x(event.pos[0])
                self.sel_anchor = None
                self._reset_blink()
        if event.type == pygame.KEYDOWN and self.active:
            ctrl = event.mod & pygame.KMOD_CTRL
            shift = event.mod & pygame.KMOD_SHIFT
            if event.key == pygame.K_a and ctrl:
                self.sel_anchor = 0
                self.cursor = len(self.text)
            elif event.key == pygame.K_c and ctrl:
                rng = self._selection_range()
                if rng is None:
                    copied = self.text
                else:
                    lo, hi = rng
                    copied = self.text[lo:hi]
                try:
                    pyperclip.copy(copied)
                except pyperclip.PyperclipException:
                    pass
            elif event.key == pygame.K_v and ctrl:
                try:
                    pasted = pyperclip.paste()
                except pyperclip.PyperclipException:
                    pasted = ""
                if pasted:
                    self._delete_selection()
                    if self.max_length is not None:
                        available = self.max_length - len(self.text)
                        pasted = pasted[:max(0, available)]
                    self.text = self.text[:self.cursor] + pasted + self.text[self.cursor:]
                    self.cursor += len(pasted)
                    self.sel_anchor = None
            elif event.key == pygame.K_LEFT:
                if shift:
                    if self.sel_anchor is None:
                        self.sel_anchor = self.cursor
                    self.cursor = max(0, self.cursor - 1)
                else:
                    self.cursor = max(0, self.cursor - 1)
                    self.sel_anchor = None
            elif event.key == pygame.K_RIGHT:
                if shift:
                    if self.sel_anchor is None:
                        self.sel_anchor = self.cursor
                    self.cursor = min(len(self.text), self.cursor + 1)
                else:
                    self.cursor = min(len(self.text), self.cursor + 1)
                    self.sel_anchor = None
            elif event.key == pygame.K_HOME:
                self.cursor = 0
                self.sel_anchor = None
            elif event.key == pygame.K_END:
                self.cursor = len(self.text)
                self.sel_anchor = None
            elif event.key == pygame.K_BACKSPACE:
                if not self._delete_selection() and self.cursor > 0:
                    self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                    self.cursor -= 1
            elif event.key == pygame.K_RETURN:
                self.active = False
            else:
                if event.unicode.isprintable() and event.unicode:
                    self._delete_selection()
                    if self.max_length is None or len(self.text) < self.max_length:
                        self.text = self.text[:self.cursor] + event.unicode + self.text[self.cursor:]
                        self.cursor += 1
                    self.sel_anchor = None
            self.cursor = max(0, min(self.cursor, len(self.text)))
            self._reset_blink()

    def update(self):
        if self.active:
            self.cursor_timer += 1
            if self.cursor_timer >= 30:
                self.cursor_timer = 0
                self.cursor_visible = not self.cursor_visible
        else:
            self.cursor_visible = False

    def draw(self, surface):
        color = BG_CARD if not self.active else (50, 50, 70)
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, ACCENT_BLUE if self.active else FG_DIM, self.rect, 2, border_radius=8)

        display = self._display_string()
        if not self.text and not self.active:
            text_surf = self.font.render(self.placeholder, True, FG_DIM)
        else:
            text_surf = self.font.render(display, True, FG_WHITE)

        clip = surface.get_clip()
        surface.set_clip(self.rect)
        text_y = self.rect.y + (self.rect.h - text_surf.get_height()) // 2

        rng = self._selection_range()
        if self.active and rng is not None:
            lo, hi = rng
            x1 = self.rect.x + 8 + self.font.size(display[:lo])[0]
            x2 = self.rect.x + 8 + self.font.size(display[:hi])[0]
            sel_rect = pygame.Rect(x1, self.rect.y + 6, x2 - x1, self.rect.h - 12)
            pygame.draw.rect(surface, ACCENT_BLUE, sel_rect)

        if self.text or self.active:
            surface.blit(text_surf, (self.rect.x + 8, text_y))
        else:
            surface.blit(text_surf, (self.rect.x + 8, text_y))

        if self.active and self.cursor_visible:
            cursor_x = self.rect.x + 8 + self.font.size(display[:self.cursor])[0]
            pygame.draw.line(surface, FG_WHITE,
                             (cursor_x, self.rect.y + 8),
                             (cursor_x, self.rect.y + self.rect.h - 8), 2)
        surface.set_clip(clip)

    def get_text(self):
        return self.text

    def clear(self):
        self.text = ""
        self.active = False
        self.cursor = 0
        self.sel_anchor = None

    def focus(self):
        self.active = True
        self.cursor = len(self.text)
        self.sel_anchor = None
        self._reset_blink()

    def blur(self):
        self.active = False
        self.sel_anchor = None

    def toggle_password_visibility(self):
        self.password = not self.password


class ToggleButton:
    def __init__(self, x, y, w, h, text, active=True, font=FONT_SMALL):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.active = active
        self.hover = False
        self.font = font

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.active = not self.active

    def draw(self, surface):
        if self.active:
            color = ACCENT_HOVER if self.hover else ACCENT_BLUE
            text_color = WHITE
        else:
            color = (60, 60, 80) if self.hover else BG_CARD
            text_color = FG_DIM
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, ACCENT_BLUE if self.active else FG_DIM, self.rect, 2, border_radius=8)
        text_surf = self.font.render(self.text, True, text_color)
        surface.blit(text_surf, (self.rect.x + (self.rect.width - text_surf.get_width()) // 2,
                                 self.rect.y + (self.rect.height - text_surf.get_height()) // 2))

    def reset_hover(self):
        self.hover = False


class Button:
    def __init__(self, x, y, w, h, text, color=ACCENT_BLUE, text_color=WHITE, callback=None, font=FONT_BODY):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.color = color
        self.hover_color = ACCENT_HOVER
        self.text_color = text_color
        self.callback = callback
        self.hover = False
        self.click_scale = 1.0
        self.font = font

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.click_scale = 0.95
            if self.callback:
                self.callback()
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.click_scale = 1.0

    def draw(self, surface):
        w = int(self.rect.width * self.click_scale)
        h = int(self.rect.height * self.click_scale)
        x = self.rect.x + (self.rect.width - w) // 2
        y = self.rect.y + (self.rect.height - h) // 2
        color = self.hover_color if self.hover else self.color
        pygame.draw.rect(surface, color, (x, y, w, h), border_radius=10)
        text_surf = self.font.render(self.text, True, self.text_color)
        surface.blit(text_surf, (x + (w - text_surf.get_width()) // 2,
                                 y + (h - text_surf.get_height()) // 2))

    def is_clicked(self, pos):
        return self.rect.collidepoint(pos)

    def reset_hover(self):
        self.hover = False


class Slider:
    def __init__(self, x, y, w, min_val=4, max_val=32, init_val=16):
        self.rect = pygame.Rect(x, y, w, 16)
        self.handle_rect = pygame.Rect(0, 0, 20, 28)
        self.min = min_val
        self.max = max_val
        self.value = init_val
        self.dragging = False
        self.update_handle_pos()
        self.label_font = FONT_SMALL

    def update_handle_pos(self):
        ratio = (self.value - self.min) / (self.max - self.min)
        x = self.rect.x + int(ratio * (self.rect.width - self.handle_rect.width))
        self.handle_rect.centerx = x + self.handle_rect.width // 2
        self.handle_rect.centery = self.rect.centery

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self.handle_rect.collidepoint(event.pos):
                self.dragging = True
            elif self.rect.collidepoint(event.pos):
                self.dragging = True
                self._set_from_mouse(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_mouse(event.pos[0])

    def _set_from_mouse(self, mouse_x):
        rel_x = max(self.rect.x, min(mouse_x, self.rect.x + self.rect.width))
        ratio = (rel_x - self.rect.x) / self.rect.width
        self.value = int(self.min + ratio * (self.max - self.min))
        self.value = max(self.min, min(self.max, self.value))
        self.update_handle_pos()

    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=8)
        filled_w = int(self.rect.width * (self.value - self.min) / (self.max - self.min))
        if filled_w > 0:
            fill_rect = pygame.Rect(self.rect.x, self.rect.y, filled_w, self.rect.height)
            pygame.draw.rect(surface, ACCENT_BLUE, fill_rect, border_radius=8)
        handle_color = ACCENT_HOVER if self.dragging else ACCENT_BLUE
        pygame.draw.rect(surface, handle_color, self.handle_rect, border_radius=6)
        pygame.draw.rect(surface, WHITE, self.handle_rect, 2, border_radius=6)
        percent = int((self.value - self.min) / (self.max - self.min) * 100)
        label = self.label_font.render(f"{self.value} ({percent}%)", True, FG_WHITE)
        surface.blit(label, (self.rect.x + self.rect.width + 12, self.rect.y - 4))


class StrengthMeter:
    def __init__(self, x, y, w, h):
        self.rect = pygame.Rect(x, y, w, h)
        self.percentage = 0
        self.label_font = FONT_SMALL

    def set_value(self, percent):
        self.percentage = max(0, min(100, percent))

    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=4)
        if self.percentage > 0:
            fill_w = int(self.rect.width * self.percentage / 100)
            if self.percentage < 50:
                r = 255
                g = int(255 * (self.percentage / 50))
            else:
                r = int(255 * (1 - (self.percentage - 50) / 50))
                g = 255
            color = (r, g, 50)
            fill_rect = pygame.Rect(self.rect.x, self.rect.y, fill_w, self.rect.height)
            pygame.draw.rect(surface, color, fill_rect, border_radius=4)
        pygame.draw.rect(surface, FG_DIM, self.rect, 1, border_radius=4)
        label = self.label_font.render(f"{self.percentage}%", True, FG_WHITE)
        surface.blit(label, (self.rect.x + self.rect.width + 12, self.rect.y - 2))


class ScrollableList:
    def __init__(self, x, y, w, h, item_height=35, body_font=FONT_BODY, mono_font=FONT_MONO):
        self.rect = pygame.Rect(x, y, w, h)
        self.items = []
        self.item_height = item_height
        self.scroll = 0
        self.scrollbar_dragging = False
        self.body_font = body_font
        self.mono_font = mono_font

    def set_items(self, items):
        self.items = items
        self.scroll = 0
        self._clamp_scroll()

    def _clamp_scroll(self):
        total_h = len(self.items) * self.item_height
        max_scroll = max(0, total_h - self.rect.height)
        self.scroll = max(0, min(self.scroll, max_scroll))

    def handle_event(self, event):
        if event.type == pygame.MOUSEWHEEL:
            self.scroll -= event.y * 30
            self._clamp_scroll()
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                total_h = len(self.items) * self.item_height
                if total_h > self.rect.height:
                    bar_rect = self._scrollbar_rect()
                    if bar_rect.collidepoint(event.pos):
                        self.scrollbar_dragging = True
                        self._scrollbar_move(event.pos[1])
        elif event.type == pygame.MOUSEBUTTONUP:
            self.scrollbar_dragging = False
        elif event.type == pygame.MOUSEMOTION and self.scrollbar_dragging:
            self._scrollbar_move(event.pos[1])

    def _scrollbar_rect(self):
        total_h = len(self.items) * self.item_height
        if total_h <= self.rect.height:
            return pygame.Rect(0, 0, 0, 0)
        bar_h = max(20, self.rect.height * self.rect.height / total_h)
        scrollable = total_h - self.rect.height
        scroll_ratio = self.scroll / scrollable if scrollable else 0
        bar_y = self.rect.y + scroll_ratio * (self.rect.height - bar_h)
        return pygame.Rect(self.rect.x + self.rect.width - 8, bar_y, 8, bar_h)

    def _scrollbar_move(self, mouse_y):
        total_h = len(self.items) * self.item_height
        if total_h <= self.rect.height:
            return
        bar_h = max(20, self.rect.height * self.rect.height / total_h)
        scrollable = total_h - self.rect.height
        rel_y = max(self.rect.y, min(mouse_y - bar_h / 2, self.rect.y + self.rect.height - bar_h))
        denom = self.rect.height - bar_h
        ratio = (rel_y - self.rect.y) / denom if denom else 0
        self.scroll = int(ratio * scrollable)
        self._clamp_scroll()

    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=8)
        old_clip = surface.get_clip()
        surface.set_clip(self.rect)
        start = self.scroll // self.item_height
        for i, item in enumerate(self.items[start:], start=start):
            y = self.rect.y + i * self.item_height - self.scroll
            if y + self.item_height < self.rect.y:
                continue
            if y > self.rect.bottom:
                break
            row_color = BG_DEEP if i % 2 == 0 else BG_CARD
            pygame.draw.rect(surface, row_color, (self.rect.x, y, self.rect.width, self.item_height))
            if ":" in item:
                service, pwd = item.split(":", 1)
                serv_text = self.body_font.render(service.strip(), True, FG_WHITE)
                pwd_text = self.mono_font.render(pwd.strip(), True, FG_DIM)
                surface.blit(serv_text, (self.rect.x + 10, y + 5))
                surface.blit(pwd_text, (self.rect.x + 200, y + 5))
            else:
                txt = self.body_font.render(item, True, FG_WHITE)
                surface.blit(txt, (self.rect.x + 10, y + 5))
        surface.set_clip(old_clip)
        total_h = len(self.items) * self.item_height
        if total_h > self.rect.height:
            bar_rect = self._scrollbar_rect()
            pygame.draw.rect(surface, FG_DIM, bar_rect, border_radius=4)


class SelectableList(ScrollableList):
    def __init__(
        self, x, y, w, h, item_height=40, body_font=FONT_BODY,
        mono_font=FONT_MONO, on_reorder=None, on_open=None
    ):
        super().__init__(x, y, w, h, item_height, body_font, mono_font)
        self.selected_index = -1
        self.subtitles = {}
        self.on_reorder = on_reorder
        self.on_open = on_open
        self.drag_index = -1
        self.dragging = False

    def set_items(self, items, subtitles=None):
        super().set_items(items)
        self.subtitles = subtitles or {}
        self.selected_index = -1

    def handle_event(self, event):
        super().handle_event(event)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            rel_y = event.pos[1] - self.rect.y + self.scroll
            index = rel_y // self.item_height
            if 0 <= index < len(self.items):
                self.selected_index = index
                if event.pos[0] <= self.rect.x + 28:
                    self.drag_index = index
                    self.dragging = True
                elif self.on_open:
                    self.on_open(self.items[index])
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            rel_y = event.pos[1] - self.rect.y + self.scroll
            target = max(0, min(len(self.items) - 1, rel_y // self.item_height))
            if target != self.drag_index:
                item = self.items.pop(self.drag_index)
                self.items.insert(target, item)
                self.selected_index = target
                self.drag_index = target
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            self.drag_index = -1
            if self.on_reorder:
                self.on_reorder(list(self.items))

    def get_selected_item(self):
        if 0 <= self.selected_index < len(self.items):
            return self.items[self.selected_index]
        return None

    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=8)
        old_clip = surface.get_clip()
        surface.set_clip(self.rect)
        mouse_pos = pygame.mouse.get_pos()
        for i, item in enumerate(self.items):
            y = self.rect.y + i * self.item_height - self.scroll
            if y + self.item_height < self.rect.y or y > self.rect.bottom:
                continue
            row_rect = pygame.Rect(self.rect.x, y, self.rect.width, self.item_height)
            if i == self.selected_index:
                color = (60, 80, 150)
            elif row_rect.collidepoint(mouse_pos):
                color = (50, 50, 75)
            else:
                color = BG_DEEP if i % 2 == 0 else BG_CARD
            pygame.draw.rect(surface, color, row_rect)
            subtitle = self.subtitles.get(item, "")
            if subtitle:
                txt = self.body_font.render(item, True, FG_WHITE)
                sub = self.body_font.render(subtitle, True, FG_DIM)
                surface.blit(txt, (self.rect.x + 34, y + 5))
                surface.blit(sub, (self.rect.x + 34, y + self.item_height - sub.get_height() - 5))
            else:
                txt = self.body_font.render(item, True, FG_WHITE)
                surface.blit(txt, (self.rect.x + 34, y + (self.item_height - txt.get_height()) // 2))
            handle_x = self.rect.x + 10
            handle_y = y + self.item_height // 2
            for offset in (-6, 0, 6):
                pygame.draw.line(
                    surface, FG_DIM,
                    (handle_x, handle_y + offset),
                    (handle_x + 10, handle_y + offset), 2
                )
        surface.set_clip(old_clip)
        total_h = len(self.items) * self.item_height
        if total_h > self.rect.height:
            bar_rect = self._scrollbar_rect()
            pygame.draw.rect(surface, FG_DIM, bar_rect, border_radius=4)


class PasswordManagerApp:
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
            # Native setters emit WINDOWMOVED/WINDOWRESIZED on some platforms.
            # Ignore that short synthetic burst to prevent cascading snaps.
            self._expected_snap_rect = target.rect
            self._snap_events_suppressed_until = (
                time.monotonic() + SNAP_EVENT_SUPPRESSION
            )
        except (AttributeError, OSError, pygame.error, TypeError, ValueError):
            self._snap_manager.release_latch()
            self._expected_snap_rect = None
            # Best-effort rollback prevents a failed native resize from leaving
            # the application state and actual window bounds out of sync.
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
            0, 0, 220, 44, "Manage Imported", color=BG_CARD,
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
        import_top = 155
        self.import_chrome.rect.topleft = (cx - 160, import_top)
        self.import_firefox.rect.topleft = (cx + 10, import_top)
        self.import_path.rect.topleft = (cx - 260, import_top + 78)
        path_width = max(260, min(520, w - 2 * margin - 150))
        self.import_path.rect.size = (path_width, 44)
        self.import_browse.rect.topleft = (self.import_path.rect.right + 12, self.import_path.rect.top)
        self.import_run.rect.topleft = (cx - 140, self.import_path.rect.bottom + 34)
        self.import_manage.rect.topleft = (cx - 110, self.import_run.rect.bottom + 18)
        self.import_back.rect.topright = (w - margin, h - margin - 44)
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

    def select_import_browser(self, browser):
        self.import_browser = browser
        self.import_chrome.color = ACCENT_BLUE if browser == "chrome" else BG_CARD
        self.import_chrome.text_color = WHITE if browser == "chrome" else FG_WHITE
        self.import_firefox.color = ACCENT_BLUE if browser == "firefox" else BG_CARD
        self.import_firefox.text_color = WHITE if browser == "firefox" else FG_WHITE

    def choose_import_file(self):
        """Open a native chooser when tkinter is available; path entry remains manual."""
        try:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = filedialog.askopenfilename(
                title=f"Select {self.import_browser.title()} password export",
                filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            )
            root.destroy()
        except Exception:  # noqa: BLE001 - chooser is optional
            path = ""
        if path:
            self.import_path.text = path
            self.import_path.cursor = len(path)

    def do_import(self):
        path = self.import_path.get_text().strip() or default_csv_path()
        result = import_csv(self.vault, path, self.import_browser)
        if result.errors:
            self.set_message(result.errors[0], RED)
        elif result.imported:
            self.set_message(
                f"Imported {result.imported} {self.import_browser.title()} password"
                f"{'' if result.imported == 1 else 's'}"
                + (
                    f" ({result.duplicates} duplicate"
                    f"{'s' if result.duplicates != 1 else ''} skipped"
                    + (
                        f", {result.invalid} invalid"
                        if result.invalid else ""
                    )
                    + ")"
                    if result.duplicates or result.invalid else ""
                ),
                GREEN,
            )
        elif result.duplicates:
            self.set_message(f"All {result.duplicates} entries were already in the vault", YELLOW)
        else:
            self.set_message("No valid passwords found in that CSV file", YELLOW)

    def refresh_imported_list(self):
        try:
            self.import_del_credentials = self.vault.load_imported_credentials()
            self.import_del_all_items = self.vault.load_imported_order()
        except Exception:
            self.import_del_credentials, self.import_del_all_items = {}, []
        self.import_del_search.clear()
        self._import_del_last_query = ""
        self._apply_imported_filter()

    def _apply_imported_filter(self):
        query = self.import_del_search.get_text().strip().lower()
        items = [service for service in self.import_del_all_items if not query or
                 query in self.import_del_credentials.get(service, {}).get("service", service).lower() or
                 query in self.import_del_credentials.get(service, {}).get("username", "").lower()]
        subtitles = {service: f"Username: {self.import_del_credentials.get(service, {}).get('username', '') or '(none)'}"
                     for service in items}
        self.import_del_list.set_items(items, subtitles)
        self.clear_imported_editor()

    def clear_imported_editor(self):
        self._selected_import_service = None
        for field in (self.import_edit_service, self.import_edit_username, self.import_edit_password):
            field.clear()
        self.import_edit_password.password = True
        self.import_edit_show_pw_btn.text = "Show"

    def load_imported_editor(self, service):
        credential = self.import_del_credentials.get(service)
        if credential is None:
            return
        self._selected_import_service = service
        self.import_edit_service.text = credential.get("service", service)
        self.import_edit_username.text = credential.get("username", "")
        self.import_edit_password.text = credential.get("password", "")
        for field in (self.import_edit_service, self.import_edit_username, self.import_edit_password):
            field.cursor, field.active, field.sel_anchor = len(field.text), False, None
        self.import_edit_password.password = True
        self.import_edit_show_pw_btn.text = "Show"

    def reorder_imported_passwords(self, order):
        try:
            self.vault.save_imported_order(order)
            self.import_del_all_items = self.vault.load_imported_order()
            self.set_message("Imported password order saved", GREEN)
        except Exception:
            self.set_message("Could not save imported password order", RED)

    def do_imported_update(self):
        if not self._selected_import_service:
            self.set_message("Select an account from the list", YELLOW)
            return
        service = self.import_edit_service.get_text().strip()
        username = self.import_edit_username.get_text().strip()
        password = self.import_edit_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        updated = self.vault.update_imported_password(self._selected_import_service, service, password, username)
        if not updated:
            self.set_message("That service and username already exist", RED)
            return
        self.set_message(f"Updated '{service}'", GREEN)
        self.refresh_imported_list()
        self._selected_import_service = updated
        self.load_imported_editor(updated)

    def do_imported_delete(self):
        if not self._selected_import_service:
            self.set_message("Select a service from the list", YELLOW)
            return
        service = self._selected_import_service
        if self.vault.delete_imported_password(service):
            self.set_message(f"Deleted '{service}'", GREEN)
            self.refresh_imported_list()
        else:
            self.set_message("Error deleting imported service", RED)

    def do_copy_imported_selected(self):
        if not self._selected_import_service:
            self.set_message("Select a service from the list", YELLOW)
            return
        credential = self.import_del_credentials.get(self._selected_import_service)
        try:
            pyperclip.copy(credential["password"])
            self.set_message("Copied password to clipboard", GREEN)
        except (pyperclip.PyperclipException, TypeError, KeyError):
            self.set_message("Clipboard unavailable", RED)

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

    def do_login(self):
        pwd = self.master_input.get_text()
        if Vault.is_master_created():
            self.vault = Vault.login(pwd)
            if self.vault:
                self.goto("MAIN")
                self.master_input.clear()
                self.set_message("Login successful", GREEN)
            else:
                self.set_message("Wrong master password", RED)
        else:
            self.set_message("No vault found. Create one.", YELLOW)

    def do_setup(self):
        pwd = self.master_input.get_text()
        confirm = self.confirm_input.get_text()
        if len(pwd) < MASTER_PASSWORD_MIN_LENGTH:
            self.set_message(
                f"Master password must be at least {MASTER_PASSWORD_MIN_LENGTH} characters",
                RED,
            )
            return
        if pwd != confirm:
            self.set_message("Passwords do not match", RED)
            return
        self.vault = Vault.create(pwd)
        self.master_input.clear()
        self.confirm_input.clear()
        self.set_message("Vault created successfully", GREEN)
        self.goto("MAIN")

    def do_add(self):
        service = self.add_service.get_text().strip()
        username = self.add_username.get_text().strip()
        password = self.add_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        self.vault.save_password(service, password, username)
        self.add_service.clear()
        self.add_username.clear()
        self.add_password.clear()
        self.add_password.password = True
        self.add_show_pw_btn.text = "Show"
        self.set_message(f"Saved '{service}'", GREEN)

    def refresh_delete_list(self):
        try:
            pwds = self.vault.load_credentials()
            self.del_all_items = self.vault.load_order()
            self.del_credentials = pwds
        except Exception:  # noqa: BLE001 - keep the UI usable if vault data is unreadable
            self.del_all_items = []
            self.del_credentials = {}
        self.del_search.clear()
        self.clear_manage_editor()
        self._del_last_query = ""
        self._apply_del_filter()

    def _apply_del_filter(self):
        query = self.del_search.get_text().strip().lower()
        if query:
            items = [
                service for service in self.del_all_items
                if query in self.del_credentials.get(service, {}).get("service", service).lower()
                or query in self.del_credentials.get(service, {}).get("username", "").lower()
            ]
        else:
            items = list(self.del_all_items)
        subtitles = {
            service: (
                f"Username: {self.del_credentials.get(service, {}).get('username', '') or '(none)'}"
            )
            for service in items
        }
        self.del_list.set_items(items, subtitles)
        self.clear_manage_editor()

    def reorder_saved_passwords(self, order):
        try:
            self.vault.save_order(order)
            self.del_all_items = self.vault.load_order()
            self.set_message("Password order saved", GREEN)
        except Exception:  # noqa: BLE001 - keep drag-and-drop usable if persistence fails
            self.set_message("Could not save password order", RED)

    def _open_service(self, service):
        value = str(service or "").strip()
        if not value:
            return
        url = value if "://" in value else f"https://{value}"
        parsed = url.split("://", 1)[-1].split("/", 1)[0]
        if "." not in parsed and parsed.lower() not in {"localhost"}:
            self.set_message("This service does not contain a website address", YELLOW)
            return
        try:
            if webbrowser.open_new_tab(url):
                self.set_message(f"Opened {url}", GREEN)
            else:
                self.set_message("Could not open the website", RED)
        except webbrowser.Error:
            self.set_message("Could not open the website", RED)

    def open_saved_service(self, service):
        credential = self.del_credentials.get(service, {})
        self._open_service(credential.get("service", service))

    def open_imported_service(self, service):
        credential = self.import_del_credentials.get(service, {})
        self._open_service(credential.get("service", service))

    def clear_manage_editor(self):
        self._selected_service = None
        self.edit_service.clear()
        self.edit_username.clear()
        self.edit_password.clear()
        self.edit_password.password = True
        self.edit_show_pw_btn.text = "Show"

    def load_manage_editor(self, service):
        credential = self.del_credentials.get(service)
        if credential is None:
            return
        self._selected_service = service
        self.edit_service.text = credential.get("service", service)
        self.edit_username.text = credential.get("username", "")
        self.edit_password.text = credential.get("password", "")
        for field in (self.edit_service, self.edit_username, self.edit_password):
            field.cursor = len(field.text)
            field.active = False
            field.sel_anchor = None
        self.edit_password.password = True
        self.edit_show_pw_btn.text = "Show"

    def do_update(self):
        service = self.edit_service.get_text().strip()
        username = self.edit_username.get_text().strip()
        password = self.edit_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        if not self._selected_service:
            credentials = self.vault.load_credentials()
            duplicate = any(
                credential.get("service", key).strip() == service
                and credential.get("username", "").strip() == username
                for key, credential in credentials.items()
            )
            if duplicate:
                self.set_message("That service and username already exist", RED)
                return
            self.vault.save_password(service, password, username)
            self.set_message(f"Saved '{service}'", GREEN)
            self.refresh_delete_list()
            saved_key = next(
                (
                    key for key, credential in self.del_credentials.items()
                    if credential.get("service", key) == service
                    and credential.get("username", "").strip() == username
                ),
                service,
            )
            self._select_managed_service(saved_key)
            return
        updated_key = self.vault.update_password(
            self._selected_service, service, password, username
        )
        if updated_key:
            self.set_message(f"Updated '{service}'", GREEN)
            self.refresh_delete_list()
            self._select_managed_service(updated_key)
        else:
            self.set_message("That service and username already exist", RED)

    def do_save_new(self):
        service = self.edit_service.get_text().strip()
        username = self.edit_username.get_text().strip()
        password = self.edit_password.get_text()
        if not service or not password:
            self.set_message("Service and password are required", RED)
            return
        credentials = self.vault.load_credentials()
        duplicate = any(
            credential.get("service", key).strip() == service
            and credential.get("username", "").strip() == username
            for key, credential in credentials.items()
        )
        if duplicate:
            self.set_message("That service and username already exist", RED)
            return
        self.vault.save_password(service, password, username)
        self.set_message(f"Saved '{service}' as a new password", GREEN)
        self.refresh_delete_list()
        saved_key = next(
            (
                key for key, credential in self.del_credentials.items()
                if credential.get("service", key) == service
                and credential.get("username", "").strip() == username
            ),
            service,
        )
        self._select_managed_service(saved_key)

    def _select_managed_service(self, service):
        if service not in self.del_list.items:
            return
        self.del_list.selected_index = self.del_list.items.index(service)
        self.load_manage_editor(service)

    def do_delete(self):
        service = self._selected_service
        if not service:
            self.set_message("Select a service from the list", YELLOW)
            return
        if self.vault.delete_password(service):
            self.set_message(f"Deleted '{service}'", GREEN)
            self.refresh_delete_list()
        else:
            self.set_message("Error deleting service", RED)

    def do_copy_selected(self):
        service = self._selected_service
        if not service:
            self.set_message("Select a service from the list", YELLOW)
            return
        pwds = self.vault.load_credentials()
        credential = pwds.get(service)
        if credential is None:
            self.set_message("Service not found", RED)
            return
        try:
            pyperclip.copy(credential["password"])
            username = credential.get("username", "").strip() or "(none)"
            self.set_message(
                f"Copied password for {service} service and {username} username",
                GREEN,
            )
        except pyperclip.PyperclipException:
            self.set_message("Clipboard unavailable", RED)

    def do_generate(self):
        t = self.gen_toggles
        self.gen_display = generate_passwd(
            self.slider.value,
            use_upper=t["upper"].active,
            use_lower=t["lower"].active,
            use_digits=t["digits"].active,
            use_punctuation=t["punctuation"].active,
        )
        self.strength_meter.set_value(check_passwd_strength(self.gen_display))

    def do_copy_generated(self):
        if self.gen_display:
            try:
                pyperclip.copy(self.gen_display)
                self.set_message("Copied to clipboard", GREEN)
            except pyperclip.PyperclipException:
                self.set_message("Clipboard unavailable", RED)

    def do_save_generated(self):
        if not self.gen_display:
            return
        self.state = "ADD"
        self.add_service.clear()
        self.add_username.clear()
        self.add_password.text = self.gen_display
        self.add_password.active = False
        self.add_password.password = True
        self.add_show_pw_btn.text = "Show"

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

        shortcuts = {
            pygame.K_m: self.del_btn,
            pygame.K_g: self.gen_btn,
            pygame.K_i: self.import_btn,
            pygame.K_b: self.about_btn,
            pygame.K_q: self.quit_btn,
        }
        button = shortcuts.get(event.key)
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
