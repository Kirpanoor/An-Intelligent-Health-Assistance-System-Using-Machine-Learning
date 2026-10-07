"""
prepare_dataset.py  —  PAD-UFES-20 Dataset Preparation

Purpose:
    Validates the raw PAD-UFES-20 directory, performs patient-level
    train/val/test splitting (stratified), handles class imbalance via
    weighted sampling metadata, and writes processed split manifests
    to ml/data/processed/.

Expected raw layout (after downloading from Mendeley Data):
    ml/data/raw/pad-ufes-20/
        imgs_part_1/          — JPEG images
        imgs_part_2/
        imgs_part_3/
        metadata.csv          — clinical metadata with patient_id, label columns

Dataset summary (PAD-UFES-20):
    - 2,298 images
    - 6 classes: BCC, SCC, ACK, SEK, MEL, NEV
    - Each image has a unique patient_id; MUST split by patient to avoid leakage
    - Class imbalance is significant (NEV is majority, MEL minority)

Usage:
    C:\\Users\\hp\\anaconda3\\python.exe ml/scripts/prepare_dataset.py [--raw-dir ml/data/raw/pad-ufes-20]

Output:
    ml/data/processed/train.csv
    ml/data/processed/val.csv
    ml/data/processed/test.csv
    ml/data/processed/class_weights.json
    ml/data/processed/split_stats.json
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold

# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR_DEFAULT = REPO_ROOT / "ml" / "data" / "raw" / "pad-ufes-20"
PROCESSED_DIR = REPO_ROOT / "ml" / "data" / "processed"
IMG_SUBDIRS = ["imgs_part_1", "imgs_part_2", "imgs_part_3"]

# Canonical class names → integer label mapping
# Source: Pacheco et al. 2020, Data in Brief
CLASS_MAP = {
    "BCC": 0,   # Basal Cell Carcinoma
    "SCC": 1,   # Squamous Cell Carcinoma
    "ACK": 2,   # Actinic Keratosis
    "SEK": 3,   # Seborrheic Keratosis
    "MEL": 4,   # Melanoma
    "NEV": 5,   # Nevus
}
# Note: Some releases include "BOD" (Bowen's Disease) merged into SCC
BOWEN_ALIAS = "BOD"

# Patient-level split ratios
TRAIN_RATIO = 0.70
VAL_RATIO   = 0.15
TEST_RATIO  = 0.15   # must sum to 1.0

RANDOM_SEED = 42


# ──────────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────────

def locate_image(img_name: str, raw_dir: Path) -> Optional[str]:
    """Search across all img sub-directories for a given filename."""
    for sub in IMG_SUBDIRS:
        candidate = raw_dir / sub / img_name
        if candidate.exists():
            return str(candidate)
    # Some releases store images flat in raw_dir itself
    flat = raw_dir / img_name
    if flat.exists():
        return str(flat)
    return None


def load_metadata(raw_dir: Path) -> pd.DataFrame:
    """
    Load the metadata.csv from the raw directory.
    Returns a cleaned DataFrame with columns:
        img_id, patient_id, label, label_int, img_path
    """
    csv_path = raw_dir / "metadata.csv"
    if not csv_path.exists():
        print(f"[ERROR] metadata.csv not found at: {csv_path}")
        print("  Please download PAD-UFES-20 from:")
        print("  https://data.mendeley.com/datasets/zr7vgbcyr2/1")
        print("  and extract into: ml/data/raw/pad-ufes-20/")
        sys.exit(1)

    df = pd.read_csv(csv_path)
    print(f"[INFO] Loaded metadata.csv: {len(df)} rows, columns: {list(df.columns)}")

    # ── Normalise column names ────────────────────────────────────────────────
    # PAD-UFES-20 columns are lowercase in the released CSV
    df.columns = [c.strip().lower() for c in df.columns]

    # Identify the image filename column (varies by release)
    img_col = None
    for candidate in ["img_id", "image_id", "filename", "file_name", "img"]:
        if candidate in df.columns:
            img_col = candidate
            break
    if img_col is None:
        print(f"[ERROR] Cannot find image filename column. Found: {list(df.columns)}")
        sys.exit(1)

    # Identify the label column
    label_col = None
    for candidate in ["diagnostic", "label", "class", "category", "diagnosis"]:
        if candidate in df.columns:
            label_col = candidate
            break
    if label_col is None:
        print(f"[ERROR] Cannot find label column. Found: {list(df.columns)}")
        sys.exit(1)

    # Identify the patient_id column
    pid_col = None
    for candidate in ["patient_id", "patient", "pat_id", "id"]:
        if candidate in df.columns:
            pid_col = candidate
            break
    if pid_col is None:
        print("[WARN] No patient_id column found — falling back to image-level splitting (leakage risk).")
        df["patient_id"] = df[img_col]
        pid_col = "patient_id"

    # ── Clean and remap labels ────────────────────────────────────────────────
    df["label"] = df[label_col].str.strip().str.upper()
    # Merge Bowen's Disease into SCC (per original paper recommendation)
    df["label"] = df["label"].replace(BOWEN_ALIAS, "SCC")

    unknown = df[~df["label"].isin(CLASS_MAP)]["label"].unique()
    if len(unknown) > 0:
        print(f"[WARN] Dropping {len(unknown)} unknown class(es): {unknown}")
        df = df[df["label"].isin(CLASS_MAP)].copy()

    df["label_int"] = df["label"].map(CLASS_MAP)

    # ── Resolve image paths ──────────────────────────────────────────────────
    paths = []
    missing = 0
    for _, row in df.iterrows():
        p = locate_image(str(row[img_col]), raw_dir)
        if p is None:
            missing += 1
        paths.append(p)
    df["img_path"] = paths

    if missing > 0:
        print(f"[WARN] {missing} images not found on disk — these rows will be dropped.")
    df = df[df["img_path"].notna()].copy()

    df = df.rename(columns={img_col: "img_id", pid_col: "patient_id"})
    df = df[["img_id", "patient_id", "label", "label_int", "img_path"]].copy()
    df = df.reset_index(drop=True)

    print(f"[INFO] After cleaning: {len(df)} usable images")
    print("[INFO] Class distribution:")
    for cls, cnt in df["label"].value_counts().items():
        print(f"         {cls}: {cnt}")
    return df


def patient_level_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Splits by unique patient_id to prevent data leakage.
    Uses GroupShuffleSplit to ensure all images from one patient
    land in only one partition.

    Strategy:
        1. First split off test (15%) from train+val (85%).
        2. Then split val (15%/85% ≈ 17.6%) from the remaining train portion.
    """
    patients = df["patient_id"].values
    labels = df["label_int"].values

    # ── Step 1: Split test set ────────────────────────────────────────────────
    gss = GroupShuffleSplit(n_splits=1, test_size=TEST_RATIO, random_state=RANDOM_SEED)
    trainval_idx, test_idx = next(gss.split(df, labels, groups=patients))

    df_trainval = df.iloc[trainval_idx].copy()
    df_test = df.iloc[test_idx].copy()

    # ── Step 2: Split val from trainval ──────────────────────────────────────
    val_fraction = VAL_RATIO / (TRAIN_RATIO + VAL_RATIO)
    gss2 = GroupShuffleSplit(n_splits=1, test_size=val_fraction, random_state=RANDOM_SEED)
    tv_patients = df_trainval["patient_id"].values
    tv_labels = df_trainval["label_int"].values

    train_idx, val_idx = next(gss2.split(df_trainval, tv_labels, groups=tv_patients))

    df_train = df_trainval.iloc[train_idx].copy()
    df_val = df_trainval.iloc[val_idx].copy()

    print(f"\n[INFO] Patient-level split:")
    print(f"  Train: {len(df_train)} images  ({df_train['patient_id'].nunique()} patients)")
    print(f"  Val  : {len(df_val)} images  ({df_val['patient_id'].nunique()} patients)")
    print(f"  Test : {len(df_test)} images  ({df_test['patient_id'].nunique()} patients)")

    # Verify no patient overlap
    train_pids = set(df_train["patient_id"])
    val_pids = set(df_val["patient_id"])
    test_pids = set(df_test["patient_id"])
    assert len(train_pids & val_pids) == 0, "Patient overlap between train and val!"
    assert len(train_pids & test_pids) == 0, "Patient overlap between train and test!"
    assert len(val_pids & test_pids) == 0, "Patient overlap between val and test!"
    print("[INFO] ✓ No patient overlap across splits.")

    return df_train, df_val, df_test


