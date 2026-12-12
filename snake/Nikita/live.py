"""Animēta mācīšanās: čūska sāk ar tukšu Q tabulu un mācās acu priekšā.

    python snake/Nikita/live.py

Tikai standarta bibliotēka (tkinter). Ātrumā „Turbo” ~1000 spēļu treniņš aizņem 1–2 minūtes.
Taustiņi: atstarpe — pauze, 1–4 — ātrums, R — sākt no jauna.
"""
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nikita_core import TRAIN_MAPS, Game, QAgent, make_env  # noqa: E402

FEATURES = "sight"  # kā labākajā eksperimentā E9
ALPHA, GAMMA, SHAPING = 0.1, 0.9, 0.1
EPS_DECAY, EPS_MIN = 0.995, 0.01
MAP_CHOICES = ["karte_1", "karte_2", "karte_3", "karte_4", "karte_5", "mana_karte", "visas 3 pēc kārtas"]
SPEEDS = {  # nosaukums: (gājieni vienā kadrā, pauze ms); None — turbo: tik spēļu, cik ietilpst 35 ms
    "Lēni": (1, 140),
    "Vidēji": (1, 35),
    "Ātri": (30, 15),
    "Turbo": (None, 1),
}
ACTION_NAMES = ("taisni", "pa labi", "pa kreisi")

BG = "#16181f"
FREE = "#1f222c"
WALL = "#3a55b5"
HEAD = "#f5d84a"
BODY = "#4cc46a"
FOOD = "#e84848"
TEXT = "#e6e8ee"
MUTED = "#8d93a5"


