"""Tests for the graded backend (backend/nfa_potrojenie.py).

The transition table is compared cell by cell with ML_2_tablica_przejsc.xlsx,
and the language of the NFA is checked exhaustively against a reference
definition (regex) for all short words.
"""

import ast
import importlib.util
import io
import itertools
import os
import re
import subprocess
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
BACKEND_PATH = ROOT / "backend" / "nfa_potrojenie.py"
EXCEL_PATH = ROOT / "ML_2_tablica_przejsc.xlsx"
SAMPLE_PATH = ROOT / "slowa.txt"

_spec = importlib.util.spec_from_file_location("nfa_potrojenie", BACKEND_PATH)
nfa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nfa)

LETTERS, DIGITS = "abc", "0123"
TRIPLE = re.compile(r"(.)\1\1")


def reference(word):
    """What the bdb version must answer: 'liter' / 'cyfr' / None."""
    if word and set(word) <= set(LETTERS) and TRIPLE.search(word):
        return "liter"
    if word and set(word) <= set(DIGITS) and TRIPLE.search(word):
        return "cyfr"
    return None


def _run_cli(args=(), stdin_text="", cwd=None, env_extra=None):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(BACKEND_PATH), *args], input=stdin_text.encode("utf-8"),
        capture_output=True, env=env, timeout=30, cwd=cwd or ROOT)


# --------------------------------------------------------------------------- #
# 1. Excel = backend (cell by cell)
# --------------------------------------------------------------------------- #

def _excel():
    ws = openpyxl.load_workbook(EXCEL_PATH)["Arkusz1"]
    header = [c.value for c in ws["B3:K3"][0]]
    rows = list(ws.iter_rows(min_row=4, max_row=3 + len(nfa.STATES), min_col=2, max_col=11,
                             values_only=True))
    return header, rows


def _cell_to_set(value):
    return set() if value == "∅" else set(value.split(", "))


def test_excel_header_matches_alphabet():
    header, _ = _excel()
    assert header[1:8] == nfa.SIGMA


def test_transition_table_matches_excel_cell_by_cell():
    header, rows = _excel()
    assert [r[0] for r in rows] == nfa.STATES
    for state, *rest in rows:
        for symbol, value in zip(header[1:8], rest[:7]):
            assert set(nfa.delta(state, symbol)) == _cell_to_set(value), (state, symbol)


def test_accepting_states_match_excel():
    _, rows = _excel()
    assert {r[0] for r in rows if r[8] == "tak"} == set(nfa.ACCEPTING_STATES)


# --------------------------------------------------------------------------- #
# 2. Structure of the table
# --------------------------------------------------------------------------- #

def test_table_is_complete_and_closed():
    assert list(nfa.TRANSITIONS) == nfa.STATES
    assert len(nfa.STATES) == 19
    for q in nfa.STATES:
        assert list(nfa.TRANSITIONS[q]) == nfa.SIGMA, q
        for a in nfa.SIGMA:
            targets = nfa.delta(q, a)
            assert isinstance(targets, tuple)
            assert len(set(targets)) == len(targets)
            assert set(targets) <= set(nfa.STATES), (q, a)


def test_states_match_descriptions_and_start():
    assert set(nfa.STATE_DESCRIPTIONS) == set(nfa.STATES)
    assert nfa.START_STATE == "q0"
    assert set(nfa.ACCEPTING_STATES) == {"qL3", "qC3"}


def test_every_state_is_reachable():
    seen, todo = {nfa.START_STATE}, [nfa.START_STATE]
    while todo:
        q = todo.pop()
        for a in nfa.SIGMA:
            for r in nfa.delta(q, a):
                if r not in seen:
                    seen.add(r)
                    todo.append(r)
    assert seen == set(nfa.STATES)