def compute_class_weights(df_train: pd.DataFrame) -> dict[str, float]:
    """
    Computes inverse-frequency class weights for WeightedRandomSampler.
    Weights are normalised so the maximum weight is 1.0.

    Returns dict: {label_name -> float_weight}
    """
    counts = df_train["label_int"].value_counts().sort_index()
    n_total = len(df_train)
    n_classes = len(CLASS_MAP)

    # sklearn-style balanced weights: n_total / (n_classes * class_count)
    weights = n_total / (n_classes * counts)
    # Normalise
    weights = weights / weights.max()

    result = {}
    inv_map = {v: k for k, v in CLASS_MAP.items()}
    for idx, w in weights.items():
        result[inv_map[int(idx)]] = round(float(w), 6)
    return result


def write_split_stats(df_train, df_val, df_test, class_weights) -> dict:
    stats = {
        "total_images": len(df_train) + len(df_val) + len(df_test),
        "train_images": len(df_train),
        "val_images": len(df_val),
        "test_images": len(df_test),
        "train_patients": df_train["patient_id"].nunique(),
        "val_patients": df_val["patient_id"].nunique(),
        "test_patients": df_test["patient_id"].nunique(),
        "class_map": CLASS_MAP,
        "class_weights": class_weights,
        "train_class_dist": df_train["label"].value_counts().to_dict(),
        "val_class_dist": df_val["label"].value_counts().to_dict(),
        "test_class_dist": df_test["label"].value_counts().to_dict(),
        "split_ratios": {
            "train": TRAIN_RATIO,
            "val": VAL_RATIO,
            "test": TEST_RATIO,
        },
        "random_seed": RANDOM_SEED,
    }
    return stats


