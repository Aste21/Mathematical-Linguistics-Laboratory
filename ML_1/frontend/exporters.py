"""Exports for the report: tables, formal definition, simulation runs, graphs.

All data comes from the backend (via ``model``); this module only formats it.
"""

from __future__ import annotations

import csv
import datetime as _dt
import os
import subprocess
import sys
from pathlib import Path

import graphs
import palette
from model import (ACCEPTING_STATES, BACKEND_FILE, EXPORTS_DIR, SCENARIOS, SIGMA, START_STATE,
                   STATES, Replay, delta, group_of, refund_amount, replay, state_change,
                   state_sum, state_ticket)

ASSUMPTIONS = [
    "Stan początkowy q0 oznacza „czekam na klienta”. Stany q0–q24 opisują sumę wrzuconych "
    "monet: atrybutem stanu qN jest suma N (wyświetlana po każdej monecie).",
    "Alfabet wejściowy Σ = {1, 2, 5, p, s, p2, s2, z}. Monety wrzucane są pojedynczo – każda "
    "moneta to jeden symbol wejściowy. Symbole p, s, p2, s2 to wybór biletu, z – żądanie zwrotu monet.",
    "Ceny biletów: p – pływalnia 1h (9), s – pływalnia z saunami 1h (12), p2 – pływalnia 2h (15), "
    "s2 – pływalnia z saunami 2h (20).",
    "Gdy suma wynosi co najmniej 20 (stany q20–q24), automat nie przyjmuje kolejnych monet: moneta "
    "zostaje odrzucona, a stan się nie zmienia. Najwyższa osiągalna suma to 24 (q19 + 5).",
    "Wybór biletu droższego niż aktualna suma jest ignorowany – automat pozostaje w bieżącym stanie.",
    "Każda kombinacja bilet × reszta ma osobny stan końcowy <bilet>_r<reszta> (np. S1_r2). Wartość "
    "reszty jest niepowtarzalnym atrybutem stanu – program jej nie oblicza, tylko odczytuje.",
    "Istnieje jeden stan zwrotu qz, niezależny od kwoty (założenie prowadzącego). Zwracana kwota to "
    "suma stanu, z którego nastąpiło przejście do qz. W q0 symbol z niczego nie zmienia.",
    "Stany końcowe (bilety i qz) kończą działanie automatu. Aby funkcja δ była określona dla każdej "
    "pary (stan, symbol), każde wejście w stanie końcowym jest pętlą.",
]

TABLE_HEADER = ["δ(q, a)"] + SIGMA + ["Suma", "Bilet", "Reszta", "∈ A"]


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def stamp() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d_%H%M%S")


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def single_path(name: str, ext: str) -> Path:
    """exports/<name>_<timestamp>.<ext> for one-click single exports."""
    return ensure_dir(EXPORTS_DIR) / ("%s_%s.%s" % (name, stamp(), ext))


def _num(v):
    return "" if v is None else str(v)


def table_rows() -> list[list[str]]:
    rows = []
    for q in STATES:
        rows.append([q] + [delta(q, a) for a in SIGMA]
                    + [_num(state_sum(q)), state_ticket(q) or "", _num(state_change(q)),
                       "tak" if q in ACCEPTING_STATES else "nie"])
    return rows


LATEX_MAP = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
    "≥": r"$\geq$", "Σ": r"$\Sigma$", "δ": r"$\delta$", "→": r"$\rightarrow$", "∈": r"$\in$",
    "×": r"$\times$", "∪": r"$\cup$", "⟨": r"$\langle$", "⟩": r"$\rangle$", "…": r"\ldots{}",
    "„": ",,", "”": "''",
}


def tex(text: str) -> str:
    return "".join(LATEX_MAP.get(ch, ch) for ch in str(text))


def md_escape(text: str) -> str:
    return str(text).replace("|", r"\|").replace("_", r"\_")


# --------------------------------------------------------------------------- #
# Transition table
# --------------------------------------------------------------------------- #

def table_csv(path: Path) -> Path:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(TABLE_HEADER)
        w.writerows(table_rows())
    return path


