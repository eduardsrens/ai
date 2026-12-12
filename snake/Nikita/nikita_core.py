"""Kopīgais kods: kartes, pazīmes, Q tabulas aģents un spēle pa soļiem.

Izmanto kopīgo snake_env.py (to nemaina). Tikai standarta bibliotēka.
"""
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snake_env import (ACTIONS, DIRECTIONS, MAPS_DIR, REWARD_DEATH, REWARD_FOOD,  # noqa: E402
                       SnakeEnv, basic_features, is_deadly, next_cell)

SEED = 42
OWN_MAP = "mana_karte"                     # snake/Nikita/karte.txt, treniņā netiek lietota
TRAIN_MAPS = ["karte_1", "karte_2", "karte_3"]
ALL_MAPS = TRAIN_MAPS + [OWN_MAP]
Q_PATH = HERE / "q_table.json"
MAX_STEPS = 5000                           # tāpat kā turnīrā


def make_env(map_name, seed=SEED):
    """Vide kartei no snake/maps/ vai savai kartei. Savu karti nolasa tas pats snake_env.load_map."""
    if map_name == OWN_MAP:
        return SnakeEnv(os.path.relpath(HERE / "karte", MAPS_DIR), seed)
    return SnakeEnv(map_name, seed)


# ---------------------------------------------------------------------------
# Pazīmes (stāvoklis). Katra funkcija pārvērš view par īsu 0/1 virkni.
# ---------------------------------------------------------------------------

def feat_basic(view):
    """11 kopīgās pazīmes: 3 briesmas, 4 absolūtie virzieni, 4 ābola puses."""
    return basic_features(view)


def _relative_food(view):
    """Ābols relatīvi pret čūskas skatu: priekšā, aizmugurē, pa labi, pa kreisi."""
    (hr, hc), (fr, fc) = view.snake[0], view.food or view.snake[0]
    dr, dc = fr - hr, fc - hc
    fwd = DIRECTIONS[view.direction]
    right = DIRECTIONS[(view.direction + 1) % 4]
    ahead = dr * fwd[0] + dc * fwd[1]
    side = dr * right[0] + dc * right[1]
    return (int(ahead > 0), int(ahead < 0), int(side > 0), int(side < 0))


def feat_rel(view):
    """7 pazīmes: 3 briesmas + ābola virziens relatīvi pret čūsku (nevis pēc debespusēm)."""
    danger = tuple(int(is_deadly(view, next_cell(view, a))) for a in ACTIONS)
    return danger + _relative_food(view)


def free_space(view, cell, limit):
    """Cik brīvu šūnu var sasniegt no `cell` pēc gājiena (skaita līdz `limit`).
    Šī ir pazīme par vietas daudzumu, nevis ceļa meklēšana uz ābolu."""
    blocked = set(view.walls)
    blocked.update(view.snake[:-1])          # aste pavirzīsies
    if cell in blocked:
        return 0
    seen = {cell}
    stack = [cell]
    while stack and len(seen) < limit:
        r, c = stack.pop()
        for dr, dc in DIRECTIONS:
            nxt = (r + dr, c + dc)
            if (0 <= nxt[0] < view.height and 0 <= nxt[1] < view.width
                    and nxt not in blocked and nxt not in seen):
                seen.add(nxt)
                stack.append(nxt)
    return len(seen)


def feat_trap(view):
    """10 pazīmes: feat_rel + 3 „slazdi”: vai pēc gājiena taisni / pa labi / pa kreisi
    čūskai paliek mazāk vietas nekā tās garums (tad tā drīz iestrēgs)."""
    length = len(view.snake)
    traps = []
    for a in ACTIONS:
        cell = next_cell(view, a)
        if is_deadly(view, cell):
            traps.append(1)
        else:
            traps.append(int(free_space(view, cell, length + 1) <= length))
    return feat_rel(view) + tuple(traps)


def _ray_blocked(view, direction, steps, blocked):
    """Vai taisnā līnijā no galvas `steps` šūnu garumā ir siena vai ķermenis."""
    r, c = view.snake[0]
    for _ in range(steps):
        r, c = r + direction[0], c + direction[1]
        if not (0 <= r < view.height and 0 <= c < view.width) or (r, c) in blocked:
            return 1
    return 0


def feat_sight(view):
    """12 pazīmes: feat_trap + 2 „redzamības” pazīmes: vai starp galvu un ābolu (pa kustības asi
    un pa sānu asi) ir siena vai ķermenis. Tā čūska var atšķirt „ābols pa labi, ceļš brīvs” no
    „ābols pa labi, bet aiz sienas” un neriņķot uz vietas."""
    (hr, hc), (fr, fc) = view.snake[0], view.food or view.snake[0]
    dr, dc = fr - hr, fc - hc
    fwd = DIRECTIONS[view.direction]
    right = DIRECTIONS[(view.direction + 1) % 4]
    ahead = dr * fwd[0] + dc * fwd[1]
    side = dr * right[0] + dc * right[1]
    blocked = set(view.walls)
    blocked.update(view.snake[1:-1])
    sight = []
    for amount, axis in ((ahead, fwd), (side, right)):
        if amount == 0:
            sight.append(0)
        else:
            direction = axis if amount > 0 else (-axis[0], -axis[1])
            sight.append(_ray_blocked(view, direction, abs(amount), blocked))
    return feat_trap(view) + tuple(sight)


