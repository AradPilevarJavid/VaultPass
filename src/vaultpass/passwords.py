"""Password generation and strength helpers."""

import secrets
import string


def generate_passwd(
    length,
    use_upper=True,
    use_lower=True,
    use_digits=True,
    use_punctuation=True,
):
    """Generate a password from the selected character sets."""
    chars = ""
    if use_upper:
        chars += string.ascii_uppercase
    if use_lower:
        chars += string.ascii_lowercase
    if use_digits:
        chars += string.digits
    if use_punctuation:
        chars += string.punctuation

    if not chars:
        chars = string.ascii_letters + string.digits

    return "".join(secrets.choice(chars) for _ in range(length))


def check_passwd_strength(passwd):
    """Return the application's password strength score."""
    if len(passwd) < 4:
        raise ValueError("length must be at least 4")
    points = 100
    if len(passwd) < 8:
        points -= (8 - len(passwd)) * 10
    if len(passwd) > 16:
        return 100

    repetition = len(passwd) - len(set(passwd))
    points -= 5 * repetition
    return max(points, 0)
