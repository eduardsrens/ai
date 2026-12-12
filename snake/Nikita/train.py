"""Pilnais treniņš: eksperimenti, q_table.json un atskaite report/report.html.

    pip install matplotlib pillow     # tikai atskaites grafikiem
    python snake/Nikita/train.py      # ap 10–15 minūtes

Treniņa spēles lieto sēklas no 1000, validācija 500–519 (pēc tās izvēlas labāko),
gala salīdzinājums turnīra sēklās 42–61. Visur seed = 42 aģenta nejaušībai.
"""
import html
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nikita_core import (ALL_MAPS, FEATURES, OWN_MAP, Q_PATH, SEED, TRAIN_MAPS,  # noqa: E402
                         Game, QAgent, evaluate, make_env)

REPORT = HERE / "report"
TRAIN_GAMES = 3000
VAL_SEEDS = range(500, 520)
TOURNAMENT_SEEDS = range(42, 62)
HEATMAP_SEEDS = range(500, 600)
SNAPSHOTS = (10, 100, 1000)

EXPERIMENTS = [
    # kods, apraksts, iestatījumi
    ("E1", "Bāze: 11 kopīgās pazīmes, karte_1",
     dict(features="basic", maps=["karte_1"], alpha=0.1, gamma=0.9, decay=0.995, shaping=0.0)),
    ("E2", "Relatīvs ābola virziens (7 pazīmes)",
     dict(features="rel", maps=["karte_1"], alpha=0.1, gamma=0.9, decay=0.995, shaping=0.0)),
    ("E3", "+ slazdu pazīmes (10)",
     dict(features="trap", maps=["karte_1"], alpha=0.1, gamma=0.9, decay=0.995, shaping=0.0)),
    ("E4", "+ treniņš visās 3 kartēs",
     dict(features="trap", maps=TRAIN_MAPS, alpha=0.1, gamma=0.9, decay=0.995, shaping=0.0)),
    ("E5", "+ ±0,1 par soli tuvāk / tālāk ābolam",
     dict(features="trap", maps=TRAIN_MAPS, alpha=0.1, gamma=0.9, decay=0.995, shaping=0.1)),
    ("E6", "E5 ar γ = 0,95 un lēnāku ε (× 0,998)",
     dict(features="trap", maps=TRAIN_MAPS, alpha=0.1, gamma=0.95, decay=0.998, shaping=0.1)),
    ("E7", "E3 + redzamības pazīmes (12), karte_1",
     dict(features="sight", maps=["karte_1"], alpha=0.1, gamma=0.9, decay=0.995, shaping=0.0)),
    ("E8", "E7 + treniņš visās 3 kartēs",
     dict(features="sight", maps=TRAIN_MAPS, alpha=0.1, gamma=0.9, decay=0.995, shaping=0.0)),
    ("E9", "E8 + ±0,1 par soli tuvāk / tālāk ābolam",
     dict(features="sight", maps=TRAIN_MAPS, alpha=0.1, gamma=0.9, decay=0.995, shaping=0.1)),
]

MAP_LABELS = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3", OWN_MAP: "mana karte"}


def train(cfg, games=TRAIN_GAMES, snapshots=SNAPSHOTS):
    agent = QAgent(cfg["features"], cfg["alpha"], cfg["gamma"], seed=SEED)
    scores, snaps = [], {}
    epsilon = 1.0
    for g in range(games):
        map_name = cfg["maps"][g % len(cfg["maps"])]
        game = Game(agent, map_name, 1000 + g, epsilon=epsilon, learn=True, shaping=cfg["shaping"])
        scores.append(game.play())
        epsilon = max(0.01, epsilon * cfg["decay"])
        if g + 1 in snapshots:
            snaps[g + 1] = agent.copy()
    return agent, scores, snaps


