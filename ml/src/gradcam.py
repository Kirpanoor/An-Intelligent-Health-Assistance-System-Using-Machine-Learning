"""
gradcam.py — Grad-CAM Explainability Module for Skin Lesion Classifier

Implements Gradient-weighted Class Activation Mapping (Grad-CAM, Selvaraju et al., 2017)
for MobileNetV3-Small (and ResNet-18) skin lesion classifiers.

Highlights regions of the input photo contributing to the model's visual pattern prediction.

IMPORTANT RESEARCH & CLINICAL DISCLAIMER
─────────────────────────────────────────────────────────────────────────────
• This visualization highlights image regions that contributed to the model's
  feature activations and visual pattern classification.
• It is a model interpretability / explainability aid for clinicians.
• It is NOT a diagnostic explanation, proof of pathology, or margin delineation.
• Always consult a qualified dermatologist for clinical evaluation.
─────────────────────────────────────────────────────────────────────────────
"""

from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Optional, Union, Tuple, Dict, Any

import numpy as np
import torch
import torch.nn as nn
from PIL import Image

# ── Color Palette for Pure-Python / NumPy Jet-like Colormap ───────────────────
# Precomputed 256-level RGB colormap lookup table (Blue -> Cyan -> Yellow -> Red)
def _generate_jet_colormap() -> np.ndarray:
    """Generate 256x3 RGB lookup table resembling standard Jet colormap."""
    lut = np.zeros((256, 3), dtype=np.uint8)
    for i in range(256):
        x = i / 255.0
        # Blue component
        if x <= 0.125:
            b = 0.5 + 4.0 * x
        elif x <= 0.375:
            b = 1.0
        elif x <= 0.625:
            b = 1.0 - 4.0 * (x - 0.375)
        else:
            b = 0.0
            
        # Green component
        if x <= 0.125:
            g = 0.0
        elif x <= 0.375:
            g = 4.0 * (x - 0.125)
        elif x <= 0.625:
            g = 1.0
        elif x <= 0.875:
            g = 1.0 - 4.0 * (x - 0.625)
        else:
            g = 0.0
            
        # Red component
        if x <= 0.375:
            r = 0.0
        elif x <= 0.625:
            r = 4.0 * (x - 0.375)
        elif x <= 0.875:
            r = 1.0
        else:
            r = 1.0 - 0.5 * (x - 0.875) / 0.125
            
        lut[i] = [
            int(np.clip(r * 255.0, 0, 255)),
            int(np.clip(g * 255.0, 0, 255)),
            int(np.clip(b * 255.0, 0, 255)),
        ]
    return lut

_JET_LUT = _generate_jet_colormap()


