"""
install_deps.py — Bootstrap ML dependencies for the skin classifier.

Run once before training or inference:
    C:\\Users\\hp\\anaconda3\\python.exe ml/scripts/install_deps.py

This uses the Anaconda base Python (3.13) which is already in the backend venv's
home.  It installs into the SAME Anaconda base env because the backend venv was
built with include-system-site-packages = false, so we install globally into
Anaconda and call the Anaconda python directly from ml/ scripts.
"""

import subprocess
import sys

PYTHON = sys.executable  # whichever python runs this script

TORCH_PACKAGES = [
    "torch==2.12.0+cpu",
    "torchvision==0.22.0+cpu",
]
TORCH_INDEX = "https://download.pytorch.org/whl/cpu"

OTHER_PACKAGES = [
    "albumentations>=1.4.0",
    "opencv-python-headless>=4.10.0",
    "tqdm>=4.66.0",
    "onnx>=1.17.0",
    "onnxruntime>=1.20.0",
]


def run(cmd: list[str]) -> None:
    print(f"\n>>> {' '.join(cmd)}\n")
    result = subprocess.run(cmd, check=False)
    if result.returncode != 0:
        print(f"[WARN] Command returned exit code {result.returncode}. Check output above.")


def main() -> None:
    print("=== Installing PyTorch CPU wheels (torch + torchvision) ===")
    run([
        PYTHON, "-m", "pip", "install",
        "--index-url", TORCH_INDEX,
        *TORCH_PACKAGES,
    ])

    print("\n=== Installing other ML dependencies ===")
    run([
        PYTHON, "-m", "pip", "install",
        *OTHER_PACKAGES,
    ])

    print("\n=== Verifying imports ===")
    verification = """
import torch, torchvision, albumentations, onnx, onnxruntime
print("torch:", torch.__version__)
print("torchvision:", torchvision.__version__)
print("albumentations:", albumentations.__version__)
print("onnx:", onnx.__version__)
print("onnxruntime:", onnxruntime.__version__)
print("CUDA available:", torch.cuda.is_available())
print("\\nAll ML packages installed successfully!")
"""
    subprocess.run([PYTHON, "-c", verification], check=False)


if __name__ == "__main__":
    main()
