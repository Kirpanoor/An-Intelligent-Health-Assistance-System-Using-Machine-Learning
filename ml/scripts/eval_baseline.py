"""
eval_baseline.py - Evaluate the existing best_model.pt on validation and test splits
"""
import sys
from pathlib import Path
import json
import torch
from torch.utils.data import DataLoader

sys.path.insert(0, str(Path("ml/src").resolve()))
sys.path.insert(0, str(Path("ml/scripts").resolve()))

from dataset import SkinLesionDataset, get_transforms, CLASS_NAMES, NUM_CLASSES
from model import build_model, load_checkpoint
from train import evaluate

def main():
    device = "cpu"
    ckpt_path = Path("ml/models/saved/best_model.pt")
    model = build_model("mobilenet_v3_small", num_classes=NUM_CLASSES, pretrained=False)
    model, meta = load_checkpoint(model, ckpt_path, device=device)
    print("Checkpoint metadata:")
    for k, v in meta.items():
        if k != "config":
            print(f"  {k}: {v}")

    # Load class weights if used in loss
    with open("ml/data/processed/class_weights.json") as f:
        cw_dict = json.load(f)
    cw_tensor = torch.tensor([cw_dict[n] for n in CLASS_NAMES], dtype=torch.float32).to(device)
    criterion_weighted = torch.nn.CrossEntropyLoss(weight=cw_tensor)
    criterion_unweighted = torch.nn.CrossEntropyLoss()

    print("\n--- Evaluating Validation Set ---")
    val_ds = SkinLesionDataset("ml/data/processed/val.csv", transform=get_transforms("val"))
    val_loader = DataLoader(val_ds, batch_size=16, shuffle=False)
    val_loss, val_metrics = evaluate(model, val_loader, criterion_weighted, device)
    print(f"Val Loss (weighted): {val_loss:.4f}")
    print(f"Val Accuracy: {val_metrics['accuracy']:.4f}")
    print(f"Val Balanced Acc: {val_metrics['balanced_accuracy']:.4f}")
    print(f"Val Macro F1: {val_metrics['macro_f1']:.4f}")
    print("Val Per-Class Metrics:")
    for cls_name, vals in val_metrics["per_class"].items():
        print(f"  {cls_name}: P={vals['precision']:.4f}, R={vals['recall']:.4f}, F1={vals['f1']:.4f}, support={vals['support']}")

    print("\n--- Evaluating Held-out Test Set ---")
    test_ds = SkinLesionDataset("ml/data/processed/test.csv", transform=get_transforms("test"))
    test_loader = DataLoader(test_ds, batch_size=16, shuffle=False)
    test_loss, test_metrics = evaluate(model, test_loader, criterion_weighted, device)
    print(f"Test Loss (weighted): {test_loss:.4f}")
    print(f"Test Accuracy: {test_metrics['accuracy']:.4f}")
    print(f"Test Balanced Acc: {test_metrics['balanced_accuracy']:.4f}")
    print(f"Test Macro F1: {test_metrics['macro_f1']:.4f}")
    print("Test Per-Class Metrics:")
    for cls_name, vals in test_metrics["per_class"].items():
        print(f"  {cls_name}: P={vals['precision']:.4f}, R={vals['recall']:.4f}, F1={vals['f1']:.4f}, support={vals['support']}")

    print("\nTest Confusion Matrix:")
    print("Classes:", CLASS_NAMES)
    for row in test_metrics["confusion_matrix"]:
        print(" ", row)

if __name__ == "__main__":
    main()