class GradCAM:
    """
    Grad-CAM engine for extracting activation maps from convolutional backbones.
    """

    def __init__(
        self,
        model: nn.Module,
        target_layer: Optional[nn.Module] = None,
    ):
        """
        Initialize Grad-CAM with a trained PyTorch model and target layer.

        Args:
            model: PyTorch model in eval mode.
            target_layer: Specific Conv2d layer or block. If None, automatically
                          selects the final feature layer for supported architectures.
        """
        self.model = model
        self.model.eval()

        if target_layer is None:
            self.target_layer = self._detect_target_layer(model)
        else:
            self.target_layer = target_layer

        self.activations: Optional[torch.Tensor] = None
        self.gradients: Optional[torch.Tensor] = None
        self._hooks: list = []
        self._register_hooks()

    @staticmethod
    def _detect_target_layer(model: nn.Module) -> nn.Module:
        """
        Auto-detect the final convolutional feature layer.
        For MobileNetV3-Small: model.features[-1] (Conv2dNormActivation block)
        For ResNet-18: model.layer4[-1]
        """
        if hasattr(model, "features") and len(model.features) > 0:
            # MobileNetV3-Small: features[12] is the final 576-channel 1x1 conv block
            last_block = model.features[-1]
            if isinstance(last_block, nn.Sequential) or hasattr(last_block, "0"):
                return getattr(last_block, "0", last_block)
            return last_block
        elif hasattr(model, "layer4") and len(model.layer4) > 0:
            # ResNet: layer4[-1].conv2
            return model.layer4[-1]
        
        # Fallback: search for last Conv2d in entire module
        last_conv = None
        for mod in model.modules():
            if isinstance(mod, nn.Conv2d):
                last_conv = mod
        if last_conv is not None:
            return last_conv

        raise ValueError("Could not automatically locate final Conv2d feature layer.")

    def _register_hooks(self) -> None:
        """Registers forward and backward hooks on the target convolutional layer."""
        def forward_hook(module, input, output):
            self.activations = output

        def backward_hook(module, grad_in, grad_out):
            self.gradients = grad_out[0]

        self._hooks.append(self.target_layer.register_forward_hook(forward_hook))
        self._hooks.append(self.target_layer.register_full_backward_hook(backward_hook))

    def remove_hooks(self) -> None:
        """Remove registered hooks to prevent memory leaks."""
        for hook in self._hooks:
            hook.remove()
        self._hooks.clear()

    def generate_heatmap(
        self,
        input_tensor: torch.Tensor,
        target_class_idx: Optional[int] = None,
        target_size: Tuple[int, int] = (224, 224),
    ) -> Tuple[np.ndarray, int, float]:
        """
        Computes the normalized 2D Grad-CAM heatmap for an input image tensor.

        Args:
            input_tensor: Preprocessed tensor (1, 3, 224, 224).
            target_class_idx: Class index to compute gradients for. If None,
                              uses the top predicted class index.
            target_size: Output spatial resolution (width, height) to interpolate heatmap to.

        Returns:
            Tuple of:
              - heatmap: 2D numpy array [0.0..1.0] of shape (height, width)
              - predicted_idx: The class index explained
              - confidence: Softmax probability for that class
        """
        self.model.zero_grad()
        self.activations = None
        self.gradients = None

        # Ensure tensor requires grad for backward pass
        x = input_tensor.clone().detach()

        # Forward pass
        logits = self.model(x)  # (1, num_classes)
        probs = torch.softmax(logits, dim=1)[0]

        if target_class_idx is None:
            target_class_idx = int(torch.argmax(logits, dim=1).item())

        score = logits[0, target_class_idx]
        score.backward()

        if self.activations is None or self.gradients is None:
            raise RuntimeError("Grad-CAM forward/backward hooks did not capture activations/gradients.")

        # Channel-wise global average pooling of gradients
        # activations shape: (1, C, H, W), gradients shape: (1, C, H, W)
        weights = torch.mean(self.gradients, dim=(2, 3), keepdim=True)  # (1, C, 1, 1)
        cam = torch.sum(weights * self.activations, dim=1, keepdim=True)  # (1, 1, H, W)

        # Apply ReLU to focus on features having positive influence on the target class
        cam = torch.relu(cam)

        cam_np = cam.detach().cpu().squeeze().numpy()  # (H, W)

        # Normalize to [0.0, 1.0]
        max_val = np.max(cam_np)
        min_val = np.min(cam_np)
        if max_val > min_val:
            cam_norm = (cam_np - min_val) / (max_val - min_val)
        else:
            cam_norm = np.zeros_like(cam_np)

        # Resize to target resolution using PIL bilinear interpolation
        heatmap_img = Image.fromarray((cam_norm * 255.0).astype(np.uint8))
        heatmap_resized = heatmap_img.resize(target_size, Image.BILINEAR)
        final_heatmap = np.array(heatmap_resized, dtype=np.float32) / 255.0

        confidence = float(probs[target_class_idx].item())
        return final_heatmap, target_class_idx, confidence

    @staticmethod
    def overlay_heatmap(
        original_image: Union[Image.Image, np.ndarray],
        heatmap: np.ndarray,
        alpha: float = 0.45,
    ) -> Image.Image:
        """
        Blends a normalized [0..1] 2D heatmap onto the original RGB image.

        Args:
            original_image: PIL Image or numpy array (RGB).
            heatmap: 2D numpy array [0.0..1.0] matching original_image size.
            alpha: Heatmap blend weight (0.0 = only original, 1.0 = only heatmap).

        Returns:
            PIL Image of the overlaid visualization.
        """
        if isinstance(original_image, np.ndarray):
            orig_pil = Image.fromarray(original_image).convert("RGB")
        else:
            orig_pil = original_image.convert("RGB")

        w, h = orig_pil.size
        # Ensure heatmap matches image dimensions
        if heatmap.shape != (h, w):
            hm_img = Image.fromarray((heatmap * 255.0).astype(np.uint8))
            hm_img = hm_img.resize((w, h), Image.BILINEAR)
            heatmap = np.array(hm_img, dtype=np.float32) / 255.0

        # Map normalized [0..1] values through Jet lookup table
        indices = np.clip((heatmap * 255.0).astype(np.uint8), 0, 255)
        color_heatmap = _JET_LUT[indices]  # (H, W, 3)

        orig_np = np.array(orig_pil, dtype=np.float32)
        blended = (1.0 - alpha) * orig_np + alpha * color_heatmap.astype(np.float32)
        blended = np.clip(blended, 0, 255).astype(np.uint8)

        return Image.fromarray(blended)

    @staticmethod
    def to_base64_data_uri(image: Image.Image, format: str = "JPEG", quality: int = 88) -> str:
        """Encodes a PIL Image to a base64 data URI string."""
        buf = io.BytesIO()
        image.save(buf, format=format, quality=quality)
        b64_str = base64.b64encode(buf.getvalue()).decode("ascii")
        mime = "image/jpeg" if format.upper() == "JPEG" else "image/png"
        return f"data:{mime};base64,{b64_str}"


