"""Text tones that several Python-drawn widgets share, light and dark.

The stylesheets (styles/*/*.qss) keep their own colours; these are for widgets that paint or build
their style in Python. Before, each of them carried the same pair of hex values.
"""
from __future__ import annotations

TEXT = {False: "#24292e", True: "#d4d4de"}
MUTED = {False: "#6a737d", True: "#9aa4b2"}


def text_tones(dark: bool) -> tuple[str, str]:
    """(text, muted) for the theme."""
    return TEXT[bool(dark)], MUTED[bool(dark)]
