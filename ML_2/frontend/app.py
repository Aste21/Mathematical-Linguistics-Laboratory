"""Desktop app (Flet 1.x) visualising the tripled-symbol NFA step by step.

Run from ML_2/:   uv run python frontend/app.py

The automaton itself (table, delta, simulation, path) is imported from the
graded backend through ``model``; this file only draws it.
"""

from __future__ import annotations

import asyncio
import datetime
import os
import subprocess
import sys
from pathlib import Path

import flet as ft

sys.path.insert(0, str(Path(__file__).resolve().parent))

import graphs  # noqa: E402
import model  # noqa: E402
from model import SIGMA, STATES, Session  # noqa: E402

MONO = "Consolas"
SEED = "#2F6DB5"
PREVIEW_DPI = 140


# --------------------------------------------------------------------------- #
# Small UI helpers
# --------------------------------------------------------------------------- #

def card(content: ft.Control, padding: int = 16, expand=False) -> ft.Container:
    return ft.Container(
        content=content, padding=padding, expand=expand,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        border_radius=ft.BorderRadius.all(14),
    )


def section_title(text: str, icon=None) -> ft.Row:
    parts = []
    if icon:
        parts.append(ft.Icon(icon, size=18, color=ft.Colors.PRIMARY))
    parts.append(ft.Text(text, size=13, weight=ft.FontWeight.W_600, color=ft.Colors.ON_SURFACE_VARIANT))
    return ft.Row(parts, spacing=8)


def state_pill(state: str, size: int = 13, active: bool = False) -> ft.Container:
    return ft.Container(
        content=ft.Text(state, size=size, weight=ft.FontWeight.W_600, color=model.INK, font_family=MONO),
        bgcolor=model.fill(state),
        border=ft.Border.all(2.5 if active else 1, model.ACTIVE if active else model.accent(state)),
        border_radius=ft.BorderRadius.all(20),
        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
        tooltip="%s – %s" % (state, model.STATE_DESCRIPTIONS[state]),
    )


def state_set(states, size: int = 13, active: bool = False) -> ft.Row:
    if not states:
        return ft.Row([ft.Text("∅  (brak stanów)", size=size, italic=True, color=model.EMPTY_TEXT)])
    return ft.Row([state_pill(q, size, active) for q in states], wrap=True, spacing=4, run_spacing=4)


def open_in_explorer(path: Path) -> None:
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def verdict_colors(run) -> tuple[str, str]:
    if run.accepting_state:
        return "#DCF1DC", "#2E7D32"
    return "#EEEEEE", "#8C8C8C"


# --------------------------------------------------------------------------- #
# Application
# --------------------------------------------------------------------------- #