def table_xlsx(path: Path) -> Path:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    wb = Workbook()
    ws = wb.active
    ws.title = "Tablica przejść"
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    ws.append(TABLE_HEADER)
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor=palette.HEADER_FILL[1:])
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center")
        cell.border = border
    for r, row in enumerate(table_rows(), start=2):
        ws.append(row)
        q = row[0]
        ws.cell(r, 1).fill = PatternFill("solid", fgColor=palette.fill(q)[1:])
        ws.cell(r, 1).font = Font(bold=True)
        for c, a in enumerate(SIGMA, start=2):
            cell = ws.cell(r, c)
            t = delta(q, a)
            if t == q:
                cell.font = Font(italic=True, color=palette.LOOP_TEXT[1:])
            else:
                cell.fill = PatternFill("solid", fgColor=palette.fill(t)[1:])
        for c in range(1, len(TABLE_HEADER) + 1):
            ws.cell(r, c).border = border
            ws.cell(r, c).alignment = Alignment(horizontal="center")
        for c in (10, 12):
            if ws.cell(r, c).value != "":
                ws.cell(r, c).value = int(ws.cell(r, c).value)
    widths = [10] + [9] * len(SIGMA) + [7, 30, 8, 6]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
    ws.freeze_panes = "B2"
    wb.save(path)
    return path


def table_markdown() -> str:
    lines = ["| " + " | ".join(TABLE_HEADER) + " |",
             "|" + "|".join([":---:"] * len(TABLE_HEADER)) + "|"]
    for row in table_rows():
        q = row[0]
        cells = ["**%s**" % md_escape(q)]
        for a, t in zip(SIGMA, row[1:9]):
            cells.append("*%s*" % md_escape(t) if t == q else md_escape(t))
        cells += [md_escape(x) for x in row[9:]]
        lines.append("| " + " | ".join(cells) + " |")
    legend = ("\n*Kursywa* = pętla (wejście ignorowane, stan bez zmian). "
              "Stany akceptujące: %d z %d." % (len(ACCEPTING_STATES), len(STATES)))
    return "## Tablica przejść δ(q, a)\n\n" + "\n".join(lines) + "\n" + legend + "\n"


def table_latex() -> str:
    cols = "|c|" + "c" * len(SIGMA) + "|cccc|"
    out = [
        "% Tablica przejść DFA – automat biletowy aquaparku",
        "% Wymagane pakiety: \\usepackage{longtable}, \\usepackage[table]{xcolor}",
        "{\\scriptsize",
        "\\setlength{\\tabcolsep}{3pt}",
        "\\begin{longtable}{%s}" % cols,
        "\\caption{Tablica przejść $\\delta(q,a)$ automatu biletowego aquaparku}\\label{tab:delta}\\\\",
        "\\hline",
    ]
    head = " & ".join("\\cellcolor[HTML]{%s}\\textcolor{white}{\\textbf{%s}}" % (palette.HEADER_FILL[1:], tex(h))
                      for h in TABLE_HEADER) + " \\\\ \\hline"
    out += [head, "\\endfirsthead", "\\hline", head, "\\endhead", "\\hline", "\\endfoot"]
    for row in table_rows():
        q = row[0]
        cells = ["\\cellcolor[HTML]{%s}\\textbf{%s}" % (palette.fill(q)[1:], tex(q))]
        for t in row[1:9]:
            if t == q:
                cells.append("\\textcolor[HTML]{%s}{\\textit{%s}}" % (palette.LOOP_TEXT[1:], tex(t)))
            else:
                cells.append("\\cellcolor[HTML]{%s}%s" % (palette.fill(t)[1:], tex(t)))
        cells += [tex(x) for x in row[9:]]
        out.append(" & ".join(cells) + " \\\\")
    out += ["\\hline", "\\end{longtable}", "}"]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- #
# Formal definition + assumptions
# --------------------------------------------------------------------------- #

