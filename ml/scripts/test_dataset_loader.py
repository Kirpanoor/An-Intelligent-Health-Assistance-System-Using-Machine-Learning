"""
test_dataset_loader.py  —  Sanity test for ml/src/dataset.py transform pipeline.

Tests:
  1. Train transform on 4 different aspect ratios produces (3, 224, 224) tensors.
  2. Val/Test transform on same inputs produces (3, 224, 224) tensors.
  3. No UserWarning is raised by any transform (CoarseDropout or otherwise).
  4. Verify specific Albumentations version is 2.x.
"""
import warnings
import sys
import numpy as np

# Treat every UserWarning as an error — test fails if any slip through
warnings.filterwarnings("error", category=UserWarning)

sys.path.insert(0, r"C:\Users\hp\Documents\IntelligentHealthAssistanceSystem\ml\src")

import albumentations as A  # noqa: E402

print(f"albumentations: {A.__version__}")
assert A.__version__.startswith("2."), f"Expected 2.x, got {A.__version__}"

from dataset import get_transforms, IMAGE_SIZE  # noqa: E402

SHAPES = [
    (250, 224, 3),   # portrait
    (224, 250, 3),   # landscape
    (400, 400, 3),   # square large
    (180, 400, 3),   # very wide / short
    (400, 180, 3),   # very tall / narrow
    (224, 224, 3),   # exact size
]

SPLITS = ["train", "val", "test"]

for split in SPLITS:
    tf = get_transforms(split)
    for shape in SHAPES:
        dummy = np.random.randint(0, 255, shape, dtype=np.uint8)
        result = tf(image=dummy)
        tensor = result["image"]
        actual_shape = tuple(tensor.shape)
        assert actual_shape == (3, IMAGE_SIZE, IMAGE_SIZE), (
            f"[FAIL] split={split!r} input={shape} -> got {actual_shape}, expected (3,{IMAGE_SIZE},{IMAGE_SIZE})"
        )
    print(f"[PASS] split={split!r:6s}  all {len(SHAPES)} shapes -> (3, {IMAGE_SIZE}, {IMAGE_SIZE})")

print()
print("[PASS] No CoarseDropout UserWarning raised.")
print("[PASS] All assertions passed.")
