"""Tests for the frontend: it must be a thin layer over the graded backend."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(FRONTEND))

import graphs  # noqa: E402
import model  # noqa: E402
from model import nfa  # noqa: E402

WORDS = ["baaa", "abcabc", "0111", "0123", "aabbbc", "2223", "aaa1", "ab x", "c"]


def test_frontend_uses_backend_objects():
    assert model.TRANSITIONS is nfa.TRANSITIONS
    assert model.STATES is nfa.STATES
    assert model.delta is nfa.delta
    assert model.simulate is nfa.simulate


def test_frontend_has_no_copy_of_table_or_delta():
    for path in FRONTEND.glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"^TRANSITIONS\s*=\s*\{", source, re.M), path.name
        assert not re.search(r"^def delta\b", source, re.M), path.name
        assert "('qL', 'qa1')" not in source and '("qL", "qa1")' not in source, path.name


def test_every_state_has_a_group_and_colour():
    for q in model.STATES:
        assert model.group_of(q) in model.GROUPS
        assert model.fill(q).startswith("#") and model.accent(q).startswith("#")


@pytest.mark.parametrize("word", WORDS)
def test_step_by_step_matches_backend(word):
    session = model.Session("#".join(WORDS))
    session.select(session.words.index(word.replace(" ", "")))
    w = session.word
    while True:
        expected = nfa.simulate(w[: session.pos])
        assert session.current_states == expected.final_states
        assert session.prefix_run.path == expected.path
        if not session.forward():
            break
    assert session.finished
    assert session.run == nfa.simulate(w)


def test_session_navigation():
    s = model.Session("aaa#11#")
    assert s.words == ["aaa", "11"] and s.pos == 0 and not s.can_back
    s.to_end()
    assert s.finished and s.current_states == ("qL", "qa1", "qa2", "qL3")
    s.back()
    assert s.pos == 2
    s.select(1)
    assert s.word == "11" and s.pos == 0 and s.current_states == ("q0",)
    s.reset()
    assert s.pos == 0


def test_last_edges_are_table_transitions():
    s = model.Session("aab#")
    s.forward()
    s.forward()
    edges = s.last_edges()
    assert ("qL", "qa1", "a") in edges and ("qa1", "qa2", "a") in edges
    for p, r, a in edges:
        assert r in nfa.delta(p, a)


def test_backend_transcript_equals_cli_output(tmp_path):
    words = ["baaa", "0123", "aaa1"]
    f = tmp_path / "w.txt"
    f.write_text("#".join(words) + "#", encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, str(ROOT / "backend" / "nfa_potrojenie.py"), str(f)],
                          capture_output=True, env=env, timeout=30)
    cli = proc.stdout.decode("utf-8").replace("\r\n", "\n")
    assert model.backend_transcript(words) in cli


def test_dot_contains_whole_automaton():
    source = graphs.to_dot(("qL", "qa1"), {("q0", "qL", "a")}, {("q0", "qL")}, "t")
    for q in model.STATES:
        assert re.search(r"\b%s\b" % q, source), q
    assert source.count("doublecircle") == len(model.ACCEPTING_STATES)
    n_edges = sum(1 for _ in graphs.merged_edges())
    assert n_edges == len({(p, r) for p in model.STATES for a in model.SIGMA for r in nfa.delta(p, a)})


@pytest.mark.skipif(not graphs.dot_available(), reason="Graphviz not installed")
def test_graph_renders():
    s = model.Session("baaa#")
    s.to_end()
    png = graphs.render(graphs.session_dot(s), "png", 60)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_app_module_imports():
    import app  # noqa: F401
