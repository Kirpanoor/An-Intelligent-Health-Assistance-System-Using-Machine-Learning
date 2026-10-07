"""
test_gradcam.py — Unit tests for Grad-CAM explainability module
"""

import io
import sys
from pathlib import Path

# Ensure repository root is on sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pytest
import numpy as np
import torch
from PIL import Image

from ml.src.model import build_model
from ml.src.gradcam import GradCAM, generate_gradcam_explanation
from ml.src.inference import predict, explain, InferenceResult


@pytest.fixture
def dummy_mobilenet():
    """Build un-pretrained MobileNetV3-Small for fast isolated unit tests."""
    model = build_model(arch="mobilenet_v3_small", num_classes=6, pretrained=False)
    model.eval()
    return model


@pytest.fixture
def sample_image():
    """Create a synthetic RGB test image."""
    arr = np.random.randint(50, 200, (224, 224, 3), dtype=np.uint8)
    return Image.fromarray(arr)


def test_gradcam_hook_registration_and_cleanup(dummy_mobilenet):
    gradcam = GradCAM(dummy_mobilenet)
    assert len(gradcam._hooks) == 2
    gradcam.remove_hooks()
    assert len(gradcam._hooks) == 0


def test_gradcam_heatmap_dimensions_and_normalization(dummy_mobilenet):
    gradcam = GradCAM(dummy_mobilenet)
    try:
        input_tensor = torch.randn(1, 3, 224, 224)
        heatmap, class_idx, conf = gradcam.generate_heatmap(
            input_tensor,
            target_class_idx=2,
            target_size=(224, 224),
        )
        assert heatmap.shape == (224, 224)
        assert class_idx == 2
        assert isinstance(conf, float)
        assert heatmap.min() >= 0.0
        assert heatmap.max() <= 1.0
    finally:
        gradcam.remove_hooks()


def test_gradcam_overlay_generation(dummy_mobilenet, sample_image):
    gradcam = GradCAM(dummy_mobilenet)
    try:
        input_tensor = torch.randn(1, 3, 224, 224)
        heatmap, _, _ = gradcam.generate_heatmap(input_tensor, target_size=(224, 224))
        overlay = gradcam.overlay_heatmap(sample_image, heatmap, alpha=0.45)
        assert isinstance(overlay, Image.Image)
        assert overlay.size == sample_image.size
        assert overlay.mode == "RGB"

        b64 = gradcam.to_base64_data_uri(overlay)
        assert b64.startswith("data:image/jpeg;base64,")
    finally:
        gradcam.remove_hooks()


def test_generate_gradcam_explanation_on_pil_and_bytes(sample_image):
    # Test on PIL image
    res = generate_gradcam_explanation(sample_image)
    assert res["status"] == "ok"
    assert "predicted_class" in res
    assert "confidence" in res
    assert "overlay_base64" in res
    assert res["overlay_base64"].startswith("data:image/jpeg;base64,")
    assert "explanation_type" in res
    assert "disclaimer" in res

    # Test on raw JPEG bytes
    buf = io.BytesIO()
    sample_image.save(buf, format="JPEG")
    res_bytes = generate_gradcam_explanation(buf.getvalue())
    assert res_bytes["status"] == "ok"
    assert res_bytes["overlay_base64"].startswith("data:image/jpeg;base64,")


def test_inference_explain_api(sample_image):
    exp = explain(sample_image)
    assert exp["status"] == "ok"
    assert exp["explanation_type"] == "Grad-CAM model attention visualization"


def test_predict_backward_compatibility_and_gradcam_flag(sample_image):
    # Default call without include_gradcam
    res_default = predict(sample_image)
    assert isinstance(res_default, InferenceResult)
    assert res_default.status in ("ok", "inconclusive")
    assert res_default.gradcam_overlay is None

    # Call with include_gradcam=True
    res_cam = predict(sample_image, include_gradcam=True)
    assert isinstance(res_cam, InferenceResult)
    assert res_cam.status in ("ok", "inconclusive")
    assert res_cam.gradcam_overlay is not None
    assert res_cam.gradcam_overlay.startswith("data:image/jpeg;base64,")
