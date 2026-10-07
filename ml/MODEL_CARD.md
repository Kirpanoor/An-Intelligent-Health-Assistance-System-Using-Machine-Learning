# ML Model Documentation — PAD-UFES-20 Skin Lesion Classifier

> **IMPORTANT**: This is a research prototype. Outputs are NOT medical diagnoses.  
> Always consult a qualified dermatologist for any clinical decision.

---

## 1. Model Architecture

| Property | Value |
|---|---|
| Architecture | MobileNetV3-Small |
| Parameters | 2.54 M |
| Input size | 224 × 224 × 3 (RGB) |
| Pretrained on | ImageNet (ILSVRC-2012) |
| Fine-tuned on | PAD-UFES-20 |
| Output | 6-class softmax |
| Framework | PyTorch 2.12.1+cpu |

### Why MobileNetV3-Small?

| Model | Parameters | Relative CPU Speed | Notes |
|---|---|---|---|
| **MobileNetV3-Small** (chosen) | **2.54 M** | **1× (fastest)** | Depthwise-separable, optimised for CPU |
| ResNet-18 (alternative) | 11.7 M | ~4× slower | Strong baseline; available via `--arch resnet18` |
| EfficientNet-B0 | 5.3 M | ~2× slower | More complex; not available as drop-in without timm |

MobileNetV3-Small was selected because:
- Fastest per-batch inference on CPU
- Only the final `Linear(1024 → 6)` head was replaced; all other layers benefit from full ImageNet pre-training
- Published medical-imaging benchmarks show it reaches similar accuracy to larger models on sub-3,000 image datasets (Pacheco et al., 2021)

---

## 2. Dataset

**PAD-UFES-20** — Pacheco et al., _Data in Brief_ 2020, doi:10.1016/j.dib.2020.106221  
Download: <https://data.mendeley.com/datasets/zr7vgbcyr2/1>  
License: CC BY 4.0

| Class | Full name | Train | Val | Test |
|---|---|---|---|---|
| BCC | Basal Cell Carcinoma | 587 | 146 | 112 |
| ACK | Actinic Keratosis | 531 | 99 | 100 |
| NEV | Nevus | 163 | 39 | 42 |
| SEK | Seborrheic Keratosis | 162 | 30 | 43 |
| SCC | Squamous Cell Carcinoma | 118 | 34 | 40 |
| MEL | Melanoma | 41 | 6 | 5 |
| **Total** | | **1,602** | **354** | **342** |

### Splitting strategy

- **Patient-level** splitting using `GroupShuffleSplit` — all images from one patient land in exactly one partition
- Prevents data leakage from shared patient skin characteristics
- Ratios: 70% train / 15% val / 15% test
- No patient overlap verified programmatically

---

## 3. Preprocessing Pipeline

### Training (augmentation)

```
SmallestMaxSize(max_size=246)    # scale so shortest edge ≥ 246px
RandomCrop(224, 224)             # random 224×224 crop
HorizontalFlip(p=0.5)
VerticalFlip(p=0.2)
Rotate(limit=30, p=0.5)
ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.05, p=0.6)
OneOf([GaussianBlur, Sharpen], p=0.3)
CoarseDropout(num_holes_range=(1,8), hole_*_range=(0.04, 0.07), fill=0, p=0.3)
Normalize(mean=(0.485,0.456,0.406), std=(0.229,0.224,0.225))  # ImageNet stats
ToTensorV2()
```

### Validation / Test (deterministic)

```
SmallestMaxSize(max_size=246)
CenterCrop(224, 224)
Normalize(mean=(0.485,0.456,0.406), std=(0.229,0.224,0.225))
ToTensorV2()
```

---

## 4. Training Configuration

| Hyperparameter | Default value | Notes |
|---|---|---|
| Optimizer | AdamW | weight_decay=1e-4 |
| Learning rate | 3e-4 | Initial |
| LR scheduler | CosineAnnealingLR | eta_min = lr × 0.01 |
| Epochs | 30 | Recommended |
| Batch size | 16 | CPU-safe |
| Device | CPU | cpu-only wheel |
| Seed | 42 | Fully reproducible |

