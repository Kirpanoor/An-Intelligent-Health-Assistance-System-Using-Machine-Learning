"""
generate_gradcam_examples.py — Generate representative Grad-CAM visualizations on PAD-UFES-20 test images.
"""

import os
import sys
import json
import base64
import io
from pathlib import Path
import pandas as pd
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from ml.src.inference import predict, explain

OUTPUT_DIR = REPO_ROOT / "docs" / "gradcam_examples"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

RAW_DIR = REPO_ROOT / "ml" / "data" / "raw" / "pad-ufes-20"
TEST_CSV = REPO_ROOT / "ml" / "data" / "processed" / "test.csv"


def find_image_file(img_id: str) -> Path | None:
    for folder in ["imgs_part_1", "imgs_part_2", "imgs_part_3"]:
        cand = RAW_DIR / folder / img_id
        if cand.exists():
            return cand
    return None


def main():
    if not TEST_CSV.exists():
        print(f"Error: {TEST_CSV} not found.")
        return

    df = pd.read_csv(TEST_CSV)
    print(f"Loaded test split with {len(df)} samples.")

    # We want examples for BCC, SCC, ACK, SEK, MEL, NEV, plus high-confidence and uncertain
    classes = ["BCC", "SCC", "ACK", "SEK", "MEL", "NEV"]
    selected_records = []

    for cls in classes:
        cls_df = df[df["label"] == cls]
        for _, row in cls_df.iterrows():
            img_path = Path(row["img_path"]) if Path(row["img_path"]).exists() else find_image_file(row["img_id"])
            if img_path and img_path.exists():
                res = predict(str(img_path), include_gradcam=True)
                selected_records.append({
                    "img_id": row["img_id"],
                    "ground_truth": cls,
                    "img_path": img_path,
                    "result": res,
                })
                break  # one per class

    # Also find one uncertain/inconclusive example
    for _, row in df.iterrows():
        img_path = Path(row["img_path"]) if Path(row["img_path"]).exists() else find_image_file(row["img_id"])
        if not img_path or not img_path.exists():
            continue
        res = predict(str(img_path), include_gradcam=True)
        if res.status == "inconclusive" or (res.confidence and res.confidence < 0.65):
            selected_records.append({
                "img_id": row["img_id"],
                "ground_truth": row["label"],
                "img_path": img_path,
                "result": res,
                "category": "uncertain/low-confidence"
            })
            break

    print(f"\nProcessing {len(selected_records)} representative samples:")
    summary_report = []

    for item in selected_records:
        img_id = item["img_id"]
        gt = item["ground_truth"]
        res = item["result"]
        img_path = item["img_path"]

        # Run explain
        exp = explain(str(img_path))
        if exp["status"] != "ok":
            print(f"  [!] Failed to explain {img_id}: {exp.get('error')}")
            continue

        pred_label = res.predicted_label or res.predicted_class or "Inconclusive"
        conf_str = f"{res.confidence:.3f}" if res.confidence else "N/A"
        
        # Decode base64 overlay
        b64_data = exp["overlay_base64"].split(",", 1)[1]
        overlay_bytes = base64.b64decode(b64_data)
        overlay_img = Image.open(io.BytesIO(overlay_bytes))

        # Save individual overlay
        out_filename = f"gradcam_{gt}_{img_id.replace('.png', '.jpg')}"
        out_path = OUTPUT_DIR / out_filename
        overlay_img.save(out_path, format="JPEG", quality=92)

        info = {
            "image_id": img_id,
            "ground_truth": gt,
            "predicted_class": res.predicted_class,
            "predicted_label": pred_label,
            "confidence": res.confidence,
            "status": res.status,
            "overlay_file": out_filename,
            "explanation_type": exp["explanation_type"],
            "target_layer": exp["target_layer"]
        }
        summary_report.append(info)
        print(f"  -> {img_id} (GT: {gt}) -> Pred: {res.predicted_class} (conf: {conf_str}) -> saved to {out_filename}")

    with open(OUTPUT_DIR / "gradcam_validation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary_report, f, indent=2)

    print(f"\nValidation summary written to {OUTPUT_DIR / 'gradcam_validation_summary.json'}")


if __name__ == "__main__":
    main()
