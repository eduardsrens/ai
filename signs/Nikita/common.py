"""Kopīgais kods: attēlu ielāde, modeļi un treniņa cikls (live.py, train.py, evaluate.py).

Attēlus izgriež pēc Roi rāmīša (pēc izvēles), samazina līdz 32 × 32 un glabā kā uint8.
Sagatavotos masīvus saglabā mapē signs/Nikita/data/ (Git to ignorē), lai nākamreiz nevajadzētu
atkal lasīt 50 000 PNG failu.
"""
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from load_data import CLASS_NAMES, DATA_DIR, get_gtsrb_data, split_train_val  # noqa: E402

SEED = 42
NUM_CLASSES = 43
CACHE_DIR = HERE / "data"
REPORT_DIR = HERE / "report"
WEIGHTS_PATH = CACHE_DIR / "best_model.pt"          # *.pt ir .gitignore
HISTORY_PATH = REPORT_DIR / "experiments.json"
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def set_seed(seed=SEED):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


# ---------------------------------------------------------------------------
# Dati
# ---------------------------------------------------------------------------

def load_image(row, size=32, roi=True):
    img = Image.open(DATA_DIR / row["Path"]).convert("RGB")
    if roi:
        img = img.crop((row["Roi.X1"], row["Roi.Y1"], row["Roi.X2"] + 1, row["Roi.Y2"] + 1))
    return np.asarray(img.resize((size, size), Image.BILINEAR), dtype=np.uint8)


def load_arrays(df, size=32, roi=True, cache_name=None, progress=None):
    """Attēli (N, 32, 32, 3) uint8 un klases (N,). Ar cache_name rezultātu saglabā .npz failā."""
    if cache_name:
        path = CACHE_DIR / f"{cache_name}_{size}_{'roi' if roi else 'full'}.npz"
        if path.exists():
            data = np.load(path)
            return data["x"], data["y"]
    rows = df.to_dict("records")
    x = np.empty((len(rows), size, size, 3), dtype=np.uint8)
    for i, row in enumerate(rows):
        x[i] = load_image(row, size, roi)
        if progress and i % 2000 == 0:
            progress(i, len(rows))
    y = df["ClassId"].to_numpy(dtype=np.int64)
    if cache_name:
        CACHE_DIR.mkdir(exist_ok=True)
        np.savez(path, x=x, y=y)
    return x, y


def get_all(size=32, roi=True):
    """Treniņa, validācijas un testa masīvi. Validācija dalīta pa sērijām (split_train_val, seed=42)."""
    train_df, test_df = get_gtsrb_data()
    tr_df, va_df = split_train_val(train_df)
    started = time.perf_counter()
    tr = load_arrays(tr_df, size, roi, "train")
    va = load_arrays(va_df, size, roi, "val")
    te = load_arrays(test_df, size, roi, "test")
    print(f"Attēli ielādēti ({time.perf_counter() - started:.0f} s): treniņš {len(tr[0])}, "
          f"validācija {len(va[0])}, tests {len(te[0])}")
    return tr, va, te, (tr_df, va_df, test_df)


def to_tensor(x):
    """uint8 (N, H, W, 3) -> float (N, 3, H, W) robežās 0..1."""
    return torch.from_numpy(x).permute(0, 3, 1, 2).float().div_(255)


class Normalizer(nn.Module):
    """Normalizē katru krāsu kanālu pēc treniņa kopas vidējā un standartnovirzes."""

    def __init__(self, mean=(0.34, 0.31, 0.32), std=(0.27, 0.26, 0.27)):
        super().__init__()
        self.register_buffer("mean", torch.tensor(mean).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(std).view(1, 3, 1, 1))

    def forward(self, x):
        return (x - self.mean) / self.std


def channel_stats(x_uint8):
    x = x_uint8.reshape(-1, 3).astype(np.float64) / 255
    return tuple(float(v) for v in x.mean(0).round(4)), tuple(float(v) for v in x.std(0).round(4))