def test_branches_never_cross():
    """Letter-branch states have no digit transitions and vice versa."""
    letter_states = {"qL", "qL3"} | {"q%s%d" % (x, i) for x in LETTERS for i in (1, 2)}
    digit_states = {"qC", "qC3"} | {"q%s%d" % (x, i) for x in DIGITS for i in (1, 2)}
    for q in letter_states:
        assert all(nfa.delta(q, d) == () for d in DIGITS), q
        assert all(set(nfa.delta(q, a)) <= letter_states for a in LETTERS), q
    for q in digit_states:
        assert all(nfa.delta(q, a) == () for a in LETTERS), q
        assert all(set(nfa.delta(q, d)) <= digit_states for d in DIGITS), q


def test_automaton_is_really_nondeterministic():
    multi = [(q, a) for q in nfa.STATES for a in nfa.SIGMA if len(nfa.delta(q, a)) > 1]
    assert ("q0", "a") in multi and ("qL", "b") in multi and ("qC", "3") in multi


# --------------------------------------------------------------------------- #
# 3. Language: exhaustive comparison with the reference
# --------------------------------------------------------------------------- #

def _all_words(alphabet, max_len):
    for n in range(1, max_len + 1):
        for t in itertools.product(alphabet, repeat=n):
            yield "".join(t)


@pytest.mark.parametrize("alphabet,max_len", [(LETTERS, 7), (DIGITS, 6), (LETTERS + DIGITS, 4)])
def test_language_matches_reference(alphabet, max_len):
    for word in _all_words(alphabet, max_len):
        run = nfa.simulate(word)
        group = nfa.ACCEPTING_STATES.get(run.accepting_state)
        assert group == reference(word), word


def test_mixed_words_end_in_empty_set():
    for word in ("aaa1", "1aaa", "000a", "a0", "abc0123", "3c"):
        run = nfa.simulate(word)
        assert run.final_states == ()
        assert "mieszane" in run.verdict


def test_symbol_outside_alphabet_rejects():
    run = nfa.simulate("aaxa")
    assert run.final_states == () and run.accepting_state is None
    assert "'x'" in run.verdict and "alfabetu" in run.verdict
    assert run.steps[2].in_sigma is False


@pytest.mark.parametrize("word,final,path,verdict", [
    ("baaa", ("qL", "qa1", "qa2", "qL3"), ["q0", "qL", "qa1", "qa2", "qL3"], "liter"),
    ("0111", ("qC", "q11", "q12", "qC3"), ["q0", "qC", "q11", "q12", "qC3"], "cyfr"),
    ("ccc", ("qL", "qc1", "qc2", "qL3"), ["q0", "qc1", "qc2", "qL3"], "liter"),
    ("2223", ("qC", "q31", "qC3"), ["q0", "q21", "q22", "qC3", "qC3"], "cyfr"),
    ("abcabc", ("qL", "qc1"), ["q0"] + ["qL"] * 6, "bez potrojenia"),
    ("0123", ("qC", "q31"), ["q0"] + ["qC"] * 4, "bez potrojenia"),
    ("aaa1", (), ["q0", "qL", "qL", "qL"], "mieszane"),
])
def test_scenarios(word, final, path, verdict):
    run = nfa.simulate(word)
    assert run.final_states == final
    assert run.path == path
    assert verdict in run.verdict


def test_path_is_a_valid_computation():
    """Every pair of consecutive path states is a transition from the table."""
    for word in ("aabbbcaaa", "0012333", "abcabc", "cc", "aab1", "1"):
        run = nfa.simulate(word)
        assert run.path[0] == nfa.START_STATE
        for i in range(1, len(run.path)):
            assert run.path[i] in nfa.delta(run.path[i - 1], word[i - 1]), (word, i)
            assert run.path[i] in run.steps[i - 1].after
        if run.final_states:
            assert len(run.path) == len(word) + 1


def test_path_shows_earliest_triple():
    run = nfa.simulate("aaaabbb")
    assert nfa.first_triple(run.path) == (1, 3)
    run = nfa.simulate("abbbcccc")
    assert nfa.first_triple(run.path) == (2, 4)


