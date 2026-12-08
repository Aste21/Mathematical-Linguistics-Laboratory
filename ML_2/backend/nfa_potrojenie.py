"""
===============================================================================
 Lingwistyka Matematyczna - laboratorium
 Zadanie 2 - NFA: wykrywanie potrojenia symbolu (3 jednakowe symbole obok siebie)

 Autor:              Wiktor Kopczyński
 Nr indeksu:         268889
 Poziom trudności:   na ocenę BARDZO DOBRĄ
                     Σ = {0, 1, 2, 3, a, b, c}, słowa NIEMIESZANE (tylko cyfry
                     albo tylko litery); komunikat, czy potrojenie wystąpiło
                     wśród liter, czy wśród cyfr.
===============================================================================

OPIS MODELU
-----------
Program symuluje niedeterministyczny automat skończony (NFA), który akceptuje
wyłącznie słowa, w których któryś symbol alfabetu wystąpił trzy razy z rzędu
(np. "baaa", "1222", "0000"). Słowa są wczytywane z pliku i oddzielone
terminatorem '#'. Każde słowo jest analizowane osobno, od stanu początkowego.

Idea automatu (zgodna z grafem stanów z projektu):
  * Pierwszy symbol słowa rozstrzyga GAŁĄŹ automatu: litera -> gałąź liter,
    cyfra -> gałąź cyfr. Z q0 nie ma przejść "w poprzek" gałęzi.
  * W każdej gałęzi jest stan "oczekiwania" (qL dla liter, qC dla cyfr) z pętlą
    na wszystkich symbolach swojej grupy - automat może w nim czekać dowolnie
    długo, zanim "zgadnie", że właśnie zaczyna się potrojenie.
  * Niedeterminizm: po wczytaniu symbolu x automat jednocześnie
      - zostaje w stanie oczekiwania (qL / qC)          - "to jeszcze nie to",
      - wchodzi w łańcuch qx1 ("widziałem jedno x")     - "tu zaczyna się xxx".
    Łańcuch qx1 -x-> qx2 -x-> stan akceptujący wymaga, by DWA KOLEJNE symbole
    były znowu równe x. Każdy inny symbol to brak przejścia (gałąź obumiera).
  * Stany akceptujące qL3 (litery) i qC3 (cyfry) mają pętle na wszystkich
    symbolach swojej grupy - raz wykryte potrojenie zostaje zapamiętane do
    końca słowa.
  * Komunikat "litery czy cyfry" wynika WYŁĄCZNIE z tego, w którym stanie
    akceptującym znalazł się automat (qL3 albo qC3).

Słowa mieszane (cyfry i litery) nie należą do języka wersji bdb: stany gałęzi
liter nie mają przejść na cyfrach (i odwrotnie), więc po pierwszym symbolu
"z drugiej grupy" zbiór stanów staje się pusty i słowo zostaje odrzucone.

DEFINICJA FORMALNA:  NFA = <Q, Σ, δ, q0, F>
    Q  = {q0, qL, qC,
          qa1, qa2, qb1, qb2, qc1, qc2,                       (łańcuchy liter)
          q01, q02, q11, q12, q21, q22, q31, q32,             (łańcuchy cyfr)
          qL3, qC3}                                           |Q| = 19
    Σ  = {a, b, c} ∪ {0, 1, 2, 3}                             |Σ| = 7
    q0 = q0                       (stan początkowy, nic jeszcze nie wczytano)
    δ  : Q × Σ -> 2^Q             (tablica TRANSITIONS poniżej; wartością jest
                                   ZBIÓR stanów następnych, być może pusty)
    F  = {qL3, qC3}               (qL3 - potrojenie liter, qC3 - potrojenie cyfr)

Język:  L = { w ∈ {a,b,c}+   : w zawiera xxx dla pewnego x ∈ {a,b,c} }
          ∪ { w ∈ {0,1,2,3}+ : w zawiera xxx dla pewnego x ∈ {0,1,2,3} }

URUCHOMIENIE
------------
    python nfa_potrojenie.py plik.txt    - słowa z podanego pliku,
    python nfa_potrojenie.py < plik.txt  - słowa ze standardowego wejścia
                                           (np. pole STDIN na onecompiler.com),
    python nfa_potrojenie.py             - plik slowa.txt z bieżącego katalogu,
                                           a gdy go nie ma - pytanie o ścieżkę.
Przykładowa zawartość pliku:   baaa#abcabc#0111#0123#ccc#
"""