# ---------------------------------------------------------------------------
# Modeļi
# ---------------------------------------------------------------------------

class BaseCNN(nn.Module):
    """Bāzes modelis: 2 konvolūcijas slāņi + 2 pilnīgi savienoti."""

    def __init__(self, mean, std):
        super().__init__()
        self.norm = Normalizer(mean, std)
        self.conv1 = nn.Conv2d(3, 32, 3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, 3, padding=1)
        self.fc1 = nn.Linear(64 * 8 * 8, 128)
        self.fc2 = nn.Linear(128, NUM_CLASSES)

    def first_conv(self, x):
        return F.relu(self.conv1(self.norm(x)))

    def forward(self, x):
        x = F.max_pool2d(self.first_conv(x), 2)
        x = F.max_pool2d(F.relu(self.conv2(x)), 2)
        x = F.relu(self.fc1(x.flatten(1)))
        return self.fc2(x)


def _block(cin, cout, bn):
    layers = [nn.Conv2d(cin, cout, 3, padding=1, bias=not bn)]
    if bn:
        layers.append(nn.BatchNorm2d(cout))
    layers += [nn.ReLU(inplace=True), nn.Conv2d(cout, cout, 3, padding=1, bias=not bn)]
    if bn:
        layers.append(nn.BatchNorm2d(cout))
    layers += [nn.ReLU(inplace=True), nn.MaxPool2d(2)]
    return layers


class DeepCNN(nn.Module):
    """3 bloki pa 2 konvolūcijām (32, 64, 128 filtri), pēc izvēles BatchNorm un Dropout."""

    def __init__(self, mean, std, bn=True, dropout=0.0):
        super().__init__()
        self.norm = Normalizer(mean, std)
        layers = _block(3, 32, bn) + _block(32, 64, bn) + _block(64, 128, bn)
        self.features = nn.Sequential(*layers)
        self.head = nn.Sequential(
            nn.Flatten(), nn.Dropout(dropout), nn.Linear(128 * 4 * 4, 256), nn.ReLU(inplace=True),
            nn.Dropout(dropout), nn.Linear(256, NUM_CLASSES))

    def first_conv(self, x):
        """Pirmā konvolūcijas slāņa izeja (feature maps) pēc BatchNorm un ReLU."""
        x = self.norm(x)
        for layer in self.features[:3]:
            x = layer(x)
        return x

    def forward(self, x):
        return self.head(self.features(self.norm(x)))


def build_model(cfg, mean, std):
    if cfg["model"] == "base":
        return BaseCNN(mean, std)
    return DeepCNN(mean, std, bn=cfg.get("bn", True), dropout=cfg.get("dropout", 0.0))


# ---------------------------------------------------------------------------
# Augmentācija uz GPU: neliels pagrieziens, mērogs, nobīde, gaišums un kontrasts.
# Spoguļošanu nelieto: „pa labi” kļūtu par „pa kreisi”.
# ---------------------------------------------------------------------------