def _ranges() -> list[tuple[str, str, int]]:
    """Consecutive runs of states of the same group: (first, last, count)."""
    runs: list[list[str]] = []
    for q in STATES:
        key = group_of(q) if group_of(q) != "blocked" else "sum"
        if runs and (group_of(runs[-1][0]) if group_of(runs[-1][0]) != "blocked" else "sum") == key:
            runs[-1].append(q)
        else:
            runs.append([q])
    return [(r[0], r[-1], len(r)) for r in runs]


def formal_markdown() -> str:
    q_parts = ["{%s}" % a if n == 1 else "{%s, …, %s}" % (a, b) for a, b, n in _ranges()]
    a_parts = ["{%s}" % a if n == 1 else "{%s, …, %s}" % (a, b) for a, b, n in _ranges() if a in ACCEPTING_STATES]
    lines = [
        "## Definicja formalna",
        "",
        "DFA = ⟨Q, Σ, q0, δ, A⟩, gdzie:",
        "",
        "- **Q** = %s  (|Q| = %d)" % (" ∪ ".join(q_parts), len(STATES)),
        "- **Σ** = {%s}" % ", ".join(SIGMA),
        "- **q0** = %s" % START_STATE,
        "- **δ**: Q × Σ → Q – zgodnie z tablicą przejść (%d × %d = %d komórek)"
        % (len(STATES), len(SIGMA), len(STATES) * len(SIGMA)),
        "- **A** = %s  (|A| = %d)" % (" ∪ ".join(a_parts), len(ACCEPTING_STATES)),
        "",
        "## Założenia",
        "",
    ]
    lines += ["%d. %s" % (i, a) for i, a in enumerate(ASSUMPTIONS, 1)]
    return md_escape_formal("\n".join(lines)) + "\n"


def md_escape_formal(text: str) -> str:
    # Underscores inside state names would start italics in some renderers.
    return text.replace("_r", r"\_r")


def _tex_state(q: str) -> str:
    if "_r" in q:
        base, r = q.split("_r")
        return "\\mathrm{%s}_{r%s}" % (base, r)
    if q.startswith("q") and q[1:].isdigit():
        return "q_{%s}" % q[1:]
    return "q_{z}" if q == "qz" else q


def formal_latex() -> str:
    q_parts = ["\\{%s\\}" % _tex_state(a) if n == 1 else "\\{%s, \\ldots, %s\\}" % (_tex_state(a), _tex_state(b))
               for a, b, n in _ranges()]
    a_parts = [p for p, (a, _, _) in zip(q_parts, _ranges()) if a in ACCEPTING_STATES]
    sigma = ", ".join("\\mathtt{%s}" % s for s in SIGMA)
    out = [
        "% Definicja formalna DFA – automat biletowy aquaparku",
        "\\subsection*{Definicja formalna}",
        "$\\mathrm{DFA} = \\langle Q, \\Sigma, q_0, \\delta, A \\rangle$, gdzie:",
        "\\begin{itemize}",
        "  \\item $Q = %s$ \\quad ($|Q| = %d$)," % (" \\cup ".join(q_parts), len(STATES)),
        "  \\item $\\Sigma = \\{%s\\}$," % sigma,
        "  \\item $q_0$ -- stan początkowy (,,czekam na klienta''),",
        "  \\item $\\delta : Q \\times \\Sigma \\rightarrow Q$ -- zgodnie z tablicą przejść (tab.~\\ref{tab:delta}),",
        "  \\item $A = %s$ \\quad ($|A| = %d$)." % (" \\cup ".join(a_parts), len(ACCEPTING_STATES)),
        "\\end{itemize}",
        "",
        "\\subsection*{Założenia}",
        "\\begin{enumerate}",
    ]
    out += ["  \\item %s" % tex(a) for a in ASSUMPTIONS]
    out += ["\\end{enumerate}"]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- #
# Simulation run
# --------------------------------------------------------------------------- #

def _step_rows(rep: Replay) -> list[list[str]]:
    rows = []
    for s in rep.steps:
        total = state_sum(s.after)
        if total is None:
            total_txt = "reszta %d" % state_change(s.after) if state_change(s.after) is not None else "zwrot %d" % refund_amount(rep)
        else:
            total_txt = str(total)
        rows.append([str(s.index), s.symbol, s.before, s.after, total_txt, "tak" if s.ignored else ""])
    return rows


