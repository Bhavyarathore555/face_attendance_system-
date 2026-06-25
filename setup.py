#!/usr/bin/env python3
"""
FaceAttend - Quick Setup Script
Run this once before launching the app.
"""

import subprocess
import sys
import os
from pathlib import Path

def run(cmd):
    print(f"  → {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"  ✗ Error: {result.stderr.strip()}")
        return False
    return True

def main():
    print("=" * 60)
    print("  FaceAttend - Setup")
    print("=" * 60)

    # Create directories
    for d in ["data", "logs", "reports", "photos"]:
        Path(d).mkdir(exist_ok=True)
        print(f"  ✓ Created directory: {d}/")

    # Install dependencies
    print("\nInstalling Python dependencies...")
    packages = [
        "customtkinter",
        "Pillow",
        "opencv-python",
        "face-recognition",
        "numpy",
        "pandas",
        "openpyxl",
        "reportlab",
    ]
    for pkg in packages:
        print(f"  Installing {pkg}...", end=" ", flush=True)
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", pkg, "-q"],
            capture_output=True, text=True
        )
        if result.returncode == 0:
            print("✓")
        else:
            print(f"✗  ({result.stderr.strip()[:60]})")

    print("\n✓ Setup complete!")
    print("\nTo start the application, run:")
    print(f"  python main.py\n")

if __name__ == "__main__":
    main()
