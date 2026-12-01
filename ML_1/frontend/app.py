"""Desktop app (Flet 1.x) visualising the aquapark ticket-machine DFA.

Run from ML_1/:   uv run python frontend/app.py

The automaton itself (table, attributes, delta) is imported from the graded
backend through ``model``; this file only draws it.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import flet as ft

sys.path.insert(0, str(Path(__file__).resolve().parent))

import exporters  # noqa: E402
import graphs  # noqa: E402
import model  # noqa: E402
import palette  # noqa: E402
from model import SIGMA, Session  # noqa: E402

MONO = "Consolas"
PREVIEW_DPI = 150
SEED = "#2F6DB5"
INPUT_ROWS = [["1", "2", "5", "z"], ["p", "s", "p2", "s2"]]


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


def state_pill(state: str, size: int = 13, current: bool = False) -> ft.Container:
    return ft.Container(
        content=ft.Text(state, size=size, weight=ft.FontWeight.W_600, color=palette.INK, font_family=MONO),
        bgcolor=palette.fill(state),
        border=ft.Border.all(2.5 if current else 1, palette.CURRENT if current else palette.accent(state)),
        border_radius=ft.BorderRadius.all(20),
        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
        tooltip="%s · %s" % (state, model.short_attr(state)),
    )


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


# --------------------------------------------------------------------------- #
# Graph tab
# --------------------------------------------------------------------------- #

class GraphPanel:
    """One graph view: toolbar (exports) + zoomable PNG rendered by Graphviz."""

    def __init__(self, app: "App", key: str, title: str, builder, description: str):
        self.app, self.key, self.title, self.builder = app, key, title, builder
        self.image = ft.Image(src=b"", fit=ft.BoxFit.CONTAIN, gapless_playback=True,
                              error_content=ft.Text(""))
        self.busy = ft.ProgressRing(width=18, height=18, stroke_width=2, visible=False)
        self.generation = 0
        self.last_source = None
        buttons = [
            ft.OutlinedButton(fmt.upper(), icon=ft.Icons.DOWNLOAD, on_click=lambda e, f=fmt: self.export((f,)))
            for fmt in ("svg", "png", "pdf", "dot")
        ]
        buttons.append(ft.FilledTonalButton("Wszystkie formaty", icon=ft.Icons.IOS_SHARE,
                                            on_click=lambda e: self.export(("svg", "png", "pdf", "dot"))))
        self.viewer = ft.InteractiveViewer(
            content=ft.Container(self.image, expand=True),
            min_scale=0.3, max_scale=10, boundary_margin=ft.Margin.all(400), expand=True,
        )
        self.control = ft.Column(
            expand=True, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Row([ft.Text(description, size=12, color=ft.Colors.ON_SURFACE_VARIANT, expand=True),
                        self.busy], vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Row(buttons, wrap=True, spacing=6, run_spacing=6),
                ft.Container(self.viewer, expand=True, bgcolor="#FFFFFF",
                             border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                             border_radius=ft.BorderRadius.all(12), clip_behavior=ft.ClipBehavior.HARD_EDGE),
                ft.Text("Kółko myszy / gest – powiększenie, przeciąganie – przesuwanie.",
                        size=11, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
        )

    def spec(self) -> graphs.GraphSpec:
        return self.builder(self.app.session.replay)

    def refresh(self) -> None:
        """Render in a worker thread; drop results that are already outdated."""
        spec = self.spec()
        source = graphs.to_dot(spec)
        if source == self.last_source:
            return
        self.last_source = source
        self.generation += 1
        gen = self.generation
        self.busy.visible = True
        self.app.page.run_task(self._render, spec, gen)

    async def _render(self, spec, gen) -> None:
        # Rendering runs in a worker thread, but the UI is updated only here,
        # on the Flet event loop (page.update() from threads races and loses patches).
        try:
            png = await asyncio.to_thread(graphs.render, spec, "png", PREVIEW_DPI)
        except Exception as exc:  # shown in the UI
            self.app.toast("Błąd renderowania grafu: %s" % exc, error=True)
            png = None
        if gen != self.generation:
            return
        if png:
            self.image.src = png
        self.busy.visible = False
        self.app.page.update()

    def export(self, formats) -> None:
        spec = self.spec()
        base = "graf_%s_%s" % (self.key, exporters.stamp())
        self.app.run_export(exporters.export_graph, spec, model.EXPORTS_DIR, base, formats)


# --------------------------------------------------------------------------- #
# Application
# --------------------------------------------------------------------------- #

class App:
    def __init__(self, page: ft.Page):
        self.page = page
        self.session = Session()
        self.playing = False
        self.speed = 0.8
        self.last_exports: list[str] = []
        self.dot_ok = graphs.dot_available()
        self.build()
        self.refresh()

    # ------------------------------------------------------------------ build
    def build(self) -> None:
        p = self.page
        p.title = "DFA – automat biletowy aquaparku (ML_1)"
        p.theme_mode = ft.ThemeMode.LIGHT
        p.theme = ft.Theme(color_scheme_seed=SEED, use_material3=True)
        p.dark_theme = ft.Theme(color_scheme_seed=SEED, use_material3=True)
        p.padding = 0
        p.spacing = 0
        p.window.width = 1560
        p.window.height = 960
        p.window.min_width = 1100
        p.window.min_height = 700

        # --- header ---------------------------------------------------------
        self.theme_btn = ft.IconButton(ft.Icons.DARK_MODE, tooltip="Tryb ciemny / jasny", on_click=self.toggle_theme)
        self.bundle_btn = ft.FilledButton("Eksportuj pakiet do raportu", icon=ft.Icons.IOS_SHARE,
                                          on_click=self.export_bundle)
        self.bundle_ring = ft.ProgressRing(width=20, height=20, stroke_width=2, visible=False)
        header = ft.Container(
            padding=ft.Padding.symmetric(horizontal=20, vertical=12),
            bgcolor=ft.Colors.SURFACE_CONTAINER,
            border=ft.Border.only(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            content=ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.CONFIRMATION_NUMBER, color=ft.Colors.PRIMARY, size=28),
                    ft.Column([
                        ft.Text("Automat biletowy aquaparku", size=18, weight=ft.FontWeight.BOLD),
                        ft.Text("DFA ⟨Q, Σ, q0, δ, A⟩ · |Q| = %d · |A| = %d · Lingwistyka Matematyczna – ML_1"
                                % (len(model.STATES), len(model.ACCEPTING_STATES)),
                                size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ], spacing=0, expand=True),
                    self.bundle_ring, self.bundle_btn,
                    ft.IconButton(ft.Icons.FOLDER_OPEN, tooltip="Otwórz folder exports/",
                                  on_click=lambda e: open_in_explorer(exporters.ensure_dir(model.EXPORTS_DIR))),
                    self.theme_btn,
                ],
            ),
        )

        banner = ft.Container(
            visible=not self.dot_ok, padding=12, bgcolor=ft.Colors.TERTIARY_CONTAINER,
            content=ft.Row([ft.Icon(ft.Icons.WARNING_AMBER),
                            ft.Text(graphs.DOT_MISSING_HELP, size=12, expand=True, selectable=True)]),
        )

        # --- current state panel -------------------------------------------
        self.state_name = ft.Text("", size=40, weight=ft.FontWeight.BOLD, font_family=MONO, color=palette.INK)
        self.state_box = ft.Container(self.state_name, padding=ft.Padding.symmetric(horizontal=18, vertical=6),
                                      border_radius=ft.BorderRadius.all(16))
        self.state_sum = ft.Text("", size=22, weight=ft.FontWeight.W_600)
        self.state_kind = ft.Container(padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                                       border_radius=ft.BorderRadius.all(20))
        self.state_group = ft.Text("", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.result_box = ft.Container(padding=12, border_radius=ft.BorderRadius.all(12), visible=False)
        state_card = card(ft.Column([
            section_title("Stan bieżący", ft.Icons.MY_LOCATION),
            ft.Row([self.state_box, ft.Column([self.state_sum, self.state_kind], spacing=6)],
                   spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            self.state_group,
            self.result_box,
        ], spacing=10))

        # --- input buttons --------------------------------------------------
        self.input_tiles: dict[str, ft.Container] = {}
        rows = []
        for row in INPUT_ROWS:
            tiles = []
            for sym in row:
                tile = ft.Container(
                    expand=True, height=78, border_radius=ft.BorderRadius.all(12), ink=True,
                    padding=ft.Padding.symmetric(horizontal=6, vertical=6),
                    on_click=lambda e, s=sym: self.press(s),
                    tooltip=model.SYMBOL_LABELS[sym],
                )
                self.input_tiles[sym] = tile
                tiles.append(tile)
            rows.append(ft.Row(tiles, spacing=8))
        inputs_card = card(ft.Column([
            section_title("Wejścia – podgląd δ(stan, symbol)", ft.Icons.TOUCH_APP),
            *rows,
            ft.Text("Wyszarzone = pętla: wejście ignorowane, stan bez zmian.", size=11,
                    color=ft.Colors.ON_SURFACE_VARIANT),
        ], spacing=8))

        # --- step-by-step mode ----------------------------------------------
        self.seq_field = ft.TextField(label="Sekwencja wejść", hint_text="np. 5 5 2 s", dense=True,
                                      text_style=ft.TextStyle(font_family=MONO), expand=True,
                                      on_submit=self.load_sequence)
        self.scenario_dd = ft.Dropdown(
            label="Gotowy scenariusz", dense=True, expand=True,
            options=[ft.DropdownOption(key=k, text="%s  (%s)" % (t, s)) for k, t, s, _ in model.SCENARIOS],
            on_select=self.pick_scenario,
        )
        self.play_btn = ft.IconButton(ft.Icons.PLAY_ARROW, tooltip="Odtwarzaj automatycznie", on_click=self.toggle_play)
        self.back_btn = ft.IconButton(ft.Icons.SKIP_PREVIOUS, tooltip="Krok wstecz", on_click=self.step_back)
        self.fwd_btn = ft.IconButton(ft.Icons.SKIP_NEXT, tooltip="Krok naprzód", on_click=self.step_forward)
        self.speed_label = ft.Text("", size=11, color=ft.Colors.ON_SURFACE_VARIANT, width=70)
        self.tokens_row = ft.Row(wrap=True, spacing=4, run_spacing=4)
        step_card = card(ft.Column([
            section_title("Tryb krok po kroku", ft.Icons.ROUTE),
            ft.Row([self.seq_field, ft.FilledTonalButton("Wczytaj", icon=ft.Icons.UPLOAD_FILE,
                                                          on_click=self.load_sequence)], spacing=8),
            self.scenario_dd,
            ft.Row([
                ft.IconButton(ft.Icons.RESTART_ALT, tooltip="Reset (wróć do q0, zachowaj sekwencję)",
                              on_click=self.reset),
                self.back_btn, self.play_btn, self.fwd_btn,
                ft.IconButton(ft.Icons.DELETE_SWEEP, tooltip="Wyczyść wszystko", on_click=self.clear),
                ft.Slider(min=0.2, max=2.0, divisions=18, value=self.speed, expand=True,
                          on_change=self.change_speed, label="{value} s"),
                self.speed_label,
            ], spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            section_title("Wpisane dotąd wejścia"),
            self.tokens_row,
        ], spacing=10))

        left = ft.Container(
            width=430, padding=ft.Padding.only(left=16, top=16, right=8, bottom=16),
            content=ft.Column([state_card, inputs_card, step_card], spacing=12, scroll=ft.ScrollMode.AUTO),
        )

        # --- right side: tabs -----------------------------------------------
        self.breadcrumb = ft.Row(wrap=True, spacing=4, run_spacing=6)
        self.steps_table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(h)) for h in ("Krok", "Symbol", "Stan przed", "Stan po", "Suma", "Uwagi")],
            rows=[], heading_row_height=38, data_row_min_height=34, data_row_max_height=40,
            column_spacing=28, border_radius=ft.BorderRadius.all(10),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        )
        self.path_text = ft.Text("", font_family=MONO, size=13, selectable=True)
        path_tab = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=14, controls=[
            section_title("Ścieżka (breadcrumb)", ft.Icons.TIMELINE),
            card(self.breadcrumb, 12),
            self.path_text,
            section_title("Kroki symulacji", ft.Icons.LIST_ALT),
            ft.Row([self.steps_table], scroll=ft.ScrollMode.AUTO),
            ft.Row([
                ft.OutlinedButton("Przebieg .md", icon=ft.Icons.DOWNLOAD, on_click=lambda e: self.export_run("md")),
                ft.OutlinedButton("Przebieg .txt", icon=ft.Icons.DOWNLOAD, on_click=lambda e: self.export_run("txt")),
                ft.OutlinedButton("Przebieg .tex", icon=ft.Icons.DOWNLOAD, on_click=lambda e: self.export_run("tex")),
            ], wrap=True),
        ])

        table_tab = self.build_table_tab()

        self.graph_panels = [
            GraphPanel(self, "lokalny", "Graf lokalny", lambda r: graphs.local_view(r.state),
                       "Bieżący stan i wszystkie krawędzie wychodzące – dokąd prowadzi każde wejście."),
            GraphPanel(self, "sciezki", "Graf ścieżki", graphs.path_view,
                       "Stany i przejścia przebytej ścieżki; etykieta = numer kroku: symbol."),
            GraphPanel(self, "przegladowy", "Graf przeglądowy", lambda r: graphs.overview_view(r.state, r),
                       "Siatka q0–q24 (moneta 1 → w prawo, 5 → w dół), stany końcowe pogrupowane; "
                       "krawędzie biletów zgrupowane, pętle pominięte. Ścieżka na pomarańczowo."),
            GraphPanel(self, "pelny", "Graf pełny", lambda r: graphs.full_view(r.state, r),
                       "Wszystkie 70 stanów i wszystkie przejścia (równoległe krawędzie i pętle scalone)."),
        ]

        definition_tab = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, controls=[
            ft.Markdown(exporters.formal_markdown().replace("\\_", "_"), selectable=True,
                        extension_set=ft.MarkdownExtensionSet.GITHUB_FLAVORED),
            section_title("Legenda kolorów (jak w Excelu)", ft.Icons.PALETTE),
            ft.Column([ft.Row([ft.Container(width=26, height=18, bgcolor=palette.FILL[g],
                                            border=ft.Border.all(1, palette.ACCENT[g]),
                                            border_radius=ft.BorderRadius.all(4)),
                               ft.Text(model.GROUP_LABELS[g], size=13)]) for g in model.GROUPS]
                      + [ft.Row([ft.Container(width=26, height=18, content=ft.Text("qN", italic=True, size=11,
                                                                                    color=palette.LOOP_TEXT)),
                                 ft.Text("szara kursywa – pętla: wejście ignorowane, stan bez zmian", size=13)])],
                      spacing=6),
            ft.Row([
                ft.OutlinedButton("Definicja .md", icon=ft.Icons.DOWNLOAD,
                                  on_click=lambda e: self.export_text("definicja_formalna", "md", exporters.formal_markdown())),
                ft.OutlinedButton("Definicja .tex", icon=ft.Icons.DOWNLOAD,
                                  on_click=lambda e: self.export_text("definicja_formalna", "tex", exporters.formal_latex())),
            ]),
        ])

        self.export_log = ft.Column(spacing=2)
        export_tab = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True, spacing=14, controls=[
            card(ft.Column([
                section_title("Pakiet do raportu", ft.Icons.IOS_SHARE),
                ft.Text("Jednym kliknięciem: wszystkie grafy (SVG, PNG 300 dpi, PDF, .dot), tablica przejść "
                        "(CSV, XLSX z kolorami, Markdown, LaTeX), definicja formalna i założenia, bieżący "
                        "przebieg (MD, TXT, LaTeX, wydruk konsoli backendu), scenariusze testowe z grafami "
                        "ścieżek oraz zrzut ekranu okna. Wynik: exports/raport_<data>/.", size=13),
                ft.Row([ft.FilledButton("Eksportuj pakiet do raportu", icon=ft.Icons.IOS_SHARE,
                                        on_click=self.export_bundle),
                        ft.OutlinedButton("Otwórz folder exports/", icon=ft.Icons.FOLDER_OPEN,
                                          on_click=lambda e: open_in_explorer(exporters.ensure_dir(model.EXPORTS_DIR)))]),
            ], spacing=10)),
            card(ft.Column([
                section_title("Pojedyncze eksporty", ft.Icons.DOWNLOAD),
                ft.Text("Tablica przejść", weight=ft.FontWeight.W_600),
                ft.Row([
                    ft.OutlinedButton("CSV", on_click=lambda e: self.export_file("tablica_przejsc", "csv", exporters.table_csv)),
                    ft.OutlinedButton("XLSX (kolory)", on_click=lambda e: self.export_file("tablica_przejsc", "xlsx", exporters.table_xlsx)),
                    ft.OutlinedButton("Markdown", on_click=lambda e: self.export_text("tablica_przejsc", "md", exporters.table_markdown())),
                    ft.OutlinedButton("LaTeX (longtable)", on_click=lambda e: self.export_text("tablica_przejsc", "tex", exporters.table_latex())),
                ], wrap=True),
                ft.Text("Definicja formalna i założenia", weight=ft.FontWeight.W_600),
                ft.Row([
                    ft.OutlinedButton("Markdown", on_click=lambda e: self.export_text("definicja_formalna", "md", exporters.formal_markdown())),
                    ft.OutlinedButton("LaTeX", on_click=lambda e: self.export_text("definicja_formalna", "tex", exporters.formal_latex())),
                ], wrap=True),
                ft.Text("Bieżący przebieg symulacji", weight=ft.FontWeight.W_600),
                ft.Row([
                    ft.OutlinedButton("Markdown", on_click=lambda e: self.export_run("md")),
                    ft.OutlinedButton("TXT", on_click=lambda e: self.export_run("txt")),
                    ft.OutlinedButton("LaTeX", on_click=lambda e: self.export_run("tex")),
                    ft.OutlinedButton("Wydruk konsoli backendu", on_click=lambda e: self.export_text(
                        "przebieg_konsola", "txt", exporters.backend_transcript(" ".join(self.session.replay.tokens)))),
                ], wrap=True),
                ft.Text("Scenariusze testowe (z grafami ścieżek i wydrukami konsoli)", weight=ft.FontWeight.W_600),
                ft.Row([ft.OutlinedButton("Eksportuj scenariusze", on_click=self.export_scenarios),
                        ft.OutlinedButton("Zrzut ekranu okna", icon=ft.Icons.PHOTO_CAMERA, on_click=self.export_screenshot)],
                       wrap=True),
            ], spacing=8)),
            section_title("Ostatnio zapisane pliki", ft.Icons.HISTORY),
            self.export_log,
        ])

        tab_defs = [
            ("Przebieg", ft.Icons.TIMELINE, path_tab),
            ("Tablica przejść", ft.Icons.TABLE_CHART, table_tab),
            ("Graf lokalny", ft.Icons.HUB, self.graph_panels[0].control),
            ("Graf ścieżki", ft.Icons.ROUTE, self.graph_panels[1].control),
            ("Graf przeglądowy", ft.Icons.ACCOUNT_TREE, self.graph_panels[2].control),
            ("Graf pełny", ft.Icons.BUBBLE_CHART, self.graph_panels[3].control),
            ("Definicja", ft.Icons.FUNCTIONS, definition_tab),
            ("Eksport", ft.Icons.IOS_SHARE, export_tab),
        ]
        self.tab_index = 0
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
        header = ["δ(q, a)"] + SIGMA + ["Suma", "Bilet", "Reszta", "∈ A"]
        rows = []
        for q in model.STATES:
            cells = [ft.DataCell(state_pill(q, 12))]
            for a in SIGMA:
                t = model.delta(q, a)
                loop = t == q
                box = ft.Container(
                    ft.Text(t, size=12, font_family=MONO, italic=loop,
                            color=palette.LOOP_TEXT if loop else palette.INK),
                    bgcolor=None if loop else palette.fill(t),
                    padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                    border_radius=ft.BorderRadius.all(6),
                    border=ft.Border.all(2, "#00000000"),
                    tooltip="δ(%s, %s) = %s%s" % (q, a, t, " (pętla)" if loop else ""),
                )
                self.table_cells[(q, a)] = box
                cells.append(ft.DataCell(box))
            total, ticket, change = model.state_sum(q), model.state_ticket(q), model.state_change(q)
            cells += [ft.DataCell(ft.Text("" if total is None else str(total))),
                      ft.DataCell(ft.Text(ticket or "", size=12)),
                      ft.DataCell(ft.Text("" if change is None else str(change))),
                      ft.DataCell(ft.Text("tak" if model.is_accepting(q) else "nie"))]
            row = ft.DataRow(cells=cells)
            self.table_rows[q] = row
            rows.append(row)
        self.table = ft.DataTable(
            columns=[ft.DataColumn(ft.Text(h, weight=ft.FontWeight.BOLD, color="#FFFFFF")) for h in header],
            rows=rows, heading_row_color=palette.HEADER_FILL, heading_row_height=38,
            data_row_min_height=30, data_row_max_height=32, column_spacing=14, horizontal_lines=ft.BorderSide(0.5, ft.Colors.OUTLINE_VARIANT),
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT), border_radius=ft.BorderRadius.all(10),
        )
        self.highlighted_rows = []
        self.highlighted_cell = None
        return ft.Column(expand=True, spacing=8, controls=[
            ft.Row([
                ft.Text("Wiersz bieżącego stanu podświetlony; obramowana komórka = ostatnio użyte przejście.",
                        size=12, color=ft.Colors.ON_SURFACE_VARIANT, expand=True),
                ft.OutlinedButton("XLSX", icon=ft.Icons.DOWNLOAD,
                                  on_click=lambda e: self.export_file("tablica_przejsc", "xlsx", exporters.table_xlsx)),
                ft.OutlinedButton("LaTeX", icon=ft.Icons.DOWNLOAD,
                                  on_click=lambda e: self.export_text("tablica_przejsc", "tex", exporters.table_latex())),
            ]),
            ft.Column([ft.Row([self.table], scroll=ft.ScrollMode.AUTO)], scroll=ft.ScrollMode.AUTO, expand=True),
        ])

    # ---------------------------------------------------------------- refresh
    def refresh(self) -> None:
        rep = self.session.replay
        state = rep.state
        finished = rep.finished

        # current state panel
        self.state_name.value = state
        self.state_box.bgcolor = palette.fill(state)
        self.state_box.border = ft.Border.all(3, palette.CURRENT)
        total = model.state_sum(state)
        self.state_sum.value = ("Suma: %d" % total) if total is not None else (
            "Reszta: %d" % model.state_change(state) if model.state_change(state) is not None else "Zwrot")
        acc = model.is_accepting(state)
        self.state_kind.content = ft.Text("stan akceptujący (końcowy)" if acc else "stan nieakceptujący",
                                          size=12, weight=ft.FontWeight.W_600,
                                          color="#FFFFFF" if acc else ft.Colors.ON_SURFACE)
        self.state_kind.bgcolor = palette.accent(state) if acc else ft.Colors.SURFACE_CONTAINER_HIGHEST
        self.state_group.value = model.GROUP_LABELS[model.group_of(state)]
        if finished:
            if state == "qz":
                title, body = "Zwrot monet", "Zwrócono: %d (suma stanu %s)" % (model.refund_amount(rep), rep.previous_state)
            else:
                title, body = "Wydano bilet", "%s\nReszta: %d" % (model.state_ticket(state), model.state_change(state))
            self.result_box.content = ft.Column([
                ft.Text(title, weight=ft.FontWeight.BOLD, size=15, color=palette.INK),
                ft.Text(body, size=14, color=palette.INK)], spacing=2)
            self.result_box.bgcolor = palette.fill(state)
            self.result_box.border = ft.Border.all(1, palette.accent(state))
            self.result_box.visible = True
        else:
            self.result_box.visible = False

        # input tiles with preview
        for sym, tile in self.input_tiles.items():
            target = model.delta(state, sym)
            loop = target == state
            if finished:
                note = "koniec"
            elif loop:
                note = {"1": "odrzucona", "2": "odrzucona", "5": "odrzucona", "z": "brak monet"}.get(sym, "za drogi")
            else:
                note = model.SYMBOL_LABELS[sym]
            tile.content = ft.Column([
                ft.Text(sym, size=22, weight=ft.FontWeight.BOLD, color=palette.LOOP_TEXT if loop else palette.INK),
                ft.Text("→ %s" % target, size=12, font_family=MONO, italic=loop,
                        color=palette.LOOP_TEXT if loop else palette.INK),
                ft.Text(note, size=10, italic=loop, color=palette.LOOP_TEXT if loop else palette.INK,
                        no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
            ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER)
            tile.bgcolor = ft.Colors.SURFACE_CONTAINER_HIGHEST if loop else palette.fill(target)
            tile.border = ft.Border.all(1, ft.Colors.OUTLINE_VARIANT if loop else palette.accent(target))
            tile.opacity = 0.45 if finished else (0.75 if loop else 1.0)
            tile.tooltip = "%s: δ(%s, %s) = %s%s" % (model.SYMBOL_LABELS[sym], state, sym, target,
                                                     " – wejście ignorowane" if loop and not finished else "")

        # token chips
        chips = []
        for i, tok in enumerate(self.session.tokens):
            applied = i < self.session.pos
            if i in rep.skipped:
                bg, fg, deco, tip = "#FDECEC", "#B42318", True, "spoza Σ – pominięty"
            elif i in rep.unconsumed or (not applied):
                bg, fg, deco, tip = None, ft.Colors.ON_SURFACE_VARIANT, False, "jeszcze nie wczytany"
            else:
                bg, fg, deco, tip = ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER, False, "wczytany"
            chips.append(ft.Container(
                ft.Text(tok, size=13, font_family=MONO, color=fg,
                        style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH) if deco else None),
                bgcolor=bg, border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                border_radius=ft.BorderRadius.all(8), padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                tooltip="#%d: %s" % (i + 1, tip)))
        if not chips:
            chips = [ft.Text("(brak – klikaj przyciski wejść albo wczytaj sekwencję)", size=12, italic=True,
                             color=ft.Colors.ON_SURFACE_VARIANT)]
        self.tokens_row.controls = chips
        self.back_btn.disabled = not self.session.can_back
        self.fwd_btn.disabled = not self.session.can_forward
        self.play_btn.icon = ft.Icons.PAUSE if self.playing else ft.Icons.PLAY_ARROW
        self.speed_label.value = "%.1f s/krok" % self.speed

        # path tab
        crumbs = [state_pill(model.START_STATE, current=(not rep.steps))]
        for st in rep.steps:
            crumbs.append(ft.Text(" –%s→ " % st.symbol, size=13, font_family=MONO,
                                  color=palette.LOOP_TEXT if st.ignored else ft.Colors.ON_SURFACE))
            crumbs.append(state_pill(st.after, current=(st is rep.steps[-1])))
        self.breadcrumb.controls = crumbs
        self.path_text.value = "Ścieżka: %s\nStan końcowy: %s\nWynik: %s" % (
            " -> ".join(rep.path), state, rep.result_text())
        rows = []
        for st in rep.steps:
            after_total = model.state_sum(st.after)
            if after_total is None:
                after_total = ("reszta %d" % model.state_change(st.after)) if model.state_change(st.after) is not None \
                    else "zwrot %d" % model.refund_amount(rep)
            remark = model.ignored_reason(st.symbol) if st.ignored else (
                "stan końcowy" if model.is_accepting(st.after) else "")
            rows.append(ft.DataRow(
                color=ft.Colors.with_opacity(0.12, palette.CURRENT) if st is rep.steps[-1] else None,
                cells=[ft.DataCell(ft.Text(str(st.index))),
                       ft.DataCell(ft.Text(st.symbol, font_family=MONO, weight=ft.FontWeight.BOLD)),
                       ft.DataCell(state_pill(st.before, 12)),
                       ft.DataCell(state_pill(st.after, 12)),
                       ft.DataCell(ft.Text(str(after_total))),
                       ft.DataCell(ft.Text(remark, size=12, italic=st.ignored,
                                           color=palette.LOOP_TEXT if st.ignored else None))]))
        self.steps_table.rows = rows

        # transition table highlight
        for row in self.highlighted_rows:
            row.color = None
        if self.highlighted_cell is not None:
            self.highlighted_cell.border = ft.Border.all(2, "#00000000")
            self.highlighted_cell = None
        self.highlighted_rows = [self.table_rows[state]]
        self.table_rows[state].color = ft.Colors.with_opacity(0.22, palette.CURRENT)
        if rep.steps:
            last = rep.steps[-1]
            self.highlighted_cell = self.table_cells[(last.before, last.symbol)]
            self.highlighted_cell.border = ft.Border.all(2, palette.CURRENT)
            if last.before != state:  # row the last transition was read from
                self.table_rows[last.before].color = ft.Colors.with_opacity(0.08, palette.CURRENT)
                self.highlighted_rows.append(self.table_rows[last.before])

        self.refresh_graph()
        self.page.update()

    def refresh_graph(self) -> None:
        idx = self.tab_index - 2
        if 0 <= idx < len(self.graph_panels):
            self.graph_panels[idx].refresh()

    # ---------------------------------------------------------------- actions
    def press(self, symbol: str) -> None:
        if self.session.press(symbol):
            self.seq_field.value = " ".join(self.session.tokens)
            self.refresh()
        else:
            self.toast("Automat jest w stanie końcowym – użyj resetu albo kroku wstecz.")

    def load_sequence(self, e=None) -> None:
        self.stop_play()
        self.session.load(self.seq_field.value or "")
        self.refresh()

    def pick_scenario(self, e) -> None:
        for key, _, text, desc in model.SCENARIOS:
            if key == self.scenario_dd.value:
                self.seq_field.value = text
                self.load_sequence()
                self.toast(desc)

    def step_forward(self, e=None) -> None:
        if self.session.pos == 0 and not self.session.tokens and self.seq_field.value:
            self.session.load(self.seq_field.value)
        if self.session.forward():
            self.refresh()

    def step_back(self, e=None) -> None:
        self.stop_play()
        if self.session.back():
            self.refresh()

    def reset(self, e=None) -> None:
        self.stop_play()
        self.session.reset()
        self.refresh()

    def clear(self, e=None) -> None:
        self.stop_play()
        self.session.clear()
        self.seq_field.value = ""
        self.scenario_dd.value = None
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
        if self.seq_field.value and " ".join(self.session.tokens) != self.seq_field.value.strip():
            self.session.load(self.seq_field.value)
        if not self.session.can_forward:
            self.session.reset()
        self.playing = True
        self.page.run_task(self.play_loop)

    async def play_loop(self) -> None:
        self.refresh()
        while self.playing and self.session.forward():
            self.refresh()
            await asyncio.sleep(self.speed)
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
    def toast(self, text: str, error: bool = False) -> None:
        self.page.show_dialog(ft.SnackBar(ft.Text(text), bgcolor=ft.Colors.ERROR if error else None,
                                          show_close_icon=True))

    def exported(self, paths) -> None:
        paths = [Path(p) for p in paths]
        for path in paths:
            try:
                rel = path.relative_to(model.ML1_ROOT)
            except ValueError:
                rel = path
            self.export_log.controls.insert(0, ft.Text(str(rel), size=12, font_family=MONO, selectable=True))
        del self.export_log.controls[40:]
        self.toast("Zapisano %d plik(ów): %s" % (len(paths), paths[0].name if len(paths) == 1 else paths[0].parent.name))
        self.page.update()

    def export_text(self, name: str, ext: str, content: str) -> None:
        path = exporters.single_path(name, ext)
        path.write_text(content, encoding="utf-8")
        self.exported([path])

    def export_file(self, name: str, ext: str, writer) -> None:
        self.exported([writer(exporters.single_path(name, ext))])

    def export_run(self, ext: str) -> None:
        rep = self.session.replay
        content = {"md": exporters.run_markdown, "txt": exporters.run_text, "tex": exporters.run_latex}[ext](rep)
        self.export_text("przebieg", ext, content)

    def export_scenarios(self, e=None) -> None:
        self.run_export(exporters.export_scenarios, model.EXPORTS_DIR / ("scenariusze_" + exporters.stamp()))

    def run_export(self, func, *args) -> None:
        """Run a (slow) export function in a thread, report on the event loop."""
        async def task():
            try:
                result = await asyncio.to_thread(func, *args)
                paths = result if isinstance(result, list) else [result]
                if func is exporters.export_scenarios:
                    paths = [args[0]]
                self.exported(paths)
            except Exception as exc:
                self.toast("Eksport nie powiódł się: %s" % exc, error=True)
        self.page.run_task(task)

    async def export_screenshot(self, e=None) -> None:
        png = await self.page.take_screenshot()
        path = exporters.single_path("zrzut_ekranu", "png")
        path.write_bytes(png)
        self.exported([path])

    async def export_bundle(self, e=None) -> None:
        self.bundle_btn.disabled = True
        self.bundle_ring.visible = True
        self.page.update()
        try:
            try:
                png = await self.page.take_screenshot()
            except Exception:
                png = None
            out = await asyncio.to_thread(exporters.export_bundle, self.session.replay, png)
            self.exported([out])
            open_in_explorer(out)
        except Exception as exc:
            self.toast("Eksport nie powiódł się: %s" % exc, error=True)
        finally:
            self.bundle_btn.disabled = False
            self.bundle_ring.visible = False
            self.page.update()


def main(page: ft.Page) -> None:
    page.enable_screenshots = True
    App(page)


if __name__ == "__main__":
    ft.run(main)
