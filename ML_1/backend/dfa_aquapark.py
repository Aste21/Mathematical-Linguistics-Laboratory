"""
===============================================================================
 Lingwistyka Matematyczna - laboratorium
 Problem 1 - DFA: automat pobierający opłaty za wejście do aquaparku

 Autor:              Wiktor Kopczyński
 Nr indeksu:         268889
 Poziom trudności:   na ocenę BARDZO DOBRĄ
===============================================================================

OPIS MODELU
-----------
Program symuluje automat biletowy aquaparku jako deterministyczny automat
skończony (DFA). Klient wrzuca pojedynczo monety 1, 2 i 5, a następnie wybiera
bilet. Ceny:
    p  - pływalnia 1h                 =  9
    s  - pływalnia z saunami 1h       = 12
    p2 - pływalnia 2h                 = 15
    s2 - pływalnia z saunami 2h       = 20
Symbol z oznacza żądanie zwrotu wszystkich wrzuconych monet.

Cały "rozum" automatu siedzi w TABLICY PRZEJŚĆ zapisanej jawnie poniżej.

DEFINICJA FORMALNA:  DFA = <Q, Σ, q0, δ, A>
    Q  = {q0, ..., q24}                (stany sumy, atrybut = suma 0..24)
       ∪ {P1_r0, ..., P1_r15}          (bilet: pływalnia 1h, reszta 0..15)
       ∪ {S1_r0, ..., S1_r12}          (bilet: pływalnia z saunami 1h, reszta 0..12)
       ∪ {P2_r0, ..., P2_r9}           (bilet: pływalnia 2h, reszta 0..9)
       ∪ {S2_r0, ..., S2_r4}           (bilet: pływalnia z saunami 2h, reszta 0..4)
       ∪ {qz}                          (zwrot wszystkich monet)
       |Q| = 25 + 16 + 13 + 10 + 5 + 1 = 70
    Σ  = {1, 2, 5, p, s, p2, s2, z}
    q0 = q0                            ("czekam na klienta", suma 0)
    δ  : Q × Σ -> Q                    (tablica TRANSITIONS poniżej)
    A  = wszystkie stany biletowe ∪ {qz}  (|A| = 45)
"""

import sys

# =============================================================================
# 1. ALFABET, STAN POCZĄTKOWY I STANY AKCEPTUJĄCE
# =============================================================================

# Alfabet wejściowy Σ - kolejność odpowiada kolumnom tablicy przejść.
SIGMA = ["1", "2", "5", "p", "s", "p2", "s2", "z"]

# Stan początkowy: "czekam na klienta", w automacie nie ma jeszcze monet.
START_STATE = "q0"

# Zbiór stanów akceptujących (końcowych) A.
# Wejście do któregokolwiek z nich kończy transakcję:
#   - stan biletowy <bilet>_r<reszta> = wydanie biletu i reszty,
#   - qz = zwrot wszystkich wrzuconych monet.
ACCEPTING_STATES = {
    "P1_r0",
    "P1_r1",
    "P1_r2",
    "P1_r3",
    "P1_r4",
    "P1_r5",
    "P1_r6",
    "P1_r7",
    "P1_r8",
    "P1_r9",
    "P1_r10",
    "P1_r11",
    "P1_r12",
    "P1_r13",
    "P1_r14",
    "P1_r15",
    "S1_r0",
    "S1_r1",
    "S1_r2",
    "S1_r3",
    "S1_r4",
    "S1_r5",
    "S1_r6",
    "S1_r7",
    "S1_r8",
    "S1_r9",
    "S1_r10",
    "S1_r11",
    "S1_r12",
    "P2_r0",
    "P2_r1",
    "P2_r2",
    "P2_r3",
    "P2_r4",
    "P2_r5",
    "P2_r6",
    "P2_r7",
    "P2_r8",
    "P2_r9",
    "S2_r0",
    "S2_r1",
    "S2_r2",
    "S2_r3",
    "S2_r4",
    "qz",
}


