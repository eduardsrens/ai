"""IMDB atsauksmju sentimenta klasifikators (Nikita).

    python imdb/Nikita/nikita_imdb.py                # eksperimenti, gala modelis, grafiki un report/report.html
    python imdb/Nikita/nikita_imdb.py --interactive  # ieraksti savu atsauksmi un redzi prognozi

Darba gaita:
  1. Datu izpēte: 4 nejauši treniņa ieraksti.
  2. Teksta attīrīšana: HTML tagi, HTML simboli, mazie burti, liekās atstarpes.
  3. Bāzes modelis: TF-IDF (tikai vārdi) + loģistiskā regresija.
  4. Eksperimenti: n-grammas, vārdnīcas izmērs, stop-vārdi, klasifikatori, C.
     Visus salīdzina VALIDĀCIJAS kopā (20 % no treniņa datiem), testa kopu neaiztiek.
  5. Labāko variantu pārtrenē ar visiem 25 000 treniņa ierakstiem un vienreiz novērtē testa kopā.
  6. Kļūdu analīze, grafiki un HTML atskaite.
"""
import argparse
import html
import json
import pickle
import random
import re
import sys
import time
import warnings
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))           # mape imdb/, lai atrastu load_data.py
from load_data import get_imdb_data             # noqa: E402

# Jaunākās scikit-learn versijās LogisticRegression parametrs C tiek aizstāts ar alpha.
# C strādā visās versijās, tāpēc brīdinājumu neizdrukā.
warnings.filterwarnings("ignore", category=FutureWarning, module="sklearn")

REPORT_DIR = HERE / "report"
MODEL_PATH = HERE / "data" / "model.pkl"        # data/ ir .gitignore, modeli repozitorijā neliek
SEED = 42

# Vārdi ar apostrofu ("don't", "isn't") paliek kopā, lai noliegums nepazūd
TOKEN_PATTERN = r"[a-z0-9]+(?:'[a-z]+)?"
NEGATIONS = {"not", "no", "never", "nor", "none", "nothing", "nobody", "neither", "nowhere",
             "don't", "doesn't", "didn't", "isn't", "wasn't", "aren't", "weren't", "can't",
             "couldn't", "won't", "wouldn't", "shouldn't", "hasn't", "haven't", "hadn't"}


# ---------------------------------------------------------------------------
# 1.–2. Dati un attīrīšana
# ---------------------------------------------------------------------------

def clean_text(text):
    text = html.unescape(str(text))
    text = re.sub(r"<[^>]+>", " ", text)          # <br /><br /> un citi tagi
    text = text.lower()
    text = text.replace("`", "'").replace("’", "'")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def show_samples(texts, labels, n=4):
    print("=== Nejauši treniņa ieraksti ===")
    rng = random.Random(SEED)
    for i in rng.sample(range(len(texts)), n):
        label = "pozitīva" if labels[i] == 1 else "negatīva"
        raw = texts[i][:220].replace("\n", " ")
        print(f"[{label}] {raw}...")
        print(f"   attīrīts: {clean_text(texts[i])[:220]}...\n")


def train_val_split(texts, labels, val_fraction=0.2, seed=SEED):
    idx = list(range(len(texts)))
    random.Random(seed).shuffle(idx)
    n_val = int(len(idx) * val_fraction)
    val, train = idx[:n_val], idx[n_val:]
    pick = lambda ids, arr: [arr[i] for i in ids]  # noqa: E731
    return pick(train, texts), pick(train, labels), pick(val, texts), pick(val, labels)


# ---------------------------------------------------------------------------
# 3.–4. Modeļi un eksperimenti
# ---------------------------------------------------------------------------