import os
import sys
from collections import namedtuple

# =============================================================================
# 1. ALFABET, STANY, STAN POCZĄTKOWY I STANY AKCEPTUJĄCE
# =============================================================================

# Alfabet wejściowy Σ - kolejność odpowiada kolumnom tablicy przejść.
LETTERS = ["a", "b", "c"]
DIGITS = ["0", "1", "2", "3"]
SIGMA = LETTERS + DIGITS

# Terminator oddzielający słowa w pliku wejściowym (nie należy do Σ).
SEPARATOR = "#"

# Plik czytany domyślnie, gdy nie podano ścieżki ani danych na wejściu.
DEFAULT_FILE = "slowa.txt"

# Zbiór stanów Q - kolejność wierszy tablicy przejść. Ta sama kolejność służy
# do wypisywania zbiorów stanów, dzięki czemu wydruk jest zawsze jednakowy.
STATES = [
    "q0",                                            # stan początkowy
    "qL", "qC",                                      # stany oczekiwania (pętle)
    "qa1", "qa2", "qb1", "qb2", "qc1", "qc2",        # łańcuchy liter
    "q01", "q02", "q11", "q12", "q21", "q22", "q31", "q32",  # łańcuchy cyfr
    "qL3", "qC3",                                    # stany akceptujące
]

# Stan początkowy q0 - automat nie wczytał jeszcze żadnego symbolu.
START_STATE = "q0"

# Zbiór stanów akceptujących F. Wartością jest grupa symboli, w której
# wystąpiło potrojenie - to z niej (czyli ze STANU KOŃCOWEGO) program
# odczytuje komunikat "litery / cyfry". Nic nie jest liczone na słowie.
ACCEPTING_STATES = {
    "qL3": "liter",
    "qC3": "cyfr",
}

# Krótki opis znaczenia każdego stanu (do wydruku i dokumentacji).
STATE_DESCRIPTIONS = {
    "q0": "start - nic jeszcze nie wczytano",
    "qL": "słowo z liter, oczekiwanie na początek potrojenia",
    "qC": "słowo z cyfr, oczekiwanie na początek potrojenia",
    "qa1": "wczytano 'a' (1. z 3)",
    "qa2": "wczytano 'aa' (2. z 3)",
    "qb1": "wczytano 'b' (1. z 3)",
    "qb2": "wczytano 'bb' (2. z 3)",
    "qc1": "wczytano 'c' (1. z 3)",
    "qc2": "wczytano 'cc' (2. z 3)",
    "q01": "wczytano '0' (1. z 3)",
    "q02": "wczytano '00' (2. z 3)",
    "q11": "wczytano '1' (1. z 3)",
    "q12": "wczytano '11' (2. z 3)",
    "q21": "wczytano '2' (1. z 3)",
    "q22": "wczytano '22' (2. z 3)",
    "q31": "wczytano '3' (1. z 3)",
    "q32": "wczytano '33' (2. z 3)",
    "qL3": "AKCEPTUJĄCY - potrojenie wśród liter",
    "qC3": "AKCEPTUJĄCY - potrojenie wśród cyfr",
}


