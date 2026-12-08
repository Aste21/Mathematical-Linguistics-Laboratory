"""Frontend adapter around the graded backend.

The frontend NEVER keeps its own copy of the transition table or its own
transition function. Everything about the automaton comes from
``backend/nfa_potrojenie.py``; this module only adds what a GUI needs:
state groups, colours, a step-by-step session over the loaded words.
"""

from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ML2_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ML2_ROOT / "backend"
EXCEL_FILE = ML2_ROOT / "ML_2_tablica_przejsc.xlsx"
SAMPLE_FILE = ML2_ROOT / "slowa.txt"
EXPORTS_DIR = ML2_ROOT / "exports"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import nfa_potrojenie as nfa  # noqa: E402  (the backend - single source of truth)

SIGMA: list[str] = nfa.SIGMA
LETTERS: list[str] = nfa.LETTERS
DIGITS: list[str] = nfa.DIGITS
STATES: list[str] = nfa.STATES
START_STATE: str = nfa.START_STATE
ACCEPTING_STATES: dict[str, str] = nfa.ACCEPTING_STATES
TRANSITIONS = nfa.TRANSITIONS
STATE_DESCRIPTIONS = nfa.STATE_DESCRIPTIONS
delta = nfa.delta
simulate = nfa.simulate
split_words = nfa.split_words
format_states = nfa.format_states


# --------------------------------------------------------------------------- #
# State groups and colours (frontend only)
# --------------------------------------------------------------------------- #

GROUPS = ("start", "wait", "letter", "digit", "accept")
GROUP_LABELS = {
    "start": "q0 – stan początkowy",
    "wait": "qL / qC – oczekiwanie na początek potrojenia (pętla)",
    "letter": "qa1…qc2 – łańcuchy liter",
    "digit": "q01…q32 – łańcuchy cyfr",
    "accept": "qL3 / qC3 – stany akceptujące",
}
FILL = {"start": "#D9E2F3", "wait": "#FFF2CC", "letter": "#E2EFDA", "digit": "#DDEBF7", "accept": "#F8CBAD"}
ACCENT = {"start": "#1F3864", "wait": "#B38A00", "letter": "#4E8A3A", "digit": "#2F6DB5", "accept": "#C0392B"}
HEADER_FILL = "#1F3864"
ACTIVE = "#E8590C"
EMPTY_TEXT = "#8C8C8C"
INK = "#1E1E1E"


def group_of(state: str) -> str:
    if state == START_STATE:
        return "start"
    if state in ("qL", "qC"):
        return "wait"
    if state in ACCEPTING_STATES:
        return "accept"
    return "letter" if state[1] in LETTERS else "digit"


def fill(state: str) -> str:
    return FILL[group_of(state)]


def accent(state: str) -> str:
    return ACCENT[group_of(state)]


def cell_text(state: str, symbol: str) -> str:
    targets = delta(state, symbol)
    return ", ".join(targets) if targets else "∅"


def backend_transcript(words: list[str]) -> str:
    """Exactly what the backend prints for these words (captured stdout)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        for i, w in enumerate(words, 1):
            nfa.analyze_word(i, w)
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# Step-by-step session
# --------------------------------------------------------------------------- #

class Session:
    """Loaded words, the selected word and the position inside it.

    The full run of each word is computed once by the backend (``simulate``);
    stepping only shows a prefix of the backend's recorded steps.
    """

    def __init__(self, text: str = ""):
        self.load(text)

    def load(self, text: str) -> None:
        self.text = text
        self.words = split_words(text)
        self.runs = [simulate(w) for w in self.words]
        self.selected = 0
        self.pos = 0

    # selection / stepping -------------------------------------------------
    @property
    def word(self) -> str:
        return self.words[self.selected] if self.words else ""

    @property
    def run(self):
        return self.runs[self.selected] if self.runs else simulate("")

    def select(self, index: int) -> None:
        if 0 <= index < len(self.words):
            self.selected = index
            self.pos = 0

    @property
    def finished(self) -> bool:
        return self.pos >= len(self.word)

    @property
    def can_forward(self) -> bool:
        return not self.finished

    @property
    def can_back(self) -> bool:
        return self.pos > 0

    def forward(self) -> bool:
        if self.can_forward:
            self.pos += 1
            return True
        return False

    def back(self) -> bool:
        if self.can_back:
            self.pos -= 1
            return True
        return False

    def reset(self) -> None:
        self.pos = 0

    def to_end(self) -> None:
        self.pos = len(self.word)

    # what is visible at the current position --------------------------------
    @property
    def steps(self):
        return self.run.steps[: self.pos]

    @property
    def current_states(self) -> tuple:
        return self.steps[-1].after if self.steps else (START_STATE,)

    @property
    def last_step(self):
        return self.steps[-1] if self.steps else None

    @property
    def prefix_run(self):
        """Backend run of the already-read prefix (its path is the path so far)."""
        return self.run if self.finished else simulate(self.word[: self.pos])

    def last_edges(self) -> set[tuple[str, str, str]]:
        """Transitions used by the last step: (from, to, symbol)."""
        st = self.last_step
        if st is None or not st.in_sigma:
            return set()
        return {(p, r, st.symbol) for p in st.before for r in delta(p, st.symbol)}

    def path_edges(self) -> set[tuple[str, str]]:
        path = self.prefix_run.path
        return set(zip(path, path[1:]))
