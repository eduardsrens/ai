"""Gala vērtējums testa kopā un atskaite report/report.html.

    python signs/Nikita/evaluate.py     # pēc train.py

Testa kopu izmanto tikai šeit, vienreiz labākajam modelim (pēc validācijas).
"""
import html
import json
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (CLASS_NAMES, DATA_DIR, DEVICE, HISTORY_PATH, NUM_CLASSES, REPORT_DIR,  # noqa: E402
                    WEIGHTS_PATH, build_model, get_all, predict, to_tensor)

# Kļūdu skaidrojumi, ko uzrakstīju pats, apskatot attēlus (atslēga — testa attēla ceļš).
# Ja pēc jauna treniņa kļūdas ir citas, atskaite norāda uz README.md.
ERROR_NOTES = {
    "Test/07330.png": "Zīme nofotografēta pretgaismā: fons ir gaišas debesis, bet pati zīme gandrīz melna, un "
                      "cipari saplūst vienā tumšā laukumā. 100 un 120 atšķiras tikai ar vidējo ciparu, kas šeit "
                      "nav salasāms, tāpēc modelis redz „apaļa ātruma zīme ar trim cipariem” un izvēlas 120.",
    "Test/02494.png": "Tumšs, izplūdis kadrs (42×48 px) ar sarkanīgu tonējumu, virs zīmes ir vēl citas zīmes "
                      "atspīdumi. Cipara 5 augšējā horizontālā svītra nav redzama, un apakšējā daļa 5 un 3 ir "
                      "vienāda, tāpēc 50 izskatās pēc 30.",
    "Test/05934.png": "Zīmei priekšā pa diagonāli iet koka stumbrs, un attēls ir pārgaismots: dzeltenais rombs "
                      "kļuvis bāli zilgans. Modelis liektu baltu joslu uz gaiša, zilgana fona sajauc ar apļveida "
                      "kustības zīmes baltajām bultām. Tā pati fiziskā zīme testa kopā ir vairākos kadros, tāpēc "
                      "pāris „Galvenais ceļš → Apļveida kustība” ir arī biežākais 2. tabulā.",
}


def load_model():
    ckpt = torch.load(WEIGHTS_PATH, map_location=DEVICE)
    model = build_model(ckpt["cfg"], ckpt["mean"], ckpt["std"]).to(DEVICE)
    model.load_state_dict(ckpt["state"])
    model.eval()
    return model, ckpt


def original(row):
    return Image.open(DATA_DIR / row["Path"]).convert("RGB")


def sharpness(x):
    """Laplasa operatora dispersija: jo mazāka, jo izplūdušāks attēls."""
    g = x.astype(np.float32).mean(axis=2)
    lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
    return lap.var()


def frame(ax, ok):
    color = "#1e9e3a" if ok else "#d62828"
    for spine in ax.spines.values():
        spine.set_edgecolor(color)
        spine.set_linewidth(4)
    ax.set_xticks([])
    ax.set_yticks([])