# =============================================================================
# 2. TABLICA PRZEJŚĆ  δ(q, a)
# =============================================================================
#
# Sposób zdefiniowania tablicy:
#   TRANSITIONS[stan][symbol] = stan następny
#
# Jest to słownik słowników: każdy WIERSZ to jeden stan q ∈ Q, każda KOLUMNA
# to jeden symbol a ∈ Σ, a w komórce zapisany jest wprost STAN NASTĘPNY.
#
# Jak czytać tablicę:
#   * Monety 1, 2, 5 w stanie qN prowadzą do stanu q(N+moneta) - suma rośnie,
#     bo kolejny stan ma większy atrybut sumy (nie dlatego, że program dodaje).
#   * Od sumy 20 (q20..q24) automat nie przyjmuje monet: komórki monet są
#     pętlami - moneta wypada z powrotem.
#     Największa osiągalna suma to 24 (q19 + 5).
#   * Wybór biletu p/s/p2/s2 prowadzi do stanu biletowego <bilet>_r<reszta>,
#     o ile suma wystarcza. Jeśli bilet jest za drogi, komórka jest PĘTLĄ -
#     wybór jest ignorowany, a automat czeka na kolejne monety.
#   * Symbol z (zwrot) prowadzi do jednego wspólnego stanu qz. W q0 nie ma
#     czego zwracać, więc δ(q0, z) = q0.
#   * Stany akceptujące kończą działanie automatu.
TRANSITIONS = {
    # --- Stany sumy q0..q19 - automat przyjmuje monety (atrybut: suma) ---
    "q0": {
        "1": "q1",
        "2": "q2",
        "5": "q5",
        "p": "q0",
        "s": "q0",
        "p2": "q0",
        "s2": "q0",
        "z": "q0",
    },
    "q1": {
        "1": "q2",
        "2": "q3",
        "5": "q6",
        "p": "q1",
        "s": "q1",
        "p2": "q1",
        "s2": "q1",
        "z": "qz",
    },
    "q2": {
        "1": "q3",
        "2": "q4",
        "5": "q7",
        "p": "q2",
        "s": "q2",
        "p2": "q2",
        "s2": "q2",
        "z": "qz",
    },
    "q3": {
        "1": "q4",
        "2": "q5",
        "5": "q8",
        "p": "q3",
        "s": "q3",
        "p2": "q3",
        "s2": "q3",
        "z": "qz",
    },
    "q4": {
        "1": "q5",
        "2": "q6",
        "5": "q9",
        "p": "q4",
        "s": "q4",
        "p2": "q4",
        "s2": "q4",
        "z": "qz",
    },
    "q5": {
        "1": "q6",
        "2": "q7",
        "5": "q10",
        "p": "q5",
        "s": "q5",
        "p2": "q5",
        "s2": "q5",
        "z": "qz",
    },
    "q6": {
        "1": "q7",
        "2": "q8",
        "5": "q11",
        "p": "q6",
        "s": "q6",
        "p2": "q6",
        "s2": "q6",
        "z": "qz",
    },
    "q7": {
        "1": "q8",
        "2": "q9",
        "5": "q12",
        "p": "q7",
        "s": "q7",
        "p2": "q7",
        "s2": "q7",
        "z": "qz",
    },
    "q8": {
        "1": "q9",
        "2": "q10",
        "5": "q13",
        "p": "q8",
        "s": "q8",
        "p2": "q8",
        "s2": "q8",
        "z": "qz",
    },
    "q9": {
        "1": "q10",
        "2": "q11",
        "5": "q14",
        "p": "P1_r0",
        "s": "q9",
        "p2": "q9",
        "s2": "q9",
        "z": "qz",
    },
    "q10": {
        "1": "q11",
        "2": "q12",
        "5": "q15",
        "p": "P1_r1",
        "s": "q10",
        "p2": "q10",
        "s2": "q10",
        "z": "qz",
    },
    "q11": {
        "1": "q12",
        "2": "q13",
        "5": "q16",
        "p": "P1_r2",
        "s": "q11",
        "p2": "q11",
        "s2": "q11",
        "z": "qz",
    },
    "q12": {
        "1": "q13",
        "2": "q14",
        "5": "q17",
        "p": "P1_r3",
        "s": "S1_r0",
        "p2": "q12",
        "s2": "q12",
        "z": "qz",
    },
    "q13": {
        "1": "q14",
        "2": "q15",
        "5": "q18",
        "p": "P1_r4",
        "s": "S1_r1",
        "p2": "q13",
        "s2": "q13",
        "z": "qz",
    },
    "q14": {
        "1": "q15",
        "2": "q16",
        "5": "q19",
        "p": "P1_r5",
        "s": "S1_r2",
        "p2": "q14",
        "s2": "q14",
        "z": "qz",
    },
    "q15": {
        "1": "q16",
        "2": "q17",
        "5": "q20",
        "p": "P1_r6",
        "s": "S1_r3",
        "p2": "P2_r0",
        "s2": "q15",
        "z": "qz",
    },
    "q16": {
        "1": "q17",
        "2": "q18",
        "5": "q21",
        "p": "P1_r7",
        "s": "S1_r4",
        "p2": "P2_r1",
        "s2": "q16",
        "z": "qz",
    },
    "q17": {
        "1": "q18",
        "2": "q19",
        "5": "q22",
        "p": "P1_r8",
        "s": "S1_r5",
        "p2": "P2_r2",
        "s2": "q17",
        "z": "qz",
    },
    "q18": {
        "1": "q19",
        "2": "q20",
        "5": "q23",
        "p": "P1_r9",
        "s": "S1_r6",
        "p2": "P2_r3",
        "s2": "q18",
        "z": "qz",
    },
    "q19": {
        "1": "q20",
        "2": "q21",
        "5": "q24",
        "p": "P1_r10",
        "s": "S1_r7",
        "p2": "P2_r4",
        "s2": "q19",
        "z": "qz",
    },
    # --- Stany q20..q24 - suma >= 20: monety odrzucane (pętle w kolumnach 1, 2, 5) ---
    "q20": {
        "1": "q20",
        "2": "q20",
        "5": "q20",
        "p": "P1_r11",
        "s": "S1_r8",
        "p2": "P2_r5",
        "s2": "S2_r0",
        "z": "qz",
    },
    "q21": {
        "1": "q21",
        "2": "q21",
        "5": "q21",
        "p": "P1_r12",
        "s": "S1_r9",
        "p2": "P2_r6",
        "s2": "S2_r1",
        "z": "qz",
    },
    "q22": {
        "1": "q22",
        "2": "q22",
        "5": "q22",
        "p": "P1_r13",
        "s": "S1_r10",
        "p2": "P2_r7",
        "s2": "S2_r2",
        "z": "qz",
    },
    "q23": {
        "1": "q23",
        "2": "q23",
        "5": "q23",
        "p": "P1_r14",
        "s": "S1_r11",
        "p2": "P2_r8",
        "s2": "S2_r3",
        "z": "qz",
    },
    "q24": {
        "1": "q24",
        "2": "q24",
        "5": "q24",
        "p": "P1_r15",
        "s": "S1_r12",
        "p2": "P2_r9",
        "s2": "S2_r4",
        "z": "qz",
    },
    # --- Stany końcowe P1_rX - bilet: pływalnia 1h (9), reszta X - wszystkie wejścia to pętle ---
    "P1_r0": {
        "1": "P1_r0",
        "2": "P1_r0",
        "5": "P1_r0",
        "p": "P1_r0",
        "s": "P1_r0",
        "p2": "P1_r0",
        "s2": "P1_r0",
        "z": "P1_r0",
    },
    "P1_r1": {
        "1": "P1_r1",
        "2": "P1_r1",
        "5": "P1_r1",
        "p": "P1_r1",
        "s": "P1_r1",
        "p2": "P1_r1",
        "s2": "P1_r1",
        "z": "P1_r1",
    },
    "P1_r2": {
        "1": "P1_r2",
        "2": "P1_r2",
        "5": "P1_r2",
        "p": "P1_r2",
        "s": "P1_r2",
        "p2": "P1_r2",
        "s2": "P1_r2",
        "z": "P1_r2",
    },
    "P1_r3": {
        "1": "P1_r3",
        "2": "P1_r3",
        "5": "P1_r3",
        "p": "P1_r3",
        "s": "P1_r3",
        "p2": "P1_r3",
        "s2": "P1_r3",
        "z": "P1_r3",
    },
    "P1_r4": {
        "1": "P1_r4",
        "2": "P1_r4",
        "5": "P1_r4",
        "p": "P1_r4",
        "s": "P1_r4",
        "p2": "P1_r4",
        "s2": "P1_r4",
        "z": "P1_r4",
    },
    "P1_r5": {
        "1": "P1_r5",
        "2": "P1_r5",
        "5": "P1_r5",
        "p": "P1_r5",
        "s": "P1_r5",
        "p2": "P1_r5",
        "s2": "P1_r5",
        "z": "P1_r5",
    },
    "P1_r6": {
        "1": "P1_r6",
        "2": "P1_r6",
        "5": "P1_r6",
        "p": "P1_r6",
        "s": "P1_r6",
        "p2": "P1_r6",
        "s2": "P1_r6",
        "z": "P1_r6",
    },
    "P1_r7": {
        "1": "P1_r7",
        "2": "P1_r7",
        "5": "P1_r7",
        "p": "P1_r7",
        "s": "P1_r7",
        "p2": "P1_r7",
        "s2": "P1_r7",
        "z": "P1_r7",
    },
    "P1_r8": {
        "1": "P1_r8",
        "2": "P1_r8",
        "5": "P1_r8",
        "p": "P1_r8",
        "s": "P1_r8",
        "p2": "P1_r8",
        "s2": "P1_r8",
        "z": "P1_r8",
    },
    "P1_r9": {
        "1": "P1_r9",
        "2": "P1_r9",
        "5": "P1_r9",
        "p": "P1_r9",
        "s": "P1_r9",
        "p2": "P1_r9",
        "s2": "P1_r9",
        "z": "P1_r9",
    },
    "P1_r10": {
        "1": "P1_r10",
        "2": "P1_r10",
        "5": "P1_r10",
        "p": "P1_r10",
        "s": "P1_r10",
        "p2": "P1_r10",
        "s2": "P1_r10",
        "z": "P1_r10",
    },
    "P1_r11": {
        "1": "P1_r11",
        "2": "P1_r11",
        "5": "P1_r11",
        "p": "P1_r11",
        "s": "P1_r11",
        "p2": "P1_r11",
        "s2": "P1_r11",
        "z": "P1_r11",
    },
    "P1_r12": {
        "1": "P1_r12",
        "2": "P1_r12",
        "5": "P1_r12",
        "p": "P1_r12",
        "s": "P1_r12",
        "p2": "P1_r12",
        "s2": "P1_r12",
        "z": "P1_r12",
    },
    "P1_r13": {
        "1": "P1_r13",
        "2": "P1_r13",
        "5": "P1_r13",
        "p": "P1_r13",
        "s": "P1_r13",
        "p2": "P1_r13",
        "s2": "P1_r13",
        "z": "P1_r13",
    },
    "P1_r14": {
        "1": "P1_r14",
        "2": "P1_r14",
        "5": "P1_r14",
        "p": "P1_r14",
        "s": "P1_r14",
        "p2": "P1_r14",
        "s2": "P1_r14",
        "z": "P1_r14",
    },
    "P1_r15": {
        "1": "P1_r15",
        "2": "P1_r15",
        "5": "P1_r15",
        "p": "P1_r15",
        "s": "P1_r15",
        "p2": "P1_r15",
        "s2": "P1_r15",
        "z": "P1_r15",
    },
    # --- Stany końcowe S1_rX - bilet: pływalnia z saunami 1h (12), reszta X ---
    "S1_r0": {
        "1": "S1_r0",
        "2": "S1_r0",
        "5": "S1_r0",
        "p": "S1_r0",
        "s": "S1_r0",
        "p2": "S1_r0",
        "s2": "S1_r0",
        "z": "S1_r0",
    },
    "S1_r1": {
        "1": "S1_r1",
        "2": "S1_r1",
        "5": "S1_r1",
        "p": "S1_r1",
        "s": "S1_r1",
        "p2": "S1_r1",
        "s2": "S1_r1",
        "z": "S1_r1",
    },
    "S1_r2": {
        "1": "S1_r2",
        "2": "S1_r2",
        "5": "S1_r2",
        "p": "S1_r2",
        "s": "S1_r2",
        "p2": "S1_r2",
        "s2": "S1_r2",
        "z": "S1_r2",
    },
    "S1_r3": {
        "1": "S1_r3",
        "2": "S1_r3",
        "5": "S1_r3",
        "p": "S1_r3",
        "s": "S1_r3",
        "p2": "S1_r3",
        "s2": "S1_r3",
        "z": "S1_r3",
    },
    "S1_r4": {
        "1": "S1_r4",
        "2": "S1_r4",
        "5": "S1_r4",
        "p": "S1_r4",
        "s": "S1_r4",
        "p2": "S1_r4",
        "s2": "S1_r4",
        "z": "S1_r4",
    },
    "S1_r5": {
        "1": "S1_r5",
        "2": "S1_r5",
        "5": "S1_r5",
        "p": "S1_r5",
        "s": "S1_r5",
        "p2": "S1_r5",
        "s2": "S1_r5",
        "z": "S1_r5",
    },
    "S1_r6": {
        "1": "S1_r6",
        "2": "S1_r6",
        "5": "S1_r6",
        "p": "S1_r6",
        "s": "S1_r6",
        "p2": "S1_r6",
        "s2": "S1_r6",
        "z": "S1_r6",
    },
    "S1_r7": {
        "1": "S1_r7",
        "2": "S1_r7",
        "5": "S1_r7",
        "p": "S1_r7",
        "s": "S1_r7",
        "p2": "S1_r7",
        "s2": "S1_r7",
        "z": "S1_r7",
    },
    "S1_r8": {
        "1": "S1_r8",
        "2": "S1_r8",
        "5": "S1_r8",
        "p": "S1_r8",
        "s": "S1_r8",
        "p2": "S1_r8",
        "s2": "S1_r8",
        "z": "S1_r8",
    },
    "S1_r9": {
        "1": "S1_r9",
        "2": "S1_r9",
        "5": "S1_r9",
        "p": "S1_r9",
        "s": "S1_r9",
        "p2": "S1_r9",
        "s2": "S1_r9",
        "z": "S1_r9",
    },
    "S1_r10": {
        "1": "S1_r10",
        "2": "S1_r10",
        "5": "S1_r10",
        "p": "S1_r10",
        "s": "S1_r10",
        "p2": "S1_r10",
        "s2": "S1_r10",
        "z": "S1_r10",
    },
    "S1_r11": {
        "1": "S1_r11",
        "2": "S1_r11",
        "5": "S1_r11",
        "p": "S1_r11",
        "s": "S1_r11",
        "p2": "S1_r11",
        "s2": "S1_r11",
        "z": "S1_r11",
    },
    "S1_r12": {
        "1": "S1_r12",
        "2": "S1_r12",
        "5": "S1_r12",
        "p": "S1_r12",
        "s": "S1_r12",
        "p2": "S1_r12",
        "s2": "S1_r12",
        "z": "S1_r12",
    },
    # --- Stany końcowe P2_rX - bilet: pływalnia 2h (15), reszta X ---
    "P2_r0": {
        "1": "P2_r0",
        "2": "P2_r0",
        "5": "P2_r0",
        "p": "P2_r0",
        "s": "P2_r0",
        "p2": "P2_r0",
        "s2": "P2_r0",
        "z": "P2_r0",
    },
    "P2_r1": {
        "1": "P2_r1",
        "2": "P2_r1",
        "5": "P2_r1",
        "p": "P2_r1",
        "s": "P2_r1",
        "p2": "P2_r1",
        "s2": "P2_r1",
        "z": "P2_r1",
    },
    "P2_r2": {
        "1": "P2_r2",
        "2": "P2_r2",
        "5": "P2_r2",
        "p": "P2_r2",
        "s": "P2_r2",
        "p2": "P2_r2",
        "s2": "P2_r2",
        "z": "P2_r2",
    },
    "P2_r3": {
        "1": "P2_r3",
        "2": "P2_r3",
        "5": "P2_r3",
        "p": "P2_r3",
        "s": "P2_r3",
        "p2": "P2_r3",
        "s2": "P2_r3",
        "z": "P2_r3",
    },
    "P2_r4": {
        "1": "P2_r4",
        "2": "P2_r4",
        "5": "P2_r4",
        "p": "P2_r4",
        "s": "P2_r4",
        "p2": "P2_r4",
        "s2": "P2_r4",
        "z": "P2_r4",
    },
    "P2_r5": {
        "1": "P2_r5",
        "2": "P2_r5",
        "5": "P2_r5",
        "p": "P2_r5",
        "s": "P2_r5",
        "p2": "P2_r5",
        "s2": "P2_r5",
        "z": "P2_r5",
    },
    "P2_r6": {
        "1": "P2_r6",
        "2": "P2_r6",
        "5": "P2_r6",
        "p": "P2_r6",
        "s": "P2_r6",
        "p2": "P2_r6",
        "s2": "P2_r6",
        "z": "P2_r6",
    },
    "P2_r7": {
        "1": "P2_r7",
        "2": "P2_r7",
        "5": "P2_r7",
        "p": "P2_r7",
        "s": "P2_r7",
        "p2": "P2_r7",
        "s2": "P2_r7",
        "z": "P2_r7",
    },
    "P2_r8": {
        "1": "P2_r8",
        "2": "P2_r8",
        "5": "P2_r8",
        "p": "P2_r8",
        "s": "P2_r8",
        "p2": "P2_r8",
        "s2": "P2_r8",
        "z": "P2_r8",
    },
    "P2_r9": {
        "1": "P2_r9",
        "2": "P2_r9",
        "5": "P2_r9",
        "p": "P2_r9",
        "s": "P2_r9",
        "p2": "P2_r9",
        "s2": "P2_r9",
        "z": "P2_r9",
    },
    # --- Stany końcowe S2_rX - bilet: pływalnia z saunami 2h (20), reszta X ---
    "S2_r0": {
        "1": "S2_r0",
        "2": "S2_r0",
        "5": "S2_r0",
        "p": "S2_r0",
        "s": "S2_r0",
        "p2": "S2_r0",
        "s2": "S2_r0",
        "z": "S2_r0",
    },
    "S2_r1": {
        "1": "S2_r1",
        "2": "S2_r1",
        "5": "S2_r1",
        "p": "S2_r1",
        "s": "S2_r1",
        "p2": "S2_r1",
        "s2": "S2_r1",
        "z": "S2_r1",
    },
    "S2_r2": {
        "1": "S2_r2",
        "2": "S2_r2",
        "5": "S2_r2",
        "p": "S2_r2",
        "s": "S2_r2",
        "p2": "S2_r2",
        "s2": "S2_r2",
        "z": "S2_r2",
    },
    "S2_r3": {
        "1": "S2_r3",
        "2": "S2_r3",
        "5": "S2_r3",
        "p": "S2_r3",
        "s": "S2_r3",
        "p2": "S2_r3",
        "s2": "S2_r3",
        "z": "S2_r3",
    },
    "S2_r4": {
        "1": "S2_r4",
        "2": "S2_r4",
        "5": "S2_r4",
        "p": "S2_r4",
        "s": "S2_r4",
        "p2": "S2_r4",
        "s2": "S2_r4",
        "z": "S2_r4",
    },
    # --- Stan końcowy qz - zwrot wszystkich wrzuconych monet ---
    "qz": {
        "1": "qz",
        "2": "qz",
        "5": "qz",
        "p": "qz",
        "s": "qz",
        "p2": "qz",
        "s2": "qz",
        "z": "qz",
    },
}