STEP_HEADER = ["Krok", "Symbol", "Stan przed", "Stan po", "Suma / wynik", "Ignorowane"]


def run_markdown(rep: Replay, title: str = "Przebieg symulacji", description: str = "") -> str:
    lines = ["## %s" % title, ""]
    if description:
        lines += [description, ""]
    lines += ["**Wejście:** `%s`" % (" ".join(rep.tokens) or "(puste)"), ""]
    if rep.skipped:
        lines += ["Pominięte symbole spoza Σ: %s" % ", ".join("`%s`" % rep.tokens[i] for i in rep.skipped), ""]
    lines += ["| " + " | ".join(STEP_HEADER) + " |", "|" + "|".join([":---:"] * len(STEP_HEADER)) + "|"]
    lines += ["| " + " | ".join(md_escape(c) for c in r) + " |" for r in _step_rows(rep)]
    lines += ["", "**Ścieżka:** %s" % md_escape(" → ".join(rep.path)), "",
              "**Stan końcowy:** %s" % md_escape(rep.state), "",
              "**Wynik:** %s" % md_escape(rep.result_text()), ""]
    return "\n".join(lines)


def run_text(rep: Replay, title: str = "Przebieg symulacji", description: str = "") -> str:
    widths = [5, 7, 11, 11, 14, 11]
    lines = [title, "=" * len(title)]
    if description:
        lines.append(description)
    lines.append("Wejście: " + (" ".join(rep.tokens) or "(puste)"))
    if rep.skipped:
        lines.append("Pominięte symbole spoza Σ: " + ", ".join(rep.tokens[i] for i in rep.skipped))
    lines.append("")
    lines.append("".join(h.ljust(w) for h, w in zip(STEP_HEADER, widths)))
    lines.append("-" * sum(widths))
    for r in _step_rows(rep):
        lines.append("".join(c.ljust(w) for c, w in zip(r, widths)))
    lines += ["", "Ścieżka: " + " -> ".join(rep.path), "Stan końcowy: " + rep.state,
              "Wynik: " + rep.result_text(), ""]
    return "\n".join(lines)


def run_latex(rep: Replay, title: str = "Przebieg symulacji", description: str = "") -> str:
    out = ["\\subsection*{%s}" % tex(title)]
    if description:
        out.append(tex(description) + "\\\\")
    out.append("Wejście: \\texttt{%s}\\\\" % tex(" ".join(rep.tokens) or "(puste)"))
    out += ["\\begin{center}", "\\begin{tabular}{|c|c|c|c|c|c|}", "\\hline",
            " & ".join("\\textbf{%s}" % tex(h) for h in STEP_HEADER) + " \\\\ \\hline"]
    for r in _step_rows(rep):
        out.append(" & ".join(tex(c) for c in r) + " \\\\")
    path = " \\rightarrow ".join(_tex_state(q) for q in rep.path)
    out += ["\\hline", "\\end{tabular}", "\\end{center}",
            "Ścieżka: $%s$\\\\" % path,
            "Stan końcowy: $%s$\\\\" % _tex_state(rep.state),
            "Wynik: %s" % tex(rep.result_text()), ""]
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Graphs
# --------------------------------------------------------------------------- #

def export_graph(spec: graphs.GraphSpec, directory: Path, basename: str | None = None,
                 formats=("svg", "png", "pdf", "dot")) -> list[Path]:
    ensure_dir(directory)
    basename = basename or spec.name
    written = []
    for fmt in formats:
        path = directory / ("%s.%s" % (basename, fmt))
        if fmt == "dot":
            path.write_text("// layout engine: %s\n%s" % (graphs.engine_of(spec), graphs.to_dot(spec)),
                            encoding="utf-8")
        else:
            path.write_bytes(graphs.render(spec, fmt, dpi=300 if fmt == "png" else 110))
        written.append(path)
    return written


# --------------------------------------------------------------------------- #
# Backend CLI transcript (exactly what the graded program prints)
# --------------------------------------------------------------------------- #

