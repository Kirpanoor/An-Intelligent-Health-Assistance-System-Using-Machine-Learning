"""
dataset.py  —  PyTorch Dataset for PAD-UFES-20

Provides:
  - SkinLesionDataset: reads from a CSV manifest produced by prepare_dataset.py
  - get_transforms: Albumentations augmentation pipelines (train / val-test)
  - build_weighted_sampler: WeightedRandomSampler for class-imbalance handling
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import pandas as pd
import torch
from PIL import Image
from torch.utils.data import Dataset, WeightedRandomSampler

try:
    import albumentations as A
    from albumentations.pytorch import ToTensorV2
    _ALBUMENTATIONS = True
except ImportError:
    _ALBUMENTATIONS = False

# ──────────────────────────────────────────────────────────────────────────────
# Class mapping (canonical — mirrors prepare_dataset.py)
# ──────────────────────────────────────────────────────────────────────────────
CLASS_NAMES = ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]
NUM_CLASSES = len(CLASS_NAMES)

# ImageNet normalisation stats (EfficientNet was pretrained on ImageNet)
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD  = (0.229, 0.224, 0.225)

# Model input resolution
IMAGE_SIZE = 224  # EfficientNet-B0 native; safe for our dataset resolution


# ──────────────────────────────────────────────────────────────────────────────
# Augmentation Pipelines
# ──────────────────────────────────────────────────────────────────────────────

def get_transforms(split: str) -> Callable:
    """
    Returns an Albumentations compose pipeline for the given split.

    Train: random flips, rotations, colour jitter, coarse dropout.
    Val/Test: deterministic resize + centre crop only.
    """
    if not _ALBUMENTATIONS:
        raise ImportError(
            "albumentations not installed. Run: pip install albumentations opencv-python-headless"
        )

    if split == "train":
        return A.Compose([
            # SmallestMaxSize ensures the SHORT edge is >= 246px so a 224-px
            # RandomCrop always fits regardless of image aspect ratio.
            A.SmallestMaxSize(max_size=int(IMAGE_SIZE * 1.1)),
            A.RandomCrop(height=IMAGE_SIZE, width=IMAGE_SIZE),
            A.HorizontalFlip(p=0.5),
            A.VerticalFlip(p=0.2),
            A.Rotate(limit=30, p=0.5),
            A.ColorJitter(
                brightness=0.2, contrast=0.2,
                saturation=0.2, hue=0.05, p=0.6
            ),
            A.OneOf([
                A.GaussianBlur(blur_limit=(3, 5), p=1.0),
                A.Sharpen(alpha=(0.1, 0.3), p=1.0),
            ], p=0.3),
            # Albumentations 2.x API: range-tuple params replace scalar max_*/min_*
            # num_holes_range=(min, max), hole_*_range as fraction of image size
            # 16px / 224px ≈ 0.071  →  use (0.04, 0.07) to match prior intent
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
    else:
        # val / test — deterministic
        return A.Compose([
            # SmallestMaxSize keeps the short edge >= 246px before centre-crop.
            A.SmallestMaxSize(max_size=int(IMAGE_SIZE * 1.1)),
            A.CenterCrop(height=IMAGE_SIZE, width=IMAGE_SIZE),
            A.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
            ToTensorV2(),
        ])


# ──────────────────────────────────────────────────────────────────────────────
# Dataset
# ──────────────────────────────────────────────────────────────────────────────

class SkinLesionDataset(Dataset):
    """
    Reads a manifest CSV with columns [img_id, patient_id, label, label_int, img_path]
    as produced by ml/scripts/prepare_dataset.py.

    Args:
        manifest_csv: Path to train.csv / val.csv / test.csv
        split: "train" | "val" | "test"  (controls augmentation)
        transform: Optional custom Albumentations Compose; if None, uses default
    """

    def __init__(
        self,
        manifest_csv: str | Path,
        split: str = "val",
        transform: Optional[Callable] = None,
    ):
        manifest_csv = Path(manifest_csv)
        if not manifest_csv.exists():
            raise FileNotFoundError(
                f"Manifest CSV not found: {manifest_csv}\n"
                "Run prepare_dataset.py first."
            )

        self.df = pd.read_csv(manifest_csv)
        self.split = split
        self.transform = transform or get_transforms(split)

        # Validate required columns
        required_cols = {"img_path", "label_int"}
        missing = required_cols - set(self.df.columns)
        if missing:
            raise ValueError(f"Manifest CSV missing columns: {missing}")

        print(f"[Dataset] Loaded {split} split: {len(self.df)} images, {NUM_CLASSES} classes")

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        row = self.df.iloc[idx]
        label = int(row["label_int"])

        # Load image
        img_path = str(row["img_path"])
        try:
            image = Image.open(img_path).convert("RGB")
        except Exception as e:
            raise OSError(f"Failed to open image at {img_path}: {e}")

        image_np = np.array(image)

        # Apply transform
        if self.transform is not None:
            augmented = self.transform(image=image_np)
            image_tensor = augmented["image"]
        else:
            # Fallback: crude resize to IMAGE_SIZE via torchvision
            import torchvision.transforms.functional as TF
            image_tensor = TF.to_tensor(image.resize((IMAGE_SIZE, IMAGE_SIZE)))

        return image_tensor, label

    @property
    def labels(self) -> list[int]:
        """All integer labels in order — used by WeightedRandomSampler."""
        return self.df["label_int"].tolist()

    @property
    def class_names(self) -> list[str]:
        return CLASS_NAMES


# ──────────────────────────────────────────────────────────────────────────────
# Weighted Sampler
# ──────────────────────────────────────────────────────────────────────────────

def build_weighted_sampler(dataset: SkinLesionDataset) -> WeightedRandomSampler:
    """
    Builds a WeightedRandomSampler that up-samples rare classes.

    Each sample's weight is inversely proportional to its class frequency,
    so on expectation every class appears equally often per epoch.
    """
    labels = dataset.labels
    class_counts = np.bincount(labels, minlength=NUM_CLASSES).astype(float)
    class_counts = np.maximum(class_counts, 1.0)   # avoid division by zero
    class_weights = 1.0 / class_counts
    sample_weights = class_weights[labels]

    return WeightedRandomSampler(
        weights=torch.from_numpy(sample_weights).float(),
        num_samples=len(sample_weights),
        replacement=True,
    )