# =============================================================================
# 3. ATRYBUTY STANÓW
# =============================================================================
#
# Każdy stan ma krotkę atrybutów (suma, bilet, reszta):
#   * suma   - suma wrzuconych monet; zdefiniowana tylko dla q0..q24,
#   * bilet  - rodzaj wydanego biletu (tylko stany biletowe; dla qz opis
#              zwrotu),
#   * reszta - wartość wydawanej reszty (tylko stany biletowe).
# None oznacza "atrybut nie dotyczy tego stanu".
#
# To właśnie z tych atrybutów program odczytuje sumę wyświetlaną po każdym
# symbolu oraz resztę przy wydaniu biletu. Reszta jest NIEPOWTARZALNYM
# atrybutem stanu: np. stan S1_r2 zawsze oznacza "bilet s, reszta 2".
#
# Stan qz jest jeden, niezależnie od kwoty zwrotu,
# dlatego nie ma atrybutu sumy.
#
STATE_ATTRIBUTES = {
    #           (suma, bilet, reszta)
    # --- Stany sumy q0..q19 - automat przyjmuje monety (atrybut: suma) ---
    "q0": (0, None, None),
    "q1": (1, None, None),
    "q2": (2, None, None),
    "q3": (3, None, None),
    "q4": (4, None, None),
    "q5": (5, None, None),
    "q6": (6, None, None),
    "q7": (7, None, None),
    "q8": (8, None, None),
    "q9": (9, None, None),
    "q10": (10, None, None),
    "q11": (11, None, None),
    "q12": (12, None, None),
    "q13": (13, None, None),
    "q14": (14, None, None),
    "q15": (15, None, None),
    "q16": (16, None, None),
    "q17": (17, None, None),
    "q18": (18, None, None),
    "q19": (19, None, None),
    # --- Stany q20..q24 - suma >= 20: monety odrzucane (pętle w kolumnach 1, 2, 5) ---
    "q20": (20, None, None),
    "q21": (21, None, None),
    "q22": (22, None, None),
    "q23": (23, None, None),
    "q24": (24, None, None),
    # --- Stany końcowe P1_rX - bilet: pływalnia 1h (9), reszta X - wszystkie wejścia to pętle ---
    "P1_r0": (None, "Pływalnia 1h (9)", 0),
    "P1_r1": (None, "Pływalnia 1h (9)", 1),
    "P1_r2": (None, "Pływalnia 1h (9)", 2),
    "P1_r3": (None, "Pływalnia 1h (9)", 3),
    "P1_r4": (None, "Pływalnia 1h (9)", 4),
    "P1_r5": (None, "Pływalnia 1h (9)", 5),
    "P1_r6": (None, "Pływalnia 1h (9)", 6),
    "P1_r7": (None, "Pływalnia 1h (9)", 7),
    "P1_r8": (None, "Pływalnia 1h (9)", 8),
    "P1_r9": (None, "Pływalnia 1h (9)", 9),
    "P1_r10": (None, "Pływalnia 1h (9)", 10),
    "P1_r11": (None, "Pływalnia 1h (9)", 11),
    "P1_r12": (None, "Pływalnia 1h (9)", 12),
    "P1_r13": (None, "Pływalnia 1h (9)", 13),
    "P1_r14": (None, "Pływalnia 1h (9)", 14),
    "P1_r15": (None, "Pływalnia 1h (9)", 15),
    # --- Stany końcowe S1_rX - bilet: pływalnia z saunami 1h (12), reszta X ---
    "S1_r0": (None, "Pływalnia z saunami 1h (12)", 0),
    "S1_r1": (None, "Pływalnia z saunami 1h (12)", 1),
    "S1_r2": (None, "Pływalnia z saunami 1h (12)", 2),
    "S1_r3": (None, "Pływalnia z saunami 1h (12)", 3),
    "S1_r4": (None, "Pływalnia z saunami 1h (12)", 4),
    "S1_r5": (None, "Pływalnia z saunami 1h (12)", 5),
    "S1_r6": (None, "Pływalnia z saunami 1h (12)", 6),
    "S1_r7": (None, "Pływalnia z saunami 1h (12)", 7),
    "S1_r8": (None, "Pływalnia z saunami 1h (12)", 8),
    "S1_r9": (None, "Pływalnia z saunami 1h (12)", 9),
    "S1_r10": (None, "Pływalnia z saunami 1h (12)", 10),
    "S1_r11": (None, "Pływalnia z saunami 1h (12)", 11),
    "S1_r12": (None, "Pływalnia z saunami 1h (12)", 12),
    # --- Stany końcowe P2_rX - bilet: pływalnia 2h (15), reszta X ---
    "P2_r0": (None, "Pływalnia 2h (15)", 0),
    "P2_r1": (None, "Pływalnia 2h (15)", 1),
    "P2_r2": (None, "Pływalnia 2h (15)", 2),
    "P2_r3": (None, "Pływalnia 2h (15)", 3),
    "P2_r4": (None, "Pływalnia 2h (15)", 4),
    "P2_r5": (None, "Pływalnia 2h (15)", 5),
    "P2_r6": (None, "Pływalnia 2h (15)", 6),
    "P2_r7": (None, "Pływalnia 2h (15)", 7),
    "P2_r8": (None, "Pływalnia 2h (15)", 8),
    "P2_r9": (None, "Pływalnia 2h (15)", 9),
    # --- Stany końcowe S2_rX - bilet: pływalnia z saunami 2h (20), reszta X ---
    "S2_r0": (None, "Pływalnia z saunami 2h (20)", 0),
    "S2_r1": (None, "Pływalnia z saunami 2h (20)", 1),
    "S2_r2": (None, "Pływalnia z saunami 2h (20)", 2),
    "S2_r3": (None, "Pływalnia z saunami 2h (20)", 3),
    "S2_r4": (None, "Pływalnia z saunami 2h (20)", 4),
    # --- Stan końcowy qz - zwrot wszystkich wrzuconych monet ---
    "qz": (None, "— (zwrot monet)", None),
}