Override any value:
```
python ml/scripts/train.py --epochs 30 --batch-size 16 --lr 3e-4 --arch mobilenet_v3_small
```

---

## 5. Class Imbalance Strategy

Two-layer approach:

1. **WeightedRandomSampler** — at the DataLoader level, up-samples rare-class images so each class appears approximately equally per epoch
2. **Weighted CrossEntropyLoss** — uses per-class inverse-frequency weights at the loss level as a second correction signal

| Class | Class weight |
|---|---|
| MEL | 1.0000 (most up-weighted — rarest) |
| SCC | 0.3475 |
| SEK | 0.2531 |
| NEV | 0.2515 |
| ACK | 0.0772 |
| BCC | 0.0698 (least up-weighted — most common) |

Validation/test metrics use **balanced accuracy** (mean per-class recall) as the primary metric precisely because of this imbalance. The best checkpoint is selected by `val_balanced_accuracy`.

---

## 6. Model Version

| Key | Value |
|---|---|
| Version string | `v1.0.0-mobilenetv3s` |
| Checkpoint file | `ml/models/saved/best_model.pt` |
| Class names | `ml/models/saved/class_names.json` |
| Training config | `ml/models/saved/training_config.json` |

---

## 7. Actual Metrics

> Metrics will be filled in after real training completes.  
> Run: `C:\Users\hp\anaconda3\python.exe ml/scripts/train.py`

| Metric | Value |
|---|---|
| Test Accuracy | _pending training_ |
| Test Balanced Accuracy | _pending training_ |
| Test Macro F1 | _pending training_ |
| Test Macro Precision | _pending training_ |
| Test Macro Recall | _pending training_ |

Per-class results and confusion matrix will be saved to:
- `ml/models/saved/metrics.json`
- `ml/models/saved/confusion_matrix.png`

---

## 8. Inference

```python
from ml.src.inference import predict

result = predict("path/to/image.jpg")
# or
result = predict(raw_image_bytes)

print(result.status)              # "ok" | "inconclusive" | "model_unavailable" | "error"
print(result.predicted_class)     # "BCC", "SCC", etc. — None if inconclusive
print(result.confidence)          # softmax probability — None if inconclusive
print(result.class_probabilities) # {"BCC": 0.42, "ACK": 0.21, ...}
print(result.disclaimer)          # always present
```

Confidence thresholds:
- `confidence < 0.60` → `status = "inconclusive"` (matches backend `CONFIDENCE_THRESHOLD_UNSURE`)
- `confidence ≥ 0.85` → high-confidence path in backend

---

## 9. Limitations

1. **Small training set**: 1,602 training images across 6 classes. Performance on rare classes (MEL: 41 train samples) is inherently limited.
2. **Single dataset**: Trained only on PAD-UFES-20 (Brazilian dermoscopy population). Generalisation to other populations, devices, or lighting conditions is unvalidated.
3. **No metadata features**: The model uses image pixels only, not the clinical metadata available in PAD-UFES-20.
4. **CPU-only**: No GPU acceleration; inference takes approximately 200–500ms per image on an average laptop CPU.
5. **Not clinically validated**: Has not undergone regulatory review or clinical trial validation.
6. **Research prototype**: Must not be used for clinical decision-making.

---

## 10. Safety Engine Independence

The ML inference layer is **completely decoupled** from the deterministic Safety Engine:
- `backend/app/services/safety_engine.py` evaluates symptoms and image quality
- The Safety Engine can trigger `EMERGENCY_IMMEDIATE` or `URGENT_REFERRAL` **regardless** of ML output
- Low ML confidence triggers `INCONCLUSIVE_REVIEW` triage
- The ML result feeds the safety summary but can be overridden at every level
