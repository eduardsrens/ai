"""
Conway's Game of Life in Python + pygame.

Modes:
  1. Sandbox - draw cells in any color, erase them, stamp famous shapes
     and press Play to watch the colony live. Newborn cells inherit the
     color of their parents.
  2. Colony Battle - our own mode: two players (or a player vs the computer)
     secretly place their cells on their half of the board with a limited
     budget. Then Life runs: a newborn cell takes the color of the majority
     of its three parents. After 500 generations the bigger colony wins.

Run:  python game_of_life.py
"""

import json
import os
import random
import sys
from collections import Counter

import pygame

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------
WIDTH, HEIGHT = 1280, 800
PANEL_W = 300
CELL = 10
COLS = (WIDTH - PANEL_W) // CELL   # 98 cells across
ROWS = HEIGHT // CELL              # 80 cells down
BOARD_W = COLS * CELL
FPS = 60

BG = (14, 16, 22)
GRID_BG = (20, 23, 31)
GRID_LINE = (31, 35, 46)
PANEL_BG = (26, 29, 39)
CARD_BG = (30, 34, 46)
TEXT = (228, 231, 238)
MUTED = (140, 146, 162)
BTN = (44, 49, 64)
BTN_HOVER = (62, 69, 90)
BTN_ON = (52, 98, 156)
GREEN = (100, 225, 110)

PALETTE = [
    (255, 255, 255), (255, 82, 82), (255, 160, 60), (255, 225, 70),
    (100, 225, 110), (60, 210, 200), (80, 150, 255), (170, 105, 255),
    (255, 105, 200), (160, 120, 85), (130, 135, 150),
]
RAINBOW = len(PALETTE)  # index of the "rainbow" brush (random color)

SPEEDS = [1, 2, 4, 8, 12, 20, 30, 60]  # generations per second