# =============================================================================
# 2. TABLICA PRZEJŚĆ  δ(q, a)
# =============================================================================
#
# Sposób zdefiniowania tablicy:
#   TRANSITIONS[stan][symbol] = krotka STANÓW NASTĘPNYCH
#
# Jest to słownik słowników: każdy WIERSZ to jeden stan q ∈ Q, każda KOLUMNA
# to jeden symbol a ∈ Σ, a w komórce zapisany jest wprost ZBIÓR stanów
# następnych δ(q, a) ⊆ Q (jako krotka - kolejność nie ma znaczenia, krotka
# jest tylko niezmienną i czytelną formą zapisu zbioru).
# Pusta krotka () oznacza zbiór pusty ∅ - brak przejścia, ta gałąź obliczeń
# NFA "obumiera". Tablica jest PEŁNA: każda para (stan, symbol) ma komórkę.
#
# Jak czytać tablicę:
#   * q0 -x-> {stan oczekiwania, qx1}: pierwszy symbol wybiera gałąź (liter
#     albo cyfr) i jednocześnie może być pierwszym symbolem potrojenia.
#   * qL -x-> {qL, qx1} dla liter, qC -x-> {qC, qx1} dla cyfr: pętla
#     oczekiwania + niedeterministyczne "zgadnięcie" początku potrojenia.
#     Na symbolach drugiej grupy - ∅ (słowo mieszane).
#   * qx1 -x-> {qx2}, qx2 -x-> {stan akceptujący}: dwa kolejne takie same
#     symbole. Każdy inny symbol - ∅.
#   * qL3 / qC3: pętle na symbolach swojej grupy, ∅ na symbolach drugiej grupy.
#
# Niedeterminizm widać w komórkach, które zawierają WIĘCEJ NIŻ JEDEN stan
# (wiersze q0, qL, qC), oraz w komórkach pustych.
TRANSITIONS = {
    # --- Stan początkowy - pierwszy symbol wybiera gałąź liter albo cyfr ---
    "q0": {
        "a": ("qL", "qa1"),
        "b": ("qL", "qb1"),
        "c": ("qL", "qc1"),
        "0": ("qC", "q01"),
        "1": ("qC", "q11"),
        "2": ("qC", "q21"),
        "3": ("qC", "q31"),
    },
    # --- Stany oczekiwania - pętla na swojej grupie + zgadnięcie początku xxx ---
    "qL": {
        "a": ("qL", "qa1"),
        "b": ("qL", "qb1"),
        "c": ("qL", "qc1"),
        "0": (),
        "1": (),
        "2": (),
        "3": (),
    },
    "qC": {
        "a": (),
        "b": (),
        "c": (),
        "0": ("qC", "q01"),
        "1": ("qC", "q11"),
        "2": ("qC", "q21"),
        "3": ("qC", "q31"),
    },
    # --- Łańcuchy liter: qx1 -x-> qx2 -x-> qL3 ---
    "qa1": {"a": ("qa2",), "b": (), "c": (), "0": (), "1": (), "2": (), "3": ()},
    "qa2": {"a": ("qL3",), "b": (), "c": (), "0": (), "1": (), "2": (), "3": ()},
    "qb1": {"a": (), "b": ("qb2",), "c": (), "0": (), "1": (), "2": (), "3": ()},
    "qb2": {"a": (), "b": ("qL3",), "c": (), "0": (), "1": (), "2": (), "3": ()},
    "qc1": {"a": (), "b": (), "c": ("qc2",), "0": (), "1": (), "2": (), "3": ()},
    "qc2": {"a": (), "b": (), "c": ("qL3",), "0": (), "1": (), "2": (), "3": ()},
    # --- Łańcuchy cyfr: qx1 -x-> qx2 -x-> qC3 ---
    "q01": {"a": (), "b": (), "c": (), "0": ("q02",), "1": (), "2": (), "3": ()},
    "q02": {"a": (), "b": (), "c": (), "0": ("qC3",), "1": (), "2": (), "3": ()},
    "q11": {"a": (), "b": (), "c": (), "0": (), "1": ("q12",), "2": (), "3": ()},
    "q12": {"a": (), "b": (), "c": (), "0": (), "1": ("qC3",), "2": (), "3": ()},
    "q21": {"a": (), "b": (), "c": (), "0": (), "1": (), "2": ("q22",), "3": ()},
    "q22": {"a": (), "b": (), "c": (), "0": (), "1": (), "2": ("qC3",), "3": ()},
    "q31": {"a": (), "b": (), "c": (), "0": (), "1": (), "2": (), "3": ("q32",)},
    "q32": {"a": (), "b": (), "c": (), "0": (), "1": (), "2": (), "3": ("qC3",)},
    # --- Stany akceptujące - potrojenie już wykryte, pętla na swojej grupie ---
    "qL3": {
        "a": ("qL3",),
        "b": ("qL3",),
        "c": ("qL3",),
        "0": (),
        "1": (),
        "2": (),
        "3": (),
    },
    "qC3": {
        "a": (),
        "b": (),
        "c": (),
        "0": ("qC3",),
        "1": ("qC3",),
        "2": ("qC3",),
        "3": ("qC3",),
    },
}


# =============================================================================
# 3. FUNKCJA PRZEJŚCIA δ ORAZ JEJ ROZSZERZENIE NA ZBIORY STANÓW
# =============================================================================