class RandomAgent(QAgent):
    """Nejaušais aģents: vienmēr ε = 1."""

    def choose(self, s, epsilon):
        return self.rng.choice((0, 1, 2)), True


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def moving_average(xs, n=100):
    out, total = [], 0.0
    for i, x in enumerate(xs):
        total += x
        if i >= n:
            total -= xs[i - n]
        out.append(total / min(i + 1, n))
    return out


# ---------------------------------------------------------------------------
# Grafiki
# ---------------------------------------------------------------------------

def draw_board(draw, walls, height, width, snake, food, cs, ox=0, oy=0):
    for r in range(height):
        for c in range(width):
            color = (40, 60, 150) if (r, c) in walls else (18, 20, 28)
            draw.rectangle([ox + c * cs, oy + r * cs, ox + c * cs + cs - 1, oy + r * cs + cs - 1], fill=color)
    if food:
        fr, fc = food
        draw.ellipse([ox + fc * cs + 2, oy + fr * cs + 2, ox + fc * cs + cs - 3, oy + fr * cs + cs - 3],
                     fill=(230, 60, 60))
    for i, (r, c) in enumerate(snake):
        color = (250, 220, 70) if i == 0 else (70, 200, 100)
        draw.rectangle([ox + c * cs + 1, oy + r * cs + 1, ox + c * cs + cs - 2, oy + r * cs + cs - 2], fill=color)


def make_gif(agent, map_name, seed, path, title, max_frames=300):
    from PIL import Image, ImageDraw
    frames = []
    game = Game(agent, map_name, seed)
    game.play(record=frames)
    env = make_env(map_name, seed)
    cs = 14
    images = []
    for snake, food in frames[:max_frames]:
        img = Image.new("RGB", (env.width * cs, env.height * cs + 18), (255, 255, 255))
        d = ImageDraw.Draw(img)
        draw_board(d, env.walls, env.height, env.width, snake, food, cs, 0, 18)
        d.text((4, 3), f"{title}: {len(snake) - 3} āboli", fill=(0, 0, 0))
        images.append(img)
    images[0].save(path, save_all=True, append_images=images[1:], duration=70, loop=0, optimize=True)
    return game.score, game.reason, len(frames)