def short(name, n=22):
    return name if len(name) <= n else name[:n - 1] + "…"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

    REPORT_DIR.mkdir(exist_ok=True)
    model, ckpt = load_model()
    roi = ckpt["cfg"]["roi"]
    (x_tr, y_tr), _, (x_te, y_te), (tr_df, va_df, te_df) = get_all(roi=roi)
    proba = predict(model, x_te)
    pred = proba.argmax(1)
    acc = accuracy_score(y_te, pred)
    macro_f1 = f1_score(y_te, pred, average="macro")
    per_class_f1 = f1_score(y_te, pred, average=None)
    print(f"Modelis {ckpt['code']}: testa accuracy {acc * 100:.2f} %, macro F1 {macro_f1:.4f}")
    history = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    te_rows = te_df.to_dict("records")

    # 0. Izpēte: klašu lielums un 3 paraugi no katras klases (no dažādām sērijām)
    counts = np.bincount(y_tr, minlength=NUM_CLASSES)
    fig = plt.figure(figsize=(14, 8))
    ax = fig.add_axes([0.05, 0.66, 0.92, 0.29])
    ax.bar(range(NUM_CLASSES), counts, color="#4a7bd0")
    ax.set_xticks(range(NUM_CLASSES))
    ax.tick_params(axis="x", labelsize=7)
    ax.set_title(f"Treniņa attēli katrā klasē (no {counts.min()} līdz {counts.max()})")
    ax.set_xlabel("ClassId")
    tr_rows = tr_df.to_dict("records")
    for k in range(NUM_CLASSES):
        members = np.where(y_tr == k)[0]
        col, row = k % 11, k // 11
        for j, frac in enumerate((0.15, 0.5, 0.85)):
            sub = fig.add_axes([0.01 + col * 0.09 + j * 0.029, 0.46 - row * 0.145, 0.027, 0.09])
            sub.imshow(original(tr_rows[int(members[int(frac * (len(members) - 1))])]))
            sub.axis("off")
            if j == 1:
                sub.set_title(f"{k}. {short(CLASS_NAMES[k], 16)}", fontsize=7)
    fig.savefig(REPORT_DIR / "fig0_izpete.png", dpi=100)
    plt.close(fig)

    # 2. Zīmju minēšanas režģis: 4 tumšas, 4 izplūdušas, 4 slīpas, 3 nejaušas un pārliecinātākā kļūda
    gray = x_te.astype(np.float32).mean(axis=3)
    brightness = gray.reshape(len(x_te), -1).mean(1)
    sharp = np.array([sharpness(x) for x in x_te])
    widths = (te_df["Roi.X2"] - te_df["Roi.X1"]).to_numpy(dtype=float)
    heights = (te_df["Roi.Y2"] - te_df["Roi.Y1"]).to_numpy(dtype=float)
    tilt = np.abs(np.log(widths / heights))           # zīme nofotografēta slīpi: rāmītis nav kvadrāts
    chosen, tags = [], []

    def pick(order, n, tag):
        used = set()
        for idx in order:
            idx = int(idx)
            if len(used) >= n:
                break
            if idx in chosen or y_te[idx] in used:
                continue
            used.add(y_te[idx])
            chosen.append(idx)
            tags.append(tag)

    pick(np.argsort(brightness), 4, "tumšs")
    bright_enough = np.where(brightness >= np.median(brightness))[0]
    pick(bright_enough[np.argsort(sharp[bright_enough])], 4, "izplūdis")
    pick(np.argsort(-tilt), 4, "slīps")
    pick(np.random.default_rng(42).permutation(len(x_te)), 3, "nejaušs")
    wrong = np.where(pred != y_te)[0]
    worst = wrong[np.argsort(-proba[wrong, pred[wrong]])]
    chosen.append(int(worst[0]))
    tags.append("kļūda")
    fig, axes = plt.subplots(4, 4, figsize=(12, 14))
    for ax, idx, tag in zip(axes.flat, chosen, tags):
        ax.imshow(original(te_rows[idx]))
        top = np.argsort(-proba[idx])[:2]
        ok = pred[idx] == y_te[idx]
        frame(ax, ok)
        ax.set_title(f"[{tag}] patiesā: {short(CLASS_NAMES[y_te[idx]])}", fontsize=8.5)
        ax.set_xlabel(f"{short(CLASS_NAMES[top[0]])}: {proba[idx, top[0]] * 100:.0f} %\n"
                      f"{short(CLASS_NAMES[top[1]])}: {proba[idx, top[1]] * 100:.0f} %", fontsize=8.5)
    fig.suptitle("Modeļa minējumi testa zīmēm (zaļš — pareizi, sarkans — kļūda)", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    fig.savefig(REPORT_DIR / "fig2_minesana.png", dpi=85)
    plt.close(fig)
    grid_wrong = sum(1 for i in chosen[:-1] if pred[i] != y_te[i])

    # 4. Kļūdu matrica 43 × 43
    cm = confusion_matrix(y_te, pred, labels=range(NUM_CLASSES))
    fig, ax = plt.subplots(figsize=(11, 10))
    shown = np.log1p(cm)
    im = ax.imshow(shown, cmap="viridis")
    ax.set_xticks(range(NUM_CLASSES))
    ax.set_yticks(range(NUM_CLASSES))
    ax.tick_params(labelsize=7)
    ax.set_xlabel("Prognozētā klase")
    ax.set_ylabel("Patiesā klase")
    ax.set_title("Kļūdu matrica 43 × 43 (krāsa: log(1 + skaits))")
    off = cm.copy()
    np.fill_diagonal(off, 0)
    for i, j in zip(*np.where(off > 0)):
        ax.text(j, i, str(off[i, j]), ha="center", va="center", fontsize=6, color="white")
    fig.colorbar(im, fraction=0.046)
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig3_kludu_matrica.png", dpi=90)
    plt.close(fig)
    pairs = sorted(((off[i, j], i, j) for i in range(NUM_CLASSES) for j in range(NUM_CLASSES) if off[i, j]),
                   reverse=True)[:8]

    # 5. Filtru redze: pirmā Conv2D slāņa feature maps vienai zīmei
    sample_idx = int(np.where((y_te == 14) & (pred == 14))[0][0])   # STOP zīme
    with torch.no_grad():
        maps = model.first_conv(to_tensor(x_te[sample_idx:sample_idx + 1]).to(DEVICE))[0].cpu().numpy()
    strongest = np.argsort(-maps.reshape(len(maps), -1).std(1))[:8]
    fig, axes = plt.subplots(1, 9, figsize=(15, 2.4))
    axes[0].imshow(x_te[sample_idx])
    axes[0].set_title("ieeja 32×32", fontsize=9)
    for ax, k in zip(axes[1:], strongest):
        ax.imshow(maps[k], cmap="gray")
        ax.set_title(f"filtrs {k}", fontsize=9)
    for ax in axes:
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig4_feature_maps.png", dpi=100)
    plt.close(fig)

    # 6. 3 pārliecinātākās kļūdas
    top3 = worst[:3]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6))
    errors = []
    for ax, idx in zip(axes, top3):
        ax.imshow(original(te_rows[idx]))
        frame(ax, False)
        ax.set_title(f"patiesā: {CLASS_NAMES[y_te[idx]]}\nmodelis: {CLASS_NAMES[pred[idx]]} "
                     f"({proba[idx, pred[idx]] * 100:.1f} %)", fontsize=9)
        errors.append({"index": int(idx), "path": te_rows[idx]["Path"], "true": int(y_te[idx]),
                       "pred": int(pred[idx]), "confidence": float(proba[idx, pred[idx]]),
                       "size": [int(te_rows[idx]["Width"]), int(te_rows[idx]["Height"])]})
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig5_kludas.png", dpi=100)
    plt.close(fig)
    for e in errors:
        print(f"Kļūda: {e['path']} {e['size']} patiesā {CLASS_NAMES[e['true']]} -> "
              f"{CLASS_NAMES[e['pred']]} {e['confidence'] * 100:.1f} %")

    worst_classes = np.argsort(per_class_f1)[:5]
    summary = {"model": ckpt["code"], "test_accuracy": acc, "macro_f1": macro_f1,
               "errors": int((pred != y_te).sum()), "top_errors": errors,
               "confused_pairs": [{"true": int(i), "pred": int(j), "count": int(n)} for n, i, j in pairs],
               "worst_classes": [{"class": int(k), "f1": float(per_class_f1[k])} for k in worst_classes]}
    (REPORT_DIR / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    write_html(history, summary, pairs, worst_classes, per_class_f1, counts, grid_wrong)
    print(f"Atskaite: {REPORT_DIR / 'report.html'}")


def min_loss_epoch(h):
    return min(range(len(h["val_loss"])), key=lambda i: h["val_loss"][i]) + 1


def write_html(history, s, pairs, worst_classes, per_class_f1, counts, grid_wrong):
    exps = history["experiments"]
    rows = "".join(
        "<tr{cls}><td>{code}</td><td>{desc}</td><td>{ep}</td><td>{ml}</td><td>{be}</td><td>{acc:.2f}</td></tr>".format(
            cls=' class="best"' if e["code"] == history["best"] else "", code=e["code"],
            desc=html.escape(e["desc"]), ep=e["epochs"], ml=min_loss_epoch(e["history"]), be=e["best_epoch"],
            acc=e["best_val_acc"] * 100)
        for e in exps)
    pair_rows = "".join(f"<tr><td>{html.escape(CLASS_NAMES[i])}</td><td>{html.escape(CLASS_NAMES[j])}</td>"
                        f"<td>{n}</td></tr>" for n, i, j in pairs)
    worst_rows = "".join(f"<tr><td>{k}</td><td>{html.escape(CLASS_NAMES[k])}</td><td>{per_class_f1[k]:.3f}</td>"
                         f"<td>{counts[k]}</td></tr>" for k in worst_classes)
    err_items = ""
    for e in s["top_errors"]:
        note = ERROR_NOTES.get(e["path"], "Skaidrojums — README.md sadaļā „Kļūdu analīze”.")
        err_items += (f"<li><b>{html.escape(CLASS_NAMES[e['true']])}</b> → modelis "
                      f"<b>{html.escape(CLASS_NAMES[e['pred']])}</b> ({e['confidence'] * 100:.1f} %), "
                      f"attēls {e['size'][0]}×{e['size'][1]} px. {html.escape(note)}</li>")
    best = next(e for e in exps if e["code"] == history["best"])
    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Ceļa zīmju atpazīšana — Nikita</title>
<style>
body {{ font-family: Segoe UI, Arial, sans-serif; max-width: 1050px; margin: 30px auto; padding: 0 16px; color: #222; }}
img {{ max-width: 100%; border: 1px solid #ddd; }}
table {{ border-collapse: collapse; margin: 10px 0; }} td, th {{ border: 1px solid #ccc; padding: 4px 9px; }}
tr.best {{ font-weight: bold; background: #eef6ee; }}
figure {{ margin: 20px 0; }} figcaption {{ color: #444; }}
</style></head><body>
<h1>Ceļa zīmju atpazīšana (GTSRB)</h1>
<p>Atskaiti ģenerē <code>evaluate.py</code>. Labākais modelis pēc validācijas: <b>{best['code']}</b>
({html.escape(best['desc'])}). Testa kopā (12 630 attēlu): <b>accuracy {s['test_accuracy'] * 100:.2f} %</b>,
<b>macro F1 {s['macro_f1']:.4f}</b>, kļūdas {s['errors']}.</p>

<h2>Saturs</h2>
<ol start="0">
<li><a href="#f0">0. att. Datu izpēte</a></li>
<li><a href="#f1">1. att. Treniņa līknes un eksperimenti</a></li>
<li><a href="#f2">2. att. Zīmju minēšanas režģis</a></li>
<li><a href="#f3">3. att. Kļūdu matrica 43 × 43</a></li>
<li><a href="#f4">4. att. Filtru redze (feature maps)</a></li>
<li><a href="#f5">5. att. 3 pārliecinātākās kļūdas</a></li>
</ol>

<figure id="f0"><img src="fig0_izpete.png" alt="Izpēte">
<figcaption><b>0. att.</b> Augšā treniņa attēlu skaits katrā klasē, apakšā 3 paraugi no katras klases (no dažādām
sērijām). Daudzi attēli ir ļoti tumši vai izplūduši. Klases nav
līdzsvarotas: lielākajā ir {counts.max() / counts.min():.0f} reizes vairāk attēlu nekā mazākajā, tāpēc papildus
accuracy skatos arī macro F1.</figcaption></figure>

<h2 id="f1">Eksperimenti</h2>
<p>1. tabula. Visi eksperimenti salīdzināti validācijas kopā (split_train_val, sērijas nejaušā kārtībā, seed = 42).
„Mazākais val. loss” — epoha, pēc kuras validācijas loss vairs nekrītas (pārmācīšanās sākums, sarkanā līnija
1. att.). Labākā epoha — epoha ar augstāko validācijas precizitāti; modelis saglabāts tajā.</p>
<table><tr><th>Kods</th><th>Eksperiments</th><th>Epohas</th><th>Mazākais val. loss</th><th>Labākā epoha</th>
<th>Validācija, %</th></tr>
{rows}</table>
<figure><img src="fig1_liknes.png" alt="Līknes">
<figcaption><b>1. att.</b> Augšā treniņa (pelēka raustīta) un validācijas loss katram eksperimentam (log skala),
apakšā validācijas precizitāte. Bez augmentācijas (E1–E4) treniņa loss jau 3.–4. epohā ir 10–100 reizes mazāks par
validācijas loss: tīkls iegaumē treniņa sērijas, un validācijas loss pēc 5.–7. epohas vairs nekrītas — tā ir
pārmācīšanās. BatchNorm (E4) validācijas loss samazina vairāk nekā 5 reizes, bet treniņa loss tik un tā nokrītas gandrīz līdz 0. Ar augmentāciju un Dropout (E5, E6) treniņa
loss krītas lēnāk un paliek tuvu validācijas loss; E6 tie sāk šķirties tikai ap 9. epohu, un validācijas precizitāte
līdz beigām nekrītas. Tāpēc katrā eksperimentā saglabāju epohu ar labāko validācijas precizitāti.</figcaption></figure>

<figure id="f2"><img src="fig2_minesana.png" alt="Minēšanas režģis">
<figcaption><b>2. att.</b> 16 testa zīmes: 4 tumšākās, 4 izplūdušākās (no pietiekami gaišajām), 4 slīpākās
(zīmes rāmītis visvairāk atšķiras no kvadrāta), 3 nejaušas un pārliecinātākā kļūda (visas no dažādām klasēm). Zem
attēla — divas varbūtīgākās klases ar pārliecību. No pirmajām 15 zīmēm modelis kļūdījās {grid_wrong}: arī ļoti tumšas
zīmes tas atpazīst, jo treniņā tādu ir daudz un augmentācija maina gaišumu un kontrastu.</figcaption></figure>

<figure id="f3"><img src="fig3_kludu_matrica.png" alt="Kļūdu matrica">
<figcaption><b>3. att.</b> Kļūdu matrica (krāsa logaritmiskā skalā, skaitļi ārpus diagonāles — kļūdu skaits).
Gandrīz viss ir uz diagonāles. Biežāk jauktās „dvīņu zīmes” (2. tabula) ir trijstūra brīdinājuma zīmes ar vertikālu
melnu simbolu (Bīstami pagriezieni → Citas briesmas, Citas briesmas → Luksofors): 32×32 pikseļos izplūdis „!”, līkums
un luksofors izskatās kā viena vertikāla svītra. Ātruma ierobežojumi jaucas savā starpā (60 → 80, 120 → 80), jo
atšķiras tikai cipari. Pāri „Galvenais ceļš → Apļveida kustība” veido gandrīz tikai divas fiziskās zīmes: viena
pārgaismota ar koka stumbru priekšā, otra ļoti izplūdusi.</figcaption></figure>
<p>2. tabula. Biežāk jauktie pāri.</p>
<table><tr><th>Patiesā</th><th>Modelis teica</th><th>Reizes</th></tr>{pair_rows}</table>
<p>3. tabula. Klases ar zemāko F1 (macro F1 ir visu 43 klašu F1 vidējais, tāpēc viena vāja klase to samazina vairāk
nekā accuracy).</p>
<table><tr><th>ClassId</th><th>Zīme</th><th>F1</th><th>Treniņa attēli</th></tr>{worst_rows}</table>

<figure id="f4"><img src="fig4_feature_maps.png" alt="Feature maps">
<figcaption><b>4. att.</b> STOP zīme un 8 pirmā Conv2D slāņa feature maps (filtri ar lielāko aktivācijas
izkliedi; gaišs — filtrs šajā vietā reaģē stipri). Šajā treniņā filtri 27 un 17 reaģē uz zīmes augšējo malu
(horizontālas malas), 16 un 9 — uz kreiso un apakšējo malu (malas citā virzienā), 7 — uz visu sarkano laukumu
(krāsa), bet 14 un 11 izceļ burtu kontūras. Nākamie slāņi no šīm vienkāršajām malām un krāsām saliek formas un
simbolus.</figcaption></figure>

<figure id="f5"><img src="fig5_kludas.png" alt="Kļūdas">
<figcaption><b>5. att.</b> 3 testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību.</figcaption></figure>
<ol>{err_items}</ol>
</body></html>
"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    main()
