"""Graph views of the DFA (Graphviz, with a networkx/matplotlib fallback).

Every view is first described as a neutral ``GraphSpec`` (nodes, edges,
clusters) built ONLY from the backend's table via ``model.delta``; then it
is rendered either with Graphviz ``dot`` or, if ``dot`` is missing, with
networkx + matplotlib.
"""

from __future__ import annotations

import io
import shutil
import subprocess
from collections import OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache

import graphviz

import palette
from model import (ACCEPTING_STATES, COINS, SIGMA, STATES, TICKET_SYMBOLS, Replay,
                   delta, group_of, is_accepting, short_attr, state_sum)

FONT = "Arial"


# --------------------------------------------------------------------------- #
# Graphviz availability
# --------------------------------------------------------------------------- #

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


DOT_MISSING_HELP = (
    "Nie znaleziono programu Graphviz (dot). Grafy są rysowane uproszczonym "
    "silnikiem (networkx + matplotlib), a eksport SVG/PDF z Graphviza jest "
    "niedostępny – zapisywane jest źródło .dot.\n"
    "Instalacja na Windows:  winget install graphviz  (potem uruchom aplikację ponownie)."
)


# --------------------------------------------------------------------------- #
# Neutral graph description
# --------------------------------------------------------------------------- #

@dataclass
class Node:
    name: str
    label: str
    current: bool = False
    visited: bool = False
    cluster: str | None = None
    detail: bool = True          # show the attribute line under the name


@dataclass
class Edge:
    src: str
    dst: str
    label: str
    on_path: bool = False
    loop_ignored: bool = False
    summary: bool = False         # an edge that stands for many transitions
    invisible: bool = False
    constraint: bool = True
    color: str | None = None


@dataclass
class GraphSpec:
    name: str
    title: str
    nodes: "OrderedDict[str, Node]" = field(default_factory=OrderedDict)
    edges: list[Edge] = field(default_factory=list)
    clusters: dict[str, str] = field(default_factory=dict)   # id -> label
    rankdir: str = "LR"
    note: str = ""
    positions: dict[str, tuple[float, float]] = field(default_factory=dict)  # pinned layout
    headings: list[tuple[str, tuple[float, float]]] = field(default_factory=list)

    def add_node(self, name: str, **kw) -> Node:
        if name not in self.nodes:
            self.nodes[name] = Node(name=name, label=name, **kw)
        else:
            for k, v in kw.items():
                if v:
                    setattr(self.nodes[name], k, v)
        return self.nodes[name]


CLUSTER_LABELS = {
    "sum": "Stany sumy q0–q24",
    "P1": "Bilet p – pływalnia 1h (9)",
    "S1": "Bilet s – pływalnia z saunami 1h (12)",
    "P2": "Bilet p2 – pływalnia 2h (15)",
    "S2": "Bilet s2 – pływalnia z saunami 2h (20)",
    "refund": "Zwrot",
}

COIN_COLORS = {"1": "#5B7DB1", "2": "#2A9D8F", "5": "#264653"}


def _cluster_of(state: str) -> str:
    g = group_of(state)
    return "sum" if g in ("sum", "blocked") else g


def _merge_symbols(symbols: list[str]) -> str:
    return ", ".join(symbols)


# --------------------------------------------------------------------------- #
# Pinned layout for the whole-automaton views
# --------------------------------------------------------------------------- #
#   sum states  : 5 x 5 grid  -> coin 1 goes right, coin 5 goes straight down,
#                 the last row q20..q24 = states with blocked coins
#   final states: grids on the right, one per ticket type, plus qz

GRID_DX, GRID_DY = 1.9, 1.75
FINAL_DX, FINAL_DY = 1.25, 1.25
FINAL_BLOCKS = [  # (group, x0, y0, columns)
    ("P1", 10.4, 0.0, 4),
    ("S1", 16.2, 0.0, 4),
    ("P2", 10.4, -6.0, 4),
    ("S2", 16.2, -6.0, 3),
    ("refund", 20.4, -6.0, 1),
]


