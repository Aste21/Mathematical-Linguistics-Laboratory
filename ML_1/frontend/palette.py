"""Colours of state groups (same as the legend in ML_1_tablica_przejsc.xlsx).

Colours are a frontend concern only - the backend knows nothing about them.
"""

from model import group_of

# Pastel fills taken 1:1 from the Excel legend.
FILL = {
    "sum": "#DDEBF7",      # blue
    "blocked": "#E4DFEC",  # violet
    "P1": "#E2EFDA",       # green
    "S1": "#FCE4D6",       # orange
    "P2": "#FFF2CC",       # yellow
    "S2": "#F4CCE0",       # pink
    "refund": "#F8CBCB",   # red
}

# Stronger accents of the same hues (borders, chips, graph outlines).
ACCENT = {
    "sum": "#2F6DB5",
    "blocked": "#7B5EA7",
    "P1": "#4E8A3A",
    "S1": "#C4631D",
    "P2": "#B38A00",
    "S2": "#B83D7A",
    "refund": "#C0392B",
}

HEADER_FILL = "#1F3864"      # Excel header colour
LOOP_TEXT = "#8C8C8C"        # grey italic = loop (input ignored)
CURRENT = "#E8590C"          # highlight of the current state
INK = "#1E1E1E"


def fill(state: str) -> str:
    return FILL[group_of(state)]


def accent(state: str) -> str:
    return ACCENT[group_of(state)]