def generate_gradcam_explanation(
    image_source: Union[str, Path, bytes, Image.Image],
    target_class_idx: Optional[int] = None,
    alpha: float = 0.45,
) -> Dict[str, Any]:
    """
    Convenience function that loads the cached model, preprocesses the image,
    and computes the Grad-CAM heatmap and overlay.

    Args:
        image_source: Path, bytes, or PIL Image.
        target_class_idx: Optional class index to explain. Defaults to predicted class.
        alpha: Overlay blend weight.

    Returns:
        Dict with keys:
          - status: "ok" | "error"
          - predicted_class: e.g. "BCC"
          - predicted_label: e.g. "Basal Cell Carcinoma pattern"
          - confidence: float
          - heatmap_normalized: 2D list or array summary
          - overlay_base64: Data URI string for immediate browser rendering
          - explanation_type: "Grad-CAM model attention visualization"
          - disclaimer: Safety disclaimer string
    """
    try:
        # Import model loader and preprocessor from inference
        try:
            from ml.src.inference import _load_model, _preprocess, CLASS_NAMES, CLASS_LABELS
        except (ImportError, ModuleNotFoundError):
            from inference import _load_model, _preprocess, CLASS_NAMES, CLASS_LABELS

        model, meta = _load_model()
        if model is None:
            return {
                "status": "error",
                "error_message": "Model checkpoint could not be loaded for Grad-CAM.",
            }

        # Prepare original PIL image for overlay
        if isinstance(image_source, Image.Image):
            orig_pil = image_source.convert("RGB")
            buf = io.BytesIO()
            orig_pil.save(buf, format="JPEG")
            input_tensor = _preprocess(buf.getvalue())
        elif isinstance(image_source, (str, Path)):
            orig_pil = Image.open(image_source).convert("RGB")
            input_tensor = _preprocess(image_source)
        elif isinstance(image_source, bytes):
            orig_pil = Image.open(io.BytesIO(image_source)).convert("RGB")
            input_tensor = _preprocess(image_source)
        else:
            return {"status": "error", "error_message": f"Unsupported image source type: {type(image_source)}"}

        # Resize PIL image to 224x224 to match network receptive field crop
        w, h = orig_pil.size
        # Match the center crop geometry used during preprocessing
        SCALE_SIZE = 246
        IMAGE_SIZE = 224
        if w < h:
            new_w = SCALE_SIZE
            new_h = int(h * SCALE_SIZE / w)
        else:
            new_h = SCALE_SIZE
            new_w = int(w * SCALE_SIZE / h)
        resized_pil = orig_pil.resize((new_w, new_h), Image.BILINEAR)
        # Center crop
        left = (new_w - IMAGE_SIZE) // 2
        top = (new_h - IMAGE_SIZE) // 2
        crop_pil = resized_pil.crop((left, top, left + IMAGE_SIZE, top + IMAGE_SIZE))

        gradcam = GradCAM(model)
        try:
            heatmap, class_idx, conf = gradcam.generate_heatmap(
                input_tensor,
                target_class_idx=target_class_idx,
                target_size=(IMAGE_SIZE, IMAGE_SIZE)
            )
            overlay_pil = gradcam.overlay_heatmap(crop_pil, heatmap, alpha=alpha)
            overlay_b64 = gradcam.to_base64_data_uri(overlay_pil, format="JPEG", quality=90)
        finally:
            gradcam.remove_hooks()

        pred_class = CLASS_NAMES[class_idx] if class_idx < len(CLASS_NAMES) else "UNKNOWN"
        pred_label = CLASS_LABELS.get(pred_class, pred_class)

        return {
            "status": "ok",
            "predicted_class": pred_class,
            "predicted_label": pred_label,
            "confidence": round(conf, 4),
            "explanation_type": "Grad-CAM model attention visualization",
            "target_layer": "MobileNetV3-Small features[12]",
            "overlay_base64": overlay_b64,
            "disclaimer": (
                "Visualization indicates image regions that contributed to the model prediction. "
                "It is not a diagnostic explanation."
            ),
        }
    except Exception as exc:
        return {
            "status": "error",
            "error_message": f"Grad-CAM generation failed: {exc}",
        }