class App:
    def __init__(self, page: ft.Page):
        self.page = page
        text = model.SAMPLE_FILE.read_text(encoding="utf-8-sig") if model.SAMPLE_FILE.exists() else "baaa#0111#"
        self.session = Session(text)
        self.playing = False
        self.speed = 0.7
        self.tab_index = 0
        self.graph_gen = 0
        self.last_graph_source = None
        self.dot_ok = graphs.dot_available()
        self.build()
        self.words_text.value = text
        self.refresh()

    # ------------------------------------------------------------------ build
    def build(self) -> None:
        p = self.page
        p.title = "NFA – potrojenie symbolu (ML_2)"
        p.theme_mode = ft.ThemeMode.LIGHT
        p.theme = ft.Theme(color_scheme_seed=SEED, use_material3=True)
        p.dark_theme = ft.Theme(color_scheme_seed=SEED, use_material3=True)
        p.padding = 0
        p.spacing = 0
        p.window.width = 1520
        p.window.height = 940
        p.window.min_width = 1100
        p.window.min_height = 700

        self.theme_btn = ft.IconButton(ft.Icons.DARK_MODE, tooltip="Tryb ciemny / jasny", on_click=self.toggle_theme)
        header = ft.Container(
            padding=ft.Padding.symmetric(horizontal=20, vertical=12),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            content=ft.Row(vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                ft.Icon(ft.Icons.ACCOUNT_TREE, color=ft.Colors.PRIMARY, size=28),
                ft.Column([
                    ft.Text("NFA – wykrywanie potrojenia symbolu", size=18, weight=ft.FontWeight.BOLD),
                    ft.Text("NFA ⟨Q, Σ, δ, q0, F⟩ · |Q| = %d · Σ = {%s} · F = {%s} · Lingwistyka Matematyczna – ML_2"
                            % (len(STATES), ", ".join(SIGMA), ", ".join(model.ACCEPTING_STATES)),
                            size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ], spacing=0, expand=True),
                ft.IconButton(ft.Icons.FOLDER_OPEN, tooltip="Otwórz folder exports/",
                              on_click=lambda e: open_in_explorer(self.exports_dir())),
                self.theme_btn,
            ]),
        )
        banner = ft.Container(
            visible=not self.dot_ok, padding=12, bgcolor=ft.Colors.TERTIARY_CONTAINER,
            content=ft.Row([ft.Icon(ft.Icons.WARNING_AMBER),
                            ft.Text(graphs.DOT_MISSING_HELP, size=12, expand=True, selectable=True)]),
        )

        # --- words: file + text ------------------------------------------------
        self.path_field = ft.TextField(label="Plik ze słowami", value=str(model.SAMPLE_FILE), dense=True,
                                       text_style=ft.TextStyle(font_family=MONO, size=12), expand=True,
                                       on_submit=self.load_file)
        self.words_text = ft.TextField(label="Słowa (oddzielone #)", multiline=True, min_lines=3, max_lines=6,
                                       text_style=ft.TextStyle(font_family=MONO, size=13), dense=True)
        self.words_list = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO)
        words_card = card(ft.Column([
            section_title("Słowa wejściowe", ft.Icons.DESCRIPTION),
            ft.Row([self.path_field, ft.FilledTonalButton("Wczytaj plik", icon=ft.Icons.UPLOAD_FILE,
                                                          on_click=self.load_file)], spacing=8),
            self.words_text,
            ft.Row([ft.FilledButton("Analizuj", icon=ft.Icons.PLAY_CIRCLE, on_click=self.analyze_text)]),
            section_title("Wyniki (kliknij słowo, aby je prześledzić)"),
            ft.Container(self.words_list, height=250),
        ], spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH))

        # --- step-by-step --------------------------------------------------------
        self.symbols_row = ft.Row(wrap=True, spacing=4, run_spacing=4)
        self.play_btn = ft.IconButton(ft.Icons.PLAY_ARROW, tooltip="Odtwarzaj automatycznie", on_click=self.toggle_play)
        self.back_btn = ft.IconButton(ft.Icons.SKIP_PREVIOUS, tooltip="Krok wstecz", on_click=self.step_back)
        self.fwd_btn = ft.IconButton(ft.Icons.SKIP_NEXT, tooltip="Krok naprzód", on_click=self.step_forward)
        self.end_btn = ft.IconButton(ft.Icons.LAST_PAGE, tooltip="Do końca słowa", on_click=self.to_end)
        self.speed_label = ft.Text("", size=11, color=ft.Colors.ON_SURFACE_VARIANT, width=70)
        self.current_box = ft.Column(spacing=6)
        self.result_box = ft.Container(padding=12, border_radius=ft.BorderRadius.all(12), visible=False)
        step_card = card(ft.Column([
            section_title("Krok po kroku", ft.Icons.ROUTE),
            self.symbols_row,
            ft.Row([
                ft.IconButton(ft.Icons.RESTART_ALT, tooltip="Od początku słowa", on_click=self.reset),
                self.back_btn, self.play_btn, self.fwd_btn, self.end_btn,
                ft.Slider(min=0.2, max=2.0, divisions=18, value=self.speed, expand=True,
                          on_change=self.change_speed, label="{value} s"),
                self.speed_label,
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            section_title("Aktualne stany NFA", ft.Icons.MY_LOCATION),
            self.current_box,
            self.result_box,
        ], spacing=10))

        left = ft.Container(
            width=450, padding=ft.Padding.only(left=16, top=16, right=8, bottom=16),
            content=ft.Column([words_card, step_card], spacing=12, scroll=ft.ScrollMode.AUTO),
        )

        # --- tabs -----------------------------------------------------------------
        self.graph_image = ft.Image(src=b"", fit=ft.BoxFit.CONTAIN, gapless_playback=True, error_content=ft.Text(""))
        self.graph_busy = ft.ProgressRing(width=18, height=18, stroke_width=2, visible=False)
        graph_tab = ft.Column(expand=True, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH, controls=[
            ft.Row([
                ft.Text("Pomarańczowe: aktywne stany i przejścia użyte przy ostatnim symbolu. "
                        "Fioletowe (po końcu słowa): ścieżka wyznaczona przez backend.",
                        size=12, color=ft.Colors.ON_SURFACE_VARIANT, expand=True),
                self.graph_busy,
                ft.OutlinedButton("SVG", icon=ft.Icons.DOWNLOAD, on_click=lambda e: self.export_graph("svg")),
                ft.OutlinedButton("PNG", icon=ft.Icons.DOWNLOAD, on_click=lambda e: self.export_graph("png")),
                ft.OutlinedButton("PDF", icon=ft.Icons.DOWNLOAD, on_click=lambda e: self.export_graph("pdf")),
            ]),
            ft.Container(ft.InteractiveViewer(content=ft.Container(self.graph_image, expand=True), min_scale=0.3,
                                              max_scale=8, boundary_margin=ft.Margin.all(400), expand=True),
                         expand=True, bgcolor="#FFFFFF", border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                         border_radius=ft.BorderRadius.all(12), clip_behavior=ft.ClipBehavior.HARD_EDGE),
        ])

        self.steps_table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(h)) for h in ("Krok", "Symbol", "Stany przed", "Stany po")],
            rows=[], heading_row_height=38, data_row_min_height=34, data_row_max_height=60,
            column_spacing=24, border_radius=ft.BorderRadius.all(10),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        )
        self.path_text = ft.Text("", font_family=MONO, size=13, selectable=True)
        run_tab = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=14, controls=[
            section_title("Ścieżka i wynik", ft.Icons.TIMELINE),
            card(self.path_text, 12),
            section_title("Kroki symulacji", ft.Icons.LIST_ALT),
            ft.Row([self.steps_table], scroll=ft.ScrollMode.AUTO),
        ])

        table_tab = self.build_table_tab()

        self.console_text = ft.Text("", font_family=MONO, size=12, selectable=True)
        console_tab = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=10, controls=[
            ft.Text("Wydruk backendu (nfa_potrojenie.py) dla wszystkich wczytanych słów – dokładnie to, "
                    "co program wypisze w konsoli / na onecompiler.com.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            card(self.console_text, 12),
        ])

        definition_tab = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Markdown(self.definition_markdown(), selectable=True,
                        extension_set=ft.MarkdownExtensionSet.GITHUB_FLAVORED),
            section_title("Legenda kolorów", ft.Icons.PALETTE),
            ft.Column([ft.Row([ft.Container(width=26, height=18, bgcolor=model.FILL[g],
                                            border=ft.Border.all(1, model.ACCENT[g]),
                                            border_radius=ft.BorderRadius.all(4)),
                               ft.Text(model.GROUP_LABELS[g], size=13)]) for g in model.GROUPS], spacing=6),
        ])

        tab_defs = [
            ("Graf NFA", ft.Icons.HUB, graph_tab),
            ("Przebieg", ft.Icons.TIMELINE, run_tab),
            ("Tablica przejść", ft.Icons.TABLE_CHART, table_tab),
            ("Konsola backendu", ft.Icons.TERMINAL, console_tab),
            ("Definicja", ft.Icons.FUNCTIONS, definition_tab),
        ]
        self.tabs = ft.Tabs(
            length=len(tab_defs), selected_index=0, expand=True, on_change=self.tab_changed,
            content=ft.Column(expand=True, controls=[
                ft.TabBar(tabs=[ft.Tab(label=t, icon=i) for t, i, _ in tab_defs], scrollable=True,
                          tab_alignment=ft.TabAlignment.START),
                ft.TabBarView(expand=True, controls=[
                    ft.Container(c, padding=ft.Padding.only(top=14), expand=True) for _, _, c in tab_defs]),
            ]),
        )
        right = ft.Container(self.tabs, expand=True, padding=ft.Padding.only(left=8, top=8, right=16, bottom=16))
        p.add(ft.Column([header, banner, ft.Row([left, right], expand=True,
                                                 vertical_alignment=ft.CrossAxisAlignment.STRETCH)],
                        expand=True, spacing=0))

    def build_table_tab(self) -> ft.Control:
        self.table_rows: dict[str, ft.DataRow] = {}
        self.table_cells: dict[tuple[str, str], ft.Container] = {}
        rows = []
        for q in STATES:
            cells = [ft.DataCell(state_pill(q, 12))]
            for a in SIGMA:
                targets = model.delta(q, a)
                box = ft.Container(
                    ft.Text(model.cell_text(q, a), size=12, font_family=MONO,
                            color=model.INK if targets else model.EMPTY_TEXT, italic=not targets),
                    bgcolor=model.fill(targets[-1]) if targets else None,
                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                    border_radius=ft.BorderRadius.all(6), border=ft.Border.all(2, "#00000000"),
                    tooltip="δ(%s, %s) = %s" % (q, a, model.format_states(targets)),
                )
                self.table_cells[(q, a)] = box
                cells.append(ft.DataCell(box))
            cells.append(ft.DataCell(ft.Text("tak" if q in model.ACCEPTING_STATES else "nie")))
            row = ft.DataRow(cells=cells)
            self.table_rows[q] = row
            rows.append(row)
        table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD, color="#FFFFFF"))
                     for h in ["δ(q, a)"] + SIGMA + ["∈ F"]],
            rows=rows, heading_row_color=model.HEADER_FILL, heading_row_height=38,
            data_row_min_height=30, data_row_max_height=32, column_spacing=16,
            horizontal_lines=ft.BorderSide(0.5, ft.Colors.OUTLINE_VARIANT),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), border_radius=ft.BorderRadius.all(10),
        )
        return ft.Column(expand=True, spacing=8, controls=[
            ft.Text("Podświetlone wiersze = aktywne stany; obramowane komórki = komórki użyte przy ostatnim "
                    "symbolu (ich suma to nowy zbiór stanów). ∅ = brak przejścia.",
                    size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ft.Column([ft.Row([table], scroll=ft.ScrollMode.AUTO)], scroll=ft.ScrollMode.AUTO, expand=True),
        ])

    @staticmethod
    def definition_markdown() -> str:
        lines = [
            "### Definicja formalna  NFA = ⟨Q, Σ, δ, q0, F⟩",
            "",
            "- **Q** = {%s},  |Q| = %d" % (", ".join(STATES), len(STATES)),
            "- **Σ** = {%s}" % ", ".join(SIGMA),
            "- **q0** = %s" % model.START_STATE,
            "- **F** = {%s}" % ", ".join("%s (potrojenie %s)" % (q, g) for q, g in model.ACCEPTING_STATES.items()),
            "- **δ** : Q × Σ → 2^Q – tablica przejść (zakładka obok)",
            "",
            "Rozszerzona funkcja przejścia: δ̂(P, a) = ⋃ δ(q, a) dla q ∈ P.",
            "Słowo jest akceptowane, gdy końcowy zbiór stanów zawiera stan z F; "
            "**który** to stan (qL3 / qC3) – mówi, czy potrojenie wystąpiło wśród liter, czy cyfr.",
            "",
            "### Znaczenie stanów",
            "",
            "| Stan | Znaczenie |",
            "|---|---|",
        ]
        lines += ["| %s | %s |" % (q, model.STATE_DESCRIPTIONS[q]) for q in STATES]
        return "\n".join(lines)

    # ---------------------------------------------------------------- refresh
    def refresh(self) -> None:
        s = self.session
        run = s.run

        # words list
        items = []
        for i, r in enumerate(s.runs):
            bg, border = verdict_colors(r)
            selected = i == s.selected
            items.append(ft.Container(
                ink=True, on_click=lambda e, i=i: self.select_word(i),
                bgcolor=bg, border=ft.Border.all(2.5 if selected else 1, model.ACTIVE if selected else border),
                border_radius=ft.BorderRadius.all(10), padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                content=ft.Column([
                    ft.Row([ft.Icon(ft.Icons.CHECK_CIRCLE if r.accepting_state else ft.Icons.CANCEL,
                                    color=border, size=18),
                            ft.Text("%d. %s" % (i + 1, r.word), font_family=MONO, size=14,
                                    weight=ft.FontWeight.BOLD, color=model.INK)], spacing=6),
                    ft.Text(r.verdict, size=11, color=model.INK),
                ], spacing=2),
            ))
        if not items:
            items = [ft.Text("(brak słów – wpisz słowa oddzielone # i kliknij Analizuj)", size=12, italic=True,
                             color=ft.Colors.ON_SURFACE_VARIANT)]
        self.words_list.controls = items

        # symbols of the selected word
        chips = []
        for i, ch in enumerate(s.word):
            read = i < s.pos
            last = i == s.pos - 1
            bad = ch not in SIGMA
            chips.append(ft.Container(
                ft.Text(ch, size=16, font_family=MONO, weight=ft.FontWeight.BOLD,
                        color="#B42318" if bad else (ft.Colors.ON_PRIMARY_CONTAINER if read else ft.Colors.ON_SURFACE_VARIANT)),
                bgcolor=ft.Colors.PRIMARY_CONTAINER if read else None,
                border=ft.Border.all(2.5 if last else 1, model.ACTIVE if last else ft.Colors.OUTLINE_VARIANT),
                border_radius=ft.BorderRadius.all(8), padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                tooltip="symbol %d%s" % (i + 1, " – spoza Σ" if bad else "")))
        self.symbols_row.controls = chips or [ft.Text("(brak słowa)", italic=True, size=12)]
        self.back_btn.disabled = not s.can_back
        self.fwd_btn.disabled = not s.can_forward
        self.end_btn.disabled = not s.can_forward
        self.play_btn.icon = ft.Icons.PAUSE if self.playing else ft.Icons.PLAY_ARROW
        self.speed_label.value = "%.1f s/krok" % self.speed

        # current set of states
        st = s.last_step
        header = "start (nic nie wczytano)" if st is None else "po symbolu nr %d: '%s'" % (st.index, st.symbol)
        self.current_box.controls = [ft.Text(header, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                                     state_set(s.current_states, 15, active=True)]
        if s.finished and s.word:
            bg, border = verdict_colors(run)
            self.result_box.content = ft.Column([
                ft.Text(run.verdict, weight=ft.FontWeight.BOLD, size=14, color=model.INK),
                ft.Text("Ścieżka: " + " → ".join(run.path), size=13, font_family=MONO, color=model.INK),
            ], spacing=4)
            self.result_box.bgcolor = bg
            self.result_box.border = ft.Border.all(1, border)
            self.result_box.visible = True
        else:
            self.result_box.visible = False

        # run tab
        prefix = s.prefix_run
        sets_path = [model.format_states((model.START_STATE,))] + [model.format_states(x.after) for x in s.steps]
        lines = ["Słowo: %s" % (s.word or "–"),
                 "Wczytano: %d z %d symboli" % (s.pos, len(s.word)),
                 "Aktualne stany: %s" % model.format_states(s.current_states),
                 "Ścieżka (lista stanów): %s" % " -> ".join(prefix.path),
                 "Kolejne zbiory stanów: %s" % " -> ".join(sets_path)]
        if s.finished and s.word:
            lines.append("Wynik: %s" % run.verdict)
        self.path_text.value = "\n".join(lines)
        rows = []
        for x in s.steps:
            rows.append(ft.DataRow(
                color=ft.Colors.with_opacity(0.12, model.ACTIVE) if x is st else None,
                cells=[ft.DataCell(ft.Text(str(x.index))),
                       ft.DataCell(ft.Text(x.symbol, font_family=MONO, weight=ft.FontWeight.BOLD,
                                           color=None if x.in_sigma else "#B42318")),
                       ft.DataCell(state_set(x.before, 11)),
                       ft.DataCell(state_set(x.after, 11))]))
        self.steps_table.rows = rows

        # transition table highlight
        active = set(s.current_states)
        for q, row in self.table_rows.items():
            row.color = ft.Colors.with_opacity(0.22, model.ACTIVE) if q in active else None
        used = {(p, st.symbol) for p in st.before} if (st is not None and st.in_sigma) else set()
        for key, box in self.table_cells.items():
            box.border = ft.Border.all(2, model.ACTIVE if key in used else "#00000000")

        # console tab
        self.console_text.value = model.backend_transcript(s.words) if s.words else ""

        self.refresh_graph()
        self.page.update()

    def refresh_graph(self) -> None:
        if self.tab_index != 0 or not self.dot_ok:
            return
        source = graphs.session_dot(self.session)
        if source == self.last_graph_source:
            return
        self.last_graph_source = source
        self.graph_gen += 1
        self.graph_busy.visible = True
        self.page.run_task(self._render_graph, source, self.graph_gen)

    async def _render_graph(self, source: str, gen: int) -> None:
        # Rendering in a worker thread; UI updated only on the Flet event loop.
        try:
            png = await asyncio.to_thread(graphs.render, source, "png", PREVIEW_DPI)
        except Exception as exc:
            self.toast("Błąd renderowania grafu: %s" % exc, error=True)
            png = None
        if gen != self.graph_gen:
            return
        if png:
            self.graph_image.src = png
        self.graph_busy.visible = False
        self.page.update()

    # ---------------------------------------------------------------- actions
    def load_file(self, e=None) -> None:
        path = Path((self.path_field.value or "").strip())
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            self.toast("Nie można wczytać pliku: %s" % exc, error=True)
            return
        self.words_text.value = text
        self.analyze_text()
        self.toast("Wczytano %d słów z %s" % (len(self.session.words), path.name))

    def analyze_text(self, e=None) -> None:
        self.stop_play()
        self.session.load(self.words_text.value or "")
        self.refresh()

    def select_word(self, index: int) -> None:
        self.stop_play()
        self.session.select(index)
        self.refresh()

    def step_forward(self, e=None) -> None:
        if self.session.forward():
            self.refresh()

    def step_back(self, e=None) -> None:
        self.stop_play()
        if self.session.back():
            self.refresh()

    def to_end(self, e=None) -> None:
        self.stop_play()
        self.session.to_end()
        self.refresh()

    def reset(self, e=None) -> None:
        self.stop_play()
        self.session.reset()
        self.refresh()

    def change_speed(self, e) -> None:
        self.speed = round(float(e.control.value), 1)
        self.speed_label.value = "%.1f s/krok" % self.speed
        self.page.update()

    def toggle_play(self, e=None) -> None:
        if self.playing:
            self.stop_play()
            self.refresh()
            return
        if not self.session.can_forward:
            self.session.reset()
        self.playing = True
        self.page.run_task(self.play_loop)

    async def play_loop(self) -> None:
        self.refresh()
        while self.playing:
            await asyncio.sleep(self.speed)
            if not self.playing or not self.session.forward():
                break
            self.refresh()
        self.playing = False
        self.refresh()

    def stop_play(self) -> None:
        self.playing = False

    def tab_changed(self, e) -> None:
        self.tab_index = int(e.control.selected_index)
        self.refresh_graph()
        self.page.update()

    def toggle_theme(self, e) -> None:
        dark = self.page.theme_mode != ft.ThemeMode.DARK
        self.page.theme_mode = ft.ThemeMode.DARK if dark else ft.ThemeMode.LIGHT
        self.theme_btn.icon = ft.Icons.LIGHT_MODE if dark else ft.Icons.DARK_MODE
        self.page.update()

    # ---------------------------------------------------------------- exports
    @staticmethod
    def exports_dir() -> Path:
        model.EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        return model.EXPORTS_DIR

    def export_graph(self, fmt: str) -> None:
        source = graphs.session_dot(self.session)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        word = "".join(ch for ch in self.session.word if ch.isalnum()) or "pusty"
        path = self.exports_dir() / ("graf_%s_%s.%s" % (word, stamp, fmt))

        async def task():
            try:
                data = await asyncio.to_thread(graphs.render, source, fmt, 300)
                path.write_bytes(data)
                self.toast("Zapisano %s" % path.name)
            except Exception as exc:
                self.toast("Eksport nie powiódł się: %s" % exc, error=True)
        self.page.run_task(task)

    def toast(self, text: str, error: bool = False) -> None:
        self.page.show_dialog(ft.SnackBar(ft.Text(text), bgcolor=ft.Colors.ERROR if error else None,
                                          show_close_icon=True))
        self.page.update()


def main(page: ft.Page) -> None:
    App(page)


if __name__ == "__main__":
    ft.run(main)
