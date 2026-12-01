"""Frontend adapter around the graded backend.

The frontend NEVER keeps its own copy of the transition table or its own
transition function. Everything about the automaton comes from
``backend/dfa_aquapark.py``; this module only adds what a GUI needs:
state groups, simulation history (replay of an input sequence), previews.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

ML1_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ML1_ROOT / "backend"
BACKEND_FILE = BACKEND_DIR / "dfa_aquapark.py"
EXCEL_FILE = ML1_ROOT / "ML_1_tablica_przejsc.xlsx"
EXPORTS_DIR = ML1_ROOT / "exports"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import dfa_aquapark as dfa  # noqa: E402  (the backend - single source of truth)

# Public backend objects re-exported for the rest of the frontend.
SIGMA: list[str] = dfa.SIGMA
START_STATE: str = dfa.START_STATE
ACCEPTING_STATES: set[str] = dfa.ACCEPTING_STATES
TRANSITIONS: dict[str, dict[str, str]] = dfa.TRANSITIONS
STATE_ATTRIBUTES = dfa.STATE_ATTRIBUTES
STATES: list[str] = list(dfa.TRANSITIONS)
delta = dfa.delta

COINS = ("1", "2", "5")
TICKET_SYMBOLS = ("p", "s", "p2", "s2")
SYMBOL_LABELS = {
    "1": "moneta 1", "2": "moneta 2", "5": "moneta 5",
    "p": "pływalnia 1h", "s": "pływalnia + sauny 1h",
    "p2": "pływalnia 2h", "s2": "pływalnia + sauny 2h", "z": "zwrot monet",
}


# --------------------------------------------------------------------------- #
# State groups (used for colours and graph clusters)
# --------------------------------------------------------------------------- #

GROUPS = ("sum", "blocked", "P1", "S1", "P2", "S2", "refund")
GROUP_LABELS = {
    "sum": "q0–q19 – suma monet, automat przyjmuje monety",
    "blocked": "q20–q24 – suma ≥ 20, monety odrzucane",
    "P1": "P1_rX – pływalnia 1h, reszta X",
    "S1": "S1_rX – pływalnia z saunami 1h, reszta X",
    "P2": "P2_rX – pływalnia 2h, reszta X",
    "S2": "S2_rX – pływalnia z saunami 2h, reszta X",
    "refund": "qz – zwrot wszystkich monet",
}


def state_sum(state: str):
    return STATE_ATTRIBUTES[state][dfa.SUM]


def state_ticket(state: str):
    return STATE_ATTRIBUTES[state][dfa.TICKET]


def state_change(state: str):
    return STATE_ATTRIBUTES[state][dfa.CHANGE]


def group_of(state: str) -> str:
    """Group of a state, derived from its backend attributes (not from the table)."""
    if state == "qz":
        return "refund"
    total = state_sum(state)
    if total is not None:
        return "sum" if not is_blocked(state) else "blocked"
    return state.split("_")[0]  # P1 / S1 / P2 / S2


def is_blocked(state: str) -> bool:
    """A sum state is 'blocked' when every coin is a loop in the backend table."""
    return state_sum(state) is not None and all(delta(state, c) == state for c in COINS)


def is_accepting(state: str) -> bool:
    return state in ACCEPTING_STATES


def short_attr(state: str) -> str:
    if state_sum(state) is not None:
        return "suma %d" % state_sum(state)
    if state_change(state) is not None:
        return "reszta %d" % state_change(state)
    return "zwrot"


# --------------------------------------------------------------------------- #
# Simulation history = replay of a token sequence through backend.delta
# --------------------------------------------------------------------------- #

@dataclass
class Step:
    index: int            # 1-based step number (only symbols from Σ count)
    token_pos: int        # position in the input token list
    symbol: str
    before: str
    after: str

    @property
    def ignored(self) -> bool:
        return self.before == self.after


@dataclass
class Replay:
    tokens: list[str]                     # all tokens considered (prefix of input)
    steps: list[Step] = field(default_factory=list)
    skipped: list[int] = field(default_factory=list)      # positions of tokens ∉ Σ
    unconsumed: list[int] = field(default_factory=list)   # tokens after a final state

    @property
    def state(self) -> str:
        return self.steps[-1].after if self.steps else START_STATE

    @property
    def previous_state(self):
        return self.steps[-1].before if self.steps else None

    @property
    def path(self) -> list[str]:
        return [START_STATE] + [s.after for s in self.steps]

    @property
    def finished(self) -> bool:
        return is_accepting(self.state)

    def result_text(self) -> str:
        # Reuse the backend's own wording of the result.
        return dfa.describe_result(self.state, self.previous_state)


def replay(tokens: list[str]) -> Replay:
    """Run tokens through the backend's delta, exactly like backend.run()."""
    r = Replay(tokens=list(tokens))
    state = START_STATE
    for pos, tok in enumerate(tokens):
        if is_accepting(state):
            r.unconsumed.extend(range(pos, len(tokens)))
            break
        if tok not in SIGMA:
            r.skipped.append(pos)
            continue
        nxt = delta(state, tok)
        r.steps.append(Step(len(r.steps) + 1, pos, tok, state, nxt))
        state = nxt
    return r


