"""
train.py  —  PAD-UFES-20 Skin Lesion Classifier Training Script

Architecture : MobileNetV3-Small (transfer learning from ImageNet)
Dataset      : PAD-UFES-20 (2,298 images, 6 classes, patient-level splits)
Strategy     : WeightedRandomSampler + CrossEntropyLoss with class weights

Usage (after installing ML deps):
    C:\\Users\\hp\\anaconda3\\python.exe ml/scripts/train.py

Override defaults with flags:
    python ml/scripts/train.py --epochs 30 --batch-size 16 --lr 3e-4 --arch mobilenet_v3_small

Full training reference command (recommended):
    C:\\Users\\hp\\anaconda3\\python.exe ml/scripts/train.py ^
        --epochs 30 --batch-size 16 --lr 3e-4 --arch mobilenet_v3_small

DO NOT run this script during CI / smoke tests — use --smoke-test flag instead.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

# ── Project paths ─────────────────────────────────────────────────────────────
REPO_ROOT   = Path(__file__).resolve().parents[2]
SRC_DIR     = REPO_ROOT / "ml" / "src"
PROCESSED   = REPO_ROOT / "ml" / "data" / "processed"
SAVED_DIR   = REPO_ROOT / "ml" / "models" / "saved"
sys.path.insert(0, str(SRC_DIR))

from dataset import SkinLesionDataset, build_weighted_sampler, CLASS_NAMES, NUM_CLASSES
from model   import build_model, MODEL_VERSION

# ──────────────────────────────────────────────────────────────────────────────
# Reproducibility
# ──────────────────────────────────────────────────────────────────────────────
SEED = 42

def set_seed(seed: int = SEED) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark     = False


# ──────────────────────────────────────────────────────────────────────────────
# Metrics
# ──────────────────────────────────────────────────────────────────────────────
def compute_metrics(
    all_labels: list[int],
    all_preds:  list[int],
    num_classes: int = NUM_CLASSES,
) -> dict[str, Any]:
    """
    Computes accuracy, balanced accuracy, macro P/R/F1, and per-class metrics.
    Pure NumPy — no sklearn dependency inside training loop.
    """
    labels = np.array(all_labels)
    preds  = np.array(all_preds)

    acc = float((preds == labels).mean())

    per_class_precision = []
    per_class_recall    = []
    per_class_f1        = []
    per_class_support   = []

    for c in range(num_classes):
        tp = int(((preds == c) & (labels == c)).sum())
        fp = int(((preds == c) & (labels != c)).sum())
        fn = int(((preds != c) & (labels == c)).sum())
        support = int((labels == c).sum())

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall    = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1        = (2 * precision * recall / (precision + recall)
                     if (precision + recall) > 0 else 0.0)

        per_class_precision.append(round(precision, 4))
        per_class_recall.append(round(recall, 4))
        per_class_f1.append(round(f1, 4))
        per_class_support.append(support)

    recalls_nonzero = [r for r, s in zip(per_class_recall, per_class_support) if s > 0]
    balanced_acc = float(np.mean(recalls_nonzero)) if recalls_nonzero else 0.0

    macro_precision = float(np.mean(per_class_precision))
    macro_recall    = float(np.mean(per_class_recall))
    macro_f1        = float(np.mean(per_class_f1))

    # Confusion matrix
    cm = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(labels, preds):
        cm[t, p] += 1

    per_class = {}
    for i, name in enumerate(CLASS_NAMES):
        per_class[name] = {
            "precision": per_class_precision[i],
            "recall":    per_class_recall[i],
            "f1":        per_class_f1[i],
            "support":   per_class_support[i],
        }

    return {
        "accuracy":         round(acc, 4),
        "balanced_accuracy": round(balanced_acc, 4),
        "macro_precision":  round(macro_precision, 4),
        "macro_recall":     round(macro_recall, 4),
        "macro_f1":         round(macro_f1, 4),
        "per_class":        per_class,
        "confusion_matrix": cm.tolist(),
    }


# ──────────────────────────────────────────────────────────────────────────────
# One epoch helpers
# ──────────────────────────────────────────────────────────────────────────────
def train_one_epoch(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer,
    device: str,
) -> tuple[float, float]:
    """Returns (avg_loss, accuracy)."""
    model.train()
    running_loss = 0.0
    correct = 0
    total   = 0

    for batch_idx, (images, labels) in enumerate(loader):
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()
        logits = model(images)
        loss   = criterion(logits, labels)
        loss.backward()
        optimizer.step()

        running_loss += loss.item() * images.size(0)
        preds = logits.argmax(dim=1)
        correct += (preds == labels).sum().item()
        total   += images.size(0)

        if (batch_idx + 1) % 20 == 0:
            print(f"  batch {batch_idx+1}/{len(loader)}  loss={loss.item():.4f}")

    avg_loss = running_loss / total if total > 0 else 0.0
    acc      = correct / total      if total > 0 else 0.0
    return avg_loss, acc


@torch.no_grad()
def evaluate(
    model:     nn.Module,
    loader:    DataLoader,
    criterion: nn.Module,
    device:    str,
) -> tuple[float, dict[str, Any]]:
    """Returns (avg_loss, metrics_dict)."""
    model.eval()
    running_loss = 0.0
    all_preds  = []
    all_labels = []

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)
        logits = model(images)
        loss   = criterion(logits, labels)

        running_loss += loss.item() * images.size(0)
        preds = logits.argmax(dim=1)
        all_preds.extend(preds.cpu().numpy().tolist())
        all_labels.extend(labels.cpu().numpy().tolist())

    avg_loss = running_loss / len(all_labels) if all_labels else 0.0
    metrics  = compute_metrics(all_labels, all_preds)
    return avg_loss, metrics


# ──────────────────────────────────────────────────────────────────────────────
# Confusion matrix PNG
# ──────────────────────────────────────────────────────────────────────────────
def save_confusion_matrix(cm: list[list[int]], save_path: Path) -> None:
    try:
        import matplotlib
        matplotlib.use("Agg")   # headless backend — no display needed
        import matplotlib.pyplot as plt
        import numpy as np

        cm_arr = np.array(cm)
        # Normalise rows to percentages for readability
        cm_norm = cm_arr.astype(float)
        row_sums = cm_arr.sum(axis=1, keepdims=True)
        row_sums = np.where(row_sums == 0, 1, row_sums)
        cm_norm  = cm_norm / row_sums * 100

        fig, ax = plt.subplots(figsize=(8, 6))
        im = ax.imshow(cm_norm, cmap="Blues", vmin=0, vmax=100)
        plt.colorbar(im, ax=ax, label="Row-normalised %")

        ax.set_xticks(range(NUM_CLASSES))
        ax.set_yticks(range(NUM_CLASSES))
        ax.set_xticklabels(CLASS_NAMES, rotation=45, ha="right")
        ax.set_yticklabels(CLASS_NAMES)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("True")
        ax.set_title("Confusion Matrix — Test Set (row-normalised %)")

        # Annotate cells
        for i in range(NUM_CLASSES):
            for j in range(NUM_CLASSES):
                count = cm_arr[i, j]
                pct   = cm_norm[i, j]
                text  = f"{count}\n({pct:.0f}%)"
                color = "white" if pct > 50 else "black"
                ax.text(j, i, text, ha="center", va="center",
                        fontsize=8, color=color)

        plt.tight_layout()
        plt.savefig(save_path, dpi=150)
        plt.close(fig)
        print(f"[INFO] Confusion matrix saved: {save_path}")
    except Exception as e:
        print(f"[WARN] Could not save confusion matrix PNG: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# Main training loop
# ──────────────────────────────────────────────────────────────────────────────
def run_training(config: dict[str, Any]) -> None:
    set_seed(config["seed"])
    device = "cpu"  # CPU-only build
    SAVED_DIR.mkdir(parents=True, exist_ok=True)

    # ── 1. Datasets ───────────────────────────────────────────────────────────
    train_ds = SkinLesionDataset(PROCESSED / "train.csv", split="train")
    val_ds   = SkinLesionDataset(PROCESSED / "val.csv",   split="val")
    test_ds  = SkinLesionDataset(PROCESSED / "test.csv",  split="test")

    # ── 2. Class weights for loss (use same inverse-freq weights) ─────────────
    class_weights_path = PROCESSED / "class_weights.json"
    with open(class_weights_path) as f:
        cw_dict = json.load(f)
    # Build tensor in class-index order
    cw_tensor = torch.tensor(
        [cw_dict[name] for name in CLASS_NAMES], dtype=torch.float32
    )
    print(f"[INFO] Loss class weights: { {n: round(cw_dict[n],4) for n in CLASS_NAMES} }")

    # ── 3. Samplers & loaders ─────────────────────────────────────────────────
    # WeightedRandomSampler on train: ensures minority classes appear each epoch
    train_sampler = build_weighted_sampler(train_ds)

    train_loader = DataLoader(
        train_ds,
        batch_size=config["batch_size"],
        sampler=train_sampler,      # replaces shuffle=True
        num_workers=0,              # Windows: 0 workers avoids multiprocessing issues
        pin_memory=False,
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=config["batch_size"],
        shuffle=False,
        num_workers=0,
    )
    test_loader = DataLoader(
        test_ds,
        batch_size=config["batch_size"],
        shuffle=False,
        num_workers=0,
    )

    # ── 4. Model ──────────────────────────────────────────────────────────────
    print(f"\n[INFO] Building model: {config['arch']}")
    model = build_model(arch=config["arch"], num_classes=NUM_CLASSES, pretrained=True)
    model.to(device)
    n_params = sum(p.numel() for p in model.parameters()) / 1e6
    print(f"[INFO] Parameters: {n_params:.2f} M")

    # ── 5. Loss, Optimiser, Scheduler ─────────────────────────────────────────
    criterion = nn.CrossEntropyLoss(weight=cw_tensor.to(device))

    # AdamW with moderate weight decay; fine-tune ALL layers (small dataset)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=config["lr"],
        weight_decay=config["weight_decay"],
    )

    # Cosine annealing: smoothly decays lr → 0 over T_max epochs
    # Good default for fine-tuning on small datasets without manual milestones
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=config["epochs"], eta_min=config["lr"] * 0.01
    )

    # ── 6. Training loop ──────────────────────────────────────────────────────
    best_val_balanced_acc = -1.0
    best_ckpt_path = SAVED_DIR / "best_model.pt"
    history: list[dict] = []

    print(f"\n{'='*60}")
    print(f"Training: {config['epochs']} epochs | batch={config['batch_size']} | lr={config['lr']}")
    print(f"{'='*60}\n")

    for epoch in range(1, config["epochs"] + 1):
        t0 = time.time()
        current_lr = optimizer.param_groups[0]["lr"]

        train_loss, train_acc = train_one_epoch(
            model, train_loader, criterion, optimizer, device
        )
        val_loss, val_metrics = evaluate(model, val_loader, criterion, device)

        scheduler.step()
        elapsed = time.time() - t0

        val_bal_acc = val_metrics["balanced_accuracy"]
        val_f1      = val_metrics["macro_f1"]
        val_acc     = val_metrics["accuracy"]

        print(
            f"Epoch {epoch:3d}/{config['epochs']}  "
            f"train_loss={train_loss:.4f} train_acc={train_acc:.3f}  |  "
            f"val_loss={val_loss:.4f} val_acc={val_acc:.3f} "
            f"val_bal_acc={val_bal_acc:.3f} val_f1={val_f1:.3f}  "
            f"lr={current_lr:.2e}  [{elapsed:.0f}s]"
        )

        epoch_record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 5),
            "train_acc":  round(train_acc, 4),
            "val_loss":   round(val_loss, 5),
            "val_acc":    round(val_acc, 4),
            "val_balanced_acc": round(val_bal_acc, 4),
            "val_macro_f1":     round(val_f1, 4),
            "lr": round(current_lr, 8),
            "elapsed_s": round(elapsed, 1),
        }
        history.append(epoch_record)

        # Save best checkpoint (by validation balanced accuracy)
        if val_bal_acc > best_val_balanced_acc:
            best_val_balanced_acc = val_bal_acc
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "epoch":            epoch,
                    "val_loss":         val_loss,
                    "val_balanced_acc": val_bal_acc,
                    "arch":             config["arch"],
                    "num_classes":      NUM_CLASSES,
                    "class_names":      CLASS_NAMES,
                    "model_version":    MODEL_VERSION,
                    "config":           config,
                },
                best_ckpt_path,
            )
            print(f"  ✓ Best checkpoint saved (val_balanced_acc={val_bal_acc:.4f})")

    # ── 7. Final test-set evaluation on BEST model ────────────────────────────
    print(f"\n{'='*60}")
    print("Evaluating BEST model on HELD-OUT TEST SET ...")
    print(f"{'='*60}")

    ckpt = torch.load(best_ckpt_path, map_location=device, weights_only=False)
    model.load_state_dict(ckpt["model_state_dict"])
    _, test_metrics = evaluate(model, test_loader, criterion, device)

    print(f"\n  Test accuracy       : {test_metrics['accuracy']:.4f}")
    print(f"  Test balanced acc   : {test_metrics['balanced_accuracy']:.4f}")
    print(f"  Test macro F1       : {test_metrics['macro_f1']:.4f}")
    print(f"  Test macro precision: {test_metrics['macro_precision']:.4f}")
    print(f"  Test macro recall   : {test_metrics['macro_recall']:.4f}")
    print("\n  Per-class results:")
    for cls_name, cls_m in test_metrics["per_class"].items():
        print(f"    {cls_name:4s}  P={cls_m['precision']:.3f}  "
              f"R={cls_m['recall']:.3f}  F1={cls_m['f1']:.3f}  "
              f"n={cls_m['support']}")

    # ── 8. Save artefacts ─────────────────────────────────────────────────────
    # class_names.json
    with open(SAVED_DIR / "class_names.json", "w") as f:
        json.dump({"class_names": CLASS_NAMES, "class_map": {n: i for i, n in enumerate(CLASS_NAMES)}}, f, indent=2)

    # training_config.json
    with open(SAVED_DIR / "training_config.json", "w") as f:
        json.dump(config, f, indent=2)

    # metrics.json  (test-set results + training history)
    metrics_out = {
        "model_version":      MODEL_VERSION,
        "arch":               config["arch"],
        "dataset":            "PAD-UFES-20",
        "split_seed":         42,
        "best_epoch":         ckpt["epoch"],
        "best_val_balanced_acc": round(best_val_balanced_acc, 4),
        "test_metrics":       test_metrics,
        "training_history":   history,
        "disclaimer": (
            "RESEARCH PROTOTYPE. Results are NOT a medical diagnosis. "
            "Do not use for clinical decision-making."
        ),
    }
    with open(SAVED_DIR / "metrics.json", "w") as f:
        json.dump(metrics_out, f, indent=2)

    # Confusion matrix PNG
    save_confusion_matrix(test_metrics["confusion_matrix"], SAVED_DIR / "confusion_matrix.png")

    print(f"\n[INFO] All artefacts saved to: {SAVED_DIR}")
    print("[INFO] Training complete.\n")
    print("DISCLAIMER: This model is a RESEARCH PROTOTYPE.")
    print("  Results must NOT be used as medical diagnoses.")
    print("  Always consult a qualified dermatologist.")


# ──────────────────────────────────────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────────────────────────────────────
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="PAD-UFES-20 Skin Classifier Training")
    p.add_argument("--arch",         default="mobilenet_v3_small",
                   choices=["mobilenet_v3_small", "resnet18"],
                   help="Model architecture (default: mobilenet_v3_small)")
    p.add_argument("--epochs",       type=int,   default=30,
                   help="Number of training epochs (default: 30)")
    p.add_argument("--batch-size",   type=int,   default=16,
                   help="Batch size (default: 16 — safe for CPU RAM)")
    p.add_argument("--lr",           type=float, default=3e-4,
                   help="Initial learning rate (default: 3e-4)")
    p.add_argument("--weight-decay", type=float, default=1e-4,
                   help="AdamW weight decay (default: 1e-4)")
    p.add_argument("--seed",         type=int,   default=42)
    p.add_argument("--smoke-test",   action="store_true",
                   help="Run ONE batch only to verify the pipeline, then exit. "
                        "Saves NO checkpoint. For CI/testing only.")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    config = {
        "arch":         args.arch,
        "epochs":       args.epochs,
        "batch_size":   args.batch_size,
        "lr":           args.lr,
        "weight_decay": args.weight_decay,
        "seed":         args.seed,
        "device":       "cpu",
        "model_version": MODEL_VERSION,
        "smoke_test":   args.smoke_test,
    }

    if args.smoke_test:
        _run_smoke_test(config)
    else:
        run_training(config)


# ──────────────────────────────────────────────────────────────────────────────
# Smoke test (CI / pipeline verification — single batch, no checkpoint)
# ──────────────────────────────────────────────────────────────────────────────
def _run_smoke_test(config: dict[str, Any]) -> None:
    """
    Loads one batch, runs one forward + backward pass, verifies output shape.
    Does NOT save any checkpoint or metrics. Safe to run in CI.
    """
    print("\n=== SMOKE TEST (single batch, no training) ===\n")
    set_seed(config["seed"])

    train_ds = SkinLesionDataset(PROCESSED / "train.csv", split="train")
    loader   = DataLoader(train_ds, batch_size=4, shuffle=False, num_workers=0)
    images, labels = next(iter(loader))

    print(f"  Image batch shape : {tuple(images.shape)}")   # (4, 3, 224, 224)
    print(f"  Label batch       : {labels.tolist()}")

    assert images.shape == (4, 3, 224, 224), \
        f"Expected (4,3,224,224), got {tuple(images.shape)}"
    assert len(labels) == 4

    model = build_model(arch=config["arch"], num_classes=NUM_CLASSES, pretrained=False)
    model.train()

    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)

    logits = model(images)
    assert logits.shape == (4, NUM_CLASSES), \
        f"Expected logits (4,{NUM_CLASSES}), got {tuple(logits.shape)}"

    loss = criterion(logits, labels)
    loss.backward()
    optimizer.step()

    print(f"  Logits shape      : {tuple(logits.shape)}")   # (4, 6)
    print(f"  Loss              : {loss.item():.4f}")
    print(f"\n[PASS] Smoke test complete — forward/backward pass OK.")
    print("[PASS] Pipeline is ready for full training.\n")


if __name__ == "__main__":
    main()