def make_model(cfg):
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import MultinomialNB
    from sklearn.pipeline import Pipeline
    from sklearn.svm import LinearSVC

    stop = None
    if cfg.get("stop") == "english":
        stop = sorted(ENGLISH_STOP_WORDS)
    elif cfg.get("stop") == "english_bez_nolieguma":
        stop = sorted(set(ENGLISH_STOP_WORDS) - NEGATIONS)
    vectorizer = TfidfVectorizer(
        token_pattern=TOKEN_PATTERN,
        ngram_range=cfg.get("ngram", (1, 1)),
        max_features=cfg.get("max_features"),
        min_df=cfg.get("min_df", 1),
        stop_words=stop,
        sublinear_tf=cfg.get("sublinear", False),
    )
    clf_name = cfg.get("clf", "logreg")
    if clf_name == "nb":
        clf = MultinomialNB(alpha=cfg.get("alpha", 1.0))
    elif clf_name == "svm":
        clf = LinearSVC(C=cfg.get("C", 1.0), random_state=SEED)
    else:
        clf = LogisticRegression(C=cfg.get("C", 1.0), max_iter=2000, random_state=SEED)
    return Pipeline([("tfidf", vectorizer), ("clf", clf)])


EXPERIMENTS = [
    # (kods, apraksts, konfigurācija)
    ("E1", "Bāze: vārdi (1-grammas) + LogReg", {}),
    ("E2", "+ bigrammas (1, 2), min_df=2", {"ngram": (1, 2), "min_df": 2}),
    ("E3a", "bigrammas, max_features=5 000", {"ngram": (1, 2), "min_df": 2, "max_features": 5000}),
    ("E3b", "bigrammas, max_features=20 000", {"ngram": (1, 2), "min_df": 2, "max_features": 20000}),
    ("E3c", "bigrammas, max_features=50 000", {"ngram": (1, 2), "min_df": 2, "max_features": 50000}),
    ("E4a", "bigrammas + stop_words='english'", {"ngram": (1, 2), "min_df": 2, "stop": "english"}),
    ("E4b", "bigrammas + stop-vārdi, bet paturot not/no/never", {"ngram": (1, 2), "min_df": 2,
                                                                 "stop": "english_bez_nolieguma"}),
    ("E5a", "bigrammas + Naive Bayes", {"ngram": (1, 2), "min_df": 2, "clf": "nb", "alpha": 0.3}),
    ("E5b", "bigrammas + LinearSVC", {"ngram": (1, 2), "min_df": 2, "clf": "svm", "C": 0.5}),
    ("E6a", "bigrammas + sublinear_tf + LogReg C=4", {"ngram": (1, 2), "min_df": 2, "sublinear": True, "C": 4}),
    ("E6b", "bigrammas + sublinear_tf + LogReg C=10", {"ngram": (1, 2), "min_df": 2, "sublinear": True, "C": 10}),
    ("E6c", "1–3 grammas + sublinear_tf + LogReg C=10", {"ngram": (1, 3), "min_df": 2, "sublinear": True, "C": 10}),
]


def scores(y_true, y_pred):
    from sklearn.metrics import accuracy_score, f1_score
    return accuracy_score(y_true, y_pred), f1_score(y_true, y_pred)


def run_experiments(tr_x, tr_y, va_x, va_y):
    results = []
    print("\n=== Eksperimenti (validācijas kopa, 5 000 ierakstu) ===")
    for code, desc, cfg in EXPERIMENTS:
        started = time.perf_counter()
        model = make_model(cfg).fit(tr_x, tr_y)
        acc, f1 = scores(va_y, model.predict(va_x))
        vocab = len(model.named_steps["tfidf"].vocabulary_)
        secs = time.perf_counter() - started
        print(f"{code:<4} {desc:<48} acc {acc:.4f}  F1 {f1:.4f}  vārdnīca {vocab:>7}  {secs:5.1f} s", flush=True)
        results.append({"code": code, "desc": desc, "cfg": {k: list(v) if isinstance(v, tuple) else v
                                                            for k, v in cfg.items()},
                        "val_acc": acc, "val_f1": f1, "vocab": vocab, "seconds": round(secs, 1)})
    return results