def delta(state, symbol):
    """Funkcja przejścia δ(q, a) - JEDNO odczytanie komórki tablicy przejść.

    Algorytm:
      1. wybierz wiersz tablicy odpowiadający stanowi q,
      2. w tym wierszu wybierz kolumnę odpowiadającą symbolowi a,
      3. zapisany tam zbiór (krotka) to stany następne; () oznacza ∅.
    Funkcja nie porównuje symboli i nie liczy powtórzeń - cała wiedza
    o potrojeniu jest zapisana w tablicy TRANSITIONS.
    """
    return TRANSITIONS[state][symbol]


def ordered(states):
    """Zbiór stanów jako krotka w kolejności wierszy tablicy (STATES)."""
    return tuple(q for q in STATES if q in states)


def step(current_states, symbol):
    """Jeden krok NFA: rozszerzona funkcja przejścia δ̂(P, a).

    NFA jest symulowany "wszystkimi gałęziami naraz": automat znajduje się
    w ZBIORZE stanów P, a po wczytaniu symbolu a przechodzi do zbioru

        δ̂(P, a) = ∪ δ(q, a)   po wszystkich q ∈ P,

    czyli do sumy komórek tablicy z kolumny a we wszystkich wierszach q ∈ P.

    Zwraca parę (nowy_zbiór, poprzednicy), gdzie poprzednicy[r] to stan
    z P, z którego przyszliśmy do r. Służy to wyłącznie do odtworzenia
    ŚCIEŻKI (listy pojedynczych stanów) po zakończeniu słowa. Gdy do r
    prowadzi kilka stanów z P, wybieramy:
      - sam stan r, jeśli był w P (pętla - "zostań tam, gdzie jesteś"),
      - w przeciwnym razie pierwszy pasujący stan w kolejności tablicy.
    Dzięki temu ścieżka pokazuje NAJWCZEŚNIEJSZE potrojenie w słowie.
    """
    predecessors = {}
    for q in current_states:                    # każdy aktywny stan (gałąź)...
        for r in delta(q, symbol):              # ...i każdy jego stan następny
            if r not in predecessors or r == q:
                predecessors[r] = q
    return ordered(predecessors), predecessors


# =============================================================================
# 4. SYMULACJA JEDNEGO SŁOWA
# =============================================================================

# Jeden krok symulacji: numer symbolu (od 1), symbol, zbiór stanów przed
# i po wczytaniu symbolu, informacja czy symbol należy do Σ oraz poprzednicy
# stanów ze zbioru "po" (do odtworzenia ścieżki).
Step = namedtuple("Step", "index symbol before after in_sigma predecessors")

# Wynik analizy słowa (opis pól w funkcji simulate).
Run = namedtuple(
    "Run", "word steps final_states accepting_state path verdict"
)


def simulate(word, on_step=None):
    """Symulacja NFA na jednym słowie.

    Algorytm:
      1. P = {q0},
      2. dla kolejnych symboli a słowa:  P = δ̂(P, a)   (funkcja step);
         symbol spoza Σ nie ma kolumny w tablicy, więc daje P = ∅,
      3. po ostatnim symbolu: słowo jest akceptowane, gdy P zawiera stan
         akceptujący; to, KTÓRY to stan (qL3 / qC3), wyznacza komunikat.
    Po każdym symbolu wywoływana jest funkcja on_step(krok) - program główny
    wypisuje w niej aktualny zbiór stanów.

    Zwraca Run(word, steps, final_states, accepting_state, path, verdict):
      final_states    - zbiór stanów po ostatnim symbolu,
      accepting_state - stan akceptujący z final_states albo None,
      path            - ścieżka: lista kolejnych pojedynczych stanów od q0
                        (dla odrzuconego słowa - ścieżka do miejsca, w którym
                        obumarła ostatnia gałąź),
      verdict         - komunikat końcowy.
    """
    states = (START_STATE,)
    steps = []
    for index, symbol in enumerate(word, start=1):
        before = states
        if symbol in SIGMA:
            states, predecessors = step(states, symbol)
            in_sigma = True
        else:
            states, predecessors = (), {}        # brak kolumny w tablicy -> ∅
            in_sigma = False
        record = Step(index, symbol, before, states, in_sigma, predecessors)
        steps.append(record)
        if on_step is not None:
            on_step(record)

    accepting_state = None
    for q in states:
        if q in ACCEPTING_STATES:
            accepting_state = q
    path = trace_path(steps, states, accepting_state)
    verdict = describe_verdict(word, steps, states, accepting_state)
    return Run(word, steps, states, accepting_state, path, verdict)


