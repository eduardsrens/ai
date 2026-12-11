"""Grafiskā vide: ātrs treniņš tiešraidē.

    python signs/Nikita/live.py

Logs atveras uzreiz. Modelis mācās ar katru 8. treniņa attēlu (train_df.iloc[::8]) dažas epohas,
un logs pats atjaunojas: loss un validācijas precizitātes līknes, epohas numurs un 9 validācijas zīmes
ar modeļa minējumu (zaļš rāmītis — pareizi, sarkans — kļūda). Darbs beidzas 1–2 minūtēs.
Testa kopu šeit nelieto, un šos skaitļus eksperimentu tabulā neliek.
"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CLASS_NAMES, DATA_DIR, DEVICE, SEED, get_gtsrb_data, load_arrays,  # noqa: E402
                    predict, run_training, split_train_val)

EPOCHS = 8
CFG = dict(model="deep", bn=True, dropout=0.3, augment=True, cosine=True, roi=True)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    import matplotlib
    import matplotlib.pyplot as plt
    from PIL import Image

    plt.ion()
    fig = plt.figure(figsize=(14, 7.5))
    fig.canvas.manager.set_window_title("Ceļa zīmes: treniņš tiešraidē — Nikita")
    ax_loss = fig.add_axes([0.05, 0.56, 0.38, 0.34])
    ax_acc = fig.add_axes([0.05, 0.08, 0.38, 0.34])
    sign_axes = [fig.add_axes([0.5 + (i % 3) * 0.165, 0.64 - (i // 3) * 0.29, 0.14, 0.22]) for i in range(9)]
    title = fig.suptitle("Ielādē attēlus ...", fontsize=14)
    for ax in sign_axes:
        ax.axis("off")
    plt.show(block=False)
    plt.pause(0.05)

    started = time.perf_counter()
    train_df, _ = get_gtsrb_data()
    tr_df, va_df = split_train_val(train_df)          # seed = 42, dalīts pa sērijām
    tr_df = tr_df.iloc[::8].reset_index(drop=True)    # katrs 8. attēls: visas klases, nevis pirmās N
    va_df = va_df.iloc[::4].reset_index(drop=True)

    def progress(i, n):
        title.set_text(f"Ielādē attēlus ... {i}/{n}")
        plt.pause(0.001)

    train = load_arrays(tr_df, roi=True, progress=progress)
    val = load_arrays(va_df, roi=True, progress=progress)
    print(f"Treniņam {len(train[0])}, validācijai {len(val[0])} attēli, ierīce {DEVICE}")

    rng = np.random.default_rng(SEED)
    shown = rng.choice(len(val[0]), 9, replace=False)
    va_rows = va_df.to_dict("records")
    originals = [Image.open(DATA_DIR / va_rows[i]["Path"]).convert("RGB") for i in shown]
    batch_x, batch_loss = [], []

    def draw_signs(model):
        proba = predict(model, val[0][shown])
        for ax, img, p, idx in zip(sign_axes, originals, proba, shown):
            ax.clear()
            ax.imshow(img)
            ax.set_xticks([])
            ax.set_yticks([])
            guess = int(p.argmax())
            ok = guess == val[1][idx]
            for spine in ax.spines.values():
                spine.set_edgecolor("#1e9e3a" if ok else "#d62828")
                spine.set_linewidth(4)
            ax.set_title(f"{CLASS_NAMES[guess][:20]}: {p[guess] * 100:.0f} %", fontsize=9,
                         color="#1e7a32" if ok else "#c01818")
            ax.set_xlabel(f"patiesā: {CLASS_NAMES[val[1][idx]][:20]}", fontsize=8)

    def on_batch(epoch, b, n, loss):
        batch_x.append(epoch - 1 + b / n)
        batch_loss.append(loss)
        if b % 5 == 0 or b == n:
            if ax_loss.lines:
                ax_loss.lines[0].set_data(batch_x, batch_loss)
            else:
                ax_loss.plot(batch_x, batch_loss, color="#9aa7c7", lw=1, label="treniņa loss (pa batch)")
            ax_loss.set_xlim(0, EPOCHS + 0.2)
            ax_loss.relim()
            ax_loss.autoscale_view(scalex=False)
            title.set_text(f"Epoha {epoch}/{EPOCHS}: batch {b}/{n}, loss {loss:.3f}")
            plt.pause(0.001)

    def on_epoch(epoch, h, model):
        ep = np.arange(1, epoch + 1)
        ax_loss.clear()
        ax_loss.plot(batch_x, batch_loss, color="#9aa7c7", lw=1, label="treniņa loss (pa batch)")
        ax_loss.plot(ep, h["val_loss"], "o-", color="#d0602e", lw=2, label="validācijas loss")
        ax_loss.set_title("Loss")
        ax_loss.set_xlabel("Epoha")
        ax_loss.set_xlim(0, EPOCHS + 0.2)
        ax_loss.legend(fontsize=9)
        ax_loss.grid(alpha=0.3)
        ax_acc.clear()
        ax_acc.plot(ep, np.array(h["train_acc"]) * 100, "o--", color="#4a7bd0", label="treniņš")
        ax_acc.plot(ep, np.array(h["val_acc"]) * 100, "o-", color="#2e9e4f", lw=2, label="validācija")
        ax_acc.set_title("Precizitāte, %")
        ax_acc.set_xlabel("Epoha")
        ax_acc.set_xlim(0.8, EPOCHS + 0.2)
        ax_acc.set_ylim(0, 100)
        ax_acc.legend(loc="lower right", fontsize=9)
        ax_acc.grid(alpha=0.3)
        draw_signs(model)
        title.set_text(f"Epoha {epoch}/{EPOCHS}: validācijas precizitāte {h['val_acc'][-1] * 100:.1f} %, "
                       f"{time.perf_counter() - started:.0f} s")
        plt.pause(0.05)

    model, h = run_training(CFG, train, val, EPOCHS, on_epoch=on_epoch, on_batch=on_batch)
    title.set_text(f"Gatavs pēc {time.perf_counter() - started:.0f} s: labākā validācijas precizitāte "
                   f"{max(h['val_acc']) * 100:.1f} % ({h['best_epoch']}. epohā). Aizver logu, lai beigtu.")
    print(title.get_text())
    plt.ioff()
    if matplotlib.get_backend().lower() != "agg":
        plt.show()


if __name__ == "__main__":
    main()
