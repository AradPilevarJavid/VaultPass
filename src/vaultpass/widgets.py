"""Reusable Pygame widgets used by the VaultPass screens."""

import unicodedata

import pygame
import pyperclip

try:
    import arabic_reshaper
    from bidi.algorithm import get_display
except ImportError:  # Keep the UI usable when optional shaping packages are absent.
    arabic_reshaper = None
    get_display = None

from .ui_theme import (
    ACCENT_BLUE,
    ACCENT_HOVER,
    BG_CARD,
    BG_DEEP,
    FG_DIM,
    FG_WHITE,
    FONT_BODY,
    FONT_MONO,
    FONT_SMALL,
    WHITE,
)


def _contains_rtl(text):
    """Return whether *text* contains right-to-left script characters."""
    return any(
        unicodedata.bidirectional(char) in {"R", "AL", "AN"}
        for char in str(text)
    )


is_rtl_text = _contains_rtl


def shape_rtl_text(text):
    """Shape Arabic/Persian characters and reorder them for Pygame rendering.

    The value returned by :class:`TextInput` remains in logical Unicode order;
    shaping is only a presentation concern.  If the optional dependencies are
    unavailable, returning the original text is preferable to rejecting input.
    """
    text = str(text)
    if not text or not _contains_rtl(text):
        return text
    if arabic_reshaper is None or get_display is None:
        return text
    return get_display(arabic_reshaper.reshape(text))


class TextInput:
    def __init__(
        self, x, y, w, h, placeholder="", password=False, font=FONT_BODY,
        max_length=None, rtl=None,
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
        # None enables automatic direction detection; callers can force either
        # direction with True/False when a field has a known writing direction.
        self.rtl = rtl

    def _display_string(self):
        return "•" * len(self.text) if self.password else self.text

    def _is_rtl(self):
        return bool(self.rtl) if self.rtl is not None else _contains_rtl(self.text)

    def _render_string(self, text=None):
        value = self._display_string() if text is None else str(text)
        return shape_rtl_text(value) if self._is_rtl() and not self.password else value

    def _text_x(self, rendered):
        if self._is_rtl() and self.text:
            return self.rect.right - 8 - rendered.get_width()
        return self.rect.x + 8

    def _caret_x(self, index, display=None):
        display = self._display_string() if display is None else display
        prefix = display[:index]
        rendered_prefix = self.font.render(
            self._render_string(prefix), True, FG_WHITE
        )
        if self._is_rtl() and self.text:
            return self.rect.right - 8 - rendered_prefix.get_width()
        return self.rect.x + 8 + rendered_prefix.get_width()

    def _selection_range(self):
        if self.sel_anchor is None:
            return None
        lo, hi = min(self.sel_anchor, self.cursor), max(self.sel_anchor, self.cursor)
        return None if lo == hi else (lo, hi)

    def _reset_blink(self):
        self.cursor_visible, self.cursor_timer = True, 0

    def _delete_selection(self):
        rng = self._selection_range()
        if rng is None:
            return False
        lo, hi = rng
        self.text = self.text[:lo] + self.text[hi:]
        self.cursor, self.sel_anchor = lo, None
        return True

    def _index_from_x(self, mouse_x):
        display = self._display_string()
        best_i, best_dist = 0, float("inf")
        for i in range(len(display) + 1):
            caret_x = self._caret_x(i, display)
            dist = abs(mouse_x - caret_x)
            if dist < best_dist:
                best_dist, best_i = dist, i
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
                self.sel_anchor, self.cursor = 0, len(self.text)
            elif event.key == pygame.K_c and ctrl:
                rng = self._selection_range()
                copied = self.text if rng is None else self.text[rng[0]:rng[1]]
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
                        pasted = pasted[:max(0, self.max_length - len(self.text))]
                    self.text = self.text[:self.cursor] + pasted + self.text[self.cursor:]
                    self.cursor += len(pasted)
                    self.sel_anchor = None
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                direction = -1 if event.key == pygame.K_LEFT else 1
                if self._is_rtl():
                    direction *= -1
                if shift and self.sel_anchor is None:
                    self.sel_anchor = self.cursor
                self.cursor = max(0, min(len(self.text), self.cursor + direction))
                if not shift:
                    self.sel_anchor = None
            elif event.key == pygame.K_HOME:
                self.cursor, self.sel_anchor = (len(self.text) if self._is_rtl() else 0), None
            elif event.key == pygame.K_END:
                self.cursor, self.sel_anchor = (0 if self._is_rtl() else len(self.text)), None
            elif event.key == pygame.K_BACKSPACE:
                if not self._delete_selection() and self.cursor > 0:
                    self.text = self.text[:self.cursor - 1] + self.text[self.cursor:]
                    self.cursor -= 1
            elif event.key == pygame.K_RETURN:
                self.active = False
            elif event.unicode.isprintable() and event.unicode:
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
                self.cursor_timer, self.cursor_visible = 0, not self.cursor_visible
        else:
            self.cursor_visible = False

    def draw(self, surface):
        color = BG_CARD if not self.active else (50, 50, 70)
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, ACCENT_BLUE if self.active else FG_DIM, self.rect, 2, border_radius=8)
        display = self._render_string()
        text_surf = self.font.render(
            self.placeholder if not self.text and not self.active else display,
            True, FG_DIM if not self.text and not self.active else FG_WHITE,
        )
        old_clip = surface.get_clip()
        surface.set_clip(self.rect)
        text_y = self.rect.y + (self.rect.h - text_surf.get_height()) // 2
        text_x = self._text_x(text_surf)
        rng = self._selection_range()
        if self.active and rng:
            x1 = self._caret_x(rng[0])
            x2 = self._caret_x(rng[1])
            x1, x2 = min(x1, x2), max(x1, x2)
            pygame.draw.rect(surface, ACCENT_BLUE, (x1, self.rect.y + 6, x2 - x1, self.rect.h - 12))
        surface.blit(text_surf, (text_x, text_y))
        if self.active and self.cursor_visible:
            cursor_x = self._caret_x(self.cursor)
            pygame.draw.line(surface, FG_WHITE, (cursor_x, self.rect.y + 8),
                             (cursor_x, self.rect.y + self.rect.h - 8), 2)
        surface.set_clip(old_clip)

    def get_text(self): return self.text
    def clear(self):
        self.text, self.active, self.cursor, self.sel_anchor = "", False, 0, None
    def focus(self):
        self.active, self.cursor, self.sel_anchor = True, len(self.text), None
        self._reset_blink()
    def blur(self):
        self.active, self.sel_anchor = False, None
    def toggle_password_visibility(self): self.password = not self.password


