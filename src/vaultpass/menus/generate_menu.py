"""Menu behavior mixin."""

import pyperclip

from ..passwords import check_passwd_strength, generate_passwd
from ..ui_theme import GREEN, FG_WHITE, RED


class GenerateMenuMixin:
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