TEAM_COLORS = [(255, 84, 84), (70, 150, 255)]
TEAM_NAMES = ["Red", "Blue"]
# Placement zones: [x0, x1). There is a neutral strip in the middle.
ZONES = [(0, COLS // 2 - 3), (COLS // 2 + 3, COLS)]

SAVE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saves")
SAVE_FILE = os.path.join(SAVE_DIR, "sandbox.json")

NEIGH = [(-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]


# ----------------------------------------------------------------------------
# Shapes
# ----------------------------------------------------------------------------
def parse(rows):
    return [(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == "O"]


PATTERNS = {
    "Glider": parse([".O.", "..O", "OOO"]),
    "Spaceship": parse(["O..O.", "....O", "O...O", ".OOOO"]),
    "Blinker": parse(["OOO"]),
    "Block": parse(["OO", "OO"]),
    "R-pentomino": parse([".OO", "OO.", ".O."]),
    "Acorn": parse([".O.....", "...O...", "OO..OOO"]),
    "Diehard": parse(["......O.", "OO......", ".O...OOO"]),
    "Pulsar": parse([
        "..OOO...OOO..",
        ".............",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        "..OOO...OOO..",
        ".............",
        "..OOO...OOO..",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        ".............",
        "..OOO...OOO..",
    ]),
    "Glider Gun": parse([
        "........................O...........",
        "......................O.O...........",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO..............",
        "OO........O...O.OO....O.O...........",
        "..........O.....O.......O...........",
        "...........O...O....................",
        "............OO......................",
    ]),
}
TOOLS = ["Brush"] + list(PATTERNS.keys())


def pat_size(cells):
    return max(x for x, _ in cells) + 1, max(y for _, y in cells) + 1


def rotate(cells):
    """Rotate 90 degrees clockwise."""
    _, h = pat_size(cells)
    return [(h - 1 - y, x) for x, y in cells]


def mirror(cells):
    """Flip left to right."""
    w, _ = pat_size(cells)
    return [(w - 1 - x, y) for x, y in cells]


def flip_v(cells):
    """Flip top to bottom."""
    _, h = pat_size(cells)
    return [(x, h - 1 - y) for x, y in cells]


def transform(cells, rot, flip):
    if flip:
        cells = mirror(cells)
    for _ in range(rot % 4):
        cells = rotate(cells)
    return cells


def line_cells(a, b):
    """All cells on the segment from a to b (Bresenham) so drawn lines have no gaps."""
    x0, y0 = a
    x1, y1 = b
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        yield x0, y0
        if x0 == x1 and y0 == y1:
            return
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


# ----------------------------------------------------------------------------
# Newborn colors
# ----------------------------------------------------------------------------
def mix_colors(colors):
    n = len(colors)
    return (sum(c[0] for c in colors) // n,
            sum(c[1] for c in colors) // n,
            sum(c[2] for c in colors) // n)


def dominant_color(colors):
    cnt = Counter(colors)
    best = max(cnt.values())
    return random.choice([c for c, k in cnt.items() if k == best])


# ----------------------------------------------------------------------------
# Life engine
# ----------------------------------------------------------------------------
class Life:
    """Live cells are kept in a dict {(x, y): (r, g, b)}; only live cells are processed."""

    def __init__(self, cols=COLS, rows=ROWS, wrap=True):
        self.cols, self.rows = cols, rows
        self.wrap = wrap
        self.cells = {}

    def step(self, color_fn):
        """Advance one generation (rules B3/S23)."""
        cells, cols, rows, wrap = self.cells, self.cols, self.rows, self.wrap
        counts = {}
        for (x, y) in cells:
            for dx, dy in NEIGH:
                nx, ny = x + dx, y + dy
                if wrap:
                    nx %= cols
                    ny %= rows
                elif nx < 0 or ny < 0 or nx >= cols or ny >= rows:
                    continue
                k = (nx, ny)
                counts[k] = counts.get(k, 0) + 1

        new = {}
        for k, n in counts.items():
            if k in cells:
                if n == 2 or n == 3:          # survival
                    new[k] = cells[k]
            elif n == 3:                      # birth
                new[k] = color_fn(self._parents(cells, k))
        self.cells = new

    def _parents(self, cells, k):
        x, y = k
        out = []
        for dx, dy in NEIGH:
            nx, ny = x + dx, y + dy
            if self.wrap:
                nx %= self.cols
                ny %= self.rows
            c = cells.get((nx, ny))
            if c is not None:
                out.append(c)
        return out


# ----------------------------------------------------------------------------
# UI helpers
# ----------------------------------------------------------------------------
def key_of(e):
    """Key name by physical key, so shortcuts work with any keyboard layout."""
    sc = getattr(e, "scancode", None)
    if sc is not None:
        if 4 <= sc <= 29:
            return chr(ord("a") + sc - 4)
        if 30 <= sc <= 39:
            return "1234567890"[sc - 30]
        if sc == 45:
            return "-"
        if sc == 46:
            return "="
    name = pygame.key.name(e.key)
    return {"keypad +": "=", "keypad -": "-", "enter": "return", "+": "="}.get(name, name)


class Button:
    def __init__(self, rect, label, action, active=None):
        self.rect = pygame.Rect(rect)
        self.label = label        # a string or a function returning a string
        self.action = action
        self.active = active      # function -> bool ("on" highlight)

    def draw(self, surf, font):
        on = self.active() if self.active else False
        hover = self.rect.collidepoint(pygame.mouse.get_pos())
        color = BTN_ON if on else (BTN_HOVER if hover else BTN)
        pygame.draw.rect(surf, color, self.rect, border_radius=7)
        label = self.label() if callable(self.label) else self.label
        t = font.render(label, True, TEXT)
        surf.blit(t, t.get_rect(center=self.rect.center))

    def click(self, pos):
        if self.rect.collidepoint(pos):
            self.action()
            return True
        return False


def text(surf, font, s, pos, color=TEXT, center=False):
    t = font.render(s, True, color)
    r = t.get_rect(center=pos) if center else t.get_rect(topleft=pos)
    surf.blit(t, r)
    return r


def draw_board(surf, app, cells, show_grid):
    surf.blit(app.grid_surf if show_grid else app.plain_surf, (0, 0))
    s = CELL - 1
    for (x, y), c in cells.items():
        surf.fill(c, (x * CELL, y * CELL, s, s))


def draw_preview(surf, cells, origin, color, wrap):
    ghost = pygame.Surface((CELL - 1, CELL - 1))
    ghost.fill(color)
    ghost.set_alpha(140)
    ox, oy = origin
    for x, y in cells:
        nx, ny = ox + x, oy + y
        if wrap:
            nx %= COLS
            ny %= ROWS
        if 0 <= nx < COLS and 0 <= ny < ROWS:
            surf.blit(ghost, (nx * CELL, ny * CELL))


def draw_toast(surf, app, toast):
    if toast[1] <= 0:
        return
    f = app.fonts["btn"]
    t = f.render(toast[0], True, TEXT)
    r = t.get_rect(center=(BOARD_W // 2, HEIGHT - 40)).inflate(28, 14)
    pygame.draw.rect(surf, (40, 45, 60), r, border_radius=10)
    surf.blit(t, t.get_rect(center=r.center))


def mouse_cell(pos):
    x, y = pos
    return min(max(x // CELL, 0), COLS - 1), min(max(y // CELL, 0), ROWS - 1)


# ----------------------------------------------------------------------------
# Main menu
# ----------------------------------------------------------------------------
class Menu:
    def __init__(self, app):
        self.app = app
        self.cols, self.rows = WIDTH // CELL, HEIGHT // CELL
        self.life = Life(self.cols, self.rows, wrap=True)
        self.seed(0.18)
        self.acc = 0.0
        x, w = WIDTH // 2 - 190, 380
        self.buttons = [
            Button((x, 345, w, 48), "Sandbox", lambda: app.go(Sandbox(app))),
            Button((x, 403, w, 48), "Colony Battle: 2 Players", lambda: app.go(Battle(app, vs_bot=False))),
            Button((x, 461, w, 48), "Colony Battle: vs Computer", lambda: app.go(Battle(app, vs_bot=True))),
            Button((x, 519, w, 48), "How to Play", lambda: app.go(HowToPlay(app))),
            Button((x, 577, w, 48), "Quit", app.quit),
        ]

    def seed(self, density):
        colors = random.sample(PALETTE[1:10], 4)
        for x in range(self.cols):
            for y in range(self.rows):
                if random.random() < density:
                    self.life.cells[(x, y)] = random.choice(colors)

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.buttons:
                if b.click(e.pos):
                    return
        if e.type == pygame.KEYDOWN and key_of(e) == "escape":
            self.app.quit()

    def update(self, dt):
        self.acc += dt
        if self.acc >= 1 / 12:
            self.acc = 0
            self.life.step(dominant_color)
            if len(self.life.cells) < 600:
                self.seed(0.05)

    def draw(self, s):
        s.fill(BG)
        for (x, y), c in self.life.cells.items():
            s.fill(c, (x * CELL, y * CELL, CELL - 1, CELL - 1))
        s.blit(self.app.dim, (0, 0))
        card = pygame.Surface((760, 540), pygame.SRCALPHA)
        pygame.draw.rect(card, (14, 16, 22, 215), card.get_rect(), border_radius=18)
        s.blit(card, (WIDTH // 2 - 380, 120))
        f = self.app.fonts
        text(s, f["title"], "GAME OF LIFE", (WIDTH // 2, 200), center=True)
        text(s, f["mid"], "Conway's Game of Life, with colors and a colony battle mode",
             (WIDTH // 2, 272), MUTED, center=True)
        for b in self.buttons:
            b.draw(s, f["btn"])
        text(s, f["small"], "Esc: quit", (WIDTH // 2, HEIGHT - 30), MUTED, center=True)


# ----------------------------------------------------------------------------
# How to Play
# ----------------------------------------------------------------------------
class HowToPlay:
    TABS = ["The Rules", "Sandbox", "Colony Battle"]

    # Examples for the rules page: (title, neighbors, center alive before, center alive after, caption)
    EXAMPLES = [
        ("Birth", [(1, 1), (3, 1), (2, 3)], False, True,
         ["An empty cell with exactly", "3 neighbors comes to life."]),
        ("Survival", [(1, 2), (3, 2)], True, True,
         ["A live cell with 2 or 3", "neighbors stays alive."]),
        ("Loneliness", [(1, 1)], True, False,
         ["A live cell with 0 or 1", "neighbors dies."]),
        ("Overcrowding", [(1, 1), (2, 1), (3, 1), (1, 3)], True, False,
         ["A live cell with 4 or more", "neighbors dies."]),
    ]

    SANDBOX_HELP = [
        ("Draw and erase", "Left mouse button draws cells, right mouse button erases them. "
                           "The mouse wheel changes the brush size."),
        ("Colors", "Pick a brush color in the palette or with keys 1-0. "
                   "The striped square paints every cell in a random color."),
        ("Shapes", "Switch the tool (Tab or the < > buttons) to stamp a famous shape: "
                   "a glider, a spaceship, a pulsar, a glider gun and more. "
                   "Q / E or the mouse wheel rotate the shape, F flips it."),
        ("Play", "Space starts and pauses the game, N makes one step. "
                 "+ / - change the speed. R fills the board randomly, C clears it."),
        ("Newborn color", "A new cell is born from 3 neighbors. 'Mix' blends their colors "
                          "(red + blue = purple). 'Majority' gives it the color that most "
                          "of the 3 parents have. Key M switches."),
        ("Edges", "'Wrap': a shape leaving one edge comes back from the opposite edge. "
                  "'Wall': cells stop at the edge. Key W switches."),
        ("Save", "S saves the board, L loads it back. G shows or hides the grid."),
    ]

    BATTLE_HELP = [
        ("1. Secret setup", "Red places cells on the left half, Blue on the right half. "
                            "Each side has 70 cells to spend. The opponent's setup is hidden."),
        ("2. Shapes cost cells", "You can place single cells or whole shapes. A shape costs as many "
                                 "cells as it has: a glider costs 5, a glider gun 36."),
        ("3. The battle", "Press Done. The game of Life runs for 500 generations with the usual rules."),
        ("4. Capturing", "A new cell takes the color of the majority of its 3 parents. "
                         "When colonies meet, they recolor each other's cells."),
        ("5. Winner", "After 500 generations the colony with more cells wins. "
                      "If one colony dies out earlier, the other wins at once."),
        ("Tip", "Gliders and spaceships fly towards the enemy. A glider gun keeps "
                "shooting gliders. Blocks are cheap walls."),
        ("Modes", "'2 Players' is played on one computer, taking turns. "
                  "In 'vs Computer' you are Red and the computer sets up Blue."),
    ]

    def __init__(self, app):
        self.app = app
        self.tab = 0
        x0 = WIDTH // 2 - 3 * 200 // 2 - 10
        self.tab_buttons = [
            Button((x0 + i * 210, 100, 200, 40), name, lambda i=i: self.set_tab(i), lambda i=i: self.tab == i)
            for i, name in enumerate(self.TABS)
        ]
        self.back = Button((40, HEIGHT - 70, 160, 40), "Back", lambda: app.go(Menu(app)))

    def set_tab(self, i):
        self.tab = i

    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for b in self.tab_buttons + [self.back]:
                if b.click(e.pos):
                    return
        elif e.type == pygame.KEYDOWN:
            k = key_of(e)
            if k in ("escape", "backspace"):
                self.app.go(Menu(self.app))
            elif k == "right":
                self.tab = (self.tab + 1) % len(self.TABS)
            elif k == "left":
                self.tab = (self.tab - 1) % len(self.TABS)

    def update(self, dt):
        pass

    def draw(self, s):
        s.fill(BG)
        f = self.app.fonts
        text(s, f["head"], "How to Play", (WIDTH // 2, 52), center=True)
        for b in self.tab_buttons:
            b.draw(s, f["btn"])
        if self.tab == 0:
            self.draw_rules(s)
        elif self.tab == 1:
            self.draw_list(s, self.SANDBOX_HELP)
        else:
            self.draw_list(s, self.BATTLE_HELP)
        self.back.draw(s, f["btn"])
        text(s, f["small"], "Left / Right arrows switch pages, Esc goes back",
             (WIDTH - 40 - f["small"].size("Left / Right arrows switch pages, Esc goes back")[0], HEIGHT - 58),
             MUTED)

    def draw_rules(self, s):
        f = self.app.fonts
        intro = [
            "The board is a grid of cells. Every cell is either alive (colored) or dead (empty).",
            "Each cell has 8 neighbors: the cells touching it, including corners.",
            "On every step (a 'generation') all cells change at the same time by these rules:",
        ]
        for i, line in enumerate(intro):
            text(s, f["mid"], line, (WIDTH // 2, 175 + i * 30), TEXT if i < 2 else MUTED, center=True)

        card_w, gap = 280, 20
        x0 = (WIDTH - 4 * card_w - 3 * gap) // 2
        for i, (title, neigh, before, after, caption) in enumerate(self.EXAMPLES):
            card = pygame.Rect(x0 + i * (card_w + gap), 285, card_w, 300)
            pygame.draw.rect(s, CARD_BG, card, border_radius=12)
            text(s, f["btn"], title, (card.centerx, card.y + 28), TEXT, center=True)
            mini = 16
            gx = card.x + 30
            gy = card.y + 70
            self.draw_mini(s, (gx, gy), mini, neigh, before)
            text(s, f["head"], "->", (card.centerx, gy + 2.5 * mini), MUTED, center=True)
            self.draw_mini(s, (card.right - 30 - 5 * mini, gy), mini, neigh, after)
            text(s, f["small"], "%d neighbors" % len(neigh), (card.centerx, gy + 5 * mini + 22), MUTED, center=True)
            for j, line in enumerate(caption):
                text(s, f["ui"], line, (card.centerx, card.y + 220 + j * 24), TEXT, center=True)

        outro = [
            "That's all! These simple rules create shapes that blink, move and even shoot other shapes.",
            "In this game every cell also has a color. A newborn cell inherits it from its 3 parents.",
        ]
        for i, line in enumerate(outro):
            text(s, f["ui"], line, (WIDTH // 2, 625 + i * 26), MUTED, center=True)

    @staticmethod
    def draw_mini(s, pos, size, neigh, center_alive):
        x0, y0 = pos
        for x in range(5):
            for y in range(5):
                r = pygame.Rect(x0 + x * size, y0 + y * size, size - 2, size - 2)
                if (x, y) == (2, 2):
                    if center_alive:
                        s.fill(GREEN, r)
                    else:
                        s.fill(GRID_BG, r)
                    pygame.draw.rect(s, TEXT, r.inflate(4, 4), 1)
                elif (x, y) in neigh:
                    s.fill((80, 150, 255), r)
                else:
                    s.fill(GRID_BG, r)

    def draw_list(self, s, items):
        f = self.app.fonts
        x, w = 140, WIDTH - 280
        y = 175
        for title, body in items:
            text(s, f["btn"], title, (x, y), TEXT)
            words, line = body.split(), ""
            ly = y
            for word in words:
                trial = (line + " " + word).strip()
                if f["ui"].size(trial)[0] > w - 230:
                    text(s, f["ui"], line, (x + 230, ly + 2), MUTED)
                    ly += 22
                    line = word
                else:
                    line = trial
            text(s, f["ui"], line, (x + 230, ly + 2), MUTED)
            y = ly + 40


# ----------------------------------------------------------------------------
# Sandbox
# ----------------------------------------------------------------------------
class Sandbox:
    def __init__(self, app):
        self.app = app
        self.life = Life(wrap=True)
        self.running = False
        self.speed_i = 3
        self.acc = 0.0
        self.gen = 0
        self.color_i = 1
        self.mix_mode = True
        self.show_grid = True
        self.tool_i = 0
        self.rot = 0
        self.flip = False
        self.brush = 1
        self.drag = None
        self.last = None
        self.toast = ("", 0.0)
        self.build_ui()

    # --- side panel ---
    def build_ui(self):
        x = BOARD_W + 16
        w = PANEL_W - 32
        half = (w - 8) // 2
        x2 = x + half + 8
        B = Button
        self.buttons = [
            B((x, 130, half, 32), lambda: "Pause" if self.running else "Play", self.toggle_run,
              lambda: self.running),
            B((x2, 130, half, 32), "Step", self.step_once),
            B((x, 170, half, 32), "Clear", self.clear),
            B((x2, 170, half, 32), "Random", self.randomize),
            B((x, 210, half, 32), "Slower", lambda: self.change_speed(-1)),
            B((x2, 210, half, 32), "Faster", lambda: self.change_speed(1)),
            B((x, 250, half, 32), "Grid", self.toggle_grid, lambda: self.show_grid),
            B((x2, 250, half, 32), lambda: "Edges: wrap" if self.life.wrap else "Edges: wall", self.toggle_wrap),
            B((x, 290, w, 32), lambda: "Newborn color: " + ("mix" if self.mix_mode else "majority"),
              self.toggle_mix),
            B((x, 330, half, 32), "Save", self.save),
            B((x2, 330, half, 32), "Load", self.load),
            B((x, 548, 32, 32), "<", lambda: self.change_tool(-1)),
            B((x + 40, 548, w - 80, 32), lambda: TOOLS[self.tool_i], lambda: self.change_tool(1)),
            B((x + w - 32, 548, 32, 32), ">", lambda: self.change_tool(1)),
            B((x, HEIGHT - 46, w, 32), "Menu", lambda: self.app.go(Menu(self.app))),
        ]
        per_row = 6
        size = (w - (per_row - 1) * 8) // per_row
        self.swatches = []
        for i in range(len(PALETTE) + 1):
            r, c = divmod(i, per_row)
            self.swatches.append(pygame.Rect(x + c * (size + 8), 404 + r * (size + 8), size, size))

    # --- actions ---
    def say(self, msg):
        self.toast = (msg, 2.0)

    def toggle_run(self):
        self.running = not self.running

    def step_once(self):
        self.running = False
        self.advance()

    def clear(self):
        self.life.cells.clear()
        self.gen = 0
        self.running = False

    def randomize(self):
        self.clear()
        colors = random.sample(PALETTE[1:10], 3)
        for x in range(COLS):
            for y in range(ROWS):
                if random.random() < 0.22:
                    self.life.cells[(x, y)] = random.choice(colors)

    def change_speed(self, d):
        self.speed_i = min(max(self.speed_i + d, 0), len(SPEEDS) - 1)

    def toggle_grid(self):
        self.show_grid = not self.show_grid

    def toggle_wrap(self):
        self.life.wrap = not self.life.wrap

    def toggle_mix(self):
        self.mix_mode = not self.mix_mode

    def change_tool(self, d):
        self.tool_i = (self.tool_i + d) % len(TOOLS)
        self.rot, self.flip = 0, False

    def save(self):
        os.makedirs(SAVE_DIR, exist_ok=True)
        data = {"wrap": self.life.wrap,
                "cells": [[x, y, *c] for (x, y), c in self.life.cells.items()]}
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.say("Saved: %d cells" % len(self.life.cells))

    def load(self):
        if not os.path.exists(SAVE_FILE):
            self.say("Nothing saved yet")
            return
        with open(SAVE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        self.clear()
        self.life.wrap = data.get("wrap", True)
        for x, y, r, g, b in data["cells"]:
            self.life.cells[(x, y)] = (r, g, b)
        self.say("Loaded: %d cells" % len(self.life.cells))

    def paint_color(self):
        if self.color_i == RAINBOW:
            return random.choice(PALETTE[1:10])
        return PALETTE[self.color_i]

    def birth_color(self, parents):
        return mix_colors(parents) if self.mix_mode else dominant_color(parents)

    def advance(self):
        self.life.step(self.birth_color)
        self.gen += 1

    # --- drawing with the mouse ---
    def brush_cells(self, cell):
        x, y = cell
        o = self.brush // 2
        for i in range(self.brush):
            for j in range(self.brush):
                nx, ny = x - o + i, y - o + j
                if 0 <= nx < COLS and 0 <= ny < ROWS:
                    yield nx, ny

    def paint(self, cell):
        for p in self.brush_cells(cell):
            self.life.cells[p] = self.paint_color()

    def erase(self, cell):
        for p in self.brush_cells(cell):
            self.life.cells.pop(p, None)

    def pattern(self):
        return transform(PATTERNS[TOOLS[self.tool_i]], self.rot, self.flip)

    def origin(self, cells, cell):
        w, h = pat_size(cells)
        return cell[0] - w // 2, cell[1] - h // 2

    def stamp(self, cell):
        cells = self.pattern()
        ox, oy = self.origin(cells, cell)
        color = self.paint_color()
        for x, y in cells:
            nx, ny = ox + x, oy + y
            if self.life.wrap:
                self.life.cells[(nx % COLS, ny % ROWS)] = color
            elif 0 <= nx < COLS and 0 <= ny < ROWS:
                self.life.cells[(nx, ny)] = color

    # --- events ---
    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
            if e.pos[0] >= BOARD_W:
                if e.button == 1:
                    for b in self.buttons:
                        if b.click(e.pos):
                            return
                    for i, r in enumerate(self.swatches):
                        if r.collidepoint(e.pos):
                            self.color_i = i
                return
            cell = mouse_cell(e.pos)
            if e.button == 1:
                if self.tool_i == 0:
                    self.drag, self.last = "draw", cell
                    self.paint(cell)
                else:
                    self.stamp(cell)
            else:
                self.drag, self.last = "erase", cell
                self.erase(cell)
        elif e.type == pygame.MOUSEBUTTONUP:
            self.drag = None
        elif e.type == pygame.MOUSEMOTION and self.drag:
            cell = mouse_cell(e.pos)
            for c in line_cells(self.last, cell):
                (self.paint if self.drag == "draw" else self.erase)(c)
            self.last = cell
        elif e.type == pygame.MOUSEWHEEL:
            if self.tool_i == 0:
                self.brush = min(max(self.brush + (1 if e.y > 0 else -1), 1), 7)
            else:
                self.rot = (self.rot + (1 if e.y > 0 else -1)) % 4
        elif e.type == pygame.KEYDOWN:
            k = key_of(e)
            shift = e.mod & pygame.KMOD_SHIFT
            actions = {
                "space": self.toggle_run, "n": self.step_once, "right": self.step_once,
                "c": self.clear, "r": self.randomize, "g": self.toggle_grid,
                "w": self.toggle_wrap, "m": self.toggle_mix,
                "s": self.save, "l": self.load,
                "=": lambda: self.change_speed(1), "-": lambda: self.change_speed(-1),
                "tab": lambda: self.change_tool(-1 if shift else 1),
                "e": lambda: setattr(self, "rot", (self.rot + 1) % 4),
                "q": lambda: setattr(self, "rot", (self.rot - 1) % 4),
                "f": lambda: setattr(self, "flip", not self.flip),
                "escape": lambda: self.app.go(Menu(self.app)),
            }
            if k in actions:
                actions[k]()
            elif len(k) == 1 and k in "1234567890":
                self.color_i = "1234567890".index(k)

    def update(self, dt):
        if self.toast[1] > 0:
            self.toast = (self.toast[0], self.toast[1] - dt)
        if not self.running:
            return
        interval = 1 / SPEEDS[self.speed_i]
        self.acc = min(self.acc + dt, interval * 3)
        while self.acc >= interval:
            self.acc -= interval
            self.advance()

    # --- rendering ---
    def draw(self, s):
        s.fill(BG)
        draw_board(s, self.app, self.life.cells, self.show_grid)
        mx, my = pygame.mouse.get_pos()
        if mx < BOARD_W:
            cell = mouse_cell((mx, my))
            color = PALETTE[self.color_i] if self.color_i != RAINBOW else (255, 255, 255)
            if self.tool_i == 0:
                o = self.brush // 2
                pygame.draw.rect(s, color, ((cell[0] - o) * CELL - 1, (cell[1] - o) * CELL - 1,
                                            self.brush * CELL + 1, self.brush * CELL + 1), 1)
            else:
                cells = self.pattern()
                draw_preview(s, cells, self.origin(cells, cell), color, self.life.wrap)
        self.draw_panel(s)
        draw_toast(s, self.app, self.toast)

    def draw_panel(self, s):
        f = self.app.fonts
        s.fill(PANEL_BG, (BOARD_W, 0, PANEL_W, HEIGHT))
        x = BOARD_W + 16
        text(s, f["head"], "Sandbox", (x, 12))
        lines = [
            "Generation: %d" % self.gen,
            "Live cells: %d" % len(self.life.cells),
            "Speed: %d gen/s" % SPEEDS[self.speed_i],
        ]
        for i, line in enumerate(lines):
            text(s, f["ui"], line, (x, 52 + i * 22), TEXT if i < 2 else MUTED)
        for b in self.buttons:
            b.draw(s, f["ui"])
        text(s, f["ui"], "Brush color (keys 1-0)", (x, 380), MUTED)
        for i, r in enumerate(self.swatches):
            if i == RAINBOW:
                stripe = r.w / 4
                for j, c in enumerate(PALETTE[1:9:2]):
                    s.fill(c, (r.x + int(j * stripe), r.y, int(stripe) + 1, r.h))
            else:
                pygame.draw.rect(s, PALETTE[i], r, border_radius=5)
            if i == self.color_i:
                pygame.draw.rect(s, TEXT, r.inflate(6, 6), 2, border_radius=7)
        text(s, f["ui"], "Tool (Tab)", (x, 524), MUTED)
        if self.tool_i == 0:
            info = "Brush size: %d (mouse wheel)" % self.brush
        else:
            info = "Rotate: Q / E or wheel, flip: F"
        text(s, f["small"], info, (x, 588), MUTED)
        hints = [
            "Left click: draw, right click: erase",
            "Space: play / pause, N: one step",
            "R: random, C: clear, + / -: speed",
            "Esc: menu",
        ]
        for i, h in enumerate(hints):
            text(s, f["small"], h, (x, 630 + i * 19), MUTED)


# ----------------------------------------------------------------------------
# Colony Battle
# ----------------------------------------------------------------------------
class Battle:
    BUDGET = 70
    MAX_GEN = 500

    def __init__(self, app, vs_bot):
        self.app = app
        self.vs_bot = vs_bot
        self.life = Life(wrap=False)
        self.phase = "place"    # place -> (handover -> place) -> run -> over
        self.team = 0
        self.tool_i = 0
        self.rot = 0
        self.flip = False
        self.drag = None
        self.last = None
        self.gen = 0
        self.running = True
        self.speed_i = 5
        self.acc = 0.0
        self.history = []
        self.counts = (0, 0)
        self.winner = None
        self.toast = ("", 0.0)
        self.build_ui()

    def build_ui(self):
        x = BOARD_W + 16
        w = PANEL_W - 32
        half = (w - 8) // 2
        x2 = x + half + 8
        B = Button
        self.place_buttons = [
            B((x, 240, 32, 32), "<", lambda: self.change_tool(-1)),
            B((x + 40, 240, w - 80, 32), lambda: TOOLS[self.tool_i], lambda: self.change_tool(1)),
            B((x + w - 32, 240, 32, 32), ">", lambda: self.change_tool(1)),
            B((x, 320, half, 32), "Clear", self.clear_zone),
            B((x2, 320, half, 32), "Random", lambda: self.auto_place(self.team, fresh=True)),
            B((x, 360, w, 40), "Done", self.done),
        ]
        self.run_buttons = [
            B((x, 400, w, 32), lambda: "Pause" if self.running else "Resume", self.toggle_run,
              lambda: not self.running),
            B((x, 440, half, 32), "Slower", lambda: self.change_speed(-1)),
            B((x2, 440, half, 32), "Faster", lambda: self.change_speed(1)),
        ]
        self.over_buttons = [
            B((x, 400, w, 40), "Rematch", self.rematch),
        ]
        self.menu_button = B((x, HEIGHT - 46, w, 32), "Menu", lambda: self.app.go(Menu(self.app)))

    # --- helpers ---
    def say(self, msg):
        self.toast = (msg, 2.2)

    def own(self, t):
        color = TEAM_COLORS[t]
        return sum(1 for c in self.life.cells.values() if c == color)

    def left(self):
        return self.BUDGET - self.own(self.team)

    def in_zone(self, x, t):
        return ZONES[t][0] <= x < ZONES[t][1]

    def change_tool(self, d):
        self.tool_i = (self.tool_i + d) % len(TOOLS)

    def change_speed(self, d):
        self.speed_i = min(max(self.speed_i + d, 0), len(SPEEDS) - 1)

    def toggle_run(self):
        self.running = not self.running

    def rematch(self):
        self.app.go(Battle(self.app, self.vs_bot))

    def pattern(self):
        return transform(PATTERNS[TOOLS[self.tool_i]], self.rot, self.flip)

    def origin(self, cells, cell):
        w, h = pat_size(cells)
        return cell[0] - w // 2, cell[1] - h // 2

    def clear_zone(self, t=None):
        t = self.team if t is None else t
        color = TEAM_COLORS[t]
        self.life.cells = {k: c for k, c in self.life.cells.items() if c != color}

    # --- setup ---
    def place_cell(self, cell):
        x, y = cell
        if not self.in_zone(x, self.team) or cell in self.life.cells:
            return
        if self.left() <= 0:
            self.say("No cells left. Press Done")
            return
        self.life.cells[cell] = TEAM_COLORS[self.team]

    def remove_cell(self, cell):
        if self.life.cells.get(cell) == TEAM_COLORS[self.team]:
            del self.life.cells[cell]

    def stamp(self, cell):
        cells = self.pattern()
        ox, oy = self.origin(cells, cell)
        pts = [(ox + x, oy + y) for x, y in cells]
        if not all(self.in_zone(x, self.team) and 0 <= y < ROWS for x, y in pts):
            self.say("The whole shape must be on your half")
            return
        new = [p for p in pts if p not in self.life.cells]
        if len(new) > self.left():
            self.say("Not enough cells: need %d, you have %d" % (len(new), self.left()))
            return
        for p in new:
            self.life.cells[p] = TEAM_COLORS[self.team]

    def auto_place(self, t, fresh=False):
        """Computer setup: ships flying towards the enemy plus some random shapes."""
        if fresh:
            self.clear_zone(t)
        x0, x1 = ZONES[t]
        color = TEAM_COLORS[t]
        left = self.BUDGET - self.own(t)
        shapes = ["Glider", "Spaceship", "R-pentomino", "Acorn", "Block", "Diehard"]
        weights = [6, 3, 2, 2, 1, 1]
        queue = []
        if left >= 36 and random.random() < 0.4:
            queue.append("Glider Gun")
        for _ in range(400):
            if left < 3:
                break
            name = queue.pop() if queue else random.choices(shapes, weights)[0]
            cells = PATTERNS[name]
            if t == 1:
                cells = mirror(cells)   # Blue flies to the left
            if random.random() < 0.5:
                cells = flip_v(cells)
            w, h = pat_size(cells)
            if len(cells) > left or w > x1 - x0:
                continue
            ox, oy = random.randint(x0, x1 - w), random.randint(1, ROWS - h - 1)
            pts = [(ox + x, oy + y) for x, y in cells]
            busy = any((px + dx, py + dy) in self.life.cells
                       for px, py in pts for dx in (-1, 0, 1) for dy in (-1, 0, 1))
            if busy:
                continue
            for p in pts:
                self.life.cells[p] = color
            left -= len(pts)

    def done(self):
        if self.own(self.team) == 0:
            self.say("Place at least one cell")
            return
        if self.team == 0:
            if self.vs_bot:
                self.auto_place(1)
                self.start()
            else:
                self.phase = "handover"
                self.team = 1
                self.tool_i, self.rot, self.flip = 0, 0, True   # Blue's shapes face left
        else:
            self.start()

    def start(self):
        self.phase = "run"
        self.gen = 0
        self.running = True
        self.counts = (self.own(0), self.own(1))
        self.history = [self.counts]

    def finish(self):
        a, b = self.counts
        self.winner = 0 if a > b else 1 if b > a else None
        if self.winner is not None:
            self.app.series[self.winner] += 1
        self.phase = "over"

    # --- events ---
    def handle(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
            if self.phase == "handover":
                self.phase = "place"
                return
            if e.pos[0] >= BOARD_W:
                if e.button == 1:
                    buttons = {"place": self.place_buttons, "run": self.run_buttons,
                               "over": self.over_buttons}[self.phase]
                    for b in buttons + [self.menu_button]:
                        if b.click(e.pos):
                            return
                return
            if self.phase != "place":
                return
            cell = mouse_cell(e.pos)
            if e.button == 1:
                if self.tool_i == 0:
                    if self.life.cells.get(cell) == TEAM_COLORS[self.team]:
                        self.drag = "erase"
                        self.remove_cell(cell)
                    else:
                        self.drag = "draw"
                        self.place_cell(cell)
                    self.last = cell
                else:
                    self.stamp(cell)
            else:
                self.drag, self.last = "erase", cell
                self.remove_cell(cell)
        elif e.type == pygame.MOUSEBUTTONUP:
            self.drag = None
        elif e.type == pygame.MOUSEMOTION and self.drag and self.phase == "place":
            cell = mouse_cell(e.pos)
            for c in line_cells(self.last, cell):
                (self.place_cell if self.drag == "draw" else self.remove_cell)(c)
            self.last = cell
        elif e.type == pygame.MOUSEWHEEL and self.phase == "place" and self.tool_i:
            self.rot = (self.rot + (1 if e.y > 0 else -1)) % 4
        elif e.type == pygame.KEYDOWN:
            k = key_of(e)
            if k == "escape":
                self.app.go(Menu(self.app))
            elif self.phase == "handover" and k in ("return", "space"):
                self.phase = "place"
            elif self.phase == "place":
                shift = e.mod & pygame.KMOD_SHIFT
                acts = {
                    "return": self.done, "c": self.clear_zone,
                    "r": lambda: self.auto_place(self.team, fresh=True),
                    "tab": lambda: self.change_tool(-1 if shift else 1),
                    "e": lambda: setattr(self, "rot", (self.rot + 1) % 4),
                    "q": lambda: setattr(self, "rot", (self.rot - 1) % 4),
                    "f": lambda: setattr(self, "flip", not self.flip),
                }
                if k in acts:
                    acts[k]()
            elif self.phase == "run":
                acts = {"space": self.toggle_run, "=": lambda: self.change_speed(1),
                        "-": lambda: self.change_speed(-1)}
                if k in acts:
                    acts[k]()
            elif self.phase == "over" and k in ("r", "return"):
                self.rematch()

    def update(self, dt):
        if self.toast[1] > 0:
            self.toast = (self.toast[0], self.toast[1] - dt)
        if self.phase != "run" or not self.running:
            return
        interval = 1 / SPEEDS[self.speed_i]
        self.acc = min(self.acc + dt, interval * 3)
        while self.acc >= interval and self.phase == "run":
            self.acc -= interval
            self.life.step(dominant_color)
            self.gen += 1
            self.counts = (self.own(0), self.own(1))
            self.history.append(self.counts)
            if self.gen >= self.MAX_GEN or 0 in self.counts:
                self.finish()

    # --- rendering ---
    def draw(self, s):
        s.fill(BG)
        if self.phase in ("place", "handover"):
            color = TEAM_COLORS[self.team]
            visible = {} if self.phase == "handover" else \
                {k: c for k, c in self.life.cells.items() if c == color}
            draw_board(s, self.app, visible, True)
            self.draw_zones(s)
        else:
            draw_board(s, self.app, self.life.cells, False)
            mid = pygame.Surface((ZONES[1][0] * CELL - ZONES[0][1] * CELL, HEIGHT), pygame.SRCALPHA)
            mid.fill((255, 255, 255, 8))
            s.blit(mid, (ZONES[0][1] * CELL, 0))

        if self.phase == "place":
            mx, my = pygame.mouse.get_pos()
            if mx < BOARD_W:
                cell = mouse_cell((mx, my))
                color = TEAM_COLORS[self.team]
                if self.tool_i == 0:
                    pygame.draw.rect(s, color, (cell[0] * CELL - 1, cell[1] * CELL - 1, CELL + 1, CELL + 1), 1)
                else:
                    cells = self.pattern()
                    draw_preview(s, cells, self.origin(cells, cell), color, False)

        self.draw_panel(s)
        if self.phase == "handover":
            self.draw_handover(s)
        if self.phase == "over":
            self.draw_result(s)
        draw_toast(s, self.app, self.toast)

    def draw_zones(self, s):
        f = self.app.fonts
        for t in (0, 1):
            x0, x1 = ZONES[t]
            zone = pygame.Surface(((x1 - x0) * CELL, HEIGHT), pygame.SRCALPHA)
            if t == self.team:
                zone.fill((*TEAM_COLORS[t], 18))
            else:
                zone.fill((0, 0, 0, 150))
            s.blit(zone, (x0 * CELL, 0))
            if t != self.team:
                cx = (x0 + x1) * CELL // 2
                label = "Opponent's setup is hidden" if self.own(t) else "Opponent's territory"
                text(s, f["mid"], label, (cx, HEIGHT // 2), MUTED, center=True)
        mid = pygame.Surface(((ZONES[1][0] - ZONES[0][1]) * CELL, HEIGHT), pygame.SRCALPHA)
        mid.fill((0, 0, 0, 90))
        s.blit(mid, (ZONES[0][1] * CELL, 0))

    def draw_handover(self, s):
        f = self.app.fonts
        s.blit(self.app.dim_dark, (0, 0))
        text(s, f["title"], "Blue's turn", (WIDTH // 2, HEIGHT // 2 - 60), TEAM_COLORS[1], center=True)
        text(s, f["mid"], "Red, look away: no peeking at the opponent's setup!",
             (WIDTH // 2, HEIGHT // 2 + 10), TEXT, center=True)
        text(s, f["ui"], "Click or press Enter to start", (WIDTH // 2, HEIGHT // 2 + 50),
             MUTED, center=True)

    def draw_result(self, s):
        f = self.app.fonts
        box = pygame.Rect(0, 0, 560, 220)
        box.center = (BOARD_W // 2, HEIGHT // 2)
        panel = pygame.Surface(box.size, pygame.SRCALPHA)
        panel.fill((14, 16, 22, 225))
        s.blit(panel, box)
        if self.winner is None:
            title, color = "Draw!", TEXT
        else:
            if self.vs_bot:
                title = "You win!" if self.winner == 0 else "The computer wins"
            else:
                title = "%s wins!" % TEAM_NAMES[self.winner]
            color = TEAM_COLORS[self.winner]
        text(s, f["big"], title, (box.centerx, box.y + 60), color, center=True)
        a, b = self.counts
        text(s, f["mid"], "%d : %d cells  ·  generation %d" % (a, b, self.gen),
             (box.centerx, box.y + 120), TEXT, center=True)
        text(s, f["ui"], "R: rematch, Esc: menu", (box.centerx, box.y + 170), MUTED, center=True)

    def draw_panel(self, s):
        f = self.app.fonts
        s.fill(PANEL_BG, (BOARD_W, 0, PANEL_W, HEIGHT))
        x = BOARD_W + 16
        w = PANEL_W - 32
        text(s, f["head"], "Colony Battle", (x, 12))
        mode = "vs Computer" if self.vs_bot else "2 players, one computer"
        text(s, f["ui"], mode, (x, 50), MUTED)
        sa, sb = self.app.series
        r = text(s, f["ui"], "Series score: ", (x, 74), MUTED)
        r = text(s, f["ui"], str(sa), (r.right, 74), TEAM_COLORS[0])
        r = text(s, f["ui"], " : ", (r.right, 74), MUTED)
        text(s, f["ui"], str(sb), (r.right, 74), TEAM_COLORS[1])

        if self.phase in ("place", "handover"):
            name = "You (Red)" if self.vs_bot else TEAM_NAMES[self.team]
            r = text(s, f["ui"], "Placing: ", (x, 116), MUTED)
            text(s, f["ui"], name, (r.right, 116), TEAM_COLORS[self.team])
            left = self.left()
            text(s, f["mid"], "Cells left: %d / %d" % (left, self.BUDGET), (x, 142))
            bar = pygame.Rect(x, 176, w, 10)
            pygame.draw.rect(s, BTN, bar, border_radius=5)
            if left:
                pygame.draw.rect(s, TEAM_COLORS[self.team],
                                 (bar.x, bar.y, int(bar.w * left / self.BUDGET), bar.h), border_radius=5)
            text(s, f["ui"], "Tool (Tab)", (x, 216), MUTED)
            if self.tool_i:
                n = len(PATTERNS[TOOLS[self.tool_i]])
                text(s, f["small"], "Cost: %d cells · rotate: Q / E, flip: F" % n, (x, 280), MUTED)
            else:
                text(s, f["small"], "Left click: place / remove, right: erase", (x, 280), MUTED)
            for b in self.place_buttons:
                b.draw(s, f["ui"])
            rules = [
                "Goal:",
                "Have more cells than your opponent",
                "after %d generations." % self.MAX_GEN,
                "",
                "A newborn cell takes the color of",
                "the majority of its 3 parents, so",
                "colonies capture each other's cells.",
                "",
                "Full rules: main menu > How to Play",
            ]
            for i, line in enumerate(rules):
                text(s, f["small"], line, (x, 430 + i * 19), TEXT if i == 0 else MUTED)
        else:
            a, b = self.counts
            text(s, f["ui"], "Generation: %d / %d" % (self.gen, self.MAX_GEN), (x, 116))
            text(s, f["ui"], "Speed: %d gen/s" % SPEEDS[self.speed_i], (x, 138), MUTED)
            text(s, f["mid"], "%s: %d" % (TEAM_NAMES[0], a), (x, 172), TEAM_COLORS[0])
            text(s, f["mid"], "%s: %d" % (TEAM_NAMES[1], b), (x, 200), TEAM_COLORS[1])
            bar = pygame.Rect(x, 234, w, 14)
            pygame.draw.rect(s, TEAM_COLORS[1], bar, border_radius=7)
            if a + b:
                pygame.draw.rect(s, TEAM_COLORS[0], (bar.x, bar.y, int(bar.w * a / (a + b)), bar.h),
                                 border_radius=7)
            self.draw_graph(s, pygame.Rect(x, 262, w, 120))
            for btn in (self.run_buttons if self.phase == "run" else self.over_buttons):
                btn.draw(s, f["ui"])
            if self.phase == "run":
                hints = ["Space: pause, + / -: speed", "Esc: menu"]
            else:
                hints = ["R or Enter: rematch", "Esc: menu"]
            for i, h in enumerate(hints):
                text(s, f["small"], h, (x, 486 + i * 19), MUTED)
        self.menu_button.draw(s, f["ui"])

    def draw_graph(self, s, rect):
        pygame.draw.rect(s, (18, 20, 28), rect, border_radius=6)
        text(s, self.app.fonts["small"], "Colony size", (rect.x + 8, rect.y + 4), MUTED)
        if len(self.history) < 2:
            return
        top = max(max(p) for p in self.history) or 1
        inner = rect.inflate(-12, -30)
        inner.y = rect.y + 24
        for t in (0, 1):
            pts = [(inner.x + i * inner.w / self.MAX_GEN, inner.bottom - p[t] * inner.h / top)
                   for i, p in enumerate(self.history)]
            pygame.draw.lines(s, TEAM_COLORS[t], False, pts, 2)


# ----------------------------------------------------------------------------
# Application
# ----------------------------------------------------------------------------
class App:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Game of Life")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        family = "segoeui,arial,dejavusans,liberationsans"
        self.fonts = {
            "title": pygame.font.SysFont(family, 72, bold=True),
            "big": pygame.font.SysFont(family, 44, bold=True),
            "head": pygame.font.SysFont(family, 26, bold=True),
            "mid": pygame.font.SysFont(family, 20),
            "btn": pygame.font.SysFont(family, 19),
            "ui": pygame.font.SysFont(family, 16),
            "small": pygame.font.SysFont(family, 13),
        }
        self.grid_surf = pygame.Surface((BOARD_W, HEIGHT))
        self.grid_surf.fill(GRID_LINE)
        self.grid_surf.fill(GRID_BG, (0, 0, BOARD_W, ROWS * CELL))
        for i in range(COLS):
            pygame.draw.line(self.grid_surf, GRID_LINE, (i * CELL + CELL - 1, 0), (i * CELL + CELL - 1, HEIGHT))
        for j in range(ROWS):
            pygame.draw.line(self.grid_surf, GRID_LINE, (0, j * CELL + CELL - 1), (BOARD_W, j * CELL + CELL - 1))
        self.plain_surf = pygame.Surface((BOARD_W, HEIGHT))
        self.plain_surf.fill(GRID_BG)
        self.dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.dim.fill((10, 12, 18, 170))
        self.dim_dark = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.dim_dark.fill((10, 12, 18, 240))
        self.series = [0, 0]     # battle series score for this session
        self.scene = Menu(self)

    def go(self, scene):
        self.scene = scene

    def quit(self):
        pygame.quit()
        sys.exit()

    def run(self):
        while True:
            dt = self.clock.tick(FPS) / 1000
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.quit()
                self.scene.handle(e)
            self.scene.update(dt)
            self.scene.draw(self.screen)
            pygame.display.flip()


if __name__ == "__main__":
    App().run()