def pinned_layout():
    positions, headings = {}, []
    for s in STATES:
        if state_sum(s) is not None:
            n = state_sum(s)
            positions[s] = ((n % 5) * GRID_DX, -(n // 5) * GRID_DY)
    headings.append((CLUSTER_LABELS["sum"], (2 * GRID_DX, 0.85)))
    for group, x0, y0, cols in FINAL_BLOCKS:
        members = [s for s in STATES if is_accepting(s) and _cluster_of(s) == group]
        for i, s in enumerate(members):
            positions[s] = (x0 + (i % cols) * FINAL_DX, y0 - (i // cols) * FINAL_DY)
        headings.append((CLUSTER_LABELS[group], (x0 + (min(cols, len(members)) - 1) * FINAL_DX / 2, y0 + 0.8)))
    return positions, headings


# --------------------------------------------------------------------------- #
# Views
# --------------------------------------------------------------------------- #

def local_view(state: str) -> GraphSpec:
    """Current state and where every input symbol leads from it."""
    spec = GraphSpec("lokalny_%s" % state, "Widok lokalny – przejścia ze stanu %s" % state)
    spec.add_node(state, current=True)
    targets: "OrderedDict[str, list[str]]" = OrderedDict()
    for symbol in SIGMA:
        targets.setdefault(delta(state, symbol), []).append(symbol)
    for dst, symbols in targets.items():
        spec.add_node(dst)
        loop = dst == state
        label = _merge_symbols(symbols) + ("\n(ignorowane)" if loop and not is_accepting(state) else "")
        spec.edges.append(Edge(state, dst, label, loop_ignored=loop))
    if is_accepting(state):
        spec.note = "Stan końcowy – każde wejście jest pętlą (automat zakończył działanie)."
    return spec


def path_view(rep: Replay) -> GraphSpec:
    """States and transitions of the travelled path, labelled with step numbers."""
    spec = GraphSpec("sciezka", "Widok ścieżki – " + (" ".join(s.symbol for s in rep.steps) or "(brak wejść)"))
    for s in rep.path:
        spec.add_node(s, visited=True)
    spec.add_node(rep.state, current=True)
    grouped: "OrderedDict[tuple[str, str], list[str]]" = OrderedDict()
    for st in rep.steps:
        grouped.setdefault((st.before, st.after), []).append("%d: %s" % (st.index, st.symbol))
    for (a, b), labels in grouped.items():
        spec.edges.append(Edge(a, b, "\n".join(labels), on_path=True, loop_ignored=(a == b)))
    spec.note = "Ścieżka: " + " → ".join(rep.path)
    return spec


def overview_view(current: str | None = None, rep: Replay | None = None) -> GraphSpec:
    """Report diagram: chain q0–q24 with coin edges, final states grouped in clusters.

    Ticket and refund transitions are drawn as one summary edge per ticket
    type (e.g. 'p: q9…q24 → P1_r0…P1_r15'), loops are omitted.
    """
    spec = GraphSpec("przeglad", "Widok przeglądowy automatu")
    path_states = set(rep.path) if rep else set()
    path_edges = {(s.before, s.after) for s in rep.steps} if rep else set()

    sum_states = [s for s in STATES if state_sum(s) is not None]
    for s in sum_states:
        spec.add_node(s, current=(s == current), visited=(s in path_states))
    for s in sum_states:
        for coin in COINS:
            t = delta(s, coin)
            if t != s:
                spec.edges.append(Edge(s, t, coin, on_path=(s, t) in path_edges,
                                       color=COIN_COLORS[coin]))

    for s in STATES:
        if is_accepting(s):
            spec.add_node(s, current=(s == current), visited=(s in path_states))
    spec.positions, spec.headings = pinned_layout()

    # One summary edge per input symbol leading out of the sum chain.
    for symbol in TICKET_SYMBOLS + ("z",):
        pairs = [(s, delta(s, symbol)) for s in sum_states if delta(s, symbol) != s]
        if not pairs:
            continue
        (first_src, first_dst), (last_src, last_dst) = pairs[0], pairs[-1]
        if first_dst == last_dst:
            label = "%s: %s…%s → %s" % (symbol, first_src, last_src, first_dst)
        else:
            label = "%s: %s…%s → %s…%s" % (symbol, first_src, last_src, first_dst, last_dst)
        on_path = any(p in path_edges for p in pairs)
        spec.edges.append(Edge(first_src, first_dst, label, summary=True, on_path=on_path))
        # If the path used a concrete transition of this kind, show it too.
        for p in pairs:
            if p in path_edges and p != (first_src, first_dst):
                spec.edges.append(Edge(p[0], p[1], symbol, on_path=True, constraint=False))
    spec.note = ("Krawędzie p, s, p2, s2, z są zgrupowane: jedna krawędź oznacza całą rodzinę przejść "
                 "qN → <bilet>_r(N−cena). Pętle (wejścia ignorowane) pominięto.")
    return spec


def full_view(current: str | None = None, rep: Replay | None = None) -> GraphSpec:
    """All 70 states and all transitions (parallel edges merged, loops merged)."""
    spec = GraphSpec("pelny", "Pełny graf automatu – wszystkie 70 stanów")
    path_edges = {(s.before, s.after) for s in rep.steps} if rep else set()
    path_states = set(rep.path) if rep else set()
    for s in STATES:
        spec.add_node(s, current=(s == current), visited=(s in path_states), detail=False)
    spec.positions, spec.headings = pinned_layout()
    for s in STATES:
        merged: "OrderedDict[str, list[str]]" = OrderedDict()
        for symbol in SIGMA:
            merged.setdefault(delta(s, symbol), []).append(symbol)
        for t, symbols in merged.items():
            label = "Σ" if len(symbols) == len(SIGMA) else _merge_symbols(symbols)
            spec.edges.append(Edge(s, t, label, on_path=(s, t) in path_edges, loop_ignored=(s == t)))
    return spec


# --------------------------------------------------------------------------- #
# Graphviz rendering
# --------------------------------------------------------------------------- #

def _node_label(node: Node) -> str:
    if not node.detail:
        return node.name
    return '<%s<BR/><FONT POINT-SIZE="9">%s</FONT>>' % (node.name, short_attr(node.name))


def _group_nodes(spec: GraphSpec):
    out: "OrderedDict[str | None, list[Node]]" = OrderedDict()
    for n in spec.nodes.values():
        out.setdefault(n.cluster if n.cluster in spec.clusters else None, []).append(n)
    return out


def engine_of(spec: GraphSpec) -> str:
    return "neato" if spec.positions else "dot"


def to_dot(spec: GraphSpec) -> str:
    g = graphviz.Digraph(spec.name)
    g.attr(rankdir=spec.rankdir, fontname=FONT, labelloc="t", fontsize="16",
           label=spec.title + ("\n" + spec.note if spec.note else ""),
           bgcolor="white", compound="true", nodesep="0.25", ranksep="0.45", pad="0.3")
    g.attr("node", fontname=FONT, fontsize="11", style="filled", width="0.8",
           fixedsize="false", margin="0.04")
    g.attr("edge", fontname=FONT, fontsize="10", color="#555555", arrowsize="0.7")

    def node_attrs(n: Node) -> dict:
        a = {
            "shape": "doublecircle" if n.name in ACCEPTING_STATES else "circle",
            "fillcolor": palette.fill(n.name),
            "color": palette.accent(n.name),
            "penwidth": "1.2",
            "label": _node_label(n),
        }
        if n.visited:
            a["penwidth"] = "2.2"
        if n.current:
            a.update(color=palette.CURRENT, penwidth="3.6", fontcolor="#000000")
        return a

    if spec.positions:
        g.attr(splines="true", overlap="true", esep="+4")
        for n in spec.nodes.values():
            x, y = spec.positions[n.name]
            g.node(n.name, pos="%.2f,%.2f!" % (x, y), **node_attrs(n))
        for i, (text, (x, y)) in enumerate(spec.headings):
            g.node("heading_%d" % i, label=text, shape="plaintext", style="", fontsize="13",
                   fontcolor="#44515E", pos="%.2f,%.2f!" % (x, y))
        by_cluster = {}
    else:
        by_cluster = None

    by_cluster = by_cluster if by_cluster is not None else _group_nodes(spec)
    for cid, nodes in by_cluster.items():
        if cid is None:
            for n in nodes:
                g.node(n.name, **node_attrs(n))
            continue
        with g.subgraph(name="cluster_" + cid) as c:
            c.attr(label=spec.clusters[cid], style="rounded,dashed", color="#9AA5B1",
                   fontsize="12", fontcolor="#44515E")
            for n in nodes:
                c.node(n.name, **node_attrs(n))

    for e in spec.edges:
        a = {"label": e.label}
        if e.invisible:
            a.update(style="invis", label="")
        if not e.constraint:
            a["constraint"] = "false"
        if e.color:
            a["color"] = e.color
            a["fontcolor"] = e.color
        if e.loop_ignored:
            a.update(color=palette.LOOP_TEXT, fontcolor=palette.LOOP_TEXT, style="dashed")
        if e.summary:
            a.update(style="bold", fontsize="11", color="#333333")
        if e.on_path:
            a.update(color=palette.CURRENT, fontcolor=palette.CURRENT, penwidth="2.4")
        g.edge(e.src, e.dst, **a)
    return g.source


@lru_cache(maxsize=64)
def _run_dot(source: str, fmt: str, dpi: int, engine: str = "dot") -> bytes:
    args = [dot_path(), "-K" + engine, "-T" + fmt]
    if fmt == "png":
        args.append("-Gdpi=%d" % dpi)
    proc = subprocess.run(args, input=source.encode("utf-8"), capture_output=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode("utf-8", "replace"))
    return proc.stdout


def render(spec: GraphSpec, fmt: str = "png", dpi: int = 110) -> bytes:
    """Render a view to bytes (png / svg / pdf). Falls back to matplotlib."""
    if dot_available():
        return _run_dot(to_dot(spec), fmt, dpi, engine_of(spec))
    return render_fallback(spec, fmt, dpi)


# --------------------------------------------------------------------------- #
# Fallback renderer (networkx + matplotlib) - used only without Graphviz
# --------------------------------------------------------------------------- #

def render_fallback(spec: GraphSpec, fmt: str = "png", dpi: int = 110) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import networkx as nx

    G = nx.MultiDiGraph()
    for n in spec.nodes:
        G.add_node(n)
    visible = [e for e in spec.edges if not e.invisible]
    for e in visible:
        G.add_edge(e.src, e.dst)
    size = max(6, min(28, len(spec.nodes) * 0.45))
    fig, ax = plt.subplots(figsize=(size, size * 0.6))
    if spec.positions:
        pos = dict(spec.positions)
    elif len(G) > 2:
        pos = nx.spring_layout(nx.Graph(G), seed=1, k=1.5)  # numpy only (no scipy)
    else:
        pos = nx.circular_layout(G)
    for name, node in spec.nodes.items():
        x, y = pos[name]
        edge_color = palette.CURRENT if node.current else palette.accent(name)
        ax.scatter([x], [y], s=900, c=palette.fill(name), edgecolors=edge_color,
                   linewidths=3 if node.current else 1.2, zorder=3)
        if name in ACCEPTING_STATES:
            ax.scatter([x], [y], s=620, facecolors="none", edgecolors=edge_color, linewidths=1, zorder=4)
        ax.text(x, y, name, ha="center", va="center", fontsize=7, zorder=5)
    for e in visible:
        color = palette.CURRENT if e.on_path else (palette.LOOP_TEXT if e.loop_ignored else "#555555")
        if e.src == e.dst:
            x, y = pos[e.src]
            ax.annotate(e.label, (x, y + 0.08), ha="center", fontsize=7, color=color)
            continue
        nx.draw_networkx_edges(G, pos, edgelist=[(e.src, e.dst)], ax=ax, edge_color=color,
                               arrows=True, arrowsize=12, node_size=900,
                               connectionstyle="arc3,rad=0.12")
        (x1, y1), (x2, y2) = pos[e.src], pos[e.dst]
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, e.label, fontsize=7, color=color,
                ha="center", va="center", bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.5))
    ax.set_title(spec.title + ("\n" + spec.note if spec.note else ""), fontsize=10)
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()