def test_state_after_each_symbol_is_reported():
    seen = []
    nfa.simulate("abbb", on_step=seen.append)
    assert [s.symbol for s in seen] == list("abbb")
    assert seen[-1].after == ("qL", "qb1", "qb2", "qL3")


# --------------------------------------------------------------------------- #
# 4. Reading words from a file
# --------------------------------------------------------------------------- #

def test_split_words():
    text = "baaa#abc\nabc#\n 0 1 1 1 #\n\n##ccc"
    assert nfa.split_words(text) == ["baaa", "abcabc", "0111", "ccc"]
    assert nfa.split_words("") == []
    assert nfa.split_words("#\n#") == []


def test_empty_word_is_rejected():
    run = nfa.simulate("")
    assert run.path == ["q0"] and run.final_states == ("q0",)
    assert "puste" in run.verdict


def test_load_input_prefers_argument(tmp_path):
    f = tmp_path / "w.txt"
    f.write_text("aaa#", encoding="utf-8")
    text, source = nfa.load_input(["prog", str(f)], io.StringIO("111#"))
    assert text == "aaa#" and str(f) in source


def test_load_input_missing_file():
    text, message = nfa.load_input(["prog", "nie_ma_takiego_pliku.txt"], io.StringIO(""))
    assert text is None and "nie_ma_takiego_pliku.txt" in message


# --------------------------------------------------------------------------- #
# 5. Command line (as on onecompiler.com)
# --------------------------------------------------------------------------- #

def test_cli_with_file_argument():
    proc = _run_cli([str(SAMPLE_PATH)])
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0, proc.stderr
    assert proc.stderr == b""
    assert "1. symbol 'b'  ->  aktualne stany: {qL, qb1}" in out
    assert "Stan końcowy NFA: {qL, qa1, qa2, qL3}" in out
    assert "Ścieżka (lista stanów): q0 -> qL -> qa1 -> qa2 -> qL3" in out
    assert "potrojenie wystąpiło wśród liter" in out
    assert "potrojenie wystąpiło wśród cyfr" in out


def test_cli_with_stdin():
    proc = _run_cli(stdin_text="0000#abab#")
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0, proc.stderr
    assert "standardowe wejście" in out
    assert "Słowa zaakceptowane przez NFA (1 z 2): 0000" in out


def test_cli_uses_default_file(tmp_path):
    (tmp_path / "slowa.txt").write_text("bbb#", encoding="utf-8")
    proc = _run_cli(cwd=tmp_path)
    out = proc.stdout.decode("utf-8")
    assert proc.returncode == 0, proc.stderr
    assert "plik slowa.txt" in out and "(stan akceptujący qL3)" in out


@pytest.mark.parametrize("stdin_text", ["#", "x#", "a1#", "\n\n", "aaa", "abc#123#?!#"])
def test_cli_never_crashes(stdin_text, tmp_path):
    proc = _run_cli(stdin_text=stdin_text, cwd=tmp_path)
    assert proc.stderr == b""
    assert proc.returncode in (0, 1)


def test_cli_missing_file_reports_error():
    proc = _run_cli(["brak.txt"])
    assert proc.returncode == 1
    assert "brak.txt" in proc.stdout.decode("utf-8")


def test_cli_with_default_console_encoding():
    """Without forcing UTF-8 (e.g. Windows cp1250 console) output must still encode."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    proc = subprocess.run([sys.executable, str(BACKEND_PATH), str(SAMPLE_PATH)],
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
    assert imported <= set(sys.stdlib_module_names), imported - set(sys.stdlib_module_names)


def test_backend_parses_as_python_38():
    ast.parse(BACKEND_PATH.read_text(encoding="utf-8"), feature_version=(3, 8))


def test_backend_is_single_file_without_frontend_references():
    source = BACKEND_PATH.read_text(encoding="utf-8").lower()
    for word in ("frontend", "flet", "graphviz", "openpyxl"):
        assert word not in source, word
    assert sorted(p.name for p in BACKEND_PATH.parent.glob("*.py")) == ["nfa_potrojenie.py"]
