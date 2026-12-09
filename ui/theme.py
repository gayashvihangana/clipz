"""Colours and theme switching. Each colour is a (light, dark) pair.

Clipz is green. Buttons with text on them use the deep green (white text on
it is easy to read); dark mode brightens it and puts black text on it.
"""

from PySide6.QtGui import QColor
from qfluentwidgets import Theme, isDarkTheme, setTheme, setThemeColor

APP_NAME = "Clipz"

ACCENT = "#15803d"  # buttons; in dark mode Fluent turns it into a bright green
GREEN = ("#16a34a", "#4ade80")  # the logo, tab underline and progress bars
ON_GREEN = ("#ffffff", "#06210f")  # text on GREEN / BADGE
BADGE = ("#15803d", "#4ade80")  # count pills: small white text needs the deep green

PAGE = ("#f3f7f4", "#0f1512")  # window background
SURFACE = ("#ffffff", "#171e1a")  # top bar
LINE = ("#e2ebe5", "#26302a")  # its bottom edge

TEXT = ("#14201a", "#ecf3ee")
MUTED = ("#4b5a52", "#a3b1a8")
GOOD = ("#15803d", "#4ade80")
BAD = ("#b42318", "#f87171")
WARN = ("#9a3412", "#fdba74")

# Settings value -> Fluent theme, and the names shown in Settings
THEMES = {"light": Theme.LIGHT, "dark": Theme.DARK, "system": Theme.AUTO}
THEME_NAMES = {"light": "Light", "dark": "Dark", "system": "Use system setting"}


def apply_theme(name):
    """Switch the whole app to "light", "dark" or "system"."""

    setTheme(THEMES.get(name, Theme.AUTO))
    setThemeColor(ACCENT)


def pick(pair):
    """The colour of a (light, dark) pair for the current theme."""

    return QColor(pair[1] if isDarkTheme() else pair[0])


def paint(label, color):
    """Colour a Fluent label with a (light, dark) pair."""

    label.setTextColor(QColor(color[0]), QColor(color[1]))
