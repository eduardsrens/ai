"""Blackjack bots: pamatstratēģija + Hi-Lo kāršu skaitīšana.

Likme aug, kad patiesais skaits (true count) ir pozitīvs, un dažos gadījumos
pamatstratēģiju maina pēc skaita (indeksu spēles). Tikai standarta bibliotēka.
"""

BOT_NAME = "NikitaHiLo"

MIN_BET = 10
MAX_BET = 200
DEFAULT_DECKS = 4  # turnīra noklusējums; pēc place_bet datiem to precizē

# Kavu skaits pašreizējā kurpē. place_bet to aprēķina no history un decks_remaining,
# decide_action to izmanto, jo tam decks_remaining netiek padots.
_shoe_decks = DEFAULT_DECKS

# Hi-Lo: 2–6 = +1, 7–9 = 0, T–A = −1
HI_LO = {"2": 1, "3": 1, "4": 1, "5": 1, "6": 1,
         "7": 0, "8": 0, "9": 0,
         "T": -1, "J": -1, "Q": -1, "K": -1, "A": -1}


def card_points(card):
    rank = card[:-1]
    if rank == "A":
        return 11
    if rank in ("T", "J", "Q", "K"):
        return 10
    return int(rank)


def hand_total(hand):
    """Atgriež (punkti, vai_mīkstā). Mīkstā = dūzis vēl tiek skaitīts kā 11."""
    total = sum(card_points(c) for c in hand)
    aces = sum(1 for c in hand if c[:-1] == "A")
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, aces > 0


def running_count(history):
    return sum(HI_LO.get(card[:-1], 0) for card in history)


def true_count(history, decks_left):
    """Tekošais skaits, dalīts ar atlikušo kavu skaitu (ne mazāk par pusi kavas)."""
    return running_count(history) / max(decks_left, 0.5)


# ---------------------------------------------------------------------------
# Likme
# ---------------------------------------------------------------------------

def bet_units(tc):
    """Cik vienību (10 žetonu) likt pie dotā patiesā skaita."""
    if tc < 1:
        return 1
    if tc < 2:
        return 2
    if tc < 3:
        return 4
    if tc < 4:
        return 6
    return 8


