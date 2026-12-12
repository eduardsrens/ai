"""Nikitas bots: 5 pēc kārtas 15 × 15 laukumā ar Swap2 atklātni.

Kā bots domā (get_move):
  1. Ja var uzvarēt ar vienu gājienu, uzvar.
  2. Ja pretinieks nākamajā gājienā var uzvarēt, bloķē.
  3. Ja var izveidot atvērto četrinieku vai dubulto četrinieku, to dara (tas uzvar).
  4. Meklē VCF: uzvaru ar nepārtrauktiem četriniekiem (katrs četrinieks pretiniekam
     liek bloķēt vienā konkrētā rūtiņā).
  5. Ja pretiniekam ir atvērtais trijnieks vai cits spēcīgs draudi, izvēlas gājienu,
     pēc kura pretinieka draudi ir vismazākie.
  6. Citādi novērtē katru rūtiņu (uzbrukums + aizsardzība) un labākos kandidātus
     pārbauda vienu pretinieka atbildi dziļāk.

Rūtiņas novērtējums: katrā no 4 virzieniem nolasa līniju (5 rūtiņas uz katru pusi)
un nosaka figūru: pieci, atvērtais četrinieks, četrinieks, atvērtais trijnieks,
slēgtais trijnieks. Līniju klasifikācija tiek kešota.
"""
import time

BOT_NAME = "Nikita Threats"

SIZE = 15
EMPTY, OWN, BLOCK = 0, 1, 2
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))
TIME_BUDGET = 0.28  # sekundes vienam gājienam; noteikumu limits 1 s, mērķis — zem 0,5 s

# Līnijas figūras
NONE, THREE, OPEN_THREE, FOUR, OPEN_FOUR, FIVE = 0, 1, 2, 3, 4, 5

# Draudu līmeņi visai rūtiņai (pēc 4 virzienu figūrām)
LVL_NONE, LVL_THREE, LVL_OPEN3, LVL_FOUR, LVL_33, LVL_43, LVL_WIN4, LVL_FIVE = range(8)

WINDOW_WEIGHT = (1, 8, 40, 160, 0)   # 5 rūtiņu logs ar 0..4 savām figūrām un bez pretinieka
SHAPE_SCORE = {NONE: 0, THREE: 300, OPEN_THREE: 2500, FOUR: 3000, OPEN_FOUR: 10**6, FIVE: 10**8}
LEVEL_BONUS = {LVL_33: 60_000, LVL_43: 300_000, LVL_WIN4: 10**6, LVL_FIVE: 10**8}

_shape_cache = {}


# ---------------------------------------------------------------------------
# Līnijas klasifikācija
# ---------------------------------------------------------------------------

def _five_cells(line):
    """Tukšās rūtiņas, kas kopā ar centru (indekss 5) dotu piecus pēc kārtas.
    Atgriež (vai_jau_ir_pieci, kopa ar rūtiņām)."""
    cells = set()
    for start in range(1, 6):          # visi 5 garie logi, kuros ir centrs
        window = line[start:start + 5]
        if BLOCK in window:
            continue
        own = window.count(OWN)
        if own == 5:
            return True, cells
        if own == 4:
            cells.add(start + window.index(EMPTY))
    return False, cells


def classify(key):
    """key — 10 vērtības (5 pa kreisi, 5 pa labi) ap centru, kurā ir sava figūra."""
    shape = _shape_cache.get(key)
    if shape is not None:
        return shape
    line = list(key[:5]) + [OWN] + list(key[5:])
    five, cells = _five_cells(line)
    if five:
        shape = FIVE
    elif len(cells) >= 2:
        shape = OPEN_FOUR      # divas dažādas uzvaras rūtiņas: pretinieks nevar bloķēt abas
    elif len(cells) == 1:
        shape = FOUR
    else:
        shape = NONE
        for i in range(11):
            if line[i] != EMPTY:
                continue
            line[i] = OWN
            five2, cells2 = _five_cells(line)
            line[i] = EMPTY
            if len(cells2) >= 2:
                shape = OPEN_THREE
                break
            if len(cells2) == 1:
                shape = THREE
    _shape_cache[key] = shape
    return shape


def _line_key(grid, r, c, dr, dc, p):
    key = []
    for k in (-5, -4, -3, -2, -1, 1, 2, 3, 4, 5):
        rr, cc = r + dr * k, c + dc * k
        if 0 <= rr < SIZE and 0 <= cc < SIZE:
            v = grid[rr][cc]
            key.append(EMPTY if v == 0 else (OWN if v == p else BLOCK))
        else:
            key.append(BLOCK)
    return tuple(key)