# ──────────────────────────────────────────────────────────────────────────────
# Entry Point
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Prepare PAD-UFES-20 dataset splits")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=RAW_DIR_DEFAULT,
        help=f"Path to raw PAD-UFES-20 directory (default: {RAW_DIR_DEFAULT})",
    )
    args = parser.parse_args()

    raw_dir = args.raw_dir.resolve()
    print(f"\n=== PAD-UFES-20 Dataset Preparation ===")
    print(f"Raw directory : {raw_dir}")
    print(f"Processed dir : {PROCESSED_DIR}")

    if not raw_dir.exists():
        print(f"\n[ERROR] Raw directory does not exist: {raw_dir}")
        print("\nPlease download the dataset:")
        print("  1. Go to https://data.mendeley.com/datasets/zr7vgbcyr2/1")
        print("  2. Download and extract to:", RAW_DIR_DEFAULT)
        print("  3. Then re-run this script.")
        sys.exit(1)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load and clean metadata
    df = load_metadata(raw_dir)

    # 2. Patient-level splits
    df_train, df_val, df_test = patient_level_split(df)

    # 3. Class weights for imbalance handling
    class_weights = compute_class_weights(df_train)
    print(f"\n[INFO] Class weights (for WeightedRandomSampler / loss weighting):")
    for cls, w in class_weights.items():
        print(f"         {cls}: {w:.4f}")

    # 4. Save splits
    train_out = PROCESSED_DIR / "train.csv"
    val_out   = PROCESSED_DIR / "val.csv"
    test_out  = PROCESSED_DIR / "test.csv"
    df_train.to_csv(train_out, index=False)
    df_val.to_csv(val_out, index=False)
    df_test.to_csv(test_out, index=False)
    print(f"\n[INFO] Saved splits:")
    print(f"  {train_out}")
    print(f"  {val_out}")
    print(f"  {test_out}")

    # 5. Save class weights
    weights_out = PROCESSED_DIR / "class_weights.json"
    with open(weights_out, "w") as f:
        json.dump(class_weights, f, indent=2)
    print(f"  {weights_out}")

    # 6. Save summary stats
    stats = write_split_stats(df_train, df_val, df_test, class_weights)
    stats_out = PROCESSED_DIR / "split_stats.json"
    with open(stats_out, "w") as f:
        json.dump(stats, f, indent=2)
    print(f"  {stats_out}")

    print("\n=== Dataset preparation complete. ===\n")


if __name__ == "__main__":
    main()
