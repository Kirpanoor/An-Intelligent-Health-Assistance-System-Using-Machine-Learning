"""
experiment_runner.py — Controlled ML Experiment Framework for PBL-2

Implements rigorous, patient-isolated, reproducible model optimization:
- Strict held-out test set preservation (model selection uses train/val only)
- Class weights calculated strictly from train.csv
- Deterministic seeding (seed=42 default)
- Early stopping with patience on validation macro F1 / balanced accuracy
- Multiple imbalance handling paradigms (Weighted Loss vs Weighted Sampler vs Focal Loss)
- Clinical lesion augmentations vs baseline augmentations
- Architectures: MobileNetV3-Small, ResNet-18
- Records complete training history, per-class metrics, duration, and checkpoint per experiment
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler
import torchvision.models as models

try:
    import albumentations as A
    from albumentations.pytorch import ToTensorV2
except ImportError:
    raise ImportError("albumentations not found. Run pip install albumentations")

# ──────────────────────────────────────────────────────────────────────────────
# Global Constants & Paths
# ──────────────────────────────────────────────────────────────────────────────
REPO_ROOT   = Path(__file__).resolve().parents[2]
PROCESSED   = REPO_ROOT / "ml" / "data" / "processed"
EXP_DIR     = REPO_ROOT / "ml" / "experiments"
LEADERBOARD = EXP_DIR / "leaderboard.json"

CLASS_NAMES = ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]
NUM_CLASSES = 6
IMAGE_SIZE  = 224
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD  = (0.229, 0.224, 0.225)


# ──────────────────────────────────────────────────────────────────────────────
# Reproducibility
# ──────────────────────────────────────────────────────────────────────────────
def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


# ──────────────────────────────────────────────────────────────────────────────
# Dataset & Augmentations
# ──────────────────────────────────────────────────────────────────────────────
def get_transforms(aug_strategy: str, split: str) -> Callable:
    if split in ("val", "test"):
        return A.Compose([
            A.SmallestMaxSize(max_size=int(IMAGE_SIZE * 1.1)),
            A.CenterCrop(height=IMAGE_SIZE, width=IMAGE_SIZE),
            A.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ToTensorV2(),
        ])

    if aug_strategy == "baseline":
        return A.Compose([
            A.SmallestMaxSize(max_size=int(IMAGE_SIZE * 1.1)),
            A.RandomCrop(height=IMAGE_SIZE, width=IMAGE_SIZE),
            A.HorizontalFlip(p=0.5),
            A.VerticalFlip(p=0.2),
            A.Rotate(limit=30, p=0.5),
            A.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.05, p=0.6),
            A.OneOf([
                A.GaussianBlur(blur_limit=(3, 5), p=1.0),
                A.Sharpen(alpha=(0.1, 0.3), p=1.0),
            ], p=0.3),
            A.CoarseDropout(
                num_holes_range=(1, 8),
                hole_height_range=(0.04, 0.07),
                hole_width_range=(0.04, 0.07),
                fill=0,
                p=0.3,
            ),
            A.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ToTensorV2(),
        ])

    elif aug_strategy == "clinical_conservative":
        # Clinical skin photographs:
        # Full rotational invariance (no canonical 'up'), gentle affine scaling/shifting,
        # gentle color jitter (lighting variability across clinical cameras),
        # NO coarse dropout (preserves lesion boundaries and pigment networks),
        # NO blur (preserves fine dermatological textural diagnostic features).
        return A.Compose([
            A.SmallestMaxSize(max_size=int(IMAGE_SIZE * 1.1)),
            A.RandomCrop(height=IMAGE_SIZE, width=IMAGE_SIZE),
            A.HorizontalFlip(p=0.5),
            A.VerticalFlip(p=0.5),
            A.RandomRotate90(p=0.5),
            A.Affine(scale=(0.92, 1.08), translate_percent=(-0.05, 0.05), rotate=(-25, 25), p=0.5),
            A.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.15, hue=0.03, p=0.5),
            A.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ToTensorV2(),
        ])
    else:
        raise ValueError(f"Unknown augmentation strategy: {aug_strategy}")


class SkinLesionDataset(Dataset):
    def __init__(self, manifest_csv: str | Path, transform: Callable):
        self.df = pd.read_csv(manifest_csv)
        self.transform = transform

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        row = self.df.iloc[idx]
        label = int(row["label_int"])
        img_path = str(row["img_path"])
        from PIL import Image
        image = Image.open(img_path).convert("RGB")
        image_np = np.array(image)
        augmented = self.transform(image=image_np)
        return augmented["image"], label

    @property
    def labels(self) -> list[int]:
        return self.df["label_int"].tolist()


# ──────────────────────────────────────────────────────────────────────────────
# Loss Functions
# ──────────────────────────────────────────────────────────────────────────────
class FocalLoss(nn.Module):
    """
    Multi-class Focal Loss:
    FL(p_t) = - alpha_t * (1 - p_t)^gamma * log(p_t)
    Focuses gradient updates on hard examples and avoids overwhelming by easy samples.
    """
    def __init__(self, alpha: Optional[torch.Tensor] = None, gamma: float = 1.5, reduction: str = "mean"):
        super().__init__()
        self.alpha = alpha
        self.gamma = gamma
        self.reduction = reduction

    def forward(self, inputs: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        ce_loss = F.cross_entropy(inputs, targets, reduction="none")
        pt = torch.exp(-ce_loss)
        focal_loss = ((1.0 - pt) ** self.gamma) * ce_loss
        if self.alpha is not None:
            alpha_t = self.alpha[targets]
            focal_loss = alpha_t * focal_loss
        if self.reduction == "mean":
            return focal_loss.mean()
        elif self.reduction == "sum":
            return focal_loss.sum()
        return focal_loss


# ──────────────────────────────────────────────────────────────────────────────
# Evaluation Metrics
# ──────────────────────────────────────────────────────────────────────────────
def compute_metrics(labels: list[int] | np.ndarray, preds: list[int] | np.ndarray) -> dict[str, Any]:
    labels = np.array(labels)
    preds  = np.array(preds)
    num_classes = NUM_CLASSES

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
        "accuracy":          round(acc, 4),
        "balanced_accuracy": round(balanced_acc, 4),
        "macro_precision":   round(macro_precision, 4),
        "macro_recall":      round(macro_recall, 4),
        "macro_f1":          round(macro_f1, 4),
        "per_class":         per_class,
        "confusion_matrix":  cm.tolist(),
    }


@torch.no_grad()
def evaluate_loader(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: str,
) -> tuple[float, dict[str, Any]]:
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
# Model Factory
# ──────────────────────────────────────────────────────────────────────────────
def build_architecture(arch: str, num_classes: int = NUM_CLASSES, pretrained: bool = True) -> nn.Module:
    weights_arg = "DEFAULT" if pretrained else None
    if arch == "mobilenet_v3_small":
        model = models.mobilenet_v3_small(weights=weights_arg)
        in_features = model.classifier[3].in_features
        model.classifier[3] = nn.Linear(in_features, num_classes)
    elif arch == "resnet18":
        model = models.resnet18(weights=weights_arg)
        in_features = model.fc.in_features
        model.fc = nn.Linear(in_features, num_classes)
    else:
        raise ValueError(f"Unsupported architecture: {arch}")
    return model


# ──────────────────────────────────────────────────────────────────────────────
# Experiment Runner Function
# ──────────────────────────────────────────────────────────────────────────────
def run_experiment(config: dict[str, Any]) -> dict[str, Any]:
    exp_id = config["exp_id"]
    save_dir = EXP_DIR / exp_id
    save_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n{'='*70}")
    print(f"STARTING EXPERIMENT: {exp_id}")
    print(f"Hypothesis / Description: {config.get('description', '')}")
    print(f"Arch: {config['arch']} | Seed: {config['seed']} | Epochs: {config['epochs']} | LR: {config['lr']}")
    print(f"Imbalance: {config['imbalance_strategy']} | Aug: {config['aug_strategy']}")
    print(f"{'='*70}")

    set_seed(config["seed"])
    device = "cpu"

    # Datasets
    train_manifest = PROCESSED / "train.csv"
    val_manifest   = PROCESSED / "val.csv"

    train_ds = SkinLesionDataset(train_manifest, transform=get_transforms(config["aug_strategy"], "train"))
    val_ds   = SkinLesionDataset(val_manifest, transform=get_transforms(config["aug_strategy"], "val"))

    # Compute class weights strictly from train.csv
    train_labels = train_ds.labels
    counts = np.bincount(train_labels, minlength=NUM_CLASSES).astype(float)
    max_count = float(np.max(counts))
    # Normalized inverse frequency: smallest class has weight 1.0
    cw_values = [round(float(min(counts) / max(counts[i], 1.0)), 6) for i in range(NUM_CLASSES)]
    # Match baseline calculation: inverse frequency normalized so max weight is 1.0
    inv_weights = 1.0 / np.maximum(counts, 1.0)
    norm_cw = inv_weights / np.max(inv_weights)
    cw_tensor = torch.tensor(norm_cw, dtype=torch.float32).to(device)

    print(f"[Train Counts] { {CLASS_NAMES[i]: int(counts[i]) for i in range(NUM_CLASSES)} }")
    print(f"[Train Normalized Class Weights] { {CLASS_NAMES[i]: round(float(norm_cw[i]), 4) for i in range(NUM_CLASSES)} }")

    # Samplers & Loaders
    imbalance_strategy = config["imbalance_strategy"]
    if imbalance_strategy in ("weighted_sampler_only", "both"):
        sample_weights = inv_weights[train_labels]
        sampler = WeightedRandomSampler(
            weights=torch.from_numpy(sample_weights).float(),
            num_samples=len(sample_weights),
            replacement=True
        )
        train_loader = DataLoader(train_ds, batch_size=config["batch_size"], sampler=sampler, num_workers=0)
    else:
        # Standard random shuffle
        train_loader = DataLoader(train_ds, batch_size=config["batch_size"], shuffle=True, num_workers=0)

    val_loader = DataLoader(val_ds, batch_size=config["batch_size"], shuffle=False, num_workers=0)

    # Loss Criterion
    if imbalance_strategy in ("weighted_loss_only", "both"):
        criterion = nn.CrossEntropyLoss(weight=cw_tensor)
    elif imbalance_strategy == "weighted_sampler_only":
        criterion = nn.CrossEntropyLoss()
    elif imbalance_strategy == "label_smoothing":
        criterion = nn.CrossEntropyLoss(weight=cw_tensor, label_smoothing=0.05)
    elif imbalance_strategy == "focal_loss":
        gamma = config.get("focal_gamma", 1.5)
        use_alpha = config.get("focal_alpha", True)
        alpha = cw_tensor if use_alpha else None
        criterion = FocalLoss(alpha=alpha, gamma=gamma)
    else:
        raise ValueError(f"Unknown imbalance_strategy: {imbalance_strategy}")

    # Model
    model = build_architecture(arch=config["arch"], num_classes=NUM_CLASSES, pretrained=True)
    model.to(device)
    n_params = sum(p.numel() for p in model.parameters()) / 1e6
    print(f"[Model Built] {config['arch']} with {n_params:.2f}M parameters.")

    # Optimizer & LR Scheduler
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=config["lr"],
        weight_decay=config.get("weight_decay", 1e-4),
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=config["epochs"], eta_min=config["lr"] * 0.01
    )

    # Training Loop with Early Stopping
    patience = config.get("patience", 5)
    best_score = -1.0
    best_epoch = -1
    best_metrics = {}
    patience_counter = 0
    history = []
    best_ckpt_path = save_dir / "best_model.pt"

    start_time = time.time()

    for epoch in range(1, config["epochs"] + 1):
        ep_t0 = time.time()
        current_lr = optimizer.param_groups[0]["lr"]

        # Train one epoch
        model.train()
        running_train_loss = 0.0
        train_correct = 0
        train_total = 0

        for images, labels in train_loader:
            images = images.to(device)
            labels = labels.to(device)

            optimizer.zero_grad()
            logits = model(images)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()

            running_train_loss += loss.item() * images.size(0)
            preds = logits.argmax(dim=1)
            train_correct += (preds == labels).sum().item()
            train_total += images.size(0)

        train_loss = running_train_loss / train_total if train_total else 0.0
        train_acc  = train_correct / train_total if train_total else 0.0

        # Validate
        val_loss, val_m = evaluate_loader(model, val_loader, criterion, device)
        scheduler.step()
        ep_time = time.time() - ep_t0

        val_bal_acc = val_m["balanced_accuracy"]
        val_macro_f1 = val_m["macro_f1"]
        val_acc = val_m["accuracy"]

        # Selection criterion: primary is val_macro_f1, tie-breaker balanced_acc
        # Composite score gives 60% weight to Macro F1 (rewards all classes including minority) and 40% to Balanced Accuracy
        composite_score = 0.6 * val_macro_f1 + 0.4 * val_bal_acc

        print(
            f"Ep {epoch:2d}/{config['epochs']} | "
            f"TrLoss={train_loss:.4f} TrAcc={train_acc:.3f} | "
            f"ValLoss={val_loss:.4f} ValAcc={val_acc:.3f} ValBal={val_bal_acc:.4f} ValF1={val_macro_f1:.4f} "
            f"Score={composite_score:.4f} | LR={current_lr:.1e} [{ep_time:.1f}s]"
        )

        ep_record = {
            "epoch": epoch,
            "train_loss": round(train_loss, 5),
            "train_acc": round(train_acc, 4),
            "val_loss": round(val_loss, 5),
            "val_acc": round(val_acc, 4),
            "val_balanced_acc": round(val_bal_acc, 4),
            "val_macro_f1": round(val_macro_f1, 4),
            "composite_score": round(composite_score, 4),
            "lr": round(current_lr, 8),
            "elapsed_s": round(ep_time, 1),
        }
        history.append(ep_record)

        if composite_score > best_score:
            best_score = composite_score
            best_epoch = epoch
            best_metrics = val_m
            patience_counter = 0

            # Save checkpoint
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "epoch": epoch,
                    "val_loss": val_loss,
                    "val_balanced_acc": val_bal_acc,
                    "val_macro_f1": val_macro_f1,
                    "composite_score": composite_score,
                    "arch": config["arch"],
                    "num_classes": NUM_CLASSES,
                    "class_names": CLASS_NAMES,
                    "model_version": f"exp-{exp_id}",
                    "config": config,
                },
                best_ckpt_path,
            )
            print(f"  --> [*] New best checkpoint saved! (Val Macro F1: {val_macro_f1:.4f}, Bal Acc: {val_bal_acc:.4f})")
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print(f"  [!] Early stopping triggered at epoch {epoch} (no improvement for {patience} epochs).")
                break

    total_duration = time.time() - start_time
    print(f"\n[Finished {exp_id}] Total Duration: {total_duration:.1f}s | Best Epoch: {best_epoch} | Best Composite: {best_score:.4f}")
    print(f"Best Val Metrics: Acc={best_metrics.get('accuracy')}, BalAcc={best_metrics.get('balanced_accuracy')}, MacroF1={best_metrics.get('macro_f1')}")

    # Summary record
    summary = {
        "exp_id": exp_id,
        "description": config.get("description", ""),
        "arch": config["arch"],
        "imbalance_strategy": config["imbalance_strategy"],
        "aug_strategy": config["aug_strategy"],
        "seed": config["seed"],
        "epochs_run": len(history),
        "best_epoch": best_epoch,
        "best_composite_score": round(best_score, 4),
        "best_val_metrics": best_metrics,
        "total_duration_s": round(total_duration, 1),
        "history": history,
        "config": config,
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }

    with open(save_dir / "experiment_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    # Update global leaderboard
    update_leaderboard(summary)
    return summary


def update_leaderboard(summary: dict[str, Any]) -> None:
    board = []
    if LEADERBOARD.exists():
        try:
            with open(LEADERBOARD, "r") as f:
                board = json.load(f)
        except Exception:
            board = []

    # Replace existing entry for this exp_id or append
    board = [e for e in board if e["exp_id"] != summary["exp_id"]]
    entry = {
        "exp_id": summary["exp_id"],
        "arch": summary["arch"],
        "imbalance_strategy": summary["imbalance_strategy"],
        "aug_strategy": summary["aug_strategy"],
        "seed": summary["seed"],
        "best_epoch": summary["best_epoch"],
        "val_acc": summary["best_val_metrics"]["accuracy"],
        "val_balanced_acc": summary["best_val_metrics"]["balanced_accuracy"],
        "val_macro_f1": summary["best_val_metrics"]["macro_f1"],
        "composite_score": summary["best_composite_score"],
        "total_duration_s": summary["total_duration_s"],
        "description": summary["description"],
    }
    board.append(entry)
    board.sort(key=lambda x: x["composite_score"], reverse=True)

    with open(LEADERBOARD, "w") as f:
        json.dump(board, f, indent=2)

    # Save readable markdown leaderboard
    md_path = EXP_DIR / "leaderboard.md"
    lines = [
        "# PBL-2 Model Optimization Leaderboard",
        "",
        "> Evaluated on Validation Set (`val.csv`). Test set strictly held out until final selection.",
        "",
        "| Rank | Experiment ID | Architecture | Imbalance Strategy | Augmentation | Val Bal Acc | Val Macro F1 | Val Acc | Score | Duration (s) |",
        "|:---:|:---|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|",
    ]
    for idx, e in enumerate(board, 1):
        lines.append(
            f"| {idx} | **{e['exp_id']}** | {e['arch']} | {e['imbalance_strategy']} | {e['aug_strategy']} | "
            f"{e['val_balanced_acc']:.4f} | {e['val_macro_f1']:.4f} | {e['val_acc']:.4f} | {e['composite_score']:.4f} | {e['total_duration_s']} |"
        )
    md_path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run ML experiment")
    parser.add_argument("--exp-id", required=True, help="Unique experiment identifier")
    parser.add_argument("--desc", default="", help="Experiment description / hypothesis")
    parser.add_argument("--arch", default="mobilenet_v3_small", choices=["mobilenet_v3_small", "resnet18"])
    parser.add_argument("--imbalance", default="weighted_loss_only", choices=["both", "weighted_loss_only", "weighted_sampler_only", "label_smoothing", "focal_loss"])
    parser.add_argument("--aug", default="clinical_conservative", choices=["baseline", "clinical_conservative"])
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--focal-gamma", type=float, default=1.5)
    args = parser.parse_args()

    cfg = {
        "exp_id": args.exp_id,
        "description": args.desc,
        "arch": args.arch,
        "imbalance_strategy": args.imbalance,
        "aug_strategy": args.aug,
        "epochs": args.epochs,
        "patience": args.patience,
        "batch_size": args.batch_size,
        "lr": args.lr,
        "seed": args.seed,
        "focal_gamma": args.focal_gamma,
    }
    run_experiment(cfg)