def backend_transcript(stdin_text: str) -> str:
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    proc = subprocess.run([sys.executable, str(BACKEND_FILE)], input=stdin_text.encode("utf-8"),
                          capture_output=True, env=env, timeout=30)
    header = "$ echo \"%s\" | python backend/dfa_aquapark.py\n" % stdin_text
    return header + proc.stdout.decode("utf-8") + proc.stderr.decode("utf-8")


# --------------------------------------------------------------------------- #
# Scenarios
# --------------------------------------------------------------------------- #

def export_scenarios(directory: Path) -> list[Path]:
    ensure_dir(directory)
    md = ["# Scenariusze testowe", ""]
    latex = ["% Scenariusze testowe – automat biletowy aquaparku", "\\section*{Testy}"]
    written = []
    for key, title, text, description in SCENARIOS:
        rep = replay(text.split())
        md += [run_markdown(rep, title, description),
               "![Ścieżka – %s](scenariusz_%s_sciezka.png)" % (title, key), ""]
        latex += [run_latex(rep, title, description),
                  "\\begin{center}\\includegraphics[width=\\linewidth]{scenariusz_%s_sciezka.pdf}\\end{center}" % key,
                  ""]
        written += export_graph(graphs.path_view(rep), directory, "scenariusz_%s_sciezka" % key,
                                formats=("svg", "png", "pdf"))
        cli = directory / ("scenariusz_%s_konsola.txt" % key)
        cli.write_text(backend_transcript(text), encoding="utf-8")
        written.append(cli)
    for name, content in (("scenariusze.md", "\n".join(md)), ("scenariusze.tex", "\n".join(latex))):
        (directory / name).write_text(content, encoding="utf-8")
        written.append(directory / name)
    return written


# --------------------------------------------------------------------------- #
# Everything at once
# --------------------------------------------------------------------------- #

def export_bundle(rep: Replay, screenshot_png: bytes | None = None, root: Path | None = None) -> Path:
    """Write the full report package to exports/raport_<timestamp>/ and return it."""
    out = ensure_dir((root or EXPORTS_DIR) / ("raport_" + stamp()))
    g = ensure_dir(out / "grafy")
    export_graph(graphs.local_view(rep.state), g, "graf_lokalny")
    export_graph(graphs.path_view(rep), g, "graf_sciezki")
    export_graph(graphs.overview_view(rep.state, rep), g, "graf_przegladowy")
    export_graph(graphs.overview_view(), g, "graf_przegladowy_czysty")
    export_graph(graphs.full_view(rep.state, rep), g, "graf_pelny")
    export_graph(graphs.full_view(), g, "graf_pelny_czysty")

    t = ensure_dir(out / "tablica")
    table_csv(t / "tablica_przejsc.csv")
    table_xlsx(t / "tablica_przejsc.xlsx")
    (t / "tablica_przejsc.md").write_text(table_markdown(), encoding="utf-8")
    (t / "tablica_przejsc.tex").write_text(table_latex(), encoding="utf-8")

    d = ensure_dir(out / "definicja")
    (d / "definicja_formalna.md").write_text(formal_markdown(), encoding="utf-8")
    (d / "definicja_formalna.tex").write_text(formal_latex(), encoding="utf-8")

    s = ensure_dir(out / "przebieg")
    (s / "przebieg.md").write_text(run_markdown(rep), encoding="utf-8")
    (s / "przebieg.txt").write_text(run_text(rep), encoding="utf-8")
    (s / "przebieg.tex").write_text(run_latex(rep), encoding="utf-8")
    (s / "przebieg_konsola.txt").write_text(backend_transcript(" ".join(rep.tokens)), encoding="utf-8")

    export_scenarios(out / "scenariusze")

    if screenshot_png:
        (out / "zrzut_ekranu_aplikacji.png").write_bytes(screenshot_png)
    if not graphs.dot_available():
        (out / "UWAGA_brak_graphviz.txt").write_text(graphs.DOT_MISSING_HELP, encoding="utf-8")
    return out


if __name__ == "__main__":
    # Headless export: python frontend/exporters.py "5 5 2 s"
    tokens = " ".join(sys.argv[1:]).split()
    print(export_bundle(replay(tokens)))