def trace_path(steps, final_states, accepting_state):
    """Odtwarza ścieżkę NFA - listę kolejnych POJEDYNCZYCH stanów od q0.

    Idziemy od końca słowa do początku po zapamiętanych poprzednikach.
    Stan, od którego zaczynamy:
      - stan akceptujący, jeśli słowo zostało zaakceptowane,
      - w przeciwnym razie stan oczekiwania qL / qC (gałąź, która przeczytała
        całe słowo bez potrojenia),
      - gdy zbiór końcowy jest pusty: stan oczekiwania z ostatniego
        niepustego zbioru (ścieżka kończy się tam, gdzie obumarła).
    """
    if final_states:
        last = len(steps)
        target = accepting_state or final_states[0]
    else:
        # Cofamy się do ostatniego kroku z niepustym zbiorem stanów.
        last = len(steps)
        while last > 0 and not steps[last - 1].after:
            last -= 1
        if last == 0:                 # słowo puste albo ∅ już po 1. symbolu
            return [START_STATE]
        target = steps[last - 1].after[0]
    path = [target]
    for i in range(last, 0, -1):      # od kroku `last` wstecz do kroku 1
        target = steps[i - 1].predecessors[target]
        path.append(target)
    path.reverse()
    return path


def first_triple(path):
    """Pozycje (od 1) pierwszego potrojenia, odczytane ze ścieżki.

    Na ścieżce akceptującej stan akceptujący pojawia się po raz pierwszy
    dokładnie po wczytaniu trzeciego symbolu potrojenia (wejście z qx2).
    Zwraca (początek, koniec) albo None.
    """
    for i in range(1, len(path)):
        if path[i] in ACCEPTING_STATES:
            return i - 2, i
    return None


def describe_verdict(word, steps, final_states, accepting_state):
    """Komunikat końcowy - wyznaczony na podstawie STANU KOŃCOWEGO NFA."""
    if not word:
        return "ODRZUCONE - słowo puste"
    if accepting_state is not None:
        return "AKCEPTOWANE - potrojenie wystąpiło wśród %s (stan akceptujący %s)" % (
            ACCEPTING_STATES[accepting_state],
            accepting_state,
        )
    if "qL" in final_states:
        return "ODRZUCONE - słowo z liter bez potrojenia (stan końcowy bez qL3)"
    if "qC" in final_states:
        return "ODRZUCONE - słowo z cyfr bez potrojenia (stan końcowy bez qC3)"
    # Zbiór końcowy jest pusty. Dla symboli z Σ może się to zdarzyć tylko
    # w słowie mieszanym: stany qL i qC mają pętle na całej swojej grupie, więc
    # w słowie z jednej grupy nigdy nie znikają.
    for s in steps:
        if not s.in_sigma:
            return "ODRZUCONE - symbol '%s' (pozycja %d) nie należy do alfabetu" % (
                s.symbol,
                s.index,
            )
    for s in steps:
        if not s.after:
            return (
                "ODRZUCONE - słowo mieszane (cyfry i litery): po symbolu '%s' "
                "(pozycja %d) zbiór stanów jest pusty" % (s.symbol, s.index)
            )
    return "ODRZUCONE"


# =============================================================================
# 5. WCZYTYWANIE SŁÓW Z PLIKU
# =============================================================================


def split_words(text):
    """Dzieli zawartość pliku na słowa oddzielone terminatorem '#'.

    * Białe znaki (spacje, tabulatory, nowe linie) nie są symbolami - są
      usuwane, więc słowa mogą być rozbite na linie lub oddzielone spacjami.
    * Puste fragmenty (np. po ostatnim '#' albo przy '##') są pomijane.
    * Tekst po ostatnim '#' bez terminatora też jest traktowany jako słowo.
    """
    words = []
    for chunk in text.split(SEPARATOR):
        word = "".join(chunk.split())
        if word:
            words.append(word)
    return words


def read_file(path):
    """Treść pliku tekstowego (UTF-8, ewentualny znak BOM jest pomijany)."""
    with open(path, encoding="utf-8-sig") as handle:
        return handle.read()


