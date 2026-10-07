"""
test_ml_pipeline.py -- Focused tests for the ML pipeline components.

Tests:
  1. Model construction (both archs, with and without pretrained weights)
  2. Logit shape (6-class output)
  3. Checkpoint save / load round-trip
  4. Inference output schema validation
  5. Missing model / unavailable handling
  6. Six-class output validation
  7. Inconclusive gate
  8. Preprocessing output shape

Run with:
    C:\\Users\\hp\\anaconda3\\python.exe ml/tests/test_ml_pipeline.py
    # or
    C:\\Users\\hp\\Documents\\IntelligentHealthAssistanceSystem\\backend\\.venv\\Scripts\\python.exe ml/tests/test_ml_pipeline.py
"""
from __future__ import annotations

import sys
# Force UTF-8 stdout on Windows (avoids cp1252 charmap errors from Unicode chars)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import io
import json
import sys
import tempfile
import traceback
from pathlib import Path

import numpy as np
import torch

# ── Resolve project imports ───────────────────────────────────────────────────
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO / "src"))

from model import build_model, load_checkpoint, CLASS_NAMES, NUM_CLASSES
import inference as inf_module

# ──────────────────────────────────────────────────────────────────────────────
# Test harness
# ──────────────────────────────────────────────────────────────────────────────
_PASSED = 0
_FAILED = 0

def _pass(name: str) -> None:
    global _PASSED
    _PASSED += 1
    print(f"  [PASS] {name}")

def _fail(name: str, reason: str) -> None:
    global _FAILED
    _FAILED += 1
    print(f"  [FAIL] {name}: {reason}")


# ──────────────────────────────────────────────────────────────────────────────
# 1. Model construction
# ──────────────────────────────────────────────────────────────────────────────
def test_model_construction():
    print("\n── 1. Model Construction ──────────────────────────────────────")
    for arch in ("mobilenet_v3_small", "resnet18"):
        try:
            model = build_model(arch=arch, num_classes=NUM_CLASSES, pretrained=False)
            assert isinstance(model, torch.nn.Module)
            n_params = sum(p.numel() for p in model.parameters())
            assert n_params > 0
            _pass(f"{arch} builds, {n_params/1e6:.2f}M params")
        except Exception as e:
            _fail(f"{arch} construction", str(e))

    # Invalid arch
    try:
        build_model(arch="nonexistent_arch", num_classes=6, pretrained=False)
        _fail("invalid arch raises ValueError", "no exception raised")
    except ValueError:
        _pass("invalid arch correctly raises ValueError")
    except Exception as e:
        _fail("invalid arch raises ValueError", f"wrong exception: {e}")


