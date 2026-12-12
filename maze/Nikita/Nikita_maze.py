"""Nikitas labirintu risinātājs.

Programma pati atrod visas labirintu kartes (.txt) mapē maze/ un tās apakšmapēs,
atrisina tās ar četriem algoritmiem (BFS, DFS, A*, Greedy) un salīdzina soļu skaitu,
apskatīto šūnu skaitu un laiku. Logā redzams, kā izvēlētais algoritms meklē, un pēc tam
Pac-Man iziet atrasto ceļu. Viss vadāms ar peli: kartes izvēles logs ar visām kartēm,
faila atvēršana, algoritma pogas ar skaidrojumu, pauze un ātrums.

    python maze/Nikita/Nikita_maze.py                  # grafiskais logs
    python maze/Nikita/Nikita_maze.py --teksts         # salīdzinājuma tabula konsolē
    python maze/Nikita/Nikita_maze.py --karte maze_25x41.txt

Kartes formāts: # siena, atstarpe eja, A sākums, B mērķis.
Saprot arī X/1 sienai, ./0 ejai, S sākumam un E/G mērķim.
"""
import argparse
import heapq
import math
import statistics
import sys
import time
from collections import deque
from pathlib import Path

MAZE_DIR = Path(__file__).resolve().parents[1]

WALL_CHARS = set("#X1")
FREE_CHARS = set(" .0")
START_CHARS = set("AS")
GOAL_CHARS = set("BEG")

# Kaimiņi: augšup, pa labi, lejup, pa kreisi
MOVES = ((-1, 0), (0, 1), (1, 0), (0, -1))


# ---------------------------------------------------------------------------
# Kartes nolasīšana
# ---------------------------------------------------------------------------

class Maze:
    def __init__(self, name, walls, height, width, start, goal, notes):
        self.name = name
        self.walls = walls          # set ar (rinda, kolonna)
        self.height = height
        self.width = width
        self.start = start
        self.goal = goal
        self.notes = notes          # piezīmes par labojumiem (piem., papildinātas rindas)

    def is_free(self, cell):
        r, c = cell
        return 0 <= r < self.height and 0 <= c < self.width and cell not in self.walls

    def neighbors(self, cell):
        r, c = cell
        for dr, dc in MOVES:
            nxt = (r + dr, c + dc)
            if self.is_free(nxt):
                yield nxt


def parse_maze(text, name):
    """Pārvērš kartes tekstu par Maze. Ja karte nederīga, izmet ValueError ar iemeslu."""
    lines = text.replace("\t", "    ").splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    while lines and not lines[0].strip():
        lines.pop(0)
    if len(lines) < 3:
        raise ValueError("pārāk maz rindu")

    notes = []
    width = max(len(line) for line in lines)
    if any(len(line) != width for line in lines):
        # Teksta redaktori mēdz nodzēst atstarpes rindas beigās. Īsākās rindas papildina ar sienu.
        notes.append("rindas dažāda garuma, papildinātas ar sienu")

    walls, starts, goals = set(), [], []
    for r, line in enumerate(lines):
        for c in range(width):
            ch = line[c] if c < len(line) else "#"
            if ch in WALL_CHARS:
                walls.add((r, c))
            elif ch in FREE_CHARS:
                pass
            elif ch in START_CHARS:
                starts.append((r, c))
            elif ch in GOAL_CHARS:
                goals.append((r, c))
            else:
                raise ValueError(f"neatpazīts simbols {ch!r} ({r + 1}. rinda)")

    if len(starts) != 1:
        raise ValueError(f"jābūt tieši vienam sākumam A, atrasti {len(starts)}")
    if len(goals) != 1:
        raise ValueError(f"jābūt tieši vienam mērķim B, atrasti {len(goals)}")
    if not walls:
        raise ValueError("nav nevienas sienas, tas nav labirints")
    return Maze(name, walls, len(lines), width, starts[0], goals[0], notes)


def find_mazes(folder=MAZE_DIR):
    """Atrod visas derīgās kartes mapē maze/ un apakšmapēs. Atgriež (kartes, izlaistie)."""
    mazes, skipped = [], []
    for path in sorted(folder.rglob("*.txt")):
        if ".venv" in path.parts or path.name.lower().startswith("requirements"):
            continue
        rel = path.relative_to(folder).as_posix()
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            skipped.append((rel, "nav teksta fails UTF-8 kodējumā"))
            continue
        try:
            mazes.append(parse_maze(text, rel))
        except ValueError as exc:
            skipped.append((rel, str(exc)))
    mazes.sort(key=lambda m: (m.height * m.width, m.name))
    return mazes, skipped