def load_input(argv, stdin):
    """Zwraca (tekst, opis_źródła) albo (None, komunikat_błędu).

    Kolejność źródeł:
      1. ścieżka podana jako argument programu,
      2. dane przekierowane na standardowe wejście (np. STDIN onecompiler.com),
      3. plik slowa.txt w bieżącym katalogu,
      4. ścieżka wpisana z klawiatury (tylko w trybie interaktywnym).
    """
    path = None
    if len(argv) > 1:
        path = argv[1]
    else:
        if not stdin.isatty():
            data = stdin.read()
            if data.strip():
                return data, "standardowe wejście"
        if os.path.isfile(DEFAULT_FILE):
            path = DEFAULT_FILE
        elif stdin.isatty():
            path = input("Podaj ścieżkę do pliku ze słowami: ").strip()
    if not path:
        return None, "Nie podano pliku ze słowami (ani danych na wejściu)."
    try:
        return read_file(path), "plik %s" % path
    except (OSError, UnicodeDecodeError) as error:
        return None, "Nie można wczytać pliku '%s': %s" % (path, error)


# =============================================================================
# 6. WYŚWIETLANIE
# =============================================================================


def format_states(states):
    """Zbiór stanów do wydruku, np. {qL, qa1}; zbiór pusty jako {}."""
    return "{" + ", ".join(states) + "}"


def print_step(record):
    """Wydruk po wczytaniu każdego symbolu: aktualny zbiór stanów NFA."""
    line = "  %3d. symbol '%s'  ->  aktualne stany: %s" % (
        record.index,
        record.symbol,
        format_states(record.after),
    )
    if not record.in_sigma:
        line += "   [symbol spoza alfabetu - brak przejść]"
    elif not record.after:
        line += "   [brak przejść - wszystkie gałęzie obumarły]"
    else:
        found = [q for q in record.after if q in ACCEPTING_STATES]
        if found:
            line += "   [stan akceptujący %s]" % found[0]
    print(line)


def analyze_word(number, word):
    """Analiza jednego słowa z pełnym wydrukiem; zwraca wynik Run."""
    print("=" * 74)
    print("Słowo nr %d: %s" % (number, word))
    print("-" * 74)
    print("  start            aktualne stany: %s" % format_states((START_STATE,)))
    run = simulate(word, on_step=print_step)
    print("-" * 74)
    print("  Stan końcowy NFA: %s" % format_states(run.final_states))
    print("  Ścieżka (lista stanów): %s" % " -> ".join(run.path))
    if not run.final_states and run.steps:
        print("  (ścieżka urywa się - dalej żadna gałąź NFA nie ma przejścia)")
    triple = first_triple(run.path) if run.accepting_state else None
    if triple:
        print(
            "  Pierwsze potrojenie: '%s' (symbole %d-%d)"
            % (word[triple[0] - 1:triple[1]], triple[0], triple[1])
        )
    sets_path = [format_states((START_STATE,))]
    sets_path += [format_states(s.after) for s in run.steps]
    print("  Kolejne zbiory stanów: %s" % " -> ".join(sets_path))
    print("  Wynik: %s" % run.verdict)
    return run


def make_output_safe():
    """Konsola Windows (np. cp1250) nie zna części znaków (Σ, δ). Zamiast
    przerywać program błędem kodowania, nieznany znak jest zastępowany '?'."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


# =============================================================================
# 7. PROGRAM GŁÓWNY
# =============================================================================


def main(argv=None):
    make_output_safe()
    argv = sys.argv if argv is None else argv
    print("NFA - wykrywanie potrojenia symbolu (wersja na ocenę bardzo dobrą)")
    print("Alfabet NFA: {%s}, terminator słowa: '%s'" % (", ".join(SIGMA), SEPARATOR))

    text, source = load_input(argv, sys.stdin)
    if text is None:
        print(source)
        return 1
    words = split_words(text)
    print("Źródło słów: %s, liczba słów: %d" % (source, len(words)))
    if not words:
        print("Brak słów do analizy.")
        return 0

    results = [analyze_word(number, word) for number, word in enumerate(words, 1)]

    print("=" * 74)
    print("PODSUMOWANIE")
    for number, run in enumerate(results, 1):
        mark = "+" if run.accepting_state else "-"
        print("  %s %2d. %-20s %s" % (mark, number, run.word, run.verdict))
    accepted = [run.word for run in results if run.accepting_state]
    print("Słowa zaakceptowane przez NFA (%d z %d): %s" % (
        len(accepted),
        len(results),
        ", ".join(accepted) if accepted else "brak",
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