_window_cache = {}


def _windows_score(key):
    """Visi 5 rūtiņu logi ar centru: ja logā nav pretinieka, pieskaita svaru pēc savu figūru skaita."""
    score = _window_cache.get(key)
    if score is not None:
        return score
    score = 0
    for start in range(1, 6):
        own = 0
        for i in range(start, start + 5):
            if i == 5:
                continue
            v = key[i if i < 5 else i - 1]
            if v == BLOCK:
                own = -1
                break
            if v == OWN:
                own += 1
        if own >= 0:
            score += WINDOW_WEIGHT[own]
    _window_cache[key] = score
    return score


def cell_eval(grid, r, c, p):
    """Rūtiņas (r, c) vērtība spēlētājam p: (draudu līmenis, punkti)."""
    shapes = []
    score = 0
    for dr, dc in DIRECTIONS:
        key = _line_key(grid, r, c, dr, dc, p)
        shape = classify(key)
        shapes.append(shape)
        score += SHAPE_SCORE[shape] + _windows_score(key)
    level = _level(shapes)
    return level, score + LEVEL_BONUS.get(level, 0)


def _level(shapes):
    if FIVE in shapes:
        return LVL_FIVE
    fours = shapes.count(FOUR)
    open3 = shapes.count(OPEN_THREE)
    if OPEN_FOUR in shapes or fours >= 2:
        return LVL_WIN4
    if fours and open3:
        return LVL_43
    if open3 >= 2:
        return LVL_33
    if fours:
        return LVL_FOUR
    if open3:
        return LVL_OPEN3
    if THREE in shapes:
        return LVL_THREE
    return LVL_NONE


# ---------------------------------------------------------------------------
# Palīgfunkcijas
# ---------------------------------------------------------------------------

def _to_grid(board, player):
    """1 — mana figūra, 2 — pretinieka, 0 — tukšs."""
    return [[0 if v == "_" else (1 if v == player else 2) for v in row] for row in board]


def _candidates(grid, radius=2):
    cells = set()
    for r in range(SIZE):
        row = grid[r]
        for c in range(SIZE):
            if row[c]:
                for rr in range(max(0, r - radius), min(SIZE, r + radius + 1)):
                    for cc in range(max(0, c - radius), min(SIZE, c + radius + 1)):
                        if grid[rr][cc] == 0:
                            cells.add((rr, cc))
    return sorted(cells)


def _five_cell_after(grid, r, c, p):
    """Pēc figūras (r, c) — tukšā rūtiņa, kas spēlētājam p dotu piecus (vai None)."""
    for dr, dc in DIRECTIONS:
        for k in range(-4, 5):
            rr, cc = r + dr * k, c + dc * k
            if 0 <= rr < SIZE and 0 <= cc < SIZE and grid[rr][cc] == 0:
                grid[rr][cc] = p
                five = classify(_line_key(grid, rr, cc, dr, dc, p)) == FIVE
                grid[rr][cc] = 0
                if five:
                    return rr, cc
    return None


class _Timeout(Exception):
    pass


def _vcf(grid, me, opp, depth, deadline, seen):
    """Uzvara ar nepārtrauktiem četriniekiem. Atgriež pirmo gājienu vai None."""
    if time.perf_counter() > deadline:
        raise _Timeout
    key = tuple(map(tuple, grid))
    if key in seen:
        return None
    seen.add(key)
    fours = []
    for r, c in _candidates(grid, 2):
        level, score = cell_eval(grid, r, c, me)
        if level in (LVL_FIVE, LVL_WIN4):
            return (r, c)
        if level in (LVL_FOUR, LVL_43):
            fours.append((score, r, c))
    if depth == 0:
        return None
    fours.sort(reverse=True)
    for _, r, c in fours[:8]:
        grid[r][c] = me
        block = _five_cell_after(grid, r, c, me)
        ok = False
        if block is not None:
            br, bc = block
            # Ja pretinieka bloķējošais gājiens viņam pašam dod četrinieku, VCF šeit pārtrūkst
            opp_level, _ = cell_eval(grid, br, bc, opp)
            if opp_level < LVL_FOUR:
                grid[br][bc] = opp
                ok = _vcf(grid, me, opp, depth - 1, deadline, seen) is not None
                grid[br][bc] = 0
        grid[r][c] = 0
        if ok:
            return (r, c)
    return None


