"""
model.py  —  Skin Lesion Classifier Model Factory

Architecture: MobileNetV3-Small (default)
  - 2.54 M parameters, ~4× faster on CPU than ResNet-18
  - ImageNet pretrained; final classifier replaced for 6-class output
  - Suitable for PAD-UFES-20 (2,298 images, 6 classes)

Why MobileNetV3-Small over ResNet-18 or EfficientNet-B0?
  - ResNet-18 has 11.7 M params → CPU forward pass is ~4× slower per batch
  - EfficientNet-B0 has 5.3 M params → slower than MV3-Small on CPU, heavier deps
  - MobileNetV3-Small: 2.54 M params, depthwise separable convolutions optimised
    for inference speed on CPU; matches transfer-learning accuracy on small
    medical datasets in published benchmarks (Pacheco et al., 2021)
  - ResNet-18 is available as drop-in via build_model(arch="resnet18") for comparison

Public API:
  build_model(arch, num_classes, pretrained) -> nn.Module
  load_checkpoint(model, checkpoint_path) -> (model, metadata_dict)
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import torch
import torch.nn as nn
import torchvision.models as models

# ──────────────────────────────────────────────────────────────────────────────
SUPPORTED_ARCHS = ("mobilenet_v3_small", "resnet18")
DEFAULT_ARCH    = "mobilenet_v3_small"
NUM_CLASSES     = 6
CLASS_NAMES     = ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]
MODEL_VERSION   = "v1.0.0-mobilenetv3s"


# ──────────────────────────────────────────────────────────────────────────────
def build_model(
    arch: str = DEFAULT_ARCH,
    num_classes: int = NUM_CLASSES,
    pretrained: bool = True,
) -> nn.Module:
    """
    Build and return a transfer-learning model with the final classifier
    replaced for `num_classes` outputs.

    Args:
        arch:        "mobilenet_v3_small" (default) or "resnet18"
        num_classes: Number of output classes (6 for PAD-UFES-20)
        pretrained:  Load ImageNet weights; set False only for unit tests

    Returns:
        nn.Module ready for fine-tuning
    """
    if arch not in SUPPORTED_ARCHS:
        raise ValueError(f"arch must be one of {SUPPORTED_ARCHS}, got '{arch}'")

    weights_arg = "DEFAULT" if pretrained else None

    if arch == "mobilenet_v3_small":
        model = models.mobilenet_v3_small(weights=weights_arg)
        # MobileNetV3-Small classifier: Sequential[Linear(576,1024), Hardswish, Dropout, Linear(1024,1000)]
        # Replace only the final Linear layer
        in_features = model.classifier[3].in_features  # 1024
        model.classifier[3] = nn.Linear(in_features, num_classes)

    elif arch == "resnet18":
        model = models.resnet18(weights=weights_arg)
        in_features = model.fc.in_features  # 512
        model.fc = nn.Linear(in_features, num_classes)

    return model


# ──────────────────────────────────────────────────────────────────────────────
def load_checkpoint(
    model: nn.Module,
    checkpoint_path: str | Path,
    device: str = "cpu",
) -> tuple[nn.Module, dict[str, Any]]:
    """
    Load a saved checkpoint into `model` and return (model, metadata).

    The checkpoint file is a dict saved by train.py with keys:
        model_state_dict, epoch, val_loss, val_balanced_acc,
        arch, num_classes, class_names, model_version, config

    Args:
        model:           nn.Module built with build_model()
        checkpoint_path: Path to .pt file
        device:          "cpu" or "cuda"

    Returns:
        (model_with_loaded_weights, metadata_dict)

    Raises:
        FileNotFoundError if checkpoint does not exist.
        RuntimeError if state_dict keys don't match.
    """
    checkpoint_path = Path(checkpoint_path)
    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Checkpoint not found: {checkpoint_path}\n"
            "Train the model first with: python ml/scripts/train.py"
        )

    ckpt = torch.load(checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(ckpt["model_state_dict"])
    model.to(device)
    model.eval()

    metadata = {k: v for k, v in ckpt.items() if k != "model_state_dict"}
    return model, metadata