def place_bet(bankroll, history, decks_remaining):
    global _shoe_decks
    # Visas izdalītās kārtis pēc partijas ir atklātas, tāpēc kurpe = redzētās + atlikušās.
    total_decks = round((len(history) + decks_remaining * 52) / 52)
    if total_decks >= 1:
        _shoe_decks = total_decks

    tc = true_count(history, decks_remaining)
    bet = MIN_BET * bet_units(tc)
    # Nerisko vairāk par 1/10 no žetoniem, lai sliktā sērija neizsistu no turnīra.
    bet = min(bet, max(MIN_BET, bankroll // 10))
    return int(max(MIN_BET, min(bet, MAX_BET, bankroll)))


# ---------------------------------------------------------------------------
# Pamatstratēģija: 4 kavas, dīleris stāv uz mīkstā 17, dubultot pēc dalīšanas drīkst.
# Šajā turnīrā dīleris Blackjack pārbauda tikai beigās, un tas paņem arī dubultotās
# un dalītās likmes, tāpēc pret 10 un dūzi nedubulto un nedala astotniekus.
# Kolonnas: dīlera kārts 2 3 4 5 6 7 8 9 T A
# H = ņemt, S = stāvēt, D = dubultot (ja nevar — ņemt), Ds = dubultot (ja nevar — stāvēt),
# P = dalīt
# ---------------------------------------------------------------------------
DEALER_INDEX = {2: 0, 3: 1, 4: 2, 5: 3, 6: 4, 7: 5, 8: 6, 9: 7, 10: 8, 11: 9}

HARD = {
    8:  "H H H H H H H H H H",
    9:  "H D D D D H H H H H",
    10: "D D D D D D D D H H",
    11: "D D D D D D D D H H",
    12: "H H S S S H H H H H",
    13: "S S S S S H H H H H",
    14: "S S S S S H H H H H",
    15: "S S S S S H H H H H",
    16: "S S S S S H H H H H",
}

SOFT = {  # mīkstās summas (dūzis + ...)
    13: "H H H D D H H H H H",   # A,2
    14: "H H H D D H H H H H",   # A,3
    15: "H H D D D H H H H H",   # A,4
    16: "H H D D D H H H H H",   # A,5
    17: "H D D D D H H H H H",   # A,6
    18: "S Ds Ds Ds Ds S S H H H",  # A,7
}

PAIRS = {  # pāra vienas kārts punkti
    2:  "P P P P P P H H H H",
    3:  "P P P P P P H H H H",
    4:  "H H H P P H H H H H",
    6:  "P P P P P H H H H H",
    7:  "P P P P P P H H H H",
    8:  "P P P P P P P P H H",
    9:  "P P P P P S P P S S",
    11: "P P P P P P P P P H",
}

for _table in (HARD, SOFT, PAIRS):
    for _key, _row in _table.items():
        _table[_key] = _row.split()

# Indeksu spēles: (summa, dīlera kārts) -> (slieksnis, darbība, ja TC >= slieksnis)
HARD_DEVIATIONS = {
    (16, 10): (0, "S"),
    (15, 10): (4, "S"),
    (16, 9): (5, "S"),
    (12, 3): (2, "S"),
    (12, 2): (3, "S"),
    (9, 2): (1, "D"),
    (9, 7): (3, "D"),
}
# Ja TC ir ZEM sliekšņa, pamatstratēģijas "S" kļūst par "H"
HARD_HIT_BELOW = {
    (12, 4): 0,
    (12, 5): -2,
    (12, 6): -1,
    (13, 2): -1,
    (13, 3): -2,
}


def basic_action(total, soft, pair_rank_points, dealer, can_split):
    col = DEALER_INDEX[dealer]
    if can_split and pair_rank_points in PAIRS:
        if PAIRS[pair_rank_points][col] == "P":
            return "P"
    if soft and total in SOFT:
        return SOFT[total][col]
    if soft:
        return "S" if total >= 19 else "H"
    if total <= 8:
        return "H"
    if total >= 17:
        return "S"
    return HARD[total][col]


def decide_action(hand, dealer_upcard, history, can_double, can_split):
    total, soft = hand_total(hand)
    if total >= 21:
        return "STAND"
    dealer = card_points(dealer_upcard)

    pair_points = None
    if len(hand) == 2 and card_points(hand[0]) == card_points(hand[1]):
        pair_points = card_points(hand[0])

    decks_left = max(_shoe_decks - len(history) / 52, 0.5)
    tc = true_count(history, decks_left)

    # Desmitnieku pāris parasti stāv; pie ļoti augsta skaita to dala pret 5 un 6.
    if can_split and pair_points == 10 and ((dealer == 5 and tc >= 5) or (dealer == 6 and tc >= 4)):
        return "SPLIT"

    action = basic_action(total, soft, pair_points, dealer, can_split)

    if not soft and action != "P":
        key = (total, dealer)
        if key in HARD_DEVIATIONS:
            threshold, alt = HARD_DEVIATIONS[key]
            if tc >= threshold:
                action = alt
        if key in HARD_HIT_BELOW and tc < HARD_HIT_BELOW[key]:
            action = "H"

    if action == "P":
        return "SPLIT"
    if action == "D":
        return "DOUBLE" if can_double else "HIT"
    if action == "Ds":
        return "DOUBLE" if can_double else "STAND"
    if action == "S":
        return "STAND"
    return "HIT"


# ---------------------------------------------------------------------------
# Pārbaude: python blackjack/Nikita/bot.py
# Izspēlē daudz partiju pret dīleri ar turnīra noteikumiem un mēra laiku.
# ---------------------------------------------------------------------------

def _simulate(rounds=200_000, decks=4, seed=42):
    import random
    import time

    rng = random.Random(seed)
    ranks = "23456789TJQKA"

    def new_shoe():
        shoe = [r + s for r in ranks for s in "HDCS"] * decks
        rng.shuffle(shoe)
        return shoe

    shoe, history = new_shoe(), []
    staked = won = 0.0
    slowest = 0.0
    legal_errors = 0

    def draw(visible=True):
        card = shoe.pop()
        if visible:
            history.append(card)
        return card

    for _ in range(rounds):
        if len(shoe) < decks * 52 * 0.25:
            shoe, history = new_shoe(), []
        t = time.perf_counter()
        bet = place_bet(1000, history, len(shoe) / 52)
        slowest = max(slowest, time.perf_counter() - t)
        if not (MIN_BET <= bet <= MAX_BET):
            legal_errors += 1
        hands = [{"cards": [draw(), None], "bet": bet, "split": False}]
        dealer = [draw()]
        hands[0]["cards"][1] = draw()
        dealer.append(draw(visible=False))

        i = 0
        while i < len(hands):
            h = hands[i]
            natural = not h["split"] and hand_total(h["cards"])[0] == 21
            while not natural:
                cards = h["cards"]
                if hand_total(cards)[0] >= 21:
                    break
                can_double = len(cards) == 2
                can_split = (len(cards) == 2 and not h["split"]
                             and card_points(cards[0]) == card_points(cards[1]))
                t = time.perf_counter()
                act = decide_action(list(cards), dealer[0], list(history), can_double, can_split)
                slowest = max(slowest, time.perf_counter() - t)
                if act not in ("HIT", "STAND", "DOUBLE", "SPLIT") or \
                        (act == "DOUBLE" and not can_double) or (act == "SPLIT" and not can_split):
                    legal_errors += 1
                    break
                if act == "STAND":
                    break
                if act == "HIT":
                    cards.append(draw())
                elif act == "DOUBLE":
                    h["bet"] *= 2
                    cards.append(draw())
                    break
                else:  # SPLIT
                    a, b = cards
                    h["cards"], h["split"] = [a, draw()], True
                    hands.insert(i + 1, {"cards": [b, draw()], "bet": h["bet"], "split": True})
                    if a[:-1] == "A":
                        break
            if h["split"] and h["cards"][0][:-1] == "A" and i + 1 < len(hands):
                i += 1  # dalītiem dūžiem otrā roka arī beidzas uzreiz
            i += 1

        history.append(dealer[1])
        while hand_total(dealer)[0] < 17:
            dealer.append(draw())
        d_total = hand_total(dealer)[0]
        d_nat = len(dealer) == 2 and d_total == 21
        for h in hands:
            total = hand_total(h["cards"])[0]
            nat = not h["split"] and len(h["cards"]) == 2 and total == 21
            staked += h["bet"]
            if total > 21:
                won -= h["bet"]
            elif nat and d_nat:
                pass
            elif nat:
                won += 1.5 * h["bet"]
            elif d_nat:
                won -= h["bet"]
            elif d_total > 21 or total > d_total:
                won += h["bet"]
            elif total < d_total:
                won -= h["bet"]

    print(f"Partijas: {rounds}")
    print(f"Rezultāts uz 1 likto žetonu: {won / staked:+.4f}")
    print(f"Vidēji uz partiju: {won / rounds:+.3f} žetoni")
    print(f"Lēnākais izsaukums: {slowest * 1000:.3f} ms")
    print(f"Nelegālas atbildes: {legal_errors}")


if __name__ == "__main__":
    import sys
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt ā, ē, ž
    _simulate()