# Indeksy pól w krotce atrybutów (dla czytelności kodu poniżej).
SUM, TICKET, CHANGE = 0, 1, 2


# =============================================================================
# 4. FUNKCJA PRZEJŚCIA δ
# =============================================================================


def delta(state, symbol):
    """Funkcja przejścia δ(q, a) - JEDNO odczytanie komórki tablicy przejść.

    Algorytm:
      1. wybierz wiersz tablicy odpowiadający bieżącemu stanowi q,
      2. w tym wierszu wybierz kolumnę odpowiadającą symbolowi a,
      3. zapisany tam stan jest stanem następnym.
    Funkcja nie wykonuje żadnej arytmetyki ani warunków na sumie -
    cała logika automatu jest zapisana w tablicy TRANSITIONS.
    """
    return TRANSITIONS[state][symbol]


# =============================================================================
# 5. WYŚWIETLANIE STANU (odczyt atrybutów)
# =============================================================================


def describe_state(state):
    """Opis stanu na ekran: nazwa + suma (lub bilet i reszta) z atrybutów."""
    attributes = STATE_ATTRIBUTES[state]
    if attributes[SUM] is not None:
        return "stan %s, suma: %d" % (state, attributes[SUM])
    if attributes[CHANGE] is not None:
        return "stan %s (końcowy), bilet: %s, reszta: %d" % (
            state,
            attributes[TICKET],
            attributes[CHANGE],
        )
    return "stan %s (końcowy), zwrot monet" % state


