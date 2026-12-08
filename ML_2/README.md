# ML_2 – NFA: wykrywanie potrojenia symbolu

Lingwistyka Matematyczna, laboratorium 2 – Zadanie 2 (NFA), wersja na ocenę bardzo dobrą:
Σ = {0, 1, 2, 3, a, b, c}, słowa niemieszane (tylko cyfry albo tylko litery), komunikat, czy
potrojenie wystąpiło wśród liter, czy wśród cyfr.

Projekt ma dwie niezależne części:

| | Backend | Frontend |
|---|---|---|
| Plik(i) | [`backend/nfa_potrojenie.py`](backend/nfa_potrojenie.py) – **jedyny oceniany plik** | [`frontend/`](frontend/) |
| Zależności | tylko biblioteka standardowa, Python 3.8+ | Flet 1.x, Graphviz |
| Rola | symulacja NFA w konsoli (plik / stdin → stdout) | aplikacja desktopowa do śledzenia NFA krok po kroku |

Źródłem prawdy o automacie jest [`ML_2_tablica_przejsc.xlsx`](ML_2_tablica_przejsc.xlsx).
Tablica przejść jest przepisana do backendu jako literał, a test
[`tests/test_backend.py`](tests/test_backend.py) sprawdza komórka po komórce, że jest identyczna z arkuszem.
Frontend importuje backend i nie ma własnej kopii tablicy ani funkcji przejścia.

## Automat

NFA = ⟨Q, Σ, δ, q0, F⟩, |Q| = 19, F = {qL3, qC3}.

- `q0` – start. Pierwszy symbol wybiera gałąź liter albo cyfr.
- `qL` / `qC` – oczekiwanie (pętla na swojej grupie symboli) i niedeterministyczne „zgadnięcie”,
  że właśnie zaczyna się potrojenie: `qL -a-> {qL, qa1}`.
- `qx1 -x-> qx2 -x-> qL3 / qC3` – łańcuch dla każdego symbolu x (np. `qa1`, `qa2`, `q01`, `q02`).
- `qL3` / `qC3` – stany akceptujące z pętlą. **To, który z nich jest w zbiorze końcowym, wyznacza
  komunikat „litery / cyfry”.**
- Słowo mieszane albo symbol spoza Σ dają pusty zbiór stanów, więc słowo jest odrzucane.

Program wypisuje zbiór aktualnych stanów po każdym symbolu, a na końcu zbiór końcowy, ścieżkę
(listę pojedynczych stanów od `q0`, np. `q0 -> qL -> qa1 -> qa2 -> qL3`), kolejne zbiory stanów i wynik.
Ścieżka pokazuje najwcześniejsze potrojenie w słowie.

## Backend – uruchomienie

### onecompiler.com (Python 3)

1. Wklej całą zawartość `backend/nfa_potrojenie.py` do edytora.
2. W polu **STDIN** wpisz słowa oddzielone `#`, np. `baaa#abcabc#0111#0123#`.
   Zamiast tego możesz też dodać w edytorze plik `slowa.txt`; program czyta go, gdy STDIN jest pusty.
3. Kliknij **Run**.

### Lokalnie (z folderu `ML_2/`)

```bash
python backend/nfa_potrojenie.py slowa.txt        # słowa z podanego pliku
echo "aaa#0123#" | python backend/nfa_potrojenie.py
python backend/nfa_potrojenie.py                  # slowa.txt z bieżącego katalogu albo pytanie o ścieżkę
```

Format pliku: słowa oddzielone `#`. Białe znaki (spacje, nowe linie) są pomijane, a puste słowa
(np. po ostatnim `#`) nie są analizowane. Przykład: [`slowa.txt`](slowa.txt).

| Słowo | Wynik |
|---|---|
| `baaa` | akceptowane – potrojenie wśród liter (`qL3`) |
| `0111` | akceptowane – potrojenie wśród cyfr (`qC3`) |
| `abcabc`, `0123` | odrzucone – brak potrojenia |
| `aaa1` | odrzucone – słowo mieszane, zbiór stanów pusty |
| `abx` | odrzucone – `x` spoza Σ |

## Frontend – aplikacja desktopowa

Wymagania: [uv](https://docs.astral.sh/uv/) oraz [Graphviz](https://graphviz.org/download/)
(Windows: `winget install graphviz`).

```bash
cd ML_2
uv sync                          # pierwsze uruchomienie: instalacja zależności
uv run python frontend/app.py    # start aplikacji
```

- **Słowa:** wczytanie pliku albo wpisanie słów i lista wyników (kliknięcie wybiera słowo).
- **Krok po kroku:** symbole słowa, krok naprzód/wstecz, autoodtwarzanie, aktualny zbiór stanów.
- **Zakładki:**
  - **Graf NFA:** aktywne stany i przejścia z ostatniego symbolu, po końcu słowa także ścieżka;
    eksport SVG/PNG/PDF do `exports/`.
  - **Przebieg:** ścieżka, kolejne zbiory stanów i tabela kroków.
  - **Tablica przejść:** podświetlone wiersze aktywnych stanów i komórki użyte w ostatnim kroku.
  - **Konsola backendu:** dokładny wydruk `nfa_potrojenie.py`.
  - **Definicja.**

## Testy

```bash
uv run pytest
```

- `tests/test_backend.py`:
  - zgodność tablicy z Excelem (każda komórka);
  - kompletność δ, osiągalność stanów, rozłączność gałęzi;
  - język automatu porównany z definicją wzorcową dla wszystkich krótkich słów;
  - ścieżki i komunikaty;
  - czytanie pliku;
  - uruchomienie jako osobny proces (plik, stdin, `slowa.txt`, konsola cp1250);
  - tylko biblioteka standardowa i składnia Pythona 3.8.
- `tests/test_frontend.py`:
  - frontend korzysta z obiektów backendu i nie ma kopii tablicy;
  - przebieg krok po kroku jest identyczny z backendem;
  - graf.

## Struktura

```
ML_2/
├── backend/nfa_potrojenie.py   # oceniany program (stdlib only)
├── frontend/
│   ├── app.py                  # aplikacja Flet (punkt wejścia)
│   ├── model.py                # adapter: import backendu, kolory, sesja krok po kroku
│   └── graphs.py               # graf NFA (Graphviz)
├── tests/
├── exports/                    # eksporty grafu (poza gitem)
├── slowa.txt                   # przykładowe słowa
├── ML_2_tablica_przejsc.xlsx
└── pyproject.toml
```
