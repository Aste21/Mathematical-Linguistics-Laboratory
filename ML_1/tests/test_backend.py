"""Tests for the graded backend (backend/dfa_aquapark.py).

The main test compares every cell of the transition table and every state
attribute with the source of truth: ML_1_tablica_przejsc.xlsx.
"""

import ast
import importlib.util
import io
import os
import subprocess
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
BACKEND_PATH = ROOT / "backend" / "dfa_aquapark.py"
EXCEL_PATH = ROOT / "ML_1_tablica_przejsc.xlsx"

_spec = importlib.util.spec_from_file_location("dfa_aquapark", BACKEND_PATH)
dfa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dfa)

SYMBOLS = ["1", "2", "5", "p", "s", "p2", "s2", "z"]
TICKETS = {"p": (9, "P1"), "s": (12, "S1"), "p2": (15, "P2"), "s2": (20, "S2")}
SUM_STATES = ["q%d" % n for n in range(25)]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _excel_rows():
    """Rows 4..73 of Arkusz1 as dicts: state, transitions, sum, ticket, change, accepting."""
    ws = openpyxl.load_workbook(EXCEL_PATH, data_only=True)["Arkusz1"]
    header = [c.value for c in ws["D3:K3"][0]]
    rows = []
    for (state, *targets, total, ticket, change, accepting) in ws.iter_rows(
            min_row=4, max_row=73, min_col=3, max_col=15, values_only=True):
        rows.append({
            "state": state,
            "transitions": dict(zip(header, targets)),
            "sum": None if total is None else int(total),
            "ticket": ticket,
            "change": None if change is None else int(change),
            "accepting": accepting,
        })
    return header, rows


def _as_number(value):
    return None if value is None else int(value)


def _simulate(text, capsys=None):
    """Run the backend's simulation on input text, return (final, path, previous)."""
    result = dfa.run(dfa.read_symbols(io.StringIO(text)))
    if capsys is not None:
        capsys.readouterr()
    return result


def _run_cli(stdin_text, env_extra=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(BACKEND_PATH)], input=stdin_text.encode("utf-8"),
        capture_output=True, env=env, timeout=30)


# --------------------------------------------------------------------------- #
# 1. Excel = backend (cell by cell)
# --------------------------------------------------------------------------- #

def test_alphabet_matches_excel_header():
    header, _ = _excel_rows()
    assert [str(h) for h in header] == dfa.SIGMA == SYMBOLS


def test_transition_table_matches_excel_cell_by_cell():
    header, rows = _excel_rows()
    excel_states = [r["state"] for r in rows]
    # Same states, same order as in the sheet.
    assert list(dfa.TRANSITIONS) == excel_states
    for row in rows:
        for symbol in header:
            assert dfa.TRANSITIONS[row["state"]][str(symbol)] == row["transitions"][symbol], (
                row["state"], symbol)
        assert set(dfa.TRANSITIONS[row["state"]]) == set(SYMBOLS)


def test_state_attributes_match_excel():
    _, rows = _excel_rows()
    assert list(dfa.STATE_ATTRIBUTES) == [r["state"] for r in rows]
    for row in rows:
        total, ticket, change = dfa.STATE_ATTRIBUTES[row["state"]]
        assert _as_number(total) == row["sum"], row["state"]
        assert ticket == row["ticket"], row["state"]
        assert _as_number(change) == row["change"], row["state"]


def test_accepting_states_match_excel():
    _, rows = _excel_rows()
    assert dfa.ACCEPTING_STATES == {r["state"] for r in rows if r["accepting"] == "tak"}
    assert all(r["accepting"] in ("tak", "nie") for r in rows)


# --------------------------------------------------------------------------- #
# 2. Completeness of δ
# --------------------------------------------------------------------------- #

def test_delta_is_total_and_closed():
    states = set(dfa.TRANSITIONS)
    assert len(states) == 70
    assert len(dfa.ACCEPTING_STATES) == 45
    assert dfa.ACCEPTING_STATES <= states
    assert dfa.START_STATE == "q0" and dfa.START_STATE in states
    assert set(dfa.STATE_ATTRIBUTES) == states
    for state in states:
        for symbol in SYMBOLS:
            assert dfa.delta(state, symbol) in states


def test_accepting_states_are_sinks():
    for state in dfa.ACCEPTING_STATES:
        for symbol in SYMBOLS:
            assert dfa.delta(state, symbol) == state


def test_every_state_is_reachable():
    seen, todo = {dfa.START_STATE}, [dfa.START_STATE]
    while todo:
        state = todo.pop()
        for symbol in SYMBOLS:
            nxt = dfa.delta(state, symbol)
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    assert seen == set(dfa.TRANSITIONS)


# --------------------------------------------------------------------------- #
# 3. Attributes consistent with the design assumptions
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("n", range(25))
def test_sum_state_semantics(n):
    state = "q%d" % n
    assert dfa.STATE_ATTRIBUTES[state][dfa.SUM] == n
    # Coins: +value below 20, rejected (loop) from 20 on.
    for coin in (1, 2, 5):
        expected = state if n >= 20 else "q%d" % (n + coin)
        assert dfa.delta(state, str(coin)) == expected
    # Tickets: change = sum - price when affordable, otherwise ignored (loop).
    for symbol, (price, prefix) in TICKETS.items():
        target = dfa.delta(state, symbol)
        if n >= price:
            assert target == "%s_r%d" % (prefix, n - price)
            assert dfa.STATE_ATTRIBUTES[target][dfa.CHANGE] == n - price
            assert ("(%d)" % price) in dfa.STATE_ATTRIBUTES[target][dfa.TICKET]
        else:
            assert target == state
    # Refund.
    assert dfa.delta(state, "z") == (state if n == 0 else "qz")