# ---------------------------------------------------------------------------
# Algoritmi. Katrs atgriež (ceļš, apskatīto šūnu secība).
# Ceļš ir šūnu saraksts no A līdz B vai None, ja ceļa nav.
# ---------------------------------------------------------------------------

def build_path(parent, goal):
    if goal not in parent:
        return None
    path = [goal]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])
    return path[::-1]


def bfs(maze):
    """Plašumā: rinda (FIFO). Šūnas apskata pēc attāluma no sākuma, tāpēc ceļš ir īsākais."""
    parent = {maze.start: None}
    queue = deque([maze.start])
    order = []
    while queue:
        cell = queue.popleft()
        order.append(cell)
        if cell == maze.goal:
            break
        for nxt in maze.neighbors(cell):
            if nxt not in parent:
                parent[nxt] = cell
                queue.append(nxt)
    return build_path(parent, maze.goal), order


def dfs(maze):
    """Dziļumā: steks (LIFO). Iet pa vienu eju līdz galam, ceļš nav obligāti īsākais.
    Šūnu atzīmē kā apmeklētu, kad to izņem no steka, un tad pieraksta tās vecāku."""
    parent = {}
    stack = [(maze.start, None)]
    order = []
    while stack:
        cell, came_from = stack.pop()
        if cell in parent:
            continue
        parent[cell] = came_from
        order.append(cell)
        if cell == maze.goal:
            break
        for nxt in reversed(list(maze.neighbors(cell))):
            if nxt not in parent:
                stack.append((nxt, cell))
    return build_path(parent, maze.goal), order


def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(maze):
    """A*: izvēlas šūnu ar mazāko f = g + h, kur g ir noietais ceļš, h ir Manhetenas attālums
    līdz mērķim. h nekad nepārvērtē īsto attālumu, tāpēc ceļš ir īsākais."""
    goal = maze.goal
    g = {maze.start: 0}
    parent = {maze.start: None}
    heap = [(manhattan(maze.start, goal), 0, maze.start)]
    closed = set()
    order = []
    while heap:
        _, neg_g, cell = heapq.heappop(heap)
        if cell in closed:
            continue
        closed.add(cell)
        order.append(cell)
        if cell == goal:
            break
        for nxt in maze.neighbors(cell):
            new_g = g[cell] + 1
            if new_g < g.get(nxt, math.inf):
                g[nxt] = new_g
                parent[nxt] = cell
                # Vienādam f priekšroka dziļākai šūnai (lielākam g): mazāk apskatīto šūnu
                heapq.heappush(heap, (new_g + manhattan(nxt, goal), -new_g, nxt))
    return build_path(parent, goal), order


def greedy(maze):
    """Alkatīgā meklēšana: vienmēr iet uz šūnu, kas pēc Manhetenas attāluma ir vistuvāk mērķim.
    Bieži ātra, bet noieto ceļu neņem vērā, tāpēc ceļš var būt garāks."""
    goal = maze.goal
    parent = {maze.start: None}
    heap = [(manhattan(maze.start, goal), 0, maze.start)]
    counter = 0
    order = []
    while heap:
        _, _, cell = heapq.heappop(heap)
        order.append(cell)
        if cell == goal:
            break
        for nxt in maze.neighbors(cell):
            if nxt not in parent:
                parent[nxt] = cell
                counter += 1
                heapq.heappush(heap, (manhattan(nxt, goal), counter, nxt))
    return build_path(parent, goal), order


ALGORITHMS = [
    ("BFS", bfs, (80, 170, 255)),
    ("DFS", dfs, (255, 120, 90)),
    ("A*", astar, (120, 220, 120)),
    ("Greedy", greedy, (200, 130, 255)),
]


def measure(maze, func, repeats=None):
    """Mediānais izpildes laiks milisekundēs. Mediāna nav jutīga pret vienu lēnu mērījumu."""
    if repeats is None:
        repeats = 7 if maze.height * maze.width < 20000 else 3
    times = []
    for _ in range(repeats):
        started = time.perf_counter()
        func(maze)
        times.append((time.perf_counter() - started) * 1000)
    return statistics.median(times)