FEATURES = {
    "basic": (feat_basic, "11 kopīgās pazīmes (basic_features)"),
    "rel": (feat_rel, "7: briesmas + relatīvs ābola virziens"),
    "trap": (feat_trap, "10: rel + slazdu pazīmes"),
    "sight": (feat_sight, "12: trap + redzamība līdz ābolam"),
}


def state_key(bits):
    return "".join(map(str, bits))


# ---------------------------------------------------------------------------
# Q tabulas aģents
# ---------------------------------------------------------------------------

class QAgent:
    def __init__(self, features="trap", alpha=0.1, gamma=0.9, seed=SEED):
        self.features = features
        self.feature_fn = FEATURES[features][0]
        self.alpha = alpha
        self.gamma = gamma
        self.q = {}                         # stāvoklis -> [Q(taisni), Q(pa labi), Q(pa kreisi)]
        self.rng = random.Random(seed)

    def state(self, view):
        return state_key(self.feature_fn(view))

    def values(self, s):
        return self.q.get(s, (0.0, 0.0, 0.0))

    def best(self, s):
        q = self.values(s)
        return max(ACTIONS, key=lambda a: q[a])

    def choose(self, s, epsilon):
        """ε-mantkārīga izvēle: ar varbūtību ε nejauša darbība (izpēte), citādi labākā pēc Q."""
        if self.rng.random() < epsilon:
            return self.rng.choice(ACTIONS), True
        return self.best(s), False

    def update(self, s, a, reward, s_next, done):
        """Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a)); beigās γ · max Q = 0."""
        q = self.q.setdefault(s, [0.0, 0.0, 0.0])
        target = reward if done else reward + self.gamma * max(self.values(s_next))
        old = q[a]
        q[a] = old + self.alpha * (target - old)
        return old, target, q[a]

    def copy(self):
        other = QAgent(self.features, self.alpha, self.gamma)
        other.q = {s: list(v) for s, v in self.q.items()}
        return other

    def save(self, path):
        data = {"features": self.features, "alpha": self.alpha, "gamma": self.gamma,
                "q": {s: [round(v, 4) for v in q] for s, q in sorted(self.q.items())}}
        Path(path).write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        agent = cls(data["features"], data["alpha"], data["gamma"])
        agent.q = {s: list(q) for s, q in data["q"].items()}
        return agent


# ---------------------------------------------------------------------------
# Viena spēle pa soļiem (to lieto gan train.py, gan live.py)
# ---------------------------------------------------------------------------

def manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def death_reason(view, action):
    """Kāpēc čūska mirtu, ja izdarītu `action`: 'siena', 'ķermenis' vai None."""
    cell = next_cell(view, action)
    r, c = cell
    if not (0 <= r < view.height and 0 <= c < view.width) or cell in view.walls:
        return "siena"
    if cell in view.snake[:-1]:
        return "ķermenis"
    return None


class Game:
    """Viena spēle. step() izdara vienu gājienu un (ja learn) atjauno Q tabulu."""

    def __init__(self, agent, map_name, seed, epsilon=0.0, learn=False, shaping=0.0):
        self.agent = agent
        self.env = make_env(map_name, seed)
        self.view = self.env.view()
        self.state = agent.state(self.view)
        self.epsilon = epsilon
        self.learn = learn
        self.shaping = shaping              # atalgojums par tuvošanos ābolam (tikai treniņā)
        self.steps = 0
        self.done = False
        self.reason = None                  # 'siena', 'ķermenis', 'riņķošana', 'uzvara', 'laiks'
        self.death_cell = None
        self.last = None                    # pēdējā gājiena informācija (live.py rāda)

    @property
    def score(self):
        return self.env.score

    def step(self):
        view, s = self.view, self.state
        action, explored = self.agent.choose(s, self.epsilon)
        crash = death_reason(view, action)
        head_before = view.snake[0]
        dist_before = manhattan(head_before, view.food) if view.food else 0
        new_view, reward, done = self.env.step(action)
        self.steps += 1
        if done:
            if reward == REWARD_FOOD:
                self.reason = "uzvara"
            else:
                self.reason = crash or "riņķošana"
                self.death_cell = head_before
        elif self.steps >= MAX_STEPS:
            done = True
            self.reason = "laiks"
        train_reward = reward
        if self.shaping and not done and reward != REWARD_FOOD and new_view.food:
            closer = manhattan(new_view.snake[0], new_view.food) < dist_before
            train_reward += self.shaping if closer else -self.shaping
        terminal = done and self.reason != "laiks"   # laika limits nav īstas beigas
        s_next = None if terminal else self.agent.state(new_view)
        update = None
        if self.learn:
            update = self.agent.update(s, action, train_reward, s_next, terminal)
        self.last = {"state": s, "action": action, "explored": explored, "reward": reward, "update": update}
        self.view, self.state, self.done = new_view, s_next, done
        return done

    def play(self, record=None):
        while not self.done:
            if record is not None:
                record.append((self.view.snake, self.view.food))
            self.step()
        if record is not None:
            record.append((self.view.snake, self.view.food))
        return self.score


def evaluate(agent, maps, seeds):
    """Spēlē ar ε = 0 un nemācās. Atgriež {karte: {'scores': [...], 'reasons': {...}, 'cells': [...]}}."""
    out = {}
    for map_name in maps:
        scores, reasons, cells = [], {}, []
        for seed in seeds:
            game = Game(agent, map_name, seed)
            scores.append(game.play())
            reasons[game.reason] = reasons.get(game.reason, 0) + 1
            if game.death_cell:
                cells.append(game.death_cell)
        out[map_name] = {"scores": scores, "reasons": reasons, "cells": cells}
    return out