# ──────────────────────────────────────────────────────────────────────────────
# 2. Forward pass output shape
# ──────────────────────────────────────────────────────────────────────────────
def test_forward_pass_shape():
    print("\n── 2. Forward Pass Output Shape ───────────────────────────────")
    model = build_model(arch="mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
    model.eval()

    for batch in (1, 4):
        dummy = torch.randn(batch, 3, 224, 224)
        with torch.no_grad():
            out = model(dummy)
        expected = (batch, NUM_CLASSES)
        if tuple(out.shape) == expected:
            _pass(f"batch={batch} → logits shape {tuple(out.shape)}")
        else:
            _fail(f"batch={batch} logits shape", f"expected {expected}, got {tuple(out.shape)}")

    # Softmax sums to 1.0
    dummy = torch.randn(1, 3, 224, 224)
    with torch.no_grad():
        probs = torch.softmax(model(dummy), dim=1)[0]
    total = float(probs.sum())
    if abs(total - 1.0) < 1e-5:
        _pass(f"softmax sums to 1.0 (got {total:.6f})")
    else:
        _fail("softmax sum", f"expected ~1.0, got {total}")


# ──────────────────────────────────────────────────────────────────────────────
# 3. Six-class output validation
# ──────────────────────────────────────────────────────────────────────────────
def test_six_class_output():
    print("\n── 3. Six-class Output Validation ─────────────────────────────")
    assert len(CLASS_NAMES) == 6, f"Expected 6 class names, got {len(CLASS_NAMES)}"
    _pass(f"CLASS_NAMES = {CLASS_NAMES}")

    assert NUM_CLASSES == 6
    _pass("NUM_CLASSES == 6")

    # All expected class codes present
    expected = {"BCC", "SCC", "ACK", "SEK", "MEL", "NEV"}
    got = set(CLASS_NAMES)
    if expected == got:
        _pass("all 6 PAD-UFES-20 class codes present")
    else:
        _fail("class codes", f"missing: {expected - got}, extra: {got - expected}")


# ──────────────────────────────────────────────────────────────────────────────
# 4. Checkpoint save/load round-trip
# ──────────────────────────────────────────────────────────────────────────────
def test_checkpoint_roundtrip():
    print("\n── 4. Checkpoint Save / Load Round-Trip ───────────────────────")
    model_a = build_model("mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
    model_a.eval()

    # Record output before save
    dummy = torch.randn(1, 3, 224, 224)
    torch.manual_seed(99)
    with torch.no_grad():
        out_before = model_a(dummy).clone()

    with tempfile.TemporaryDirectory() as tmpdir:
        ckpt_path = Path(tmpdir) / "test_checkpoint.pt"
        torch.save(
            {
                "model_state_dict": model_a.state_dict(),
                "epoch": 1,
                "val_loss": 1.23,
                "val_balanced_acc": 0.45,
                "arch": "mobilenet_v3_small",
                "num_classes": NUM_CLASSES,
                "class_names": CLASS_NAMES,
                "model_version": "v-test",
                "config": {},
            },
            ckpt_path,
        )
        _pass("checkpoint saved successfully")

        # Load into fresh model
        model_b = build_model("mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
        model_b, meta = load_checkpoint(model_b, ckpt_path, device="cpu")
        _pass("checkpoint loaded without error")

        # Verify metadata
        assert meta["epoch"] == 1
        assert meta["arch"] == "mobilenet_v3_small"
        assert meta["class_names"] == CLASS_NAMES
        _pass("checkpoint metadata intact")

        # Verify weights identical
        with torch.no_grad():
            out_after = model_b(dummy)
        max_diff = (out_after - out_before).abs().max().item()
        if max_diff < 1e-5:
            _pass(f"output identical after reload (max_diff={max_diff:.2e})")
        else:
            _fail("output after reload", f"max_diff={max_diff:.4f}")


# ──────────────────────────────────────────────────────────────────────────────
# 5. Missing model / unavailable handling
# ──────────────────────────────────────────────────────────────────────────────
def test_missing_model():
    print("\n── 5. Missing Model / Unavailable Handling ─────────────────────")

    # Temporarily point inference module at a non-existent checkpoint
    original_path = inf_module.CHECKPOINT_PATH
    inf_module.CHECKPOINT_PATH = Path("/nonexistent/path/model.pt")
    inf_module._model_cache = None
    inf_module._model_meta  = None

    try:
        # Create a minimal valid PNG image in memory
        from PIL import Image
        img = Image.fromarray(
            np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
        )
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        img_bytes = buf.getvalue()

        result = inf_module.predict(img_bytes)

        assert result.status == "model_unavailable", \
            f"Expected 'model_unavailable', got '{result.status}'"
        _pass("status == 'model_unavailable' when checkpoint missing")

        assert result.predicted_class is None
        _pass("predicted_class is None when model unavailable")

        assert result.disclaimer
        _pass("disclaimer always present even when model unavailable")

        assert result.error_message is not None
        _pass(f"error_message set: '{result.error_message[:60]}...'")

    finally:
        # Restore
        inf_module.CHECKPOINT_PATH = original_path
        inf_module._model_cache = None
        inf_module._model_meta  = None


# ──────────────────────────────────────────────────────────────────────────────
# 6. Inference output schema
# ──────────────────────────────────────────────────────────────────────────────
def test_inference_schema():
    print("\n── 6. Inference Output Schema Validation ───────────────────────")

    # Build a fake model and monkeypatch the module cache
    fake_model = build_model("mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
    fake_model.eval()
    fake_meta = {
        "model_version": "v-test",
        "arch": "mobilenet_v3_small",
        "class_names": CLASS_NAMES,
    }

    original_cache = inf_module._model_cache
    original_meta  = inf_module._model_meta
    inf_module._model_cache = fake_model
    inf_module._model_meta  = fake_meta

    try:
        from PIL import Image
        img = Image.fromarray(
            np.random.randint(30, 200, (300, 300, 3), dtype=np.uint8)
        )
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        img_bytes = buf.getvalue()

        result = inf_module.predict(img_bytes)

        # Status must be one of the defined values
        assert result.status in ("ok", "inconclusive", "model_unavailable", "error"), \
            f"Unexpected status: {result.status}"
        _pass(f"status is valid: '{result.status}'")

        # class_probabilities must have exactly 6 keys matching CLASS_NAMES
        assert set(result.class_probabilities.keys()) == set(CLASS_NAMES), \
            f"class_probabilities keys mismatch: {result.class_probabilities.keys()}"
        _pass("class_probabilities has exactly 6 keys")

        # All probabilities in [0, 1]
        for cls, prob in result.class_probabilities.items():
            assert 0.0 <= prob <= 1.0, f"{cls} prob out of range: {prob}"
        _pass("all class probabilities in [0.0, 1.0]")

        # Disclaimer always set
        assert result.disclaimer
        _pass("disclaimer always present")

        # model_version always set
        assert result.model_version
        _pass(f"model_version set: '{result.model_version}'")

        # to_dict() produces JSON-serialisable output
        d = result.to_dict()
        json_str = json.dumps(d)
        assert len(json_str) > 0
        _pass("to_dict() is JSON-serialisable")

        # If ok, predicted_class must be in CLASS_NAMES
        if result.status == "ok":
            assert result.predicted_class in CLASS_NAMES, \
                f"predicted_class '{result.predicted_class}' not in CLASS_NAMES"
            _pass(f"predicted_class '{result.predicted_class}' in CLASS_NAMES")
            assert result.predicted_label is not None
            _pass("predicted_label is set when status==ok")
            assert result.confidence is not None and 0.0 <= result.confidence <= 1.0
            _pass(f"confidence in [0,1]: {result.confidence}")

        # If inconclusive, predicted_class must be None
        if result.status == "inconclusive":
            assert result.predicted_class is None
            _pass("predicted_class is None when inconclusive")

    finally:
        inf_module._model_cache = original_cache
        inf_module._model_meta  = original_meta


# ──────────────────────────────────────────────────────────────────────────────
# 7. Inconclusive confidence gate
# ──────────────────────────────────────────────────────────────────────────────
def test_inconclusive_gate():
    print("\n── 7. Inconclusive Confidence Gate ─────────────────────────────")

    # Create a model that always outputs near-uniform logits (low confidence)
    class UniformModel(torch.nn.Module):
        def forward(self, x):
            return torch.zeros(x.shape[0], NUM_CLASSES)

    fake_model = UniformModel()
    fake_model.eval()
    fake_meta = {"model_version": "v-uniform"}

    original_cache = inf_module._model_cache
    original_meta  = inf_module._model_meta
    inf_module._model_cache = fake_model
    inf_module._model_meta  = fake_meta

    try:
        from PIL import Image
        img = Image.fromarray(
            np.random.randint(30, 200, (300, 300, 3), dtype=np.uint8)
        )
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        img_bytes = buf.getvalue()

        result = inf_module.predict(img_bytes, confidence_threshold=0.60)

        # Uniform logits → softmax = 1/6 ≈ 0.167 → below 0.60 threshold
        assert result.status == "inconclusive", \
            f"Expected 'inconclusive', got '{result.status}'"
        _pass("uniform-logit model correctly returns status='inconclusive'")
        assert result.predicted_class is None
        _pass("predicted_class is None for inconclusive result")
        assert result.confidence is not None
        expected_conf = round(1.0 / NUM_CLASSES, 4)
        assert abs(result.confidence - expected_conf) < 0.01, \
            f"Expected conf≈{expected_conf}, got {result.confidence}"
        _pass(f"confidence ≈ 1/6 = {result.confidence}")

    finally:
        inf_module._model_cache = original_cache
        inf_module._model_meta  = original_meta


# ──────────────────────────────────────────────────────────────────────────────
# 8. Preprocessing output shape
# ──────────────────────────────────────────────────────────────────────────────
def test_preprocessing_shape():
    print("\n── 8. Preprocessing Output Shape ───────────────────────────────")
    from PIL import Image

    for h, w in [(300, 400), (400, 300), (224, 224), (512, 512), (150, 400)]:
        img = Image.fromarray(
            np.random.randint(30, 200, (h, w, 3), dtype=np.uint8)
        )
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        img_bytes = buf.getvalue()

        try:
            tensor = inf_module._preprocess(img_bytes)
            if tuple(tensor.shape) == (1, 3, 224, 224):
                _pass(f"input ({h}×{w}) → tensor (1, 3, 224, 224)")
            else:
                _fail(f"input ({h}×{w})", f"got {tuple(tensor.shape)}")
        except Exception as e:
            _fail(f"preprocess ({h}×{w})", str(e))


# ──────────────────────────────────────────────────────────────────────────────
# Runner
# ──────────────────────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("ML Pipeline Test Suite")
    print("=" * 60)

    tests = [
        test_model_construction,
        test_forward_pass_shape,
        test_six_class_output,
        test_checkpoint_roundtrip,
        test_missing_model,
        test_inference_schema,
        test_inconclusive_gate,
        test_preprocessing_shape,
    ]

    for t in tests:
        try:
            t()
        except Exception:
            _fail(t.__name__, traceback.format_exc().strip().split("\n")[-1])

    print("\n" + "=" * 60)
    print(f"Results: {_PASSED} passed, {_FAILED} failed")
    print("=" * 60)

    if _FAILED > 0:
        sys.exit(1)
    else:
        print("\nAll tests passed.\n")


if __name__ == "__main__":
    main()