def augment(x, gen):
    n = x.shape[0]
    dev = x.device
    angle = (torch.rand(n, generator=gen) * 2 - 1).to(dev) * (12 * np.pi / 180)
    scale = (0.9 + torch.rand(n, generator=gen) * 0.2).to(dev)
    shift = ((torch.rand(n, 2, generator=gen) * 2 - 1) * 0.1).to(dev)
    cos, sin = torch.cos(angle) / scale, torch.sin(angle) / scale
    theta = torch.stack([torch.stack([cos, -sin, shift[:, 0]], 1), torch.stack([sin, cos, shift[:, 1]], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    x = F.grid_sample(x, grid, padding_mode="border", align_corners=False)
    bright = (0.7 + torch.rand(n, 1, 1, 1, generator=gen) * 0.6).to(dev)
    contrast = (0.7 + torch.rand(n, 1, 1, 1, generator=gen) * 0.6).to(dev)
    mean = x.mean(dim=(1, 2, 3), keepdim=True)
    return ((x - mean) * contrast + mean * bright).clamp_(0, 1)


# ---------------------------------------------------------------------------
# Treniņš un prognozes
# ---------------------------------------------------------------------------

@torch.no_grad()
def predict(model, x_uint8, batch=1024):
    """Varbūtības (N, 43) numpy masīvā."""
    model.eval()
    out = []
    for i in range(0, len(x_uint8), batch):
        xb = to_tensor(x_uint8[i:i + batch]).to(DEVICE)
        out.append(F.softmax(model(xb), dim=1).cpu())
    return torch.cat(out).numpy()


def run_training(cfg, train, val, epochs, on_epoch=None, on_batch=None, seed=SEED):
    """Trenē modeli. Atgriež (modelis ar labāko validācijas epohu, vēsture)."""
    set_seed(seed)
    x_tr, y_tr = train
    x_va, y_va = val
    mean, std = channel_stats(x_tr)
    model = build_model(cfg, mean, std).to(DEVICE)
    opt = torch.optim.Adam(model.parameters(), lr=cfg.get("lr", 1e-3))
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs) if cfg.get("cosine") else None

    weights = None
    if cfg.get("class_weights"):
        counts = np.bincount(y_tr, minlength=NUM_CLASSES)
        weights = torch.tensor(len(y_tr) / (NUM_CLASSES * counts), dtype=torch.float32, device=DEVICE)

    xt = to_tensor(x_tr).to(DEVICE)
    yt = torch.tensor(y_tr, dtype=torch.long, device=DEVICE)
    xv = to_tensor(x_va).to(DEVICE)
    yv = torch.tensor(y_va, dtype=torch.long, device=DEVICE)
    gen = torch.Generator().manual_seed(seed)
    batch = cfg.get("batch", 128)
    history = {"train_loss": [], "train_acc": [], "val_loss": [], "val_acc": [], "seconds": []}
    best_state, best_acc = None, -1.0

    for epoch in range(1, epochs + 1):
        started = time.perf_counter()
        model.train()
        perm = torch.randperm(len(yt), generator=gen).to(DEVICE)
        total_loss = total_correct = 0.0
        n_batches = (len(perm) + batch - 1) // batch
        for b in range(n_batches):
            idx = perm[b * batch:(b + 1) * batch]
            xb, yb = xt[idx], yt[idx]
            if cfg.get("augment"):
                xb = augment(xb, gen)
            logits = model(xb)
            loss = F.cross_entropy(logits, yb, weight=weights, label_smoothing=cfg.get("smoothing", 0.0))
            opt.zero_grad()
            loss.backward()
            opt.step()
            total_loss += loss.item() * len(idx)
            total_correct += (logits.argmax(1) == yb).sum().item()
            if on_batch:
                on_batch(epoch, b + 1, n_batches, loss.item())
        if sched:
            sched.step()

        model.eval()
        with torch.no_grad():
            v_loss = v_correct = 0.0
            for i in range(0, len(yv), 1024):
                logits = model(xv[i:i + 1024])
                v_loss += F.cross_entropy(logits, yv[i:i + 1024], reduction="sum").item()
                v_correct += (logits.argmax(1) == yv[i:i + 1024]).sum().item()
        history["train_loss"].append(total_loss / len(yt))
        history["train_acc"].append(total_correct / len(yt))
        history["val_loss"].append(v_loss / len(yv))
        history["val_acc"].append(v_correct / len(yv))
        history["seconds"].append(time.perf_counter() - started)
        if history["val_acc"][-1] > best_acc:
            best_acc = history["val_acc"][-1]
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        if on_epoch:
            on_epoch(epoch, history, model)

    model.load_state_dict(best_state)
    history["best_epoch"] = int(np.argmax(history["val_acc"])) + 1
    history["mean"], history["std"] = mean, std
    return model, history