def ignored_reason(symbol):
    """Wyjaśnienie, dlaczego wejście okazało się pętlą (stan bez zmian).

    O tym, CZY wejście jest ignorowane, decyduje wyłącznie tablica
    (δ(q, a) = q). Ta funkcja tylko dobiera tekst komunikatu do rodzaju
    symbolu.
    """
    if symbol in ("1", "2", "5"):
        return "moneta odrzucona (suma >= 20, automat nie przyjmuje monet)"
    if symbol == "z":
        return "brak monet do zwrotu"
    return "bilet za drogi - wybór zignorowany"


def describe_result(final_state, previous_state):
    """Wynik transakcji na podstawie stanu końcowego i jego atrybutów."""
    attributes = STATE_ATTRIBUTES[final_state]
    if final_state not in ACCEPTING_STATES:
        return (
            "automat nie zakończył transakcji (nie wybrano biletu); "
            "w automacie pozostaje suma %d" % attributes[SUM]
        )
    if final_state == "qz":
        # Kwota zwrotu = atrybut sumy stanu, z którego przeszliśmy do qz.
        refund = STATE_ATTRIBUTES[previous_state][SUM]
        return "zwrot wszystkich monet: %d" % refund
    return "wydano bilet: %s, reszta: %d" % (attributes[TICKET], attributes[CHANGE])


