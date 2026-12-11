"""Pilnais treniņš: visi eksperimenti, labākā modeļa svari un treniņa līknes.

    python signs/Nikita/train.py      # ar GPU ~10 min, ar CPU vairākas stundas

Eksperimentus salīdzina VALIDĀCIJAS kopā (split_train_val, seed=42). Testa kopu šeit neizmanto.
Rezultāts: signs/Nikita/data/best_model.pt (Git ignorē) un report/experiments.json, report/fig1_liknes.png.
"""
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DEVICE, HISTORY_PATH, REPORT_DIR, WEIGHTS_PATH, get_all, run_training  # noqa: E402

EXPERIMENTS = [
    ("E1", "Bāze: 2 Conv2D, viss attēls 32×32", dict(model="base", roi=False), 12),
    ("E2", "+ zīme izgriezta pēc Roi", dict(model="base", roi=True), 12),
    ("E3", "Dziļāks: 3 bloki pa 2 Conv2D", dict(model="deep", bn=False, roi=True), 12),
    ("E4", "+ BatchNorm", dict(model="deep", bn=True, roi=True), 12),
    ("E5", "+ Dropout 0,3, augmentācija, kosinusa lr, 20 epohas", dict(model="deep", bn=True, dropout=0.3, augment=True,
                                                           cosine=True, roi=True), 20),
    ("E6", "+ klašu svari", dict(model="deep", bn=True, dropout=0.3, augment=True, cosine=True,
                                 class_weights=True, roi=True), 20),
]


def plot_curves(results, path):
    """Augšā katram eksperimentam treniņa un validācijas loss (log skala), apakšā validācijas precizitāte.
    Vertikālā līnija — epoha ar mazāko validācijas loss: pēc tās validācijas loss vairs nekrītas, lai gan treniņa
    loss turpina kristies, t. i., sākas pārmācīšanās."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(13, 10))
    grid = fig.add_gridspec(3, 3, height_ratios=[1, 1, 1.25], hspace=0.45, wspace=0.25)
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    max_epochs = max(len(r["history"]["val_loss"]) for r in results)
    for k, r in enumerate(results[:6]):
        h = r["history"]
        ax = fig.add_subplot(grid[k // 3, k % 3])
        ep = range(1, len(h["val_loss"]) + 1)
        ax.plot(ep, h["train_loss"], "--", color="#888", lw=1.4, label="treniņš")
        ax.plot(ep, h["val_loss"], color=colors[k], lw=2, label="validācija")
        best = min(range(len(h["val_loss"])), key=lambda i: h["val_loss"][i]) + 1
        ax.axvline(best, color="#d62828", lw=1, ls=":")
        ax.plot(best, h["val_loss"][best - 1], "o", color="#d62828", ms=6)
        ax.text(best, 1.5, f" {best}.", color="#d62828", fontsize=8, va="top")
        ax.set_yscale("log")
        ax.set_ylim(5e-4, 2)
        ax.set_xlim(0.5, max_epochs + 0.5)
        ax.set_title(f"{r['code']}: loss", fontsize=10)
        ax.grid(alpha=0.3, which="both")
        if k == 0:
            ax.legend(fontsize=8, loc="lower left")
    ax = fig.add_subplot(grid[2, :])
    for k, r in enumerate(results):
        h = r["history"]
        ep = range(1, len(h["val_acc"]) + 1)
        ax.plot(ep, [a * 100 for a in h["val_acc"]], "o-", ms=3, color=colors[k % len(colors)], lw=1.8,
                label=r["code"])
    ax.set_title("Validācijas precizitāte, %")
    ax.set_xlabel("Epoha")
    ax.set_ylim(85, 100)
    ax.set_xlim(0.5, max_epochs + 0.5)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9, loc="lower right", ncol=6)
    fig.suptitle("Treniņa līknes. Sarkanā līnija — mazākais validācijas loss; pēc tās sākas pārmācīšanās", fontsize=12)
    fig.savefig(path, dpi=90, bbox_inches="tight")
    plt.close(fig)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print(f"Ierīce: {DEVICE}")
    REPORT_DIR.mkdir(exist_ok=True)
    data = {}
    results = []
    best = None
    for code, desc, cfg, epochs in EXPERIMENTS:
        roi = cfg["roi"]
        if roi not in data:
            data[roi] = get_all(roi=roi)
        (tr, va, _, _) = data[roi]

        def report(epoch, h, model, code=code):
            print(f"  {code} epoha {epoch:2d}: loss {h['train_loss'][-1]:.4f} / {h['val_loss'][-1]:.4f}, "
                  f"acc {h['train_acc'][-1] * 100:.2f} / {h['val_acc'][-1] * 100:.2f} %, "
                  f"{h['seconds'][-1]:.1f} s", flush=True)
            # līknes atjaunojas katras epohas beigās (var atvērt report/fig1_liknes.png treniņa laikā)
            plot_curves(results + [{"code": code, "history": h}], REPORT_DIR / "fig1_liknes.png")

        model, hist = run_training(cfg, tr, va, epochs, on_epoch=report)
        best_val = max(hist["val_acc"])
        print(f"{code} {desc}: labākā validācijas precizitāte {best_val * 100:.2f} % ({hist['best_epoch']}. epohā)\n",
              flush=True)
        results.append({"code": code, "desc": desc, "cfg": cfg, "epochs": epochs, "best_val_acc": best_val,
                        "best_epoch": hist["best_epoch"], "history": hist})
        if best is None or best_val > best[0]:
            best = (best_val, code, cfg, model)
            torch.save({"code": code, "cfg": cfg, "state": model.state_dict(),
                        "mean": hist["mean"], "std": hist["std"]}, WEIGHTS_PATH)

    print(f"Labākais pēc validācijas: {best[1]} ({best[0] * 100:.2f} %). Svari: {WEIGHTS_PATH}")
    HISTORY_PATH.write_text(json.dumps({"best": best[1], "experiments": results}, ensure_ascii=False, indent=1),
                            encoding="utf-8")
    plot_curves(results, REPORT_DIR / "fig1_liknes.png")
    print("Tagad palaid evaluate.py, lai novērtētu testa kopā un izveidotu report.html.")


if __name__ == "__main__":
    main()