class LiveApp:
    def __init__(self, root):
        self.root = root
        root.title("Čūska mācās (Q-learning) — Nikita")
        root.configure(bg=BG)
        self.map_var = tk.StringVar(value="karte_1")
        self.speed_var = tk.StringVar(value="Vidēji")
        self.paused = False
        self._build()
        self.reset()
        root.bind("<space>", lambda e: self.toggle_pause())
        root.bind("<Key-r>", lambda e: self.reset())
        for i, name in enumerate(SPEEDS, start=1):
            root.bind(f"<Key-{i}>", lambda e, n=name: self.speed_var.set(n))
        self.tick()

    # ---------- saskarne ----------
    def _build(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("Big.TLabel", font=("Segoe UI", 15, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("TFrame", background=BG)
        style.configure("TRadiobutton", background=BG, foreground=TEXT)

        left = ttk.Frame(self.root, padding=10)
        left.grid(row=0, column=0, sticky="n")
        right = ttk.Frame(self.root, padding=10)
        right.grid(row=0, column=1, sticky="n")

        self.field = tk.Canvas(left, width=448, height=448, bg=BG, highlightthickness=0)
        self.field.pack()
        self.decision = ttk.Label(left, text="", style="Muted.TLabel", justify="left")
        self.decision.pack(anchor="w", pady=(8, 0))

        ttk.Label(right, text="Mācīšanās līkne", style="Big.TLabel").pack(anchor="w")
        self.plot = tk.Canvas(right, width=600, height=300, bg="#101219", highlightthickness=0)
        self.plot.pack(pady=(4, 8))

        stats = ttk.Frame(right)
        stats.pack(anchor="w", fill="x")
        self.stat_labels = {}
        for i, key in enumerate(("Spēle", "ε", "Āboli tagad", "Rekords", "Vidēji pēdējās 50", "Q stāvokļi")):
            ttk.Label(stats, text=key + ":", style="Muted.TLabel").grid(row=i // 3, column=(i % 3) * 2, sticky="w",
                                                                     padx=(0, 4))
            lbl = ttk.Label(stats, text="—", font=("Segoe UI", 12, "bold"))
            lbl.grid(row=i // 3, column=(i % 3) * 2 + 1, sticky="w", padx=(0, 22))
            self.stat_labels[key] = lbl

        ctrl = ttk.Frame(right)
        ctrl.pack(anchor="w", pady=(12, 0), fill="x")
        ttk.Label(ctrl, text="Karte:").grid(row=0, column=0, sticky="w")
        box = ttk.Combobox(ctrl, textvariable=self.map_var, values=MAP_CHOICES, state="readonly", width=20)
        box.grid(row=0, column=1, sticky="w", padx=6)
        box.bind("<<ComboboxSelected>>", lambda e: self.change_map())
        ttk.Label(ctrl, text="Ātrums:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        speeds = ttk.Frame(ctrl)
        speeds.grid(row=1, column=1, sticky="w", pady=(8, 0))
        for i, name in enumerate(SPEEDS, start=1):
            ttk.Radiobutton(speeds, text=f"{name} ({i})", value=name, variable=self.speed_var).pack(side="left",
                                                                                               padx=(6, 6))
        buttons = ttk.Frame(ctrl)
        buttons.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        self.pause_btn = ttk.Button(buttons, text="Pauze (atstarpe)", command=self.toggle_pause)
        self.pause_btn.pack(side="left")
        ttk.Button(buttons, text="No jauna (R)", command=self.reset).pack(side="left", padx=8)

        info = (f"Pazīmes: 3 briesmas, ābola virziens relatīvi pret čūsku, 3 slazdi (10 jā/nē). "
                f"α = {ALPHA}, γ = {GAMMA}, ε × {EPS_DECAY} pēc katras spēles (līdz {EPS_MIN}). "
                f"Treniņā ±{SHAPING} par soli tuvāk / tālāk ābolam. Kartes maiņa Q tabulu patur.")
        ttk.Label(right, text=info, style="Muted.TLabel", wraplength=600, justify="left").pack(anchor="w",
                                                                                           pady=(12, 0))

    # ---------- treniņa stāvoklis ----------
    def reset(self):
        self.agent = QAgent(FEATURES, ALPHA, GAMMA)
        self.epsilon = 1.0
        self.scores = []
        self.map_marks = []          # (spēles nr., kartes nosaukums), kad mainīta karte
        self.best = 0
        self.games = 0
        self.map_marks.append((0, self.map_var.get()))
        self.new_game()
        self.draw_plot()

    def current_map(self):
        choice = self.map_var.get()
        if choice == "visas 3 pēc kārtas":
            return TRAIN_MAPS[self.games % 3]
        return choice

    def change_map(self):
        self.map_marks.append((self.games, self.map_var.get()))
        self.new_game()
        self.draw_plot()

    def new_game(self):
        name = self.current_map()
        self.game = Game(self.agent, name, 1000 + self.games, epsilon=self.epsilon, learn=True, shaping=SHAPING)
        self.map_name = name
        env = make_env(name)
        self.cs = min(448 // env.width, 448 // env.height)
        self.field.delete("all")
        for r in range(env.height):
            for c in range(env.width):
                color = WALL if (r, c) in env.walls else FREE
                x, y = c * self.cs, r * self.cs
                self.field.create_rectangle(x, y, x + self.cs - 1, y + self.cs - 1, fill=color, width=0)

    def finish_game(self):
        self.scores.append(self.game.score)
        self.best = max(self.best, self.game.score)
        self.games += 1
        self.epsilon = max(EPS_MIN, self.epsilon * EPS_DECAY)
        self.new_game()

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.configure(text="Turpināt (atstarpe)" if self.paused else "Pauze (atstarpe)")

    # ---------- cikls ----------
    def tick(self):
        steps, delay = SPEEDS[self.speed_var.get()]
        games_before = self.games
        if not self.paused:
            if steps is None:                       # turbo: spēlē, kamēr ietilpst 35 ms
                stop = time.perf_counter() + 0.035
                while time.perf_counter() < stop:
                    if self.game.step():
                        self.finish_game()
            else:
                for _ in range(steps):
                    if self.game.step():
                        self.finish_game()
                        break
        self.draw_field()
        self.draw_stats()
        if self.games != games_before:
            self.draw_plot()
        self.root.after(delay, self.tick)

    # ---------- zīmēšana ----------
    def draw_field(self):
        f, cs = self.field, self.cs
        f.delete("dyn")
        view = self.game.view
        if view.food:
            r, c = view.food
            f.create_oval(c * cs + 3, r * cs + 3, c * cs + cs - 4, r * cs + cs - 4, fill=FOOD, width=0, tags="dyn")
        for i, (r, c) in enumerate(view.snake):
            f.create_rectangle(c * cs + 1, r * cs + 1, c * cs + cs - 2, r * cs + cs - 2,
                               fill=HEAD if i == 0 else BODY, width=0, tags="dyn")
        last = self.game.last
        if last:
            q = self.agent.values(last["state"])
            how = "nejaušs (izpēte)" if last["explored"] else "labākais pēc Q"
            qs = ",  ".join(f"{ACTION_NAMES[a]} {q[a]:+.2f}" for a in range(3))
            self.decision.configure(text=f"Karte: {self.map_name}\nStāvoklis {last['state']}: Q = {qs}\n"
                                         f"Pēdējais gājiens: {ACTION_NAMES[last['action']]}, {how}")

    def draw_stats(self):
        recent = self.scores[-50:]
        values = {
            "Spēle": str(self.games + 1),
            "ε": f"{self.epsilon:.3f}",
            "Āboli tagad": str(self.game.score),
            "Rekords": str(self.best),
            "Vidēji pēdējās 50": f"{sum(recent) / len(recent):.1f}" if recent else "—",
            "Q stāvokļi": str(len(self.agent.q)),
        }
        for key, value in values.items():
            self.stat_labels[key].configure(text=value)

    def draw_plot(self):
        p = self.plot
        p.delete("all")
        w, h, left, bottom, top = 600, 300, 40, 24, 10
        pw, ph = w - left - 40, h - bottom - top
        n = len(self.scores)
        ymax = max(10, max(self.scores, default=0) + 2)
        xmax = max(100, n)
        x = lambda i: left + i / xmax * pw          # noqa: E731
        y = lambda v: top + ph - v / ymax * ph      # noqa: E731
        p.create_line(left, top, left, top + ph, fill="#555")
        p.create_line(left, top + ph, left + pw, top + ph, fill="#555")
        for k in range(0, ymax + 1, max(1, ymax // 5)):
            p.create_text(left - 6, y(k), text=str(k), anchor="e", fill=MUTED, font=("Segoe UI", 8))
        p.create_text(left + pw, top + ph + 12, text=f"spēle {n}", anchor="e", fill=MUTED, font=("Segoe UI", 8))
        p.create_text(left + 4, top + 2, text="āboli", anchor="nw", fill=MUTED, font=("Segoe UI", 8))
        for g, name in self.map_marks:
            p.create_line(x(g), top, x(g), top + ph, fill="#444", dash=(3, 3))
            p.create_text(x(g) + 3, top + ph - 4, text=name, anchor="sw", fill=MUTED, font=("Segoe UI", 8))
        step = max(1, n // 600)
        for i in range(0, n, step):
            p.create_rectangle(x(i), y(self.scores[i]), x(i) + 1, y(self.scores[i]) + 1, outline="#6c7a99")
        if n:
            pts, total = [], 0
            for i, s in enumerate(self.scores):
                total += s
                if i >= 50:
                    total -= self.scores[i - 50]
                if i % step == 0 or i == n - 1:
                    pts += [x(i), y(total / min(i + 1, 50))]
            if len(pts) >= 4:
                p.create_line(*pts, fill="#f5d84a", width=2)
            eps_pts = []
            for i in range(0, n, step):
                eps_pts += [x(i), top + ph - (EPS_DECAY ** i if EPS_DECAY ** i > EPS_MIN else EPS_MIN) * ph]
            if len(eps_pts) >= 4:
                p.create_line(*eps_pts, fill="#c05ad0", width=1, dash=(4, 2))
        p.create_text(w - 4, top + 2, text="— vidējais (50)", anchor="ne", fill="#f5d84a", font=("Segoe UI", 8))
        p.create_text(w - 4, top + 16, text="- - ε (0…1)", anchor="ne", fill="#c05ad0", font=("Segoe UI", 8))


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
