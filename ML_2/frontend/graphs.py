"""Graph of the NFA (Graphviz), built ONLY from the backend's table.

Highlights: active states (current set), transitions used by the last
symbol, and the path (list of states) reconstructed by the backend.
"""

from __future__ import annotations

import shutil
import subprocess
from collections import OrderedDict
from functools import lru_cache

import graphviz

import model
from model import ACCEPTING_STATES, SIGMA, STATES, delta

FONT = "Arial"

DOT_MISSING_HELP = (
    "Nie znaleziono programu Graphviz (dot) – graf nie może zostać narysowany. "
    "Instalacja na Windows:  winget install graphviz  (potem uruchom aplikację ponownie)."
)


def dot_path() -> str | None:
    return shutil.which("dot")


def dot_available() -> bool:
    exe = dot_path()
    if not exe:
        return False
    try:
        subprocess.run([exe, "-V"], capture_output=True, timeout=10, check=True)
        return True
    except Exception:
        return False


def merged_edges() -> "OrderedDict[tuple[str, str], list[str]]":
    """All transitions of the table, parallel edges merged: (p, r) -> symbols."""
    edges: "OrderedDict[tuple[str, str], list[str]]" = OrderedDict()
    for p in STATES:
        for a in SIGMA:
            for r in delta(p, a):
                edges.setdefault((p, r), []).append(a)
    return edges


def to_dot(active=(), last_edges=frozenset(), path_edges=frozenset(), title: str = "") -> str:
    """DOT source of the whole NFA with optional highlights."""
    active = set(active)
    last_pairs = {(p, r) for p, r, _ in last_edges}
    g = graphviz.Digraph("nfa")
    g.attr(rankdir="LR", fontname=FONT, labelloc="t", fontsize="15", label=title,
           bgcolor="white", nodesep="0.22", ranksep="0.9", pad="0.3", newrank="true")
    g.attr("node", fontname=FONT, fontsize="12", style="filled", shape="circle", width="0.62",
           fixedsize="true")
    g.attr("edge", fontname=FONT, fontsize="10", color="#666666", arrowsize="0.7")

    g.node("__start", label="", shape="point", width="0.05", style="invis")
    g.edge("__start", model.START_STATE, color="#333333")

    for q in STATES:
        attrs = {
            "shape": "doublecircle" if q in ACCEPTING_STATES else "circle",
            "fillcolor": model.fill(q), "color": model.accent(q), "penwidth": "1.3",
            "tooltip": model.STATE_DESCRIPTIONS[q],
        }
        if q in active:
            attrs.update(color=model.ACTIVE, penwidth="3.5", fillcolor="#FFD8B5")
        g.node(q, **attrs)

    # Keep chains of letters above chains of digits, each column on one rank.
    for rank in (["qL", "qC"], ["qa1", "qb1", "qc1", "q01", "q11", "q21", "q31"],
                 ["qa2", "qb2", "qc2", "q02", "q12", "q22", "q32"], ["qL3", "qC3"]):
        with g.subgraph() as s:
            s.attr(rank="same")
            for q in rank:
                s.node(q)

    for (p, r), symbols in merged_edges().items():
        attrs = {"label": ", ".join(symbols)}
        if (p, r) in last_pairs:
            attrs.update(color=model.ACTIVE, fontcolor=model.ACTIVE, penwidth="3.0")
        if (p, r) in path_edges:
            attrs.update(color="#7A3DB8", fontcolor="#7A3DB8", penwidth="3.0")
        g.edge(p, r, **attrs)
    return g.source


@lru_cache(maxsize=64)
def _run_dot(source: str, fmt: str, dpi: int) -> bytes:
    args = [dot_path(), "-T" + fmt]
    if fmt == "png":
        args.append("-Gdpi=%d" % dpi)
    proc = subprocess.run(args, input=source.encode("utf-8"), capture_output=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace"))
    return proc.stdout


def render(source: str, fmt: str = "png", dpi: int = 110) -> bytes:
    if not dot_available():
        raise RuntimeError(DOT_MISSING_HELP)
    return _run_dot(source, fmt, dpi)


def session_dot(session: "model.Session") -> str:
    word = session.word
    read = word[: session.pos]
    title = "NFA – potrojenie symbolu" + (
        "\nsłowo: %s   wczytano: %s   stany: %s" % (word, read or "ε", model.format_states(session.current_states))
        if word else "")
    return to_dot(session.current_states, session.last_edges(),
                  session.path_edges() if session.finished else frozenset(), title)