def parse_tokens(text: str) -> list[str]:
    return text.split()


def ignored_reason(symbol: str) -> str:
    return dfa.ignored_reason(symbol)


def refund_amount(rep: Replay):
    if rep.state == "qz" and rep.previous_state is not None:
        return state_sum(rep.previous_state)
    return None


class Session:
    """Interactive session: an input token list + a cursor (how many are applied)."""

    def __init__(self) -> None:
        self.tokens: list[str] = []
        self.pos: int = 0

    # -- derived ------------------------------------------------------------
    @property
    def replay(self) -> Replay:
        return replay(self.tokens[: self.pos])

    @property
    def can_forward(self) -> bool:
        return self.pos < len(self.tokens) and not self.replay.finished

    @property
    def can_back(self) -> bool:
        return self.pos > 0

    # -- actions ------------------------------------------------------------
    def load(self, text: str) -> None:
        self.tokens = parse_tokens(text)
        self.pos = 0

    def press(self, symbol: str) -> bool:
        """Manual input: drop 'future' tokens, append symbol, apply it."""
        if self.replay.finished:
            return False
        self.tokens = self.tokens[: self.pos] + [symbol]
        self.pos = len(self.tokens)
        return True

    def forward(self) -> bool:
        if not self.can_forward:
            return False
        self.pos += 1
        return True

    def back(self) -> bool:
        if not self.can_back:
            return False
        self.pos -= 1
        return True

    def reset(self) -> None:
        self.pos = 0

    def clear(self) -> None:
        self.tokens = []
        self.pos = 0


# --------------------------------------------------------------------------- #
# Ready-made test scenarios (for the report's "Testy" section)
# --------------------------------------------------------------------------- #

SCENARIOS = [
    ("dokladna_kwota", "Dokładna kwota", "5 5 2 s",
     "Wrzucono dokładnie 12 i wybrano bilet s – bilet bez reszty."),
    ("reszta", "Wydanie reszty", "5 5 1 p",
     "Wrzucono 11 i wybrano bilet p (9) – reszta 2 jako atrybut stanu P1_r2."),
    ("zwrot", "Zwrot monet w trakcie", "5 2 z",
     "Po wrzuceniu 7 klient żąda zwrotu – stan qz, zwrot 7 (suma stanu q7)."),
    ("blokada_wplat", "Blokada wpłat od 20", "5 5 5 5 5 1 s2",
     "Po osiągnięciu 20 kolejne monety są odrzucane (pętle), potem bilet s2."),
    ("bilet_za_drogi", "Bilet za drogi", "5 2 2 s 5 s",
     "Przy sumie 9 wybór s (12) jest ignorowany; po dorzuceniu 5 bilet s z resztą 2."),
    ("maksimum", "Maksymalna suma 24", "5 5 5 2 2 5 p",
     "Najwyższa osiągalna suma 24 (q19 + 5) i bilet p – reszta 15."),
    ("zwrot_w_q0", "Zwrot w q0 i nieznany symbol", "z x 2 z",
     "z w q0 nic nie zmienia, symbol x spoza Σ jest pomijany, potem zwrot 2."),
]