def test_change_is_unique_per_ticket_type():
    seen = set()
    for state, (total, ticket, change) in dfa.STATE_ATTRIBUTES.items():
        if change is not None:
            assert (ticket, change) not in seen
            seen.add((ticket, change))
    assert len(seen) == 44


# --------------------------------------------------------------------------- #
# 4. End-to-end scenarios (simulation function)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("text, final, path", [
    # exact amount
    ("5 5 2 s", "S1_r0", ["q0", "q5", "q10", "q12", "S1_r0"]),
    ("5 2 2 p", "P1_r0", ["q0", "q5", "q7", "q9", "P1_r0"]),
    # with change
    ("5 5 1 p", "P1_r2", ["q0", "q5", "q10", "q11", "P1_r2"]),
    ("5 5 5 2 p2", "P2_r2", ["q0", "q5", "q10", "q15", "q17", "P2_r2"]),
    ("5 5 5 2 2 2 s2", "S2_r1", ["q0", "q5", "q10", "q15", "q17", "q19", "q21", "S2_r1"]),
    # s2 at 19 is too expensive -> ignored (loop)
    ("5 5 5 2 2 s2", "q19", ["q0", "q5", "q10", "q15", "q17", "q19", "q19"]),
    # too little money + ticket (ignored), then more coins
    ("5 s 5 2 s", "S1_r0", ["q0", "q5", "q5", "q10", "q12", "S1_r0"]),
    # coins blocked from 20
    ("5 5 5 5 5 1 2 s2", "S2_r0",
     ["q0", "q5", "q10", "q15", "q20", "q20", "q20", "q20", "S2_r0"]),
    ("5 5 5 2 2 5 p", "P1_r15", ["q0", "q5", "q10", "q15", "q17", "q19", "q24", "P1_r15"]),
    # refund mid-way
    ("5 2 z", "qz", ["q0", "q5", "q7", "qz"]),
    # z in q0 does nothing
    ("z", "q0", ["q0", "q0"]),
    # unknown symbol skipped (not on the path)
    ("5 x 5 P 2 s", "S1_r0", ["q0", "q5", "q10", "q12", "S1_r0"]),
    # empty input
    ("", "q0", ["q0"]),
    ("   \n\n  ", "q0", ["q0"]),
    # EOF mid-transaction (no trailing newline)
    ("5 5\n2", "q12", ["q0", "q5", "q10", "q12"]),
    # multi-line input, input after the final state is not consumed
    ("5\n5\n2\ns\n5 5", "S1_r0", ["q0", "q5", "q10", "q12", "S1_r0"]),
])
def test_scenarios(text, final, path, capsys):
    got_final, got_path, _ = _simulate(text, capsys)
    assert got_final == final
    assert got_path == path


def test_refund_amount_comes_from_previous_state(capsys):
    final, _, previous = _simulate("5 2 1 z", capsys)
    assert final == "qz" and previous == "q8"
    assert dfa.describe_result(final, previous) == "zwrot wszystkich monet: 8"


def test_result_descriptions():
    assert "reszta: 2" in dfa.describe_result("S1_r2", "q14")
    assert "Pływalnia z saunami 1h (12)" in dfa.describe_result("S1_r2", "q14")
    assert "nie zakończył" in dfa.describe_result("q12", "q10")


# --------------------------------------------------------------------------- #
# 5. CLI as a subprocess (like onecompiler.com: stdin given up front)
# --------------------------------------------------------------------------- #

def test_cli_full_transaction():
    proc = _run_cli("5 5 2 s")
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == b""
    assert "Stan końcowy DFA: S1_r0" in out
    assert "Ścieżka stanów: q0 -> q5 -> q10 -> q12 -> S1_r0" in out
    assert "reszta: 0" in out
    # Current state and sum after each symbol.
    assert "stan q5, suma: 5" in out and "stan q12, suma: 12" in out


@pytest.mark.parametrize("stdin_text", ["", "5 5", "5 x z", "z\n", "q 1 2"])
def test_cli_never_crashes(stdin_text):
    proc = _run_cli(stdin_text)
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == b""
    assert "Ścieżka stanów: q0" in proc.stdout.decode("utf-8")


def test_cli_with_default_console_encoding():
    """Without forcing UTF-8 (e.g. Windows cp1250 console) output must still encode."""
    env = {k: v for k, v in os.environ.items() if k != "PYTHONIOENCODING"}
    env.pop("PYTHONUTF8", None)
    proc = subprocess.run([sys.executable, str(BACKEND_PATH)], input=b"5 5 2 s z",
                          capture_output=True, env=env, timeout=30)
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == b""


# --------------------------------------------------------------------------- #
# 6. Backend uses the standard library only, Python 3.8 syntax
# --------------------------------------------------------------------------- #

def test_backend_imports_stdlib_only():
    tree = ast.parse(BACKEND_PATH.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "relative import in backend"
            imported.add(node.module.split(".")[0])
    assert imported, "expected at least one import (sys)"
    assert imported <= set(sys.stdlib_module_names), imported - set(sys.stdlib_module_names)


def test_backend_parses_as_python_38():
    ast.parse(BACKEND_PATH.read_text(encoding="utf-8"), feature_version=(3, 8))


def test_backend_is_single_file_without_frontend_references():
    source = BACKEND_PATH.read_text(encoding="utf-8").lower()
    for word in ("frontend", "flet", "graphviz", "openpyxl", "json", "color"):
        assert word not in source, word
    assert sorted(p.name for p in BACKEND_PATH.parent.glob("*.py")) == ["dfa_aquapark.py"]