class ToggleButton:
    def __init__(self, x, y, w, h, text, active=True, font=FONT_SMALL):
        self.rect, self.text, self.active, self.hover, self.font = pygame.Rect(x, y, w, h), text, active, False, font
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION: self.hover = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.active = not self.active
    def draw(self, surface):
        color = (ACCENT_HOVER if self.hover else ACCENT_BLUE) if self.active else ((60, 60, 80) if self.hover else BG_CARD)
        pygame.draw.rect(surface, color, self.rect, border_radius=8)
        pygame.draw.rect(surface, ACCENT_BLUE if self.active else FG_DIM, self.rect, 2, border_radius=8)
        txt = self.font.render(self.text, True, WHITE if self.active else FG_DIM)
        surface.blit(txt, (self.rect.x + (self.rect.width - txt.get_width()) // 2,
                           self.rect.y + (self.rect.height - txt.get_height()) // 2))
    def reset_hover(self): self.hover = False


class Button:
    def __init__(self, x, y, w, h, text, color=ACCENT_BLUE, text_color=WHITE, callback=None, font=FONT_BODY):
        self.rect, self.text, self.color, self.text_color = pygame.Rect(x, y, w, h), text, color, text_color
        self.hover_color, self.callback, self.hover, self.click_scale, self.font = ACCENT_HOVER, callback, False, 1.0, font
    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION: self.hover = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.click_scale = 0.95
            if self.callback: self.callback()
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1: self.click_scale = 1.0
    def draw(self, surface):
        w, h = int(self.rect.width * self.click_scale), int(self.rect.height * self.click_scale)
        x, y = self.rect.x + (self.rect.width - w) // 2, self.rect.y + (self.rect.height - h) // 2
        pygame.draw.rect(surface, self.hover_color if self.hover else self.color, (x, y, w, h), border_radius=10)
        txt = self.font.render(self.text, True, self.text_color)
        surface.blit(txt, (x + (w - txt.get_width()) // 2, y + (h - txt.get_height()) // 2))
    def is_clicked(self, pos): return self.rect.collidepoint(pos)
    def reset_hover(self): self.hover = False


class Slider:
    def __init__(self, x, y, w, min_val=4, max_val=32, init_val=16):
        self.rect, self.handle_rect = pygame.Rect(x, y, w, 16), pygame.Rect(0, 0, 20, 28)
        self.min, self.max, self.value, self.dragging, self.label_font = min_val, max_val, init_val, False, FONT_SMALL
        self.update_handle_pos()
    def update_handle_pos(self):
        ratio = (self.value - self.min) / (self.max - self.min)
        self.handle_rect.centerx = self.rect.x + int(ratio * (self.rect.width - self.handle_rect.width)) + self.handle_rect.width // 2
        self.handle_rect.centery = self.rect.centery
    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and (self.handle_rect.collidepoint(event.pos) or self.rect.collidepoint(event.pos)):
            self.dragging = True
            self._set_from_mouse(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP: self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging: self._set_from_mouse(event.pos[0])
    def _set_from_mouse(self, mouse_x):
        if self.rect.width <= 0:
            return
        rel = max(self.rect.x, min(mouse_x, self.rect.right))
        self.value = max(self.min, min(self.max, int(self.min + (rel - self.rect.x) / self.rect.width * (self.max - self.min))))
        self.update_handle_pos()
    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=8)
        filled = int(self.rect.width * (self.value - self.min) / (self.max - self.min))
        if filled: pygame.draw.rect(surface, ACCENT_BLUE, (self.rect.x, self.rect.y, filled, self.rect.height), border_radius=8)
        pygame.draw.rect(surface, ACCENT_HOVER if self.dragging else ACCENT_BLUE, self.handle_rect, border_radius=6)
        pygame.draw.rect(surface, WHITE, self.handle_rect, 2, border_radius=6)
        label = self.label_font.render(f"{self.value} ({int((self.value - self.min) / (self.max - self.min) * 100)}%)", True, FG_WHITE)
        surface.blit(label, (self.rect.right + 12, self.rect.y - 4))


class StrengthMeter:
    def __init__(self, x, y, w, h):
        self.rect, self.percentage, self.label_font = pygame.Rect(x, y, w, h), 0, FONT_SMALL
    def set_value(self, percent): self.percentage = max(0, min(100, percent))
    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=4)
        if self.percentage:
            fill_w = int(self.rect.width * self.percentage / 100)
            color = (255, int(255 * self.percentage / 50), 50) if self.percentage < 50 else (int(255 * (1 - (self.percentage - 50) / 50)), 255, 50)
            pygame.draw.rect(surface, color, (self.rect.x, self.rect.y, fill_w, self.rect.height), border_radius=4)
        pygame.draw.rect(surface, FG_DIM, self.rect, 1, border_radius=4)
        surface.blit(self.label_font.render(f"{self.percentage}%", True, FG_WHITE), (self.rect.right + 12, self.rect.y - 2))


class ScrollableList:
    def __init__(self, x, y, w, h, item_height=35, body_font=FONT_BODY, mono_font=FONT_MONO):
        self.rect, self.items, self.item_height, self.scroll = pygame.Rect(x, y, w, h), [], item_height, 0
        self.scrollbar_dragging, self.body_font, self.mono_font = False, body_font, mono_font
    def set_items(self, items): self.items, self.scroll = items, 0; self._clamp_scroll()
    def _clamp_scroll(self): self.scroll = max(0, min(self.scroll, max(0, len(self.items) * self.item_height - self.rect.height)))
    def handle_event(self, event):
        if event.type == pygame.MOUSEWHEEL: self.scroll -= event.y * 30; self._clamp_scroll()
        elif event.type == pygame.MOUSEBUTTONDOWN and self.rect.collidepoint(event.pos) and len(self.items) * self.item_height > self.rect.height and self._scrollbar_rect().collidepoint(event.pos):
            self.scrollbar_dragging = True; self._scrollbar_move(event.pos[1])
        elif event.type == pygame.MOUSEBUTTONUP: self.scrollbar_dragging = False
        elif event.type == pygame.MOUSEMOTION and self.scrollbar_dragging: self._scrollbar_move(event.pos[1])
    def _scrollbar_rect(self):
        total = len(self.items) * self.item_height
        if not 0 < self.rect.height < total: return pygame.Rect(0, 0, 0, 0)
        bar_h = min(self.rect.height, max(20, self.rect.height * self.rect.height / total))
        y = self.rect.y + (self.scroll / (total - self.rect.height) if total > self.rect.height else 0) * (self.rect.height - bar_h)
        return pygame.Rect(self.rect.right - 8, y, 8, bar_h)
    def _scrollbar_move(self, mouse_y):
        total = len(self.items) * self.item_height
        bar_h = self._scrollbar_rect().height
        if not 0 < bar_h < self.rect.height:
            return
        rel = max(self.rect.y, min(mouse_y - bar_h / 2, self.rect.bottom - bar_h))
        self.scroll = int((rel - self.rect.y) / (self.rect.height - bar_h) * (total - self.rect.height)); self._clamp_scroll()
    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=8)
        old = surface.get_clip(); surface.set_clip(self.rect)
        for i, item in enumerate(self.items):
            y = self.rect.y + i * self.item_height - self.scroll
            if y + self.item_height < self.rect.y: continue
            if y > self.rect.bottom: break
            pygame.draw.rect(surface, BG_DEEP if i % 2 == 0 else BG_CARD, (self.rect.x, y, self.rect.width, self.item_height))
            if ":" in item:
                service, pwd = item.split(":", 1)
                surface.blit(self.body_font.render(service.strip(), True, FG_WHITE), (self.rect.x + 10, y + 5))
                surface.blit(self.mono_font.render(pwd.strip(), True, FG_DIM), (self.rect.x + 200, y + 5))
            else: surface.blit(self.body_font.render(item, True, FG_WHITE), (self.rect.x + 10, y + 5))
        surface.set_clip(old)
        if len(self.items) * self.item_height > self.rect.height: pygame.draw.rect(surface, FG_DIM, self._scrollbar_rect(), border_radius=4)


class SelectableList(ScrollableList):
    def __init__(self, x, y, w, h, item_height=40, body_font=FONT_BODY, mono_font=FONT_MONO, on_reorder=None, on_open=None):
        super().__init__(x, y, w, h, item_height, body_font, mono_font)
        self.selected_index, self.subtitles, self.on_reorder, self.on_open = -1, {}, on_reorder, on_open
        self.drag_index, self.dragging = -1, False
    def set_items(self, items, subtitles=None):
        super().set_items(items); self.subtitles, self.selected_index = subtitles or {}, -1
    def handle_event(self, event):
        super().handle_event(event)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            index = (event.pos[1] - self.rect.y + self.scroll) // self.item_height
            if 0 <= index < len(self.items):
                self.selected_index = index
                if event.pos[0] <= self.rect.x + 28: self.drag_index, self.dragging = index, True
                elif self.on_open: self.on_open(self.items[index])
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            target = max(0, min(len(self.items) - 1, (event.pos[1] - self.rect.y + self.scroll) // self.item_height))
            if target != self.drag_index:
                item = self.items.pop(self.drag_index); self.items.insert(target, item)
                self.selected_index = self.drag_index = target
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging, self.drag_index = False, -1
            if self.on_reorder: self.on_reorder(list(self.items))
    def get_selected_item(self): return self.items[self.selected_index] if 0 <= self.selected_index < len(self.items) else None
    def draw(self, surface):
        pygame.draw.rect(surface, BG_CARD, self.rect, border_radius=8)
        old = surface.get_clip(); surface.set_clip(self.rect); mouse = pygame.mouse.get_pos()
        for i, item in enumerate(self.items):
            y = self.rect.y + i * self.item_height - self.scroll
            if y + self.item_height < self.rect.y or y > self.rect.bottom: continue
            row = pygame.Rect(self.rect.x, y, self.rect.width, self.item_height)
            color = (60, 80, 150) if i == self.selected_index else ((50, 50, 75) if row.collidepoint(mouse) else (BG_DEEP if i % 2 == 0 else BG_CARD))
            pygame.draw.rect(surface, color, row)
            subtitle = self.subtitles.get(item, "")
            txt = self.body_font.render(item, True, FG_WHITE)
            if subtitle:
                surface.blit(txt, (self.rect.x + 34, y + 5)); surface.blit(self.body_font.render(subtitle, True, FG_DIM), (self.rect.x + 34, y + self.item_height - self.body_font.get_height() - 5))
            else: surface.blit(txt, (self.rect.x + 34, y + (self.item_height - txt.get_height()) // 2))
            for offset in (-6, 0, 6): pygame.draw.line(surface, FG_DIM, (self.rect.x + 10, y + self.item_height // 2 + offset), (self.rect.x + 20, y + self.item_height // 2 + offset), 2)
        surface.set_clip(old)
        if len(self.items) * self.item_height > self.rect.height: pygame.draw.rect(surface, FG_DIM, self._scrollbar_rect(), border_radius=4)