def plot_learning(curves, path):
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 5))
    for code, scores in curves.items():
        ma = moving_average(scores)
        xs = list(range(1, len(ma) + 1))[::10]
        ax.plot(xs, ma[::10], label=code, lw=1.8)
    best = list(curves)[-1]
    ax.scatter(range(1, len(curves[best]) + 1, 3), curves[best][::3], s=2, alpha=0.15, color="gray",
               label=f"{best}: katra 3. spēle")
    ax.set_xlabel("Treniņa spēle")
    ax.set_ylabel("Āboli (slīdošais vidējais no 100 spēlēm)")
    ax.set_title("Mācīšanās līkne katram eksperimentam")
    ax.legend(ncol=4, fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def plot_comparison(table, path):
    import matplotlib.pyplot as plt
    import numpy as np
    names = list(table)
    x = np.arange(len(ALL_MAPS))
    w = 0.8 / len(names)
    colors = ["#999999", "#4a7bd0", "#2e9e4f"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for i, name in enumerate(names):
        vals = [table[name][m] for m in ALL_MAPS]
        bars = ax.bar(x + (i - (len(names) - 1) / 2) * w, vals, w, label=name, color=colors[i % 3])
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.3, f"{v:.1f}", ha="center", fontsize=8)
    ax.set_xticks(x, [MAP_LABELS[m] for m in ALL_MAPS])
    ax.set_ylabel("Vidēji āboli (20 spēles)")
    ax.set_title("Nejaušais, bāzes un labākais aģents turnīra sēklās 42–61")
    ax.legend()
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


REASONS = ["siena", "ķermenis", "riņķošana", "laiks", "uzvara"]
REASON_COLORS = {"siena": "#4a6fd0", "ķermenis": "#e08a2e", "riņķošana": "#c04545", "laiks": "#888888",
                 "uzvara": "#2e9e4f"}


def plot_reasons(results, path):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(results), figsize=(11, 4), sharey=True)
    for ax, (name, res) in zip(axes, results.items()):
        bottom = [0] * len(ALL_MAPS)
        for reason in REASONS:
            vals = [res[m]["reasons"].get(reason, 0) for m in ALL_MAPS]
            if any(vals):
                ax.bar([MAP_LABELS[m] for m in ALL_MAPS], vals, bottom=bottom, label=reason,
                       color=REASON_COLORS[reason])
                bottom = [b + v for b, v in zip(bottom, vals)]
        ax.set_title(name)
        ax.tick_params(axis="x", rotation=20)
    axes[0].set_ylabel("Spēles (no 20)")
    axes[-1].legend(fontsize=9)
    fig.suptitle("Kā beidzas spēles (turnīra sēklas 42–61)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def plot_heatmap(heat, path):
    import matplotlib.pyplot as plt
    import numpy as np
    fig, axes = plt.subplots(1, len(ALL_MAPS), figsize=(13, 3.8))
    for ax, map_name in zip(axes, ALL_MAPS):
        env = make_env(map_name)
        grid = np.zeros((env.height, env.width))
        for r, c in heat[map_name]:
            grid[r, c] += 1
        walls = np.zeros((env.height, env.width))
        for r, c in env.walls:
            walls[r, c] = 1
        masked = np.ma.masked_where(walls == 1, grid)
        ax.imshow(walls, cmap="Blues", vmin=0, vmax=1.6)
        im = ax.imshow(masked, cmap="hot_r", vmin=0, vmax=max(1, grid.max()))
        ax.set_title(f"{MAP_LABELS[map_name]} ({len(heat[map_name])} nāves)")
        ax.set_xticks([])
        ax.set_yticks([])
        fig.colorbar(im, ax=ax, fraction=0.046)
    fig.suptitle("Kur čūska iet bojā: galvas pozīcija pirms nāves (100 spēles katrā kartē)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


# ---------------------------------------------------------------------------

def write_report(rows, best_code, final_table, gifs, reasons_res, heat_counts):
    bold = ' style="font-weight:bold"'
    exp_rows = "\n".join(
        f"<tr{bold if r['code'] == best_code else ''}><td>{r['code']}</td>"
        f"<td>{html.escape(r['desc'])}</td><td>{r['states']}</td>"
        + "".join(f"<td>{r['val'][m]:.1f}</td>" for m in ALL_MAPS)
        + f"<td>{r['val_mean']:.1f}</td><td>{r['minutes']:.1f}</td></tr>" for r in rows)
    fin_rows = "\n".join(
        f"<tr><td>{name}</td>" + "".join(f"<td>{vals[m]:.1f}</td>" for m in ALL_MAPS) + "</tr>"
        for name, vals in final_table.items())
    gif_cells = "".join(
        f"<td><img src='{g['file']}' alt='pēc {g['games']} spēlēm'><br>Pēc {g['games']} spēlēm: "
        f"{g['score']} āboli, beigas — {g['reason']}</td>" for g in gifs)
    best = next(r for r in rows if r["code"] == best_code)
    base = rows[0]
    rand = final_table["Nejaušais"]
    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Čūska, kas mācās — Nikita</title>
<style>
body {{ font-family: Segoe UI, Arial, sans-serif; max-width: 1000px; margin: 30px auto; padding: 0 16px; color: #222; }}
img {{ max-width: 100%; border: 1px solid #ddd; }}
table {{ border-collapse: collapse; margin: 10px 0; }} td, th {{ border: 1px solid #ccc; padding: 4px 9px; text-align: center; }}
figure {{ margin: 18px 0; }} figcaption {{ color: #444; }}
</style></head><body>
<h1>Čūska, kas mācās (Q-learning)</h1>
<p>Atskaiti ģenerē <code>train.py</code>. Katrs eksperiments trenēts {TRAIN_GAMES} spēles (sēklas no 1000),
α un γ kā tabulā, ε no 1 līdz 0,01. Labākais izvēlēts pēc validācijas (sēklas 500–519) kartēs 1–3.
Sava karte (<code>karte.txt</code>) treniņā netiek izmantota: tā ir pārneses pārbaude.</p>
<h2>Saturs</h2>
<ol>
<li><a href="#e">Eksperimentu tabula</a></li>
<li><a href="#f1">1. att. Mācīšanās līkne</a></li>
<li><a href="#f2">2. att. Pirms un pēc: čūska pēc 10, 100 un 1000 spēlēm</a></li>
<li><a href="#f3">3. att. Nejaušais, bāzes un labākais aģents</a></li>
<li><a href="#f4">4. att. Nāves iemesli</a></li>
<li><a href="#f5">5. att. Nāves vietu siltumkarte</a></li>
</ol>

<h2 id="e">Eksperimenti</h2>
<p>1. tabula. Vidēji āboli validācijā (20 spēles katrā kartē, ε = 0). „Stāvokļi” — cik dažādu stāvokļu ir Q tabulā.</p>
<table><tr><th>Kods</th><th>Eksperiments</th><th>Stāvokļi</th>{''.join(f'<th>{MAP_LABELS[m]}</th>' for m in ALL_MAPS)}
<th>Vidēji 1–3</th><th>min</th></tr>
{exp_rows}</table>

<figure id="f1"><img src="fig1_macisanas_likne.png" alt="Mācīšanās līkne">
<figcaption><b>1. att.</b> Āboli treniņa spēlēs (slīdošais vidējais no 100). Sākumā ε ≈ 1 un čūska kustas nejauši;
kad ε samazinās, rezultāts aug. E4–E6, E8 un E9 trenējas visās trīs kartēs pēc kārtas, tāpēc to līknes ir zemākas
(karte_3 ir grūtāka). Validācijā (1. tabula) tomēr labākais ir E9, jo tas vienīgais labi spēlē karte_3.</figcaption></figure>

<figure id="f2"><table><tr>{gif_cells}</tr></table>
<figcaption><b>2. att.</b> Labākā eksperimenta ({best_code}) Q tabula pēc 10, 100 un 1000 treniņa spēlēm, spēle kartē
karte_1 (sēkla 500, ε = 0). Pēc 10 spēlēm tabula gandrīz tukša, čūska drīz ietriecas; pēc 1000 spēlēm tā mērķtiecīgi
ķer ābolus.</figcaption></figure>

<figure id="f3"><img src="fig3_salidzinajums.png" alt="Salīdzinājums">
<figcaption><b>3. att.</b> Gala salīdzinājums turnīra sēklās 42–61. Nejaušais aģents apēd vidēji
{mean([rand[m] for m in TRAIN_MAPS]):.1f} ābolus, bāzes (E1) {mean([final_table['Bāze (E1)'][m] for m in TRAIN_MAPS]):.1f},
labākais ({best_code}) {mean([final_table[f'Labākais ({best_code})'][m] for m in TRAIN_MAPS]):.1f} kartēs 1–3.</figcaption></figure>
<table><tr><th>Aģents</th>{''.join(f'<th>{MAP_LABELS[m]}</th>' for m in ALL_MAPS)}</tr>{fin_rows}</table>

<figure id="f4"><img src="fig4_naves_iemesli.png" alt="Nāves iemesli">
<figcaption><b>4. att.</b> Kā beidzas spēles. „Riņķošana” — čūska pārāk ilgi nevar atrast ābolu (bada nāve).
Bāzes aģents kartēs ar sienām bieži riņķo, labākais biežāk iet bojā, ietriecoties savā ķermenī, kad ir jau garš.</figcaption></figure>

<figure id="f5"><img src="fig5_siltumkarte.png" alt="Siltumkarte">
<figcaption><b>5. att.</b> Labākā aģenta nāves vietas (100 spēles katrā kartē). Kartēs ar sienām nāves sakoncentrējas
pie iekšējām sienām un šaurajās ejās.</figcaption></figure>
</body></html>
"""
    (REPORT / "report.html").write_text(page, encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    REPORT.mkdir(exist_ok=True)
    rows, curves, agents, snaps_all = [], {}, {}, {}
    for code, desc, cfg in EXPERIMENTS:
        started = time.perf_counter()
        agent, scores, snaps = train(cfg)
        val = evaluate(agent, ALL_MAPS, VAL_SEEDS)
        val_means = {m: mean(val[m]["scores"]) for m in ALL_MAPS}
        minutes = (time.perf_counter() - started) / 60
        row = {"code": code, "desc": desc, "features": cfg["features"], "states": len(agent.q),
               "val": val_means, "val_mean": mean([val_means[m] for m in TRAIN_MAPS]), "minutes": minutes}
        rows.append(row)
        curves[code], agents[code], snaps_all[code] = scores, agent, snaps
        print(f"{code} {desc:<42} " + " ".join(f"{m}={val_means[m]:5.1f}" for m in ALL_MAPS)
              + f"  vid.1–3={row['val_mean']:5.1f}  stāvokļi={len(agent.q)}  {minutes:.1f} min", flush=True)

    best = max(rows, key=lambda r: r["val_mean"])
    best_code = best["code"]
    best_agent = agents[best_code]
    best_agent.save(Q_PATH)
    print(f"\nLabākais: {best_code}. Q tabula saglabāta: {Q_PATH}")

    # Gala salīdzinājums turnīra sēklās
    random_agent = RandomAgent("basic", seed=SEED)
    contenders = {"Nejaušais": random_agent, "Bāze (E1)": agents["E1"], f"Labākais ({best_code})": best_agent}
    final_res = {name: evaluate(a, ALL_MAPS, TOURNAMENT_SEEDS) for name, a in contenders.items()}
    final_table = {name: {m: mean(res[m]["scores"]) for m in ALL_MAPS} for name, res in final_res.items()}
    for name, vals in final_table.items():
        print(f"{name:<16} " + " ".join(f"{m}={vals[m]:5.1f}" for m in ALL_MAPS))

    # Grafiki
    plot_learning(curves, REPORT / "fig1_macisanas_likne.png")
    gifs = []
    for games, snap in sorted(snaps_all[best_code].items()):
        file = f"fig2_pec_{games}.gif"
        score, reason, frames = make_gif(snap, "karte_1", 500, REPORT / file, f"pēc {games} spēlēm")
        gifs.append({"games": games, "file": file, "score": score, "reason": reason})
    plot_comparison(final_table, REPORT / "fig3_salidzinajums.png")
    plot_reasons({k: final_res[k] for k in ("Bāze (E1)", f"Labākais ({best_code})")},
                 REPORT / "fig4_naves_iemesli.png")
    heat_res = evaluate(best_agent, ALL_MAPS, HEATMAP_SEEDS)
    heat = {m: heat_res[m]["cells"] for m in ALL_MAPS}
    plot_heatmap(heat, REPORT / "fig5_siltumkarte.png")
    write_report(rows, best_code, final_table, gifs, final_res, {m: len(heat[m]) for m in ALL_MAPS})

    summary = {
        "experiments": rows,
        "best": best_code,
        "final_tournament_seeds": final_table,
        "final_reasons": {name: {m: res[m]["reasons"] for m in ALL_MAPS} for name, res in final_res.items()},
        "heatmap_reasons": {m: heat_res[m]["reasons"] for m in ALL_MAPS},
        "heatmap_mean": {m: mean(heat_res[m]["scores"]) for m in ALL_MAPS},
        "snapshots": gifs,
        "learning_curve_ma100_every50": {c: [round(v, 2) for v in moving_average(s)[::50]] for c, s in curves.items()},
    }
    (REPORT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Atskaite: {REPORT / 'report.html'}")


if __name__ == "__main__":
    main()