# =============================================================================
# 6. SYMULACJA DFA
# =============================================================================


def read_symbols(stream):
    """Generator symboli wejściowych z podanego strumienia (np. sys.stdin).

    Symbole mogą być rozdzielone spacjami i/lub nowymi liniami. Czytanie
    linia po linii działa zarówno na onecompiler.com (całe wejście podane
    z góry), jak i w terminalu (symbole wpisywane na bieżąco).
    Pusty napis z readline() oznacza koniec wejścia (EOF) - wtedy generator
    po prostu się kończy, bez wyjątku EOFError.
    """
    interactive = stream.isatty()
    while True:
        if interactive:
            print("> ", end="", flush=True)
        line = stream.readline()
        if line == "":  # EOF
            return
        for token in line.split():
            yield token


def run(symbols):
    """Symulacja DFA na ciągu symboli.

    Zaczynamy w START_STATE i dla każdego symbolu wykonujemy jedno przejście
    state = δ(state, symbol), dopisując nowy stan do ścieżki. Symulacja
    kończy się po wejściu w stan akceptujący albo gdy skończy się wejście.

    Zwraca krotkę (stan_końcowy, ścieżka, stan_poprzedni), gdzie
    stan_poprzedni jest potrzebny do odczytania kwoty zwrotu w qz.
    """
    state = START_STATE
    previous_state = None
    path = [state]  # lista kolejnych stanów, zaczyna się od q0
    step = 0

    print("Start: " + describe_state(state))

    for symbol in symbols:
        # Symbol spoza alfabetu Σ nie jest wejściem automatu - pomijamy go,
        # nie zmieniając stanu i nie dopisując niczego do ścieżki.
        if symbol not in SIGMA:
            print(
                "  ? '%s' nie należy do alfabetu %s - pominięto"
                % (symbol, " ".join(SIGMA))
            )
            continue

        step += 1
        previous_state = state
        state = delta(state, symbol)  # <-- jedyne miejsce przejścia
        path.append(state)

        line = "%3d. wejście %-2s  %6s -> %-6s | aktualnie: %s" % (
            step,
            symbol,
            previous_state,
            state,
            describe_state(state),
        )
        if state == previous_state:
            line += "  [ignorowane: %s]" % ignored_reason(symbol)
        print(line)

        if state in ACCEPTING_STATES:
            print("Osiągnięto stan końcowy - automat kończy działanie.")
            break

    return state, path, previous_state


def main():
    print("Automat biletowy aquaparku (DFA)")
    print("Wejścia: monety 1 2 5 | bilety p(9) s(12) p2(15) s2(20) | z = zwrot")
    print("Podaj symbole oddzielone spacjami, np.: 5 5 2 s")
    print("-" * 70)

    final_state, path, previous_state = run(read_symbols(sys.stdin))

    print("-" * 70)
    if len(path) == 1:
        print("Nie podano żadnego symbolu wejściowego.")
    print("Stan końcowy DFA: " + final_state)
    print("Wynik: " + describe_result(final_state, previous_state))
    print("Ścieżka stanów: " + " -> ".join(path))


if __name__ == "__main__":
    main()
