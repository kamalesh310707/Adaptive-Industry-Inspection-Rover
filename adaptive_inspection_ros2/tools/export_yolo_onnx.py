"""Export an Ultralytics YOLOv8 .pt model to ONNX (run on a PC with `pip install ultralytics`).

Usage:
    python3 tools/export_yolo_onnx.py --weights ../../../models/model_v2_best.pt --imgsz 416
Then copy the generated .onnx to models/best_defect.onnx.
"""
import argparse
import os
import shutil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=416)
    ap.add_argument("--out", default="models/best_defect.onnx")
    a = ap.parse_args()
    from ultralytics import YOLO
    path = YOLO(a.weights).export(format="onnx", imgsz=a.imgsz, opset=12, simplify=True)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    shutil.copy(path, a.out)
    print("Saved", a.out)


if __name__ == "__main__":
    main()