def compare(maze):
    """Salīdzinājuma tabulas rindas: nosaukums, soļi (vai None), apskatītās šūnas, laiks ms."""
    rows = []
    for name, func, _ in ALGORITHMS:
        path, order = func(maze)
        steps = len(path) - 1 if path else None
        rows.append((name, steps, len(order), measure(maze, func)))
    return rows


# ---------------------------------------------------------------------------
# Teksta režīms
# ---------------------------------------------------------------------------

def text_mode(mazes, skipped):
    print(f"Atrastas {len(mazes)} kartes mapē {MAZE_DIR.name}/\n")
    header = f"{'Karte':<34}{'Izmērs':>10}  " + "".join(f"{n:>22}" for n, _, _ in ALGORITHMS)
    print(header)
    print(f"{'':<34}{'':>10}  " + "".join(f"{'soļi / šūnas / ms':>22}" for _ in ALGORITHMS))
    print("-" * len(header))
    for maze in mazes:
        cells = []
        for name, steps, visited, ms in compare(maze):
            steps_text = "—" if steps is None else str(steps)
            cells.append(f"{steps_text} / {visited} / {ms:.2f}")
        size = f"{maze.height}x{maze.width}"
        print(f"{maze.name[:33]:<34}{size:>10}  " + "".join(f"{c:>22}" for c in cells))
        for note in maze.notes:
            print(f"    piezīme: {note}")
    if skipped:
        print("\nIzlaisti faili:")
        for name, reason in skipped:
            print(f"    {name}: {reason}")


# ---------------------------------------------------------------------------
# Grafiskais režīms (pygame). Viss vadāms ar peli: kartes izvēle, algoritms, ātrums.
# ---------------------------------------------------------------------------

BG = (12, 13, 20)
PANEL_BG = (22, 24, 34)
CARD_BG = (30, 33, 46)
BUTTON_BG = (44, 48, 66)
BUTTON_HOVER = (62, 68, 92)
FREE_COLOR = (6, 6, 12)
WALL_COLOR = (84, 90, 112)
TEXT = (230, 232, 240)
MUTED = (140, 146, 165)
PATH_COLOR = (255, 214, 0)
START_COLOR = (70, 220, 110)
GOAL_COLOR = (255, 70, 90)
ERROR_COLOR = (255, 120, 110)

# Algoritmu skaidrojumi panelī: nosaukums, apraksts vienkāršiem vārdiem, vai ceļš vienmēr īsākais
EXPLANATIONS = {
    "BFS": ("Meklēšana plašumā (Breadth-First Search)",
            "Kā ūdens, kas no A izplūst uz visām pusēm vienlaikus: vispirms apskata visas šūnas 1 soļa "
            "attālumā, tad 2 soļu, tad 3 utt. Gaidošās šūnas glabā rindā: kura pirmā ielikta, tā pirmā "
            "apskatīta. Kad ūdens aizplūst līdz B, ceļš noteikti ir īsākais, bet apskatīts ir daudz šūnu.",
            True),
    "DFS": ("Meklēšana dziļumā (Depth-First Search)",
            "Kā cilvēks labirintā, kurš iet pa vienu eju līdz galam. Ja tur strupceļš, viņš atgriežas "
            "līdz pēdējam krustojumam un mēģina citu eju. Gaidošās šūnas glabā kaudzē (stekā): pēdējā "
            "ieliktā tiek apskatīta pirmā. Atrod kādu ceļu, bet bieži ne īsāko.",
            False),
    "A*": ("A* („A zvaigzne”)",
           "Gudrā meklēšana. Katrai šūnai saskaita: cik soļu jau noiets no A + cik soļu vēl līdz B, ja "
           "sienu nebūtu. Vispirms apskata šūnu ar mazāko summu, tāpēc meklē B virzienā. Atrod īsāko "
           "ceļu, un parasti apskata mazāk šūnu nekā BFS.",
           True),
    "Greedy": ("Alkatīgā meklēšana (Greedy Best-First)",
               "Vienmēr iet uz šūnu, kas ir vistuvāk B, un neskatās, cik garš ceļš jau noiets. Ja B ir "
               "aiz sienas, tā ieskrien strupceļā un tikai tad meklē apkārt. Bieži ļoti ātra, bet ceļš "
               "var būt garāks par īsāko.",
               False),
}

SPEEDS = (("Lēni", 0.25), ("Normāli", 1.0), ("Ātri", 4.0), ("Uzreiz", 10000.0))