def best_config(results):
    """Gala modelim vajag predict_proba, tāpēc izvēlas labāko loģistiskās regresijas variantu pēc validācijas F1."""
    candidates = [r for r in results if r["cfg"].get("clf", "logreg") == "logreg"]
    best = max(candidates, key=lambda r: r["val_f1"])
    cfg = {k: tuple(v) if isinstance(v, list) else v for k, v in best["cfg"].items()}
    return best["code"], cfg


# ---------------------------------------------------------------------------
# 5.–6. Gala novērtējums, kļūdas un grafiki
# ---------------------------------------------------------------------------

def word_weights(model):
    vec, clf = model.named_steps["tfidf"], model.named_steps["clf"]
    names = vec.get_feature_names_out()
    return names, clf.coef_[0]


def explain(model, text, top=6):
    """Vārdi, kas visvairāk ietekmēja prognozi: TF-IDF vērtība × modeļa svars."""
    vec, clf = model.named_steps["tfidf"], model.named_steps["clf"]
    row = vec.transform([clean_text(text)])
    names = vec.get_feature_names_out()
    contrib = [(names[j], row[0, j] * clf.coef_[0][j]) for j in row.nonzero()[1]]
    contrib.sort(key=lambda x: x[1])
    return contrib[:top], contrib[::-1][:top]


def plot_all(model, results, final, y_test, proba, test_texts, best_code):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from sklearn.metrics import ConfusionMatrixDisplay, confusion_matrix, roc_curve, auc

    REPORT_DIR.mkdir(exist_ok=True)
    plt.rcParams.update({"font.size": 10})

    # 1. Svarīgākie vārdi
    names, coef = word_weights(model)
    order = np.argsort(coef)
    neg, pos = order[:15], order[-15:]
    fig, ax = plt.subplots(figsize=(9, 8))
    labels = [names[i] for i in neg] + [names[i] for i in pos]
    values = [coef[i] for i in neg] + [coef[i] for i in pos]
    colors = ["#d64545"] * 15 + ["#2e9e4f"] * 15
    ax.barh(range(30), values, color=colors)
    ax.set_yticks(range(30), labels)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Svars loģistiskajā regresijā (− negatīvs, + pozitīvs)")
    ax.set_title("15 vārdi / frāzes pozitīvai un 15 negatīvai atsauksmei")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig1_vardi.png", dpi=110)
    plt.close(fig)

    # 2. Kļūdu matrica
    pred = (proba >= 0.5).astype(int)
    cm = confusion_matrix(y_test, pred)
    fig, ax = plt.subplots(figsize=(5.2, 4.6))
    ConfusionMatrixDisplay(cm, display_labels=["negatīva (0)", "pozitīva (1)"]).plot(
        ax=ax, cmap="Blues", values_format="d", colorbar=False)
    ax.set_xlabel("Prognoze")
    ax.set_ylabel("Patiesā klase")
    ax.set_title("Kļūdu matrica (testa kopa, 25 000)")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig2_kludu_matrica.png", dpi=110)
    plt.close(fig)

    # 3. Eksperimentu salīdzinājums
    fig, ax = plt.subplots(figsize=(10, 4.8))
    codes = [r["code"] for r in results]
    x = np.arange(len(codes))
    ax.bar(x - 0.2, [r["val_acc"] * 100 for r in results], 0.4, label="Accuracy", color="#4a7bd0")
    ax.bar(x + 0.2, [r["val_f1"] * 100 for r in results], 0.4, label="F1", color="#f0a030")
    for i, r in enumerate(results):
        ax.text(i, r["val_acc"] * 100 + 0.25, f"{r['val_acc'] * 100:.1f}", ha="center", fontsize=8)
    ax.set_xticks(x, codes)
    low = min(min(r["val_acc"], r["val_f1"]) for r in results) * 100
    ax.set_ylim(low - 2, 93)
    ax.set_ylabel("%")
    ax.set_title(f"Eksperimenti validācijas kopā (gala modelim izvēlēts {best_code})")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig3_eksperimenti.png", dpi=110)
    plt.close(fig)

    # 4. Pārliecības histogramma
    correct = pred == np.array(y_test)
    conf = np.where(pred == 1, proba, 1 - proba)
    fig, ax = plt.subplots(figsize=(7, 4))
    bins = np.linspace(0.5, 1.0, 26)
    ax.hist(conf[correct], bins=bins, color="#2e9e4f", alpha=0.75, label="pareizi")
    ax.hist(conf[~correct], bins=bins, color="#d64545", alpha=0.85, label="kļūdas")
    ax.set_xlabel("Modeļa pārliecība par izvēlēto klasi")
    ax.set_ylabel("Atsauksmju skaits")
    ax.set_yscale("log")
    ax.set_title("Pārliecības sadalījums: pareizās un kļūdainās prognozes")
    ax.legend()
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig4_parliecibas_histogramma.png", dpi=110)
    plt.close(fig)

    # 5. ROC līkne
    fpr, tpr, _ = roc_curve(y_test, proba)
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot(fpr, tpr, color="#4a7bd0", lw=2, label=f"AUC = {auc(fpr, tpr):.3f}")
    ax.plot([0, 1], [0, 1], "--", color="gray", lw=1)
    ax.set_xlabel("Viltus pozitīvo daļa")
    ax.set_ylabel("Patieso pozitīvo daļa")
    ax.set_title("ROC līkne")
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig5_roc.png", dpi=110)
    plt.close(fig)

    # 6. Precizitāte pēc atsauksmes garuma
    lengths = np.array([len(clean_text(t).split()) for t in test_texts])
    edges = [0, 100, 150, 200, 300, 500, 100000]
    names_len = ["< 100", "100–149", "150–199", "200–299", "300–499", "≥ 500"]
    accs, counts, pos_share = [], [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (lengths >= lo) & (lengths < hi)
        accs.append(correct[m].mean() * 100)
        counts.append(int(m.sum()))
        pos_share.append(np.array(y_test)[m].mean() * 100)
    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.bar(names_len, accs, color="#4a7bd0")
    for b, n in zip(bars, counts):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.2, f"n={n}", ha="center", fontsize=8)
    ax.set_ylim(min(accs) - 3, 100)
    ax.set_ylabel("Accuracy, %")
    ax.set_xlabel("Atsauksmes garums (vārdi)")
    ax.set_title("Precizitāte pēc atsauksmes garuma")
    fig.tight_layout()
    fig.savefig(REPORT_DIR / "fig6_garums.png", dpi=110)
    plt.close(fig)
    conf_err = conf[~correct]
    return {"err_low_share": float((conf_err < 0.7).mean()), "err_high_count": int((conf_err > 0.9).sum()),
            "err_total": int((~correct).sum()),
            "length_bins": names_len, "length_acc": accs, "length_counts": counts,
            "length_pos_share": pos_share, "auc": float(auc(fpr, tpr)), "cm": cm.tolist()}