def _evaluate_all(grid, cells, me, opp):
    att = {m: cell_eval(grid, m[0], m[1], me) for m in cells}
    dfn = {m: cell_eval(grid, m[0], m[1], opp) for m in cells}
    return att, dfn


def _max_threat(grid, p, cells):
    """Spēlētāja p spēcīgākais gājiens: (līmenis, punkti)."""
    best = (LVL_NONE, 0)
    for r, c in cells:
        if grid[r][c] == 0:
            v = cell_eval(grid, r, c, p)
            if v > best:
                best = v
    return best


def _neighborhood(cells, extra):
    out = set(cells)
    r, c = extra
    for rr in range(max(0, r - 2), min(SIZE, r + 3)):
        for cc in range(max(0, c - 2), min(SIZE, c + 3)):
            out.add((rr, cc))
    return out


# ---------------------------------------------------------------------------
# Galvenā funkcija
# ---------------------------------------------------------------------------

def _choose(grid, budget):
    started = time.perf_counter()
    deadline = started + budget
    me, opp = 1, 2
    cells = _candidates(grid)
    if not cells:
        return (SIZE // 2, SIZE // 2)
    att, dfn = _evaluate_all(grid, cells, me, opp)

    def combined(m):
        return att[m][1] + 0.9 * dfn[m][1]

    # 1. Uzvara
    wins = [m for m in cells if att[m][0] == LVL_FIVE]
    if wins:
        return wins[0]
    # 2. Pretinieka pieci jābloķē
    blocks = [m for m in cells if dfn[m][0] == LVL_FIVE]
    if blocks:
        return max(blocks, key=combined)
    # 3. Atvērtais vai dubultais četrinieks uzvar
    strong = [m for m in cells if att[m][0] == LVL_WIN4]
    if strong:
        return max(strong, key=combined)
    # 4. VCF
    try:
        move = _vcf([row[:] for row in grid], me, opp, 6, started + budget * 0.4, set())
        if move:
            return move
    except _Timeout:
        pass
    # 4-3 uzvar nākamajā gājienā, ja pretiniekam nav četrinieka (to jau pārbaudījām)
    four_three = [m for m in cells if att[m][0] == LVL_43]
    if four_three:
        return max(four_three, key=combined)

    # 5. Kandidāti: labākie pēc kopvērtējuma. Ja pretiniekam ir atvērtais trijnieks, 4-3 vai 3-3,
    #    pievieno arī visas aizsardzības rūtiņas un savus četriniekus (pretuzbrukums).
    ranked = sorted(cells, key=combined, reverse=True)
    opp_best = max(dfn[m][0] for m in cells)
    pool = ranked[:10]
    if opp_best >= LVL_WIN4 or opp_best in (LVL_43, LVL_33):
        pool += [m for m in cells if dfn[m][0] >= LVL_OPEN3 or att[m][0] >= LVL_FOUR]
    pool = sorted(set(pool), key=combined, reverse=True)[:18]

    # 6. Katram kandidātam pārbauda pretinieka labāko atbildi un manu nākamo iespēju
    scored = []
    for m in pool:
        if time.perf_counter() > deadline - budget * 0.3:
            break
        grid[m[0]][m[1]] = me
        near = _neighborhood(cells, m)
        near.discard(m)
        opp_reply = _max_threat(grid, opp, near)
        my_next = _max_threat(grid, me, near)
        grid[m[0]][m[1]] = 0
        penalty = 0
        if att[m][0] < LVL_FOUR:  # mans četrinieks liek pretiniekam bloķēt, tad viņa draudi pagaidām nestrādā
            if opp_reply[0] >= LVL_WIN4:
                penalty = 4 * 10**7    # pretinieks izveidos atvērto četrinieku
            elif opp_reply[0] in (LVL_43, LVL_33) and my_next[0] < LVL_FOUR:
                penalty = 2 * 10**7    # pretinieks izveidos 4-3 vai 3-3
        scored.append((combined(m) + 0.25 * my_next[1] - 0.35 * opp_reply[1] - penalty, m))
    if not scored:
        return ranked[0]
    scored.sort(reverse=True)

    # 7. Labākajiem gājieniem pārbauda, vai pēc tiem pretiniekam ir VCF; tādus izlaiž
    for _, m in scored[:6]:
        if time.perf_counter() > deadline:
            break
        if att[m][0] >= LVL_FOUR:
            return m
        test = [row[:] for row in grid]
        test[m[0]][m[1]] = me
        try:
            opp_win = _vcf(test, opp, me, 5, min(deadline, time.perf_counter() + budget * 0.12), set())
        except _Timeout:
            opp_win = None
        if not opp_win:
            return m
    return scored[0][1]


def get_move(board, player):
    grid = _to_grid(board, player)
    r, c = _choose(grid, TIME_BUDGET)
    if board[r][c] != "_":  # drošība: nekad neatgriež aizņemtu rūtiņu
        for rr in range(SIZE):
            for cc in range(SIZE):
                if board[rr][cc] == "_":
                    return (rr, cc)
    return (r, c)


# ---------------------------------------------------------------------------
# Swap2
# ---------------------------------------------------------------------------

def _static_value(grid, p):
    """Visi 5 rūtiņu logi, kuros ir tikai p figūras: jo vairāk figūru, jo vērtīgāk."""
    weights = (0, 1, 10, 100, 1000, 100000)
    q = 3 - p
    total = 0
    for r in range(SIZE):
        for c in range(SIZE):
            for dr, dc in DIRECTIONS:
                er, ec = r + 4 * dr, c + 4 * dc
                if not (0 <= er < SIZE and 0 <= ec < SIZE):
                    continue
                own = 0
                for k in range(5):
                    v = grid[r + k * dr][c + k * dc]
                    if v == q:
                        own = -1
                        break
                    if v == p:
                        own += 1
                if own > 0:
                    total += weights[own]
    return total


def _o_advantage(board):
    """Cik labi ir spēlēt ar O, ja O tagad izdara gājienu (Swap2 pēc atklātnes gājiens ir O)."""
    grid = _to_grid(board, "O")         # 1 = O, 2 = X
    r, c = _choose(grid, 0.12)
    grid[r][c] = 1
    return _static_value(grid, 1) - _static_value(grid, 2)


def swap2_propose(board):
    # Divi X pa diagonāli ar atstarpi un O blakus: X nav pārāk spēcīgs, O ir gājiens.
    return [(7, 7, "X"), (8, 8, "O"), (7, 9, "X")]


def swap2_respond(board):
    adv = _o_advantage(board)
    if adv > 15:
        return {"action": "TAKE_O"}
    if adv < -15:
        return {"action": "TAKE_X"}
    # Gandrīz vienlīdzīgi: pieliek vēl X un O tā, lai pozīcija paliktu līdzsvarota,
    # un krāsu izvēlas pretinieks.
    grid = _to_grid(board, "X")
    cells = _candidates(grid, 1)
    x_cell = min(cells, key=lambda m: cell_eval(grid, m[0], m[1], 1)[1])
    grid[x_cell[0]][x_cell[1]] = 1
    o_cell = max((m for m in cells if m != x_cell), key=lambda m: cell_eval(grid, m[0], m[1], 2)[1])
    return {"action": "PLACE_TWO", "moves": [(x_cell[0], x_cell[1], "X"), (o_cell[0], o_cell[1], "O")]}


def swap2_final_choice(board):
    return "O" if _o_advantage(board) >= 0 else "X"


# ---------------------------------------------------------------------------
# Pārbaude: python tic-tac-toe/Nikita/bot.py
# Izspēlē partijas pret testa botiem un parāda rezultātu un lēnāko gājienu.
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    from pathlib import Path

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    import main as tournament

    games = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    bots = {b["id"]: b for b in tournament.load_all_bots()}
    me = bots[Path(__file__).resolve().parent.name]
    opponents = [b for b in bots.values() if b["id"].startswith("Test")]
    slowest = []

    def timing(bot_id, elapsed):
        if bot_id == me["id"]:
            slowest.append(elapsed)

    for opp in opponents:
        score = 0.0
        for g in range(games):
            p1, p2 = (me, opp) if g % 2 == 0 else (opp, me)
            winner, reason = tournament.play_match(p1, p2, on_timing=timing)
            score += 1 if winner == me["id"] else 0.5 if winner == "DRAW" else 0
            who = "uzvara" if winner == me["id"] else "neizšķirts" if winner == "DRAW" else "zaudējums"
            print(f"  pret {opp['name']}: {who} — {reason}", flush=True)
        print(f"{opp['name']}: {score}/{games}", flush=True)
    if slowest:
        print(f"Gājieni: {len(slowest)}, lēnākais {max(slowest):.3f} s, "
              f"virs 0,5 s: {sum(t > 0.5 for t in slowest)}")