def wrap_text(font, text, width):
    """Sadala tekstu rindās, kas ietilpst platumā `width` pikseļos."""
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if font.size(test)[0] <= width:
            line = test
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def maze_surface(maze, cell):
    """Kartes attēls: katra šūna `cell` × `cell` pikseļi."""
    import pygame
    surface = pygame.Surface((maze.width * cell, maze.height * cell))
    surface.fill(FREE_COLOR)
    for r, c in maze.walls:
        surface.fill(WALL_COLOR, (c * cell, r * cell, cell, cell))
    return surface


class Run:
    """Viena algoritma animācija: meklēšana, atrastais ceļš un Pac-Man, kas to iziet."""

    def __init__(self, maze, algo_index, rect):
        import pygame
        self.maze = maze
        self.name, func, self.color = ALGORITHMS[algo_index]
        self.path, self.order = func(maze)
        self.rect = rect
        self.cs = max(1, min(rect.width // maze.width, rect.height // maze.height))
        w, h = maze.width * self.cs, maze.height * self.cs
        # Lielas kartes zīmē pa 1–2 pikseļiem šūnai un tad izstiepj līdz laukuma izmēram
        self.scale = min(rect.width / w, rect.height / h)
        if self.scale < 1.2:
            self.scale = 1.0
        self.view_size = (int(w * self.scale), int(h * self.scale))
        self.origin = (rect.x + (rect.width - self.view_size[0]) // 2,
                       rect.y + (rect.height - self.view_size[1]) // 2)
        self.surface = maze_surface(maze, self.cs)
        self.shown = 0          # cik apskatītās šūnas jau uzzīmētas
        self.path_shown = 0     # cik ceļa šūnas jau uzzīmētas
        self.pac = 0.0          # Pac-Man pozīcija ceļā (indekss ar daļu)
        self._mark(maze.start, START_COLOR)
        self._mark(maze.goal, GOAL_COLOR)
        self.pygame = pygame

    def _mark(self, cell, color, small=False):
        r, c = cell
        cs = self.cs
        if small and cs >= 5:
            d = max(2, cs // 3)
            self.surface.fill(color, (c * cs + (cs - d) // 2, r * cs + (cs - d) // 2, d, d))
        else:
            self.surface.fill(color, (c * cs, r * cs, cs, cs))

    def phase(self):
        if self.shown < len(self.order):
            return "meklē"
        if self.path and self.path_shown < len(self.path):
            return "ceļš"
        if self.path and self.pac < len(self.path) - 1:
            return "iet"
        return "gatavs"

    def update(self, budget, speed):
        """budget — cik apskatītās šūnas uzzīmēt šajā kadrā."""
        n = len(self.order)
        while budget > 0 and self.shown < n:
            cell = self.order[self.shown]
            if cell not in (self.maze.start, self.maze.goal):
                t = self.shown / max(1, n - 1)  # krāsa kļūst tumšāka ar laiku
                k = 0.75 - 0.45 * t
                self._mark(cell, tuple(int(v * k) for v in self.color))
            self.shown += 1
            budget -= 1
        if self.shown < n or not self.path:
            return
        path_budget = max(1, round(len(self.path) / 40 * min(speed, 50)))
        while path_budget > 0 and self.path_shown < len(self.path):
            cell = self.path[self.path_shown]
            if cell not in (self.maze.start, self.maze.goal):
                self._mark(cell, PATH_COLOR, small=True)
            self.path_shown += 1
            path_budget -= 1
        if self.path_shown >= len(self.path):
            step = max(0.25, len(self.path) / 240) * min(speed, 4)
            self.pac = min(len(self.path) - 1, self.pac + step)

    def draw(self, screen, fonts, frame):
        pygame = self.pygame
        if self.scale == 1.0:
            screen.blit(self.surface, self.origin)
        else:
            screen.blit(pygame.transform.scale(self.surface, self.view_size), self.origin)
        if self.path and self.path_shown >= len(self.path):
            self._draw_pacman(screen, frame)
        if self.phase() == "gatavs" and not self.path:
            msg = fonts["mid"].render("Ceļš no A līdz B nav atrasts", True, GOAL_COLOR)
            screen.blit(msg, msg.get_rect(center=self.rect.center))

    def _draw_pacman(self, screen, frame):
        pygame = self.pygame
        i = int(self.pac)
        frac = self.pac - i
        (r1, c1) = self.path[i]
        (r2, c2) = self.path[min(i + 1, len(self.path) - 1)]
        r = r1 + (r2 - r1) * frac
        c = c1 + (c2 - c1) * frac
        cs = self.cs * self.scale
        x = self.origin[0] + c * cs + cs / 2
        y = self.origin[1] + r * cs + cs / 2
        radius = max(4, cs * 0.9)
        angle = math.atan2(r2 - r1, c2 - c1) if (r2, c2) != (r1, c1) else 0.0
        mouth = 0.15 + 0.5 * abs(math.sin(frame * 0.25))
        points = [(x, y)]
        steps = 24
        for k in range(steps + 1):
            a = angle + mouth + (2 * math.pi - 2 * mouth) * k / steps
            points.append((x + radius * math.cos(a), y + radius * math.sin(a)))
        pygame.draw.polygon(screen, PATH_COLOR, points)


class App:
    def __init__(self, mazes, skipped, start_index=0, show_picker=True):
        import pygame
        pygame.init()
        pygame.display.set_caption("Nikitas labirints: BFS, DFS, A*, Greedy")
        info = pygame.display.Info()
        screen_w = info.current_w if info.current_w > 0 else 1920
        screen_h = info.current_h if info.current_h > 0 else 1080
        self.width = min(1400, screen_w - 40)
        self.height = min(860, screen_h - 90)
        self.panel_w = 440
        self.screen = pygame.display.set_mode((self.width, self.height))
        self.clock = pygame.time.Clock()
        self.fonts = {
            "big": pygame.font.SysFont("segoeui,arial", 24, bold=True),
            "mid": pygame.font.SysFont("segoeui,arial", 18, bold=True),
            "small": pygame.font.SysFont("segoeui,arial", 15),
            "button": pygame.font.SysFont("segoeui,arial", 16, bold=True),
            "mono": pygame.font.SysFont("consolas,couriernew", 15),
        }
        self.pygame = pygame
        self.mazes, self.skipped = mazes, skipped
        self.index = start_index
        self.algo = 0
        self.paused = False
        self.speed = 1.0
        self.frame = 0
        self.table = []
        self.buttons = []           # (taisnstūris, darbība) — tiek pārzīmētas katrā kadrā
        self.message = None         # (teksts, krāsa) — piemēram, kļūda, atverot failu
        self.picker = show_picker   # kartes izvēles logs
        self.picker_scroll = 0
        self.thumbs = {}
        self.load()

    # ---------- stāvoklis ----------
    def area(self):
        return self.pygame.Rect(10, 10, self.width - self.panel_w - 20, self.height - 20)

    def load(self, remeasure=True):
        maze = self.mazes[self.index]
        self.run = Run(maze, self.algo, self.area())
        self.paused = False
        if remeasure:
            self.table = compare(maze)

    def select_maze(self, index):
        self.index = index
        self.picker = False
        self.message = None
        self.load()

    def select_algo(self, index):
        self.algo = index
        self.load(remeasure=False)

    def open_file(self):
        """Standarta Windows logs faila izvēlei. Izvēlēto karti pievieno sarakstam."""
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        name = filedialog.askopenfilename(parent=root, title="Izvēlies labirinta failu", initialdir=MAZE_DIR,
                                          filetypes=[("Labirints", "*.txt"), ("Visi faili", "*.*")])
        root.destroy()
        if not name:
            return
        path = Path(name).resolve()
        try:
            label = path.relative_to(MAZE_DIR).as_posix()
        except ValueError:
            label = path.name
        try:
            maze = parse_maze(path.read_text(encoding="utf-8-sig"), label)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            self.message = (f"Neizdevās atvērt {path.name}: {exc}", ERROR_COLOR)
            return
        for i, existing in enumerate(self.mazes):
            if existing.name == label:
                self.mazes[i] = maze
                self.select_maze(i)
                break
        else:
            self.mazes.append(maze)
            self.select_maze(len(self.mazes) - 1)
        self.message = (f"Atvērts fails {path.name}", START_COLOR)

    # ---------- notikumi ----------
    def click(self, pos):
        for rect, action in reversed(self.buttons):
            if rect.collidepoint(pos):
                action()
                return

    def handle_key(self, key):
        pygame = self.pygame
        if key == pygame.K_ESCAPE:
            if self.picker:
                self.picker = False
                return True
            return False
        if self.picker:
            return True
        if key == pygame.K_RIGHT:
            self.select_maze((self.index + 1) % len(self.mazes))
        elif key == pygame.K_LEFT:
            self.select_maze((self.index - 1) % len(self.mazes))
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
            self.select_algo(key - pygame.K_1)
        elif key == pygame.K_SPACE:
            self.paused = not self.paused
        elif key == pygame.K_r:
            self.load(remeasure=False)
        return True

    def run_loop(self):
        pygame = self.pygame
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    running = self.handle_key(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(event.pos)
                elif event.type == pygame.MOUSEWHEEL and self.picker:
                    self.picker_scroll = max(0, self.picker_scroll - event.y * 60)
            if not self.paused and not self.picker:
                self.frame += 1
                # Meklēšanas animācija ilgst ~4 s neatkarīgi no kartes izmēra (ātrumā „Normāli”)
                budget = max(1, round(len(self.run.order) / 240 * self.speed))
                self.run.update(budget, self.speed)
            self.draw()
            self.clock.tick(60)
        pygame.quit()

    # ---------- zīmēšana ----------
    def text(self, font, s, pos, color=TEXT):
        surf = self.fonts[font].render(s, True, color)
        self.screen.blit(surf, pos)
        return surf.get_height()

    def button(self, label, rect, action, active=False, color=None):
        """Uzzīmē pogu un atceras, ko darīt, ja uz tās noklikšķina."""
        pygame = self.pygame
        rect = pygame.Rect(rect)
        hover = rect.collidepoint(pygame.mouse.get_pos())
        if active:
            bg = color or (90, 110, 200)
        else:
            bg = BUTTON_HOVER if hover else BUTTON_BG
        pygame.draw.rect(self.screen, bg, rect, border_radius=7)
        if active:
            pygame.draw.rect(self.screen, TEXT, rect, 2, border_radius=7)
        surf = self.fonts["button"].render(label, True, (15, 15, 22) if active else TEXT)
        self.screen.blit(surf, surf.get_rect(center=rect.center))
        self.buttons.append((rect, action))

    def draw(self):
        pygame = self.pygame
        self.buttons = []
        self.screen.fill(BG)
        self.run.draw(self.screen, self.fonts, self.frame)
        self.draw_panel()
        if self.picker:
            self.draw_picker()
        pygame.display.flip()

    def draw_panel(self):
        pygame = self.pygame
        x0 = self.width - self.panel_w
        pygame.draw.rect(self.screen, PANEL_BG, (x0, 0, self.panel_w, self.height))
        x, y = x0 + 18, 12
        inner = self.panel_w - 36
        maze = self.mazes[self.index]

        # 1. Karte
        y += self.text("big", "1. Karte", (x, y)) + 2
        y += self.text("small", f"{maze.name}  ({maze.height} × {maze.width})", (x, y), MUTED) + 6
        half = (inner - 10) // 2
        self.button("Izvēlēties karti", (x, y, half, 36), self.open_picker)
        self.button("Atvērt failu…", (x + half + 10, y, half, 36), self.open_file)
        y += 44
        for note in maze.notes:
            y += self.text("small", f"Piezīme: {note}", (x, y), (230, 180, 90))
        if self.message:
            for line in wrap_text(self.fonts["small"], self.message[0], inner):
                y += self.text("small", line, (x, y), self.message[1])
        y += 8

        # 2. Algoritms
        y += self.text("big", "2. Algoritms", (x, y)) + 6
        w = (inner - 3 * 8) // 4
        for i, (name, _, color) in enumerate(ALGORITHMS):
            self.button(name, (x + i * (w + 8), y, w, 36), lambda i=i: self.select_algo(i),
                        active=(i == self.algo), color=color)
        y += 44
        name, _, color = ALGORITHMS[self.algo]
        title, description, shortest = EXPLANATIONS[name]
        box_top = y
        y += 8
        y += self.text("mid", title, (x + 10, y), color) + 2
        for line in wrap_text(self.fonts["small"], description, inner - 20):
            y += self.text("small", line, (x + 10, y))
        verdict = "Ceļš vienmēr īsākais." if shortest else "Ceļš ne vienmēr ir īsākais."
        y += self.text("small", verdict, (x + 10, y), START_COLOR if shortest else (240, 170, 80)) + 8
        pygame.draw.rect(self.screen, color, (x, box_top, inner, y - box_top), 1, border_radius=6)
        y += 10

        # 3. Animācija
        y += self.text("big", "3. Animācija", (x, y)) + 6
        third = (inner - 2 * 8) // 3
        self.button("Turpināt" if self.paused else "Pauze", (x, y, third, 34), self.toggle_pause)
        self.button("No sākuma", (x + third + 8, y, third, 34), lambda: self.load(remeasure=False))
        self.button("Mērīt vēlreiz", (x + 2 * (third + 8), y, third, 34), lambda: self.load(remeasure=True))
        y += 40
        w = (inner - 3 * 8) // 4
        for i, (label, value) in enumerate(SPEEDS):
            self.button(label, (x + i * (w + 8), y, w, 30), lambda v=value: self.set_speed(v),
                        active=(self.speed == value), color=(200, 200, 215))
        y += 38
        y += self.text("small", self.status(), (x, y), PATH_COLOR if self.run.phase() != "meklē" else TEXT) + 10

        # 4. Salīdzinājums
        y += self.text("big", "Visu 4 salīdzinājums", (x, y)) + 2
        y += self.text("mono", f"{'':8}{'soļi':>6}{'šūnas':>9}{'laiks':>11}", (x, y), MUTED) + 2
        best_steps = min((s for _, s, _, _ in self.table if s is not None), default=None)
        for i, (name, steps, visited, ms) in enumerate(self.table):
            if i == self.algo:
                pygame.draw.rect(self.screen, CARD_BG, (x - 4, y - 1, inner + 8, 20))
            steps_text = "—" if steps is None else str(steps)
            mark = " *" if steps is not None and steps == best_steps else ""
            line = f"{name:<8}{steps_text:>6}{visited:>9}{ms:>8.2f} ms{mark}"
            y += self.text("mono", line, (x, y), ALGORITHMS[i][2]) + 2
        for line in ("soļi — atrastā ceļa garums (* — īsākais);",
                     "šūnas — cik šūnas algoritms apskatīja, līdz atrada B;",
                     "laiks — mediāna no vairākiem mērījumiem."):
            y += self.text("small", line, (x, y), MUTED)
        y += 8

        # Krāsas
        legend = ((START_COLOR, "A — sākums"), (GOAL_COLOR, "B — mērķis"), (WALL_COLOR, "siena"),
                  (PATH_COLOR, "atrastais ceļš"), (ALGORITHMS[self.algo][2], "apskatītās šūnas"))
        for k, (col, label) in enumerate(legend):
            lx = x + (k % 2) * (inner // 2)
            ly = y + (k // 2) * 20
            if ly + 20 > self.height:
                break
            pygame.draw.rect(self.screen, col, (lx, ly + 4, 14, 14))
            self.text("small", label, (lx + 20, ly))

    def status(self):
        run = self.run
        phase = run.phase()
        if self.paused:
            return "Pauze. Spied „Turpināt”."
        if phase == "meklē":
            return f"Meklē: apskatītas {run.shown} no {len(run.order)} šūnām"
        if phase == "ceļš":
            return "B atrasts! Zīmē ceļu atpakaļ līdz A"
        if phase == "iet":
            return f"Pac-Man iet pa atrasto ceļu ({len(run.path) - 1} soļi)"
        if not run.path:
            return "Gatavs: ceļa nav"
        return f"Gatavs: ceļš {len(run.path) - 1} soļi, apskatītas {len(run.order)} šūnas"

    def toggle_pause(self):
        self.paused = not self.paused

    def set_speed(self, value):
        self.speed = value

    def open_picker(self):
        self.picker = True
        self.picker_scroll = 0

    def thumbnail(self, maze, size):
        key = (maze.name, size)
        if key not in self.thumbs:
            surface = maze_surface(maze, 2)
            surface.fill(START_COLOR, (maze.start[1] * 2, maze.start[0] * 2, 2, 2))
            surface.fill(GOAL_COLOR, (maze.goal[1] * 2, maze.goal[0] * 2, 2, 2))
            k = min(size[0] / surface.get_width(), size[1] / surface.get_height())
            new = (max(1, int(surface.get_width() * k)), max(1, int(surface.get_height() * k)))
            scale = self.pygame.transform.scale if k >= 1 else self.pygame.transform.smoothscale
            self.thumbs[key] = scale(surface, new)  # mazas kartes palielina bez izpludināšanas
        return self.thumbs[key]

    def draw_picker(self):
        """Logs ar visām atrastajām kartēm: noklikšķini uz kartes, lai to atvērtu."""
        pygame = self.pygame
        shade = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 190))
        self.screen.blit(shade, (0, 0))
        win = pygame.Rect(30, 25, self.width - 60, self.height - 50)
        pygame.draw.rect(self.screen, PANEL_BG, win, border_radius=12)
        pygame.draw.rect(self.screen, (70, 76, 100), win, 1, border_radius=12)
        self.buttons = []   # kamēr logs atvērts, darbojas tikai tā pogas
        self.text("big", f"Izvēlies karti ({len(self.mazes)} atrastas mapē maze/)", (win.x + 24, win.y + 16))
        self.text("small", "Noklikšķini uz kartes. Zaļš punkts — A (sākums), sarkans — B (mērķis).",
                  (win.x + 24, win.y + 50), MUTED)
        self.button("Atvērt failu…", (win.right - 330, win.y + 16, 160, 36), self.open_file)
        self.button("Aizvērt", (win.right - 160, win.y + 16, 136, 36), self.close_picker)

        card_w, card_h, gap = 250, 210, 18
        grid = pygame.Rect(win.x + 24, win.y + 84, win.width - 48, win.height - 100)
        cols = max(1, (grid.width + gap) // (card_w + gap))
        rows = (len(self.mazes) + cols - 1) // cols
        max_scroll = max(0, rows * (card_h + gap) - grid.height)
        self.picker_scroll = min(self.picker_scroll, max_scroll)
        self.screen.set_clip(grid)
        for i, maze in enumerate(self.mazes):
            cx = grid.x + (i % cols) * (card_w + gap)
            cy = grid.y + (i // cols) * (card_h + gap) - self.picker_scroll
            rect = pygame.Rect(cx, cy, card_w, card_h)
            if rect.bottom < grid.top or rect.top > grid.bottom:
                continue
            hover = rect.collidepoint(pygame.mouse.get_pos()) and grid.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, BUTTON_HOVER if hover else CARD_BG, rect, border_radius=10)
            if i == self.index:
                pygame.draw.rect(self.screen, PATH_COLOR, rect, 2, border_radius=10)
            thumb = self.thumbnail(maze, (card_w - 24, card_h - 70))
            self.screen.blit(thumb, thumb.get_rect(center=(rect.centerx, rect.y + 12 + (card_h - 70) // 2)))
            name = maze.name if self.fonts["small"].size(maze.name)[0] < card_w - 20 else "…" + maze.name[-26:]
            self.text("small", name, (rect.x + 12, rect.bottom - 50))
            self.text("small", f"{maze.height} × {maze.width}", (rect.x + 12, rect.bottom - 30), MUTED)
            if grid.colliderect(rect):
                self.buttons.append((rect.clip(grid), lambda i=i: self.select_maze(i)))
        self.screen.set_clip(None)
        if max_scroll:
            self.text("small", "Ritini ar peles ritenīti, lai redzētu visas kartes.",
                      (win.x + 24, win.bottom - 22), MUTED)

    def close_picker(self):
        self.picker = False


def main():
    parser = argparse.ArgumentParser(description="Labirintu risinātājs: BFS, DFS, A*, Greedy")
    parser.add_argument("--teksts", action="store_true", help="tikai salīdzinājuma tabula konsolē")
    parser.add_argument("--karte", help="faila nosaukums, ar kuru sākt (piem., maze_25x41.txt)")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt ā, ē, ņ

    mazes, skipped = find_mazes()
    if not mazes:
        print(f"Mapē {MAZE_DIR} nav nevienas derīgas kartes.")
        return
    if args.teksts:
        text_mode(mazes, skipped)
        return

    print(f"Atrastas {len(mazes)} kartes:")
    for maze in mazes:
        print(f"    {maze.name} ({maze.height}x{maze.width})")
    for name, reason in skipped:
        print(f"    izlaists {name}: {reason}")
    start, show_picker = 0, True
    if args.karte:
        matches = [i for i, m in enumerate(mazes) if Path(m.name).name == args.karte or m.name == args.karte]
        if matches:
            start, show_picker = matches[0], False
        else:
            print(f"Karte {args.karte} nav atrasta, izvēlies to logā.")
    App(mazes, skipped, start, show_picker).run_loop()


if __name__ == "__main__":
    main()