def highlight_html(model, text):
    """Atsauksme, kurā katrs vārds iekrāsots pēc tā ietekmes: zaļš — pozitīvs, sarkans — negatīvs."""
    vec, clf = model.named_steps["tfidf"], model.named_steps["clf"]
    vocab = vec.vocabulary_
    coef = clf.coef_[0]
    cleaned = clean_text(text)
    parts = []
    for token in re.findall(r"[a-z0-9]+(?:'[a-z]+)?|[^a-z0-9]+", cleaned):
        j = vocab.get(token)
        if j is None or not re.match(TOKEN_PATTERN, token):
            parts.append(html.escape(token))
            continue
        w = max(-1.0, min(1.0, coef[j] / 4))
        color = f"rgba(46,158,79,{w:.2f})" if w > 0 else f"rgba(214,69,69,{-w:.2f})"
        parts.append(f'<span style="background:{color}" title="{coef[j]:+.2f}">{html.escape(token)}</span>')
    return "".join(parts)


def write_report(results, final, errors, extra, model, best_code):
    rows = "\n".join(
        f"<tr><td>{r['code']}</td><td>{html.escape(r['desc'])}</td><td>{r['val_acc'] * 100:.2f}</td>"
        f"<td>{r['val_f1'] * 100:.2f}</td><td>{r['vocab']}</td></tr>" for r in results)
    err_html = ""
    for i, e in enumerate(errors, start=1):
        true = "pozitīva" if e["label"] == 1 else "negatīva"
        err_html += (f"<h3>Kļūda {i}: patiesībā {true}, modelis {e['confidence'] * 100:.1f} % pārliecināts "
                     f"par pretējo</h3><p class='rev'>{highlight_html(model, e['text'])}</p>")
    len_rows = "".join(f"<tr><td>{b}</td><td>{n}</td><td>{a:.1f}</td><td>{p:.0f}</td></tr>"
                       for b, n, a, p in zip(extra["length_bins"], extra["length_counts"],
                                             extra["length_acc"], extra["length_pos_share"]))
    page = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>IMDB sentimenta klasifikators — Nikita</title>
