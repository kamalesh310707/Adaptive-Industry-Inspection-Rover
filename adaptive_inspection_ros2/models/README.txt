MODEL FILES (included)

Source: https://huggingface.co/Ironman1612/defect-detection-model
License: MIT
Architecture: YOLOv8 (Ultralytics), NEU-DET surface defects

Files:
  best.pt              Original Ultralytics weights (for PC training / re-export)
  best_defect.onnx     ONNX export for Jetson Nano OpenCV DNN (imgsz=416)

Classes (match detector.py):
  0 crazing
  1 inclusion
  2 patches
  3 pitted_surface
  4 rolled-in_scale
  5 scratches

On Jetson the detector loads:
  models/best_defect.onnx
  (path set in adaptive_inspection_ros2/config.py as MODEL_PATH)

To re-export on a PC:
  python3 tools/export_yolo_onnx.py --weights models/best.pt --imgsz 416
  then copy the generated ONNX to models/best_defect.onnx
