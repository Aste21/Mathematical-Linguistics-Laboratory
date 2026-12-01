"""Tests for the frontend adapter and exports (not graded, keep the GUI honest)."""

import ast
import contextlib
import csv
import io
import re
import sys
from pathlib import Path

import openpyxl
import pytest

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
sys.path.insert(0, str(FRONTEND))

import exporters  # noqa: E402
import graphs  # noqa: E402
import model  # noqa: E402

dfa = model.dfa


def _backend_run(text):
    with contextlib.redirect_stdout(io.StringIO()):
        return dfa.run(dfa.read_symbols(io.StringIO(text)))


# --------------------------------------------------------------------------- #
# Separation: the frontend uses the backend, it does not copy it
# --------------------------------------------------------------------------- #

def test_frontend_uses_backend_objects():
    assert model.TRANSITIONS is dfa.TRANSITIONS
    assert model.delta is dfa.delta
    assert model.STATE_ATTRIBUTES is dfa.STATE_ATTRIBUTES


def test_frontend_has_no_copy_of_the_table():
    """No frontend file may spell out ticket states or define its own delta/table."""
    state_literal = re.compile(r"^(q\d+|[PS][12]_r\d+)$")
    for path in FRONTEND.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        literals = [n.value for n in ast.walk(tree)
                    if isinstance(n, ast.Constant) and isinstance(n.value, str) and state_literal.match(n.value)]
        assert not literals, (path.name, literals)
        defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        assert "delta" not in defs, path.name
        assigned = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign)
                    for t in n.targets if isinstance(t, ast.Name)}
        assert "TRANSITIONS" not in assigned or path.name == "model.py", path.name


def test_backend_does_not_know_the_frontend():
    src = model.BACKEND_FILE.read_text(encoding="utf-8")
    assert "frontend" not in src and "import model" not in src


# --------------------------------------------------------------------------- #
# Replay = backend.run
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("text", [s[2] for s in model.SCENARIOS] + ["", "5 5", "z z 1", "5 5 2 s 5 5"])
def test_replay_matches_backend_run(text):
    final, path, previous = _backend_run(text)
    rep = model.replay(text.split())
    assert rep.state == final
    assert rep.path == path
    assert rep.previous_state == previous


def test_session_navigation():
    s = model.Session()
    s.load("5 x 5 2 s 5")
    assert s.replay.state == "q0"
    while s.forward():
        pass
    rep = s.replay
    assert rep.state == "S1_r0" and rep.skipped == [1]
    assert not s.press("5")                      # final state: input refused
    s.back()
    assert s.replay.state == "q12"
    assert s.press("p") and s.replay.state == "P1_r3"
    assert s.tokens == ["5", "x", "5", "2", "p"]  # future tokens dropped
    s.reset()
    assert s.replay.state == "q0" and s.tokens


def test_groups_cover_all_states():
    groups = {q: model.group_of(q) for q in model.STATES}
    assert set(groups.values()) == set(model.GROUPS)
    assert [q for q, g in groups.items() if g == "blocked"] == ["q20", "q21", "q22", "q23", "q24"]


# --------------------------------------------------------------------------- #
# Graph specs
# --------------------------------------------------------------------------- #

def test_full_view_covers_every_transition():
    spec = graphs.full_view()
    assert len(spec.nodes) == 70
    covered = {(e.src, e.dst) for e in spec.edges}
    for q in model.STATES:
        for a in model.SIGMA:
            assert (q, model.delta(q, a)) in covered


def test_path_view_and_local_view():
    rep = model.replay("5 5 5 5 5 s2".split())
    spec = graphs.path_view(rep)
    assert spec.nodes["S2_r0"].current
    assert any(e.src == e.dst == "q20" for e in spec.edges)  # the rejected coin
    local = graphs.local_view("q14")
    assert {e.dst for e in local.edges} == {model.delta("q14", a) for a in model.SIGMA}


@pytest.mark.skipif(not graphs.dot_available(), reason="Graphviz not installed")
def test_graphviz_renders_all_views():
    rep = model.replay("5 5 2 s".split())
    for spec in (graphs.local_view(rep.state), graphs.path_view(rep),
                 graphs.overview_view(rep.state, rep), graphs.full_view(rep.state, rep)):
        assert graphs.render(spec, "svg").lstrip().startswith(b"<?xml")
        assert graphs.render(spec, "png", 50).startswith(b"\x89PNG")


def test_fallback_renderer():
    png = graphs.render_fallback(graphs.path_view(model.replay("5 2 z".split())), "png", 50)
    assert png.startswith(b"\x89PNG")


# --------------------------------------------------------------------------- #
# Exports
# --------------------------------------------------------------------------- #

def test_table_xlsx_roundtrip_matches_source_excel(tmp_path):
    out = exporters.table_xlsx(tmp_path / "t.xlsx")
    exported = openpyxl.load_workbook(out).active
    source = openpyxl.load_workbook(model.EXCEL_FILE, data_only=True)["Arkusz1"]
    for i, q in enumerate(model.STATES):
        got = [c.value for c in exported[i + 2][:9]]
        want = [c.value for c in source[i + 4][2:11]]
        assert got == want, q


def test_table_csv(tmp_path):
    out = exporters.table_csv(tmp_path / "t.csv")
    rows = list(csv.reader(out.open(encoding="utf-8-sig"), delimiter=";"))
    assert len(rows) == 71 and rows[0][0] == "δ(q, a)"


def test_latex_outputs_are_balanced():
    rep = model.replay("5 5 2 s".split())
    for text in (exporters.table_latex(), exporters.formal_latex(), exporters.run_latex(rep)):
        body = re.sub(r"\\[{}]", "", text)
        assert body.count("{") == body.count("}")
        assert "_" not in re.sub(r"\\_|_\{|\$[^$]*\$", "", text)
    assert exporters.table_latex().count("\\\\") >= 70


def test_markdown_outputs():
    md = exporters.table_markdown()
    assert md.count("\n|") >= 71
    assert "|Q| = 70" in exporters.formal_markdown() and "|A| = 45" in exporters.formal_markdown()
    rep = model.replay("5 2 z".split())
    assert "zwrot wszystkich monet: 7" in exporters.run_markdown(rep)


def test_backend_transcript():
    out = exporters.backend_transcript("5 5 2 s")
    assert "Ścieżka stanów: q0 -> q5 -> q10 -> q12 -> S1_r0" in out


@pytest.mark.skipif(not graphs.dot_available(), reason="Graphviz not installed")
def test_export_bundle(tmp_path):
    out = exporters.export_bundle(model.replay("5 5 2 s".split()), b"\x89PNGfake", root=tmp_path)
    names = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    for view in ("graf_lokalny", "graf_sciezki", "graf_przegladowy", "graf_pelny"):
        for ext in ("svg", "png", "pdf", "dot"):
            assert "grafy/%s.%s" % (view, ext) in names
    for f in ("tablica/tablica_przejsc.csv", "tablica/tablica_przejsc.xlsx", "tablica/tablica_przejsc.md",
              "tablica/tablica_przejsc.tex", "definicja/definicja_formalna.md", "definicja/definicja_formalna.tex",
              "przebieg/przebieg.md", "przebieg/przebieg.txt", "przebieg/przebieg.tex",
              "przebieg/przebieg_konsola.txt", "scenariusze/scenariusze.md", "scenariusze/scenariusze.tex",
              "zrzut_ekranu_aplikacji.png"):
        assert f in names, f
    assert len([n for n in names if n.startswith("scenariusze/") and n.endswith("_sciezka.pdf")]) == len(model.SCENARIOS)
