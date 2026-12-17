"""Common Tk layout for the built-in apps."""

BLUE = "#3859ed"
INK = "#17223b"
MUTED = "#53647c"


def ui_size(root):
    # Webtop can expose a high-DPI display even when the browser occupies half a screen.
    scale = min(1.8, root.winfo_screenwidth() / 740, root.winfo_screenheight() / 580)
    return lambda n: max(1, round(n * scale))