<style>
body {{ font-family: Segoe UI, Arial, sans-serif; max-width: 980px; margin: 30px auto; padding: 0 16px; color: #222; }}
img {{ max-width: 100%; border: 1px solid #ddd; }}
table {{ border-collapse: collapse; margin: 10px 0; }} td, th {{ border: 1px solid #ccc; padding: 4px 10px; }}
figure {{ margin: 18px 0; }} figcaption {{ color: #555; font-size: 0.95em; }}
.rev {{ line-height: 1.7; background: #fafafa; padding: 10px; border: 1px solid #eee; }}
</style></head><body>
<h1>IMDB filmu atsauksmju sentimenta klasifikators</h1>
<p>Ģenerē <code>nikita_imdb.py</code>. Gala modelis: {html.escape(final['desc'])}.
Testa kopā (25 000 atsauksmju): <b>accuracy {final['test_acc'] * 100:.2f} %</b>, <b>F1 {final['test_f1'] * 100:.2f} %</b>,
ROC AUC {extra['auc']:.3f}.</p>
<h2>Saturs</h2>
<ol>
<li><a href="#eksp">Eksperimenti</a> (1. tabula, 3. att.)</li>
<li><a href="#f1">1. att. Svarīgākie vārdi</a></li>
<li><a href="#f2">2. att. Kļūdu matrica</a></li>
<li><a href="#f3">3. att. Eksperimentu salīdzinājums</a></li>
<li><a href="#f4">4. att. Pārliecības histogramma</a></li>
<li><a href="#f5">5. att. ROC līkne</a></li>
<li><a href="#f6">6. att. Precizitāte pēc garuma</a></li>
<li><a href="#kludas">3 pārliecinātākās kļūdas (teksta „rentgens”)</a></li>
</ol>

<h2 id="eksp">Eksperimenti</h2>
<p>1. tabula. Visi eksperimenti trenēti ar 20 000 treniņa atsauksmēm un salīdzināti validācijas kopā (5 000),
testa kopa netiek izmantota. Labākais loģistiskās regresijas variants ({best_code}) pārtrenēts ar visiem 25 000
treniņa ierakstiem un vienreiz novērtēts testa kopā.</p>
<table><tr><th>Kods</th><th>Eksperiments</th><th>Accuracy, %</th><th>F1, %</th><th>Vārdnīca</th></tr>
{rows}</table>

<figure id="f1"><img src="fig1_vardi.png" alt="Svarīgākie vārdi">
<figcaption><b>1. att.</b> 15 vārdi un frāzes ar lielāko pozitīvo (zaļi) un negatīvo (sarkani) svaru. Spēcīgākie ir
vērtējuma vārdi („great”, „excellent”, „bad”, „worst”, „waste”). Bigrammas kā „the best” un „the worst” modelim ir
atsevišķas pazīmes. Cipari „7” un „8” ir pozitīvi, jo cilvēki atsauksmē raksta savu vērtējumu („7/10”).</figcaption></figure>

<figure id="f2"><img src="fig2_kludu_matrica.png" alt="Kļūdu matrica">
<figcaption><b>2. att.</b> Kļūdu matrica: pareizi atpazītas {extra['cm'][0][0]} negatīvas un {extra['cm'][1][1]}
pozitīvas atsauksmes, {extra['cm'][0][1]} negatīvas nosauktas par pozitīvām, {extra['cm'][1][0]} pozitīvas — par
negatīvām. Kļūdu abos virzienos ir līdzīgi daudz.</figcaption></figure>

<figure id="f3"><img src="fig3_eksperimenti.png" alt="Eksperimenti">
<figcaption><b>3. att.</b> Eksperimentu precizitāte un F1 validācijas kopā. Lielāko pieaugumu dod bigrammas un
sublinear_tf ar mazāku regularizāciju; stop-vārdu izmešana rezultātu pasliktina.</figcaption></figure>

<figure id="f4"><img src="fig4_parliecibas_histogramma.png" alt="Pārliecība">
<figcaption><b>4. att.</b> Pārliecības sadalījums (logaritmiskā skala). No {extra['err_total']} kļūdām
{extra['err_low_share'] * 100:.0f} % ir pie pārliecības zem 70 %, tātad modelis pārsvarā kļūdās šaubīgos gadījumos.
Tomēr {extra['err_high_count']} kļūdās tas ir pārliecināts par vairāk nekā 90 % (skat. 3 pārliecinātākās kļūdas).</figcaption></figure>

<figure id="f5"><img src="fig5_roc.png" alt="ROC">
<figcaption><b>5. att.</b> ROC līkne: AUC {extra['auc']:.3f}, tātad modelis gandrīz vienmēr pozitīvajai atsauksmei
dod lielāku varbūtību nekā negatīvajai.</figcaption></figure>

<figure id="f6"><img src="fig6_garums.png" alt="Garums">
<figcaption><b>6. att.</b> Precizitāte pēc atsauksmes garuma: no {min(extra['length_acc']):.1f} līdz
{max(extra['length_acc']):.1f} %. Garums precizitāti ietekmē maz; īsās atsauksmes ir nedaudz vieglākas, jo tajās ir
mazāk satura atstāstījuma un vairāk paša vērtējuma.</figcaption></figure>
<table><tr><th>Garums (vārdi)</th><th>Atsauksmes</th><th>Accuracy, %</th><th>Pozitīvo daļa, %</th></tr>{len_rows}</table>

<h2 id="kludas">3 pārliecinātākās kļūdas</h2>
<p>Katrs vārds iekrāsots pēc svara modelī (zaļš — pozitīvs, sarkans — negatīvs; uzbrauc ar peli, lai redzētu
svaru). Kļūdu skaidrojumi ir README.md.</p>
{err_html}
</body></html>
"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


def full_run():
    train_texts, train_labels, test_texts, test_labels = get_imdb_data()
    show_samples(train_texts, train_labels)

    train_clean = [clean_text(t) for t in train_texts]
    test_clean = [clean_text(t) for t in test_texts]
    tr_x, tr_y, va_x, va_y = train_val_split(train_clean, train_labels)
    results = run_experiments(tr_x, tr_y, va_x, va_y)

    best_code, cfg = best_config(results)
    desc = next(r["desc"] for r in results if r["code"] == best_code)
    print(f"\nLabākais pēc validācijas: {best_code} ({desc}). Pārtrenē ar visiem treniņa datiem ...")
    model = make_model(cfg).fit(train_clean, train_labels)
    proba = model.predict_proba(test_clean)[:, 1]
    acc, f1 = scores(test_labels, (proba >= 0.5).astype(int))
    print(f"TESTA KOPA: accuracy {acc:.4f}, F1 {f1:.4f}")

    # Bāzes modelis testa kopā tikai salīdzinājumam README (izvēlē netiek izmantots)
    base = make_model({}).fit(train_clean, train_labels)
    base_acc, base_f1 = scores(test_labels, base.predict(test_clean))
    print(f"Bāzes modelis (E1) testa kopā: accuracy {base_acc:.4f}, F1 {base_f1:.4f}")

    y = np.array(test_labels)
    wrong = np.where((proba >= 0.5).astype(int) != y)[0]
    conf_wrong = np.abs(proba[wrong] - 0.5)
    top_err = wrong[np.argsort(-conf_wrong)[:3]]
    errors = []
    print("\n=== 3 pārliecinātākās kļūdas ===")
    for i in top_err:
        p = proba[i]
        e = {"index": int(i), "label": int(y[i]), "proba_pos": float(p),
             "confidence": float(max(p, 1 - p)), "text": test_texts[i]}
        errors.append(e)
        neg, pos = explain(model, test_texts[i])
        print(f"\n#{i}: patiesā klase {y[i]}, P(pozitīva) = {p:.3f}")
        print(f"   {clean_text(test_texts[i])[:600]}")
        print(f"   pozitīvie vārdi: {', '.join(f'{w} {v:+.2f}' for w, v in pos)}")
        print(f"   negatīvie vārdi: {', '.join(f'{w} {v:+.2f}' for w, v in neg)}")

    final = {"code": best_code, "desc": desc, "test_acc": acc, "test_f1": f1,
             "baseline_test_acc": base_acc, "baseline_test_f1": base_f1}
    extra = plot_all(model, results, final, test_labels, proba, test_texts, best_code)
    write_report(results, final, errors, extra, model, best_code)
    summary = {"experiments": results, "final": final, "auc": extra["auc"], "confusion_matrix": extra["cm"],
               "length": {k: extra[k] for k in ("length_bins", "length_acc", "length_counts")},
               "top_errors": [{k: e[k] for k in ("index", "label", "proba_pos")} for e in errors]}
    (REPORT_DIR / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")

    MODEL_PATH.parent.mkdir(exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    print(f"\nAtskaite: {REPORT_DIR / 'report.html'}")
    print(f"Modelis saglabāts: {MODEL_PATH} (repozitorijā netiek likts)")


def interactive():
    if MODEL_PATH.exists():
        with open(MODEL_PATH, "rb") as f:
            model = pickle.load(f)
    else:
        # Ja pilnais palaidiens jau bija, ņem tā labāko variantu, citādi E6b
        code = "E6b"
        results_path = REPORT_DIR / "results.json"
        if results_path.exists():
            code = json.loads(results_path.read_text(encoding="utf-8"))["final"]["code"]
        print(f"Modelis vēl nav uztrenēts. Trenē gala modeli ({code}) ...")
        train_texts, train_labels, _, _ = get_imdb_data()
        model = make_model({c: cfg for c, _, cfg in EXPERIMENTS}[code])
        model.fit([clean_text(t) for t in train_texts], train_labels)
        MODEL_PATH.parent.mkdir(exist_ok=True)
        with open(MODEL_PATH, "wb") as f:
            pickle.dump(model, f)
    print("Ieraksti filmas atsauksmi angļu valodā (tukša rinda — beigt).")
    while True:
        try:
            text = input("\nAtsauksme: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text:
            break
        p = model.predict_proba([clean_text(text)])[0, 1]
        verdict = "POZITĪVA" if p >= 0.5 else "NEGATĪVA"
        print(f"  {verdict}: pozitīva {p * 100:.1f} %, negatīva {(1 - p) * 100:.1f} %")
        neg, pos = explain(model, text, top=4)
        if pos and pos[0][1] > 0:
            print("  par pozitīvu runā: " + ", ".join(f"{w} ({v:+.2f})" for w, v in pos if v > 0))
        if neg and neg[0][1] < 0:
            print("  par negatīvu runā: " + ", ".join(f"{w} ({v:+.2f})" for w, v in neg if v < 0))


def main():
    parser = argparse.ArgumentParser(description="IMDB sentimenta klasifikators")
    parser.add_argument("--interactive", action="store_true", help="pārbaudīt savas atsauksmes")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if args.interactive:
        interactive()
    else:
        full_run()


if __name__ == "__main__":
    main()
