# ML_1 – DFA: automat biletowy aquaparku

Lingwistyka Matematyczna, laboratorium 1 – Problem 1 (DFA), wersja na ocenę bardzo dobrą.

Projekt ma dwie niezależne części:

| | Backend | Frontend |
|---|---|---|
| Plik(i) | [`backend/dfa_aquapark.py`](backend/dfa_aquapark.py) – **jedyny oceniany plik** | [`frontend/`](frontend/) |
| Zależności | tylko biblioteka standardowa, Python 3.8+ | Flet 1.x, Graphviz, openpyxl, matplotlib, networkx |
| Rola | symulacja DFA w konsoli (stdin → stdout) | aplikacja desktopowa do wizualizacji i eksportu do raportu |

Źródłem prawdy o automacie jest [`ML_1_tablica_przejsc.xlsx`](ML_1_tablica_przejsc.xlsx).
Tablica przejść jest przepisana do backendu jako literał, a test
[`tests/test_backend.py`](tests/test_backend.py) sprawdza komórka po komórce, że jest identyczna z arkuszem.
Frontend importuje backend i nie ma własnej kopii tablicy ani funkcji przejścia.

## Backend – uruchomienie

### onecompiler.com (Python 3)

1. Wklej całą zawartość `backend/dfa_aquapark.py` do edytora.
2. W polu **STDIN** wpisz symbole oddzielone spacjami, np. `5 5 2 s`.
3. Kliknij **Run**.

Alfabet: monety `1 2 5`, bilety `p` (9), `s` (12), `p2` (15), `s2` (20), `z` – zwrot monet.

Przykładowe wejścia:

| Wejście | Wynik |
|---|---|
| `5 5 2 s` | bilet s, reszta 0 (`S1_r0`) |
| `5 5 1 p` | bilet p, reszta 2 (`P1_r2`) |
| `5 2 z` | zwrot 7 (`qz`) |
| `5 5 5 5 5 1 s2` | monety od sumy 20 odrzucane, bilet s2 (`S2_r0`) |
| `5 2 2 s 5 s` | s przy sumie 9 ignorowane, potem bilet s, reszta 2 |

### Lokalnie (z folderu `ML_1/`)

```bash
echo "5 5 2 s" | python backend/dfa_aquapark.py   # wejście podane z góry
python backend/dfa_aquapark.py                    # wpisywanie symboli z klawiatury (Ctrl+Z/Ctrl+D = koniec)
```

Nic nie trzeba instalować.

## Frontend – aplikacja desktopowa

Wymagania: [uv](https://docs.astral.sh/uv/) oraz [Graphviz](https://graphviz.org/download/)
(Windows: `winget install graphviz`). Bez Graphviza aplikacja działa, ale grafy rysuje
uproszczonym silnikiem (networkx + matplotlib) i pokazuje o tym komunikat.

```bash
cd ML_1
uv sync                          # pierwsze uruchomienie: instalacja zależności
uv run python frontend/app.py    # start aplikacji
```

Co jest w aplikacji:

- **Stan bieżący:** nazwa, suma (z atrybutu stanu), czy stan jest akceptujący; po zakończeniu
  także wydany bilet z resztą albo kwota zwrotu.
- **Przyciski wejść** z podglądem przejścia (`5 → q14`, `s → S1_r2`). Pętle, czyli wejścia ignorowane,
  są wyszarzone.
- **Tryb krok po kroku:** sekwencja wejść, gotowe scenariusze, krok naprzód/wstecz, autoodtwarzanie
  z regulowaną prędkością, reset. Wpisane wejścia są widoczne jako chipy; symbole spoza Σ są przekreślone.
- **Zakładki:**
  - **Przebieg:** breadcrumb ścieżki i tabela kroków.
  - **Tablica przejść:** pełna tabela 70 × 8 w kolorach z Excela, z podświetlonym wierszem bieżącego
    stanu i obramowaną komórką ostatnio użytego przejścia.
  - **Grafy:** lokalny, ścieżki, przeglądowy i pełny. Stany akceptujące są podwójnymi kółkami,
    stan bieżący jest wyróżniony.
  - **Definicja formalna** z legendą kolorów.
  - **Eksport.**
- **Tryb jasny i ciemny:** przełącznik w prawym górnym rogu.

## Eksport do raportu

Przycisk **„Eksportuj pakiet do raportu”** zapisuje wszystko do `exports/raport_<data>/`:

| Folder | Zawartość |
|---|---|
| `grafy/` | każdy widok grafu jako SVG, PNG (300 dpi), PDF i źródło `.dot`, także wersje „czyste” bez ścieżki |
| `tablica/` | tablica przejść jako CSV, XLSX (z kolorami), Markdown i LaTeX (`longtable`) |
| `definicja/` | definicja formalna ⟨Q, Σ, q0, δ, A⟩ i założenia jako Markdown i LaTeX |
| `przebieg/` | bieżąca symulacja jako MD, TXT i LaTeX oraz wydruk konsoli backendu |
| `scenariusze/` | gotowe scenariusze testowe (dokładna kwota, reszta, zwrot, blokada wpłat, bilet za drogi…) z grafami ścieżek i wydrukami konsoli; `scenariusze.md` / `.tex` do sekcji „Testy” |
| `zrzut_ekranu_aplikacji.png` | zrzut okna aplikacji |

Pojedyncze pliki eksportuje się z zakładki **Eksport** albo przyciskami przy każdym grafie i tabeli.
Trafiają one do `exports/` z datą w nazwie.

Ten sam pakiet można też zrobić bez GUI:

```bash
uv run python frontend/exporters.py 5 5 2 s
```

Pliki LaTeX wymagają pakietów `longtable`, `xcolor` z opcją `table` oraz `graphicx` (dla scenariuszy).

## Testy

```bash
uv run pytest
```

- `tests/test_backend.py`:
  - zgodność tablicy i atrybutów z Excelem (każda komórka);
  - kompletność δ i spójność z założeniami;
  - scenariusze end-to-end;
  - uruchomienie backendu jako osobnego procesu (jak na onecompiler);
  - tylko biblioteka standardowa i składnia Pythona 3.8.
- `tests/test_frontend.py`:
  - frontend korzysta z obiektów backendu i nie ma kopii tablicy;
  - przebieg w GUI jest identyczny z `run()` backendu;
  - grafy i eksporty.

## Struktura

```
ML_1/
├── backend/dfa_aquapark.py   # oceniany program (stdlib only)
├── frontend/
│   ├── app.py                # aplikacja Flet (punkt wejścia)
│   ├── model.py              # adapter: import backendu, historia kroków, scenariusze
│   ├── graphs.py             # widoki grafu (Graphviz + fallback matplotlib)
│   ├── exporters.py          # eksporty do raportu
│   └── palette.py            # kolory grup stanów (jak w Excelu)
├── tests/
├── exports/                  # wyniki eksportu (poza gitem)
├── ML_1_tablica_przejsc.xlsx
└── pyproject.toml
```
